"""Twiggy Genie: FastAPI, commerce API, Genie UI, and MCP in one service."""
from __future__ import annotations

import json
import asyncio
import logging
import os
import secrets
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv

load_dotenv(".env.local")
load_dotenv(".env/api_key.md")

from argon2 import PasswordHasher
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select

import service
from db import ApiToken, Base, CartItem, Dish, Order, Restaurant, SessionLocal, User, engine
from agent import GROQ_MODEL, events as chat_events
from mcp_api import mcp_app, server

password_hasher = PasswordHasher()


def seed_data() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Restaurant.id).limit(1)):
            return
        archive = Path(os.getenv("DATA_ZIP", "data/1797832421911-twiggy_genie_v1.zip"))
        if not archive.exists():
            return
        with zipfile.ZipFile(archive) as z:
            restaurants = json.loads(z.read("twiggy_genie_v1/restaurants.json"))
            dishes = json.loads(z.read("twiggy_genie_v1/dishes.json"))
        db.add_all([Restaurant(id=x["id"], name=x["name"], city=service.ALIASES.get(x["city"].lower(), x["city"]), cuisine=x["cuisine"], lat=x["lat"], lng=x["lng"], rating=x["rating"], open_hours=x["open_hours"], is_open=x["is_open"], price_band=x["price_band"]) for x in restaurants])
        db.flush()
        db.add_all([Dish(id=x["id"], restaurant_id=x["restaurant_id"], name=x["name"], veg_type=x["veg_type"], jain_friendly=x["jain_friendly"], spice_level=x["spice_level"], allergens=json.dumps(x["allergens"]) if "allergens" in x else None, price=x["price"], prep_minutes=x["prep_minutes"], rating=x["rating"]) for x in dishes])
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.getLogger("twiggy.config").info("Chat provider=Groq model=%s", GROQ_MODEL)
    seed_data()
    async with server.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", version="1.0.0", lifespan=lifespan)


@app.get("/healthz", tags=["health"])
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


class ProfileInput(BaseModel):
    name: str = "Guest"
    address: str = "City centre"
    city: str
    diet: str
    allergens: list[str] = []
    budget: int = Field(default=500, ge=1)


class EvalProfile(BaseModel):
    city: str
    diet: str
    allergens: list[str] = []
    budget: int = Field(default=500, ge=1)


class Credentials(BaseModel):
    email: str
    password: str = Field(min_length=8)


class SignupInput(Credentials):
    name: str = "Guest"
    address: str = "City centre"
    city: str
    diet: str
    allergens: list[str] = []
    budget: int = Field(default=500, ge=1)


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


async def authenticated(authorization: Annotated[str | None, Header()] = None) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Bearer token required")
    raw = authorization.split(" ", 1)[1].strip()
    with SessionLocal() as db:
        user = service.token_user(db, raw)
        if not user: raise HTTPException(401, "Invalid or expired token")
        db.expunge(user)
        return user


AuthUser = Annotated[User, Depends(authenticated)]


def create_user(profile: ProfileInput | EvalProfile, name: str = "Guest", email: str | None = None, password_hash: str | None = None) -> tuple[str, int]:
    try: diet = service.normalize_diet(profile.diet)
    except ValueError as exc: raise HTTPException(422, str(exc))
    city = service.ALIASES.get(profile.city.strip().lower())
    if not city: raise HTTPException(422, "City must match a supplied dataset city")
    with SessionLocal() as db:
        user = User(name=name, email=email, password_hash=password_hash, address=getattr(profile, "address", "City centre"), city=city, diet=diet, allergens=json.dumps(profile.allergens), budget=profile.budget)
        db.add(user); db.flush()
        raw = service.issue_token(db, user)
        return raw, user.id


@app.post("/api/eval/token")
async def eval_token(profile: EvalProfile) -> dict[str, str]:
    raw, _ = create_user(profile)
    return {"token": raw}


@app.post("/api/auth/signup")
async def signup(body: SignupInput) -> dict[str, str]:
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == body.email.lower())):
            raise HTTPException(409, "Email already registered")
    raw, _ = create_user(body, name=body.name, email=body.email.lower(), password_hash=password_hasher.hash(body.password))
    return {"token": raw}


@app.post("/api/auth/login")
async def login(body: Credentials) -> dict[str, str]:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == body.email.lower()))
        if not user or not user.password_hash:
            raise HTTPException(401, "Invalid email or password")
        try: password_hasher.verify(user.password_hash, body.password)
        except Exception: raise HTTPException(401, "Invalid email or password")
        return {"token": service.issue_token(db, user)}


@app.get("/api/profile")
async def get_profile(user: AuthUser) -> dict:
    return {"name": user.name, "address": user.address, "city": user.city, "diet": user.diet, "allergens": json.loads(user.allergens), "budget": user.budget}


@app.put("/api/profile")
async def update_profile(profile: ProfileInput, user: AuthUser) -> dict:
    city = service.ALIASES.get(profile.city.strip().lower())
    if not city: raise HTTPException(422, "City must match a supplied dataset city")
    try: diet = service.normalize_diet(profile.diet)
    except ValueError as exc: raise HTTPException(422, str(exc))
    with SessionLocal() as db:
        stored = db.get(User, user.id)
        stored.name, stored.address = profile.name, profile.address
        stored.city = city
        stored.diet, stored.allergens, stored.budget = diet, json.dumps(profile.allergens), profile.budget
        db.commit()
        return {"status": "updated"}


@app.get("/api/search")
async def search_restaurants(user: AuthUser, query: str | None = None, cuisine: str | None = None, max_price: int | None = None, max_eta_minutes: int | None = None, min_rating: float | None = None, diet: str | None = None, exclude_allergens: list[str] | None = None) -> list[dict]:
    with SessionLocal() as db:
        return service.search(db, db.get(User, user.id), query=query, cuisine=cuisine, max_price=max_price, max_eta_minutes=max_eta_minutes, min_rating=min_rating, diet=diet, exclude_allergens=exclude_allergens)


@app.get("/api/restaurants/{restaurant_id}/menu")
async def get_menu(restaurant_id: str, user: AuthUser) -> dict:
    try:
        with SessionLocal() as db: return service.menu(db, db.get(User, user.id), restaurant_id)
    except ValueError as e: raise HTTPException(404, str(e))


class AddBody(BaseModel):
    dish_id: str
    quantity: int = 1
    mode: str = "add"
    replace_cart: bool = False
    diet: str | None = None
    exclude_allergens: list[str] | None = None


@app.post("/api/cart/items")
async def add_cart(body: AddBody, user: AuthUser) -> dict:
    try:
        with SessionLocal() as db: return service.add(db, db.get(User, user.id), body.dish_id, body.quantity, body.mode, body.replace_cart, body.diet, body.exclude_allergens)
    except ValueError as e: raise HTTPException(400, str(e))


@app.get("/api/cart")
async def get_cart(user: AuthUser) -> dict:
    with SessionLocal() as db: return service.view(db, db.get(User, user.id))


class PreviewBody(BaseModel):
    max_total: int | None = None
    max_eta_minutes: int | None = None
    diet: str | None = None
    exclude_allergens: list[str] | None = None
    acknowledge_over_limit: bool = False


@app.post("/api/orders/preview")
async def preview_order(body: PreviewBody, user: AuthUser) -> dict:
    try:
        with SessionLocal() as db: return service.preview(db, db.get(User, user.id), body.max_total, body.max_eta_minutes, body.diet, body.exclude_allergens, body.acknowledge_over_limit)
    except ValueError as e: raise HTTPException(400, str(e))


class PlaceBody(BaseModel): confirmation_id: str


@app.post("/api/orders")
async def place_order(body: PlaceBody, user: AuthUser) -> dict:
    try:
        with SessionLocal() as db: return service.place(db, db.get(User, user.id), body.confirmation_id)
    except ValueError as e: raise HTTPException(400, str(e))


@app.get("/api/orders/{order_id}")
async def track_order(order_id: int, user: AuthUser) -> dict:
    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
        if not order: raise HTTPException(404, "Order not found")
        return {"order_id": order.id, "status": service.order_status(order), "total": order.total}


@app.get("/api/orders")
async def list_orders(user: AuthUser) -> list[dict]:
    with SessionLocal() as db:
        rows = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()).limit(20)).all()
        return [{"order_id": row.id, "status": service.order_status(row), "total": row.total} for row in rows]


@app.get("/api/orders/{order_id}/events")
async def order_events(order_id: int, user: AuthUser):
    async def stream():
        while True:
            with SessionLocal() as db:
                row = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
                if row is None:
                    yield "event: error\ndata: {\"message\":\"Order not found\"}\n\n"
                    return
                status = service.order_status(row)
                payload = json.dumps({"order_id": row.id, "status": status, "total": row.total})
            yield f"event: status\ndata: {payload}\n\n"
            if status in {"DELIVERED", "CANCELLED"}: return
            await asyncio.sleep(5)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/orders/{order_id}/cancel")
async def cancel_order(order_id: int, user: AuthUser) -> dict:
    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
        if not order: raise HTTPException(404, "Order not found")
        if service.order_status(order) not in {"PLACED", "ACCEPTED"}: raise HTTPException(409, "Cancellation is allowed only before PREPARING")
        order.cancelled = True; db.commit()
        return {"order_id": order.id, "status": "CANCELLED"}


@app.post("/api/chat")
async def chat(body: ChatInput, user: AuthUser, authorization: Annotated[str | None, Header()] = None):
    token = authorization.split(" ", 1)[1].strip() if authorization else ""
    return StreamingResponse(chat_events(user, token, body.message, body.conversation_id), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


app.mount("/static", StaticFiles(directory=Path(__file__).with_name("static")), name="static")


@app.get("/", response_class=HTMLResponse)
async def home() -> str:
    return Path(__file__).with_name("static").joinpath("index.html").read_text(encoding="utf-8")


# Mount last: this keeps /mcp exact while leaving all REST and UI routes reachable.
app.mount("/", mcp_app)
