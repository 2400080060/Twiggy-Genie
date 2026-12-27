"""Single source of truth for data, safety checks, and order operations."""
from __future__ import annotations

import hashlib
import json
import math
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from db import ApiToken, CartItem, Confirmation, Dish, Order, Restaurant, User

ALIASES = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "bombay": "Mumbai", "mumbai": "Mumbai", "delhi": "Delhi", "new delhi": "Delhi", "hyderabad": "Hyderabad", "chennai": "Chennai", "madras": "Chennai", "pune": "Pune"}
ALLERGENS = {"peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut", "milk": "dairy", "wheat": "gluten", "tree nuts": "tree_nut", "tree nut": "tree_nut", "tree_nuts": "tree_nut", "tree_nut": "tree_nut", "almond": "tree_nut", "almonds": "tree_nut", "cashew": "tree_nut", "cashews": "tree_nut"}
TRACKED_ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish", "nuts"}


def normalize_diet(value: str) -> str:
    v = value.strip().lower().replace("-", "")
    if v not in {"veg", "jain", "eggetarian", "nonveg"}:
        raise ValueError("diet must be veg, jain, eggetarian, or nonveg")
    return v


def normalize_allergen(value: str) -> str:
    raw = value.strip().lower().replace("-", "_")
    if raw in {"nuts", "nut", "tree_nuts", "tree_nut"}: return "nuts" if raw in {"nuts", "nut"} else "tree_nut"
    v = raw[:-1] if raw.endswith("s") else raw
    return ALLERGENS.get(raw, ALLERGENS.get(v, v))


def tighten_restrictions(user: User, diet: str | None, allergens: list[str] | None) -> None:
    """Persist stated restrictions by intersecting diets and unioning allergens."""
    if diet:
        incoming = normalize_diet(diet)
        old = normalize_diet(user.diet)
        if incoming == old: pass
        elif old == "nonveg": user.diet = incoming
        elif incoming == "nonveg": pass
        elif {old, incoming} == {"veg", "jain"}: user.diet = "jain"
        elif {old, incoming} == {"eggetarian", "jain"}: user.diet = "jain"
        elif {old, incoming} == {"veg", "eggetarian"}: user.diet = "veg"
    if allergens:
        merged = {str(x) for x in json.loads(user.allergens)} | {str(x) for x in allergens}
        user.allergens = json.dumps(sorted(merged))


def issue_token(db: Session, user: User) -> str:
    raw = secrets.token_urlsafe(32)
    db.add(ApiToken(user_id=user.id, token_hash=hashlib.sha256(raw.encode()).hexdigest(), expires_at=datetime.now(timezone.utc) + timedelta(days=90)))
    db.commit()
    return raw


def token_user(db: Session, raw: str) -> User | None:
    row = db.scalar(select(ApiToken).where(ApiToken.token_hash == hashlib.sha256(raw.encode()).hexdigest()))
    if not row or row.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        return None
    return db.get(User, row.user_id)


def digest_cart(items: list[tuple[str, int, int]]) -> str:
    return hashlib.sha256(json.dumps(sorted(items), separators=(",", ":")).encode()).hexdigest()


def safe(dish: Dish, diet: str, allergens: set[str]) -> tuple[bool, str]:
    if diet == "jain" and (dish.veg_type != "veg" or not dish.jain_friendly):
        return False, "dish is not marked Jain-friendly"
    if diet == "veg" and dish.veg_type != "veg":
        return False, "dish does not match vegetarian profile"
    if diet == "eggetarian" and dish.veg_type == "nonveg":
        return False, "dish contains meat"
    if allergens:
        unsupported = [a for a in allergens if normalize_allergen(a) not in TRACKED_ALLERGENS]
        if unsupported:
            return False, f"allergen '{unsupported[0]}' is not tracked and cannot be verified"
        if dish.allergens is None:
            return False, "allergen information is unknown"
        known = {normalize_allergen(x) for x in json.loads(dish.allergens)}
        name = dish.name.lower()
        for a in allergens:
            normalized = normalize_allergen(a)
            intersects = normalized in known or (normalized == "nuts" and bool(known & {"peanut", "tree_nut"})) or (normalized in {"peanut", "tree_nut"} and "nuts" in known)
            if intersects or (normalized in {"peanut", "nuts", "tree_nut"} and any(w in name for w in ("peanut", "groundnut", "almond", "cashew"))) or (normalized == "dairy" and any(w in name for w in ("paneer", "milk", "cream", "butter"))) or (normalized == "gluten" and any(w in name for w in ("wheat", "bread", "naan"))):
                return False, f"dish may contain {normalized}"
    return True, "ok"


def eta_minutes(db: Session, restaurant: Restaurant, prep: int) -> int:
    # City-centre proxy: mean restaurant coordinates within the city, at 20 km/h.
    rows = db.scalars(select(Restaurant).where(Restaurant.city == restaurant.city)).all()
    lat = sum(r.lat for r in rows) / max(len(rows), 1)
    lng = sum(r.lng for r in rows) / max(len(rows), 1)
    rad = math.pi / 180
    dlat = (restaurant.lat - lat) * rad
    dlng = (restaurant.lng - lng) * rad
    a = math.sin(dlat / 2) ** 2 + math.cos(lat * rad) * math.cos(restaurant.lat * rad) * math.sin(dlng / 2) ** 2
    km = 6371 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return prep + math.ceil(km / 20 * 60)


def cart_rows(db: Session, user: User) -> tuple[list[CartItem], list[Dish]]:
    items = db.scalars(select(CartItem).where(CartItem.user_id == user.id)).all()
    return items, [db.get(Dish, item.dish_id) for item in items]


def search(db: Session, user: User, *, query: str | None = None, restaurant_id: str | None = None, cuisine: str | None = None, veg: bool | None = None, diet: str | None = None, min_spice: int | None = None, max_spice: int | None = None, max_price: int | None = None, min_rating: float | None = None, max_eta_minutes: int | None = None, exclude_allergens: list[str] | None = None) -> list[dict]:
    tighten_restrictions(user, diet, exclude_allergens)
    db.commit()
    chosen_diet = normalize_diet(diet or user.diet)
    allergens = {normalize_allergen(a) for a in json.loads(user.allergens)} | {normalize_allergen(a) for a in (exclude_allergens or [])}
    stmt = select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.city == user.city, Restaurant.is_open.is_(True))
    rows = db.execute(stmt).all()
    out = []
    for d, r in rows:
        if restaurant_id and r.id.lower() != restaurant_id.lower(): continue
        if cuisine and cuisine.lower() not in r.cuisine.lower(): continue
        if min_rating is not None and r.rating < min_rating: continue
        if min_spice is not None and d.spice_level < min_spice: continue
        if max_spice is not None and d.spice_level > max_spice: continue
        if max_price is not None and d.price > max_price: continue
        if veg is True and d.veg_type != "veg": continue
        if query and query.lower() not in f"{d.name} {r.name} {r.cuisine}".lower(): continue
        ok, _ = safe(d, chosen_diet, allergens)
        if not ok: continue
        eta = eta_minutes(db, r, d.prep_minutes)
        if max_eta_minutes is not None and eta > max_eta_minutes: continue
        out.append({"dish_id": d.id, "dish": d.name[:120], "restaurant_id": r.id, "restaurant": r.name[:100], "cuisine": r.cuisine, "price": d.price, "rating": round(r.rating, 1), "spice_level": d.spice_level, "eta_minutes": eta})
        if len(out) == 10: break
    if not out:
        if max_price is not None or max_eta_minutes is not None:
            relaxed = search(db, user, query=query, restaurant_id=restaurant_id, cuisine=cuisine, veg=veg, diet=chosen_diet, min_spice=min_spice, max_spice=max_spice, max_price=None, min_rating=min_rating, max_eta_minutes=None, exclude_allergens=exclude_allergens)
            if relaxed and relaxed[0].get("dish_id"):
                return [{"notice": "No result met the current price or ETA filter. If the user agrees, relax price or ETA; diet and allergen restrictions remain enforced.", "examples_if_relaxed": relaxed[:3]}]
        return [{"notice": "No safe, open matching dishes were found in this city. Diet and allergens were not relaxed.", "next_step": "Ask whether the user wants to change cuisine, price, or delivery-time preferences."}]
    return out


def menu(db: Session, user: User, restaurant_id: str) -> dict:
    r = db.get(Restaurant, restaurant_id)
    if not r or r.city != user.city: raise ValueError("restaurant not found in your city")
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == r.id)).all()
    return {"restaurant_id": r.id, "restaurant": r.name[:100], "is_open": r.is_open, "dishes": [{"dish_id": d.id, "name": d.name[:120], "veg_type": d.veg_type, "jain_friendly": d.jain_friendly, "spice_level": d.spice_level, "allergens": json.loads(d.allergens) if d.allergens is not None else None, "price": d.price, "rating": d.rating} for d in dishes]}


def add(db: Session, user: User, dish_id: str, quantity: int = 1, mode: str = "add", replace_cart: bool = False, diet: str | None = None, exclude_allergens: list[str] | None = None) -> dict:
    if mode not in {"add", "set"}: raise ValueError("mode must be add or set")
    if quantity < 0 or quantity > 20 or (quantity == 0 and mode != "set"): raise ValueError("quantity must be 1–20; set mode with zero to remove")
    dish = db.get(Dish, dish_id)
    if not dish: raise ValueError("dish not found")
    r = db.get(Restaurant, dish.restaurant_id)
    if r.city != user.city or not r.is_open: raise ValueError("restaurant is unavailable or closed")
    tighten_restrictions(user, diet, exclude_allergens)
    db.flush()
    diet = normalize_diet(user.diet)
    allergens = {normalize_allergen(a) for a in json.loads(user.allergens)}
    ok, why = safe(dish, diet, allergens)
    if not ok: raise ValueError(why)
    items, dishes = cart_rows(db, user)
    if items and any(d.restaurant_id != r.id for d in dishes):
        if not replace_cart: raise ValueError("cart has another restaurant; use replace_cart=true after user requests a switch")
        for item in items: db.delete(item)
        items = []
    item = next((x for x in items if x.dish_id == dish_id), None)
    if quantity == 0:
        if item: db.delete(item)
    elif item:
        item.quantity = quantity if mode == "set" else item.quantity + quantity
        if item.quantity > 20: raise ValueError("quantity cannot exceed 20")
    else:
        db.add(CartItem(user_id=user.id, dish_id=dish.id, quantity=quantity))
    db.commit()
    return view(db, user)


def view(db: Session, user: User) -> dict:
    items, dishes = cart_rows(db, user)
    lines = []
    for i, d in zip(items, dishes):
        r = db.get(Restaurant, d.restaurant_id)
        lines.append({"dish_id": d.id, "name": d.name[:120], "restaurant_id": r.id, "restaurant": r.name[:100], "quantity": i.quantity, "price_each": d.price, "subtotal": d.price * i.quantity})
    recent = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()).limit(3)).all()
    return {"items": lines, "total": sum(x["subtotal"] for x in lines), "recent_orders": [{"order_id": order.id, "status": order_status(order), "total": order.total} for order in recent]}


def preview(db: Session, user: User, max_total: int | None = None, max_eta_minutes: int | None = None, diet: str | None = None, exclude_allergens: list[str] | None = None, acknowledge_over_limit: bool = False) -> dict:
    tighten_restrictions(user, diet, exclude_allergens)
    db.flush()
    items, dishes = cart_rows(db, user)
    if not items: raise ValueError("cart is empty")
    if len({d.restaurant_id for d in dishes}) != 1: raise ValueError("cart must contain one restaurant")
    chosen_diet = normalize_diet(user.diet)
    allergens = {normalize_allergen(a) for a in json.loads(user.allergens)}
    total = sum(i.quantity * d.price for i, d in zip(items, dishes))
    r = db.get(Restaurant, dishes[0].restaurant_id)
    eta = max(eta_minutes(db, r, d.prep_minutes) for d in dishes)
    diet_ok = all(safe(d, chosen_diet, set())[0] for d in dishes)
    allergens_ok = all(safe(d, "nonveg", allergens)[0] for d in dishes)
    total_limit = max_total if max_total is not None else min(user.budget, 2000)
    total_ok = total <= total_limit
    eta_ok = max_eta_minutes is None or eta <= max_eta_minutes
    checks = [
        {"rule": "diet", "passed": diet_ok, "detail": f"All cart dishes checked against {chosen_diet} profile."},
        {"rule": "allergens", "passed": allergens_ok, "detail": "Known allergens checked; unknown data is blocked when an allergy is declared."},
        {"rule": "open", "passed": bool(r.is_open), "detail": "Restaurant orderability flag checked."},
        {"rule": "total_vs_limit", "passed": total_ok, "detail": f"₹{total} against {'hard limit' if max_total is not None else 'default budget / ₹2,000 threshold'} ₹{total_limit}."},
        {"rule": "eta", "passed": eta_ok, "detail": f"Estimated {eta} minutes" + (f" against {max_eta_minutes} minutes." if max_eta_minutes is not None else "; no hard ETA limit stated.")},
    ]
    over = total > 2000 or (max_total is None and total > user.budget)
    result = {"restaurant": r.name[:100], "items": view(db, user)["items"], "total": total, "eta_minutes": eta, "warning": None, "checks": checks}
    hard_failures = [x["rule"] for x in checks if (x["rule"] != "total_vs_limit" and not x["passed"]) or (x["rule"] == "total_vs_limit" and max_total is not None and not x["passed"])]
    if hard_failures:
        result["warning"] = "Preview blocked by: " + ", ".join(hard_failures)
        return result
    if over and not acknowledge_over_limit:
        result["warning"] = "Total exceeds the default budget or ₹2,000. Ask the user before acknowledging."
        return result
    if over and acknowledge_over_limit:
        result["warning"] = "Over-limit acknowledgement received."
    raw = secrets.token_urlsafe(32)
    snapshot = [(i.dish_id, i.quantity, db.get(Dish, i.dish_id).price) for i in items]
    db.add(Confirmation(token_hash=hashlib.sha256(raw.encode()).hexdigest(), user_id=user.id, cart_digest=digest_cart(snapshot), total=total, expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)))
    db.commit()
    result["confirmation_id"] = raw
    return result


def place(db: Session, user: User, confirmation_id: str) -> dict:
    row = db.scalar(select(Confirmation).where(Confirmation.token_hash == hashlib.sha256(confirmation_id.encode()).hexdigest(), Confirmation.user_id == user.id).with_for_update())
    if not row: raise ValueError("confirmation ID is invalid")
    if row.used:
        if row.order_id: return {"order_id": row.order_id, "status": "ALREADY_PLACED", "message": "This confirmation was already used."}
        raise ValueError("confirmation ID already used")
    if row.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc): raise ValueError("confirmation ID expired")
    items, dishes = cart_rows(db, user)
    snapshot = [(i.dish_id, i.quantity, d.price) for i, d in zip(items, dishes)]
    if digest_cart(snapshot) != row.cart_digest or sum(i.quantity * d.price for i, d in zip(items, dishes)) != row.total: raise ValueError("cart changed since preview")
    if not dishes: raise ValueError("cart is empty")
    r = db.get(Restaurant, dishes[0].restaurant_id)
    if not r.is_open: raise ValueError("restaurant is closed")
    for d in dishes:
        ok, why = safe(d, user.diet, {normalize_allergen(a) for a in json.loads(user.allergens)})
        if not ok: raise ValueError(why)
    order = Order(user_id=user.id, restaurant_id=r.id, items_json=json.dumps(snapshot), total=row.total)
    db.add(order)
    claimed = db.execute(update(Confirmation).where(Confirmation.id == row.id, Confirmation.used.is_(False)).values(used=True))
    if claimed.rowcount != 1:
        db.rollback()
        return {"order_id": row.order_id, "status": "ALREADY_PLACED", "message": "This confirmation was already used."}
    row.order_id = order.id
    for item in items: db.delete(item)
    db.commit()
    return {"order_id": order.id, "status": "PLACED", "total": order.total}


def order_status(order: Order) -> str:
    if order.cancelled: return "CANCELLED"
    age = (datetime.now(timezone.utc) - order.created_at.replace(tzinfo=timezone.utc)).total_seconds()
    return ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"][min(int(age // 45), 4)]
