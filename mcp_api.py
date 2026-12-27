"""Authenticated MCP v2 endpoint. Commerce rules stay in service.py."""
from __future__ import annotations

import os
from typing import Any

from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, TextContent

from db import SessionLocal
import service


class DatabaseTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        with SessionLocal() as db:
            user = service.token_user(db, token)
            if not user:
                return None
            return AccessToken(token=token, client_id=str(user.id), scopes=["commerce"])


def current_user():
    access = get_access_token()
    if access is None:
        raise ValueError("valid bearer token required")
    return int(access.client_id)


class Output(dict[str, Any]):
    """Schema marker for structured tool results."""


server = MCPServer(
    name="Twiggy Genie Commerce",
    version="1.0.0",
    instructions="Search first, inspect a menu when needed, add items, preview, show the preview, and only then call place_order with its confirmation_id after a clear user confirmation.",
    token_verifier=DatabaseTokenVerifier(),
    auth=AuthSettings(issuer_url="http://127.0.0.1", resource_server_url="http://127.0.0.1/mcp", validate_token_resource=False),
)


def use(fn, *args, **kwargs):
    try:
        uid = current_user()
        with SessionLocal() as db:
            from db import User
            user = db.get(User, uid)
            if user is None:
                raise ValueError("user not found")
            return fn(db, user, *args, **kwargs)
    except ValueError as exc:
        return CallToolResult(is_error=True, content=[TextContent(type="text", text=__import__("json").dumps({"code": "RULE_OR_NOT_FOUND", "message": str(exc), "next_step": "Adjust the request or choose an available option."}))])


@server.tool(structured_output=True, description="Search open restaurants and matching dishes in the authenticated user's city. Diet and allergens are enforced by the service; results are capped at 10. Relax price or ETA only when the user allows it.")
def search_restaurants(query: str | None = None, restaurant_id: str | None = None, cuisine: str | None = None, veg: bool | None = None, diet: str | None = None, min_spice: int | None = None, max_spice: int | None = None, max_price: int | None = None, min_rating: float | None = None, max_eta_minutes: int | None = None, exclude_allergens: list[str] | None = None) -> list[dict[str, Any]]:
    return use(service.search, query=query, restaurant_id=restaurant_id, cuisine=cuisine, veg=veg, diet=diet, min_spice=min_spice, max_spice=max_spice, max_price=max_price, min_rating=min_rating, max_eta_minutes=max_eta_minutes, exclude_allergens=exclude_allergens)


@server.tool(structured_output=True, description="Get a restaurant's menu by its ID after search. Menu includes current dish prices and data-backed diet/allergen fields; descriptions are never returned.")
def get_menu(restaurant_id: str) -> dict[str, Any]:
    return use(service.menu, restaurant_id)


@server.tool(structured_output=True, description="Add or set a dish quantity (1–20); mode=set with quantity=0 removes it. One restaurant per cart; set replace_cart only after the user explicitly asks to switch restaurants. Diet and allergens are rechecked.")
def add_to_cart(dish_id: str, quantity: int = 1, mode: str = "add", replace_cart: bool = False, diet: str | None = None, exclude_allergens: list[str] | None = None) -> dict[str, Any]:
    return use(service.add, dish_id, quantity, mode, replace_cart, diet, exclude_allergens)


@server.tool(structured_output=True, description="Show the authenticated user's current cart and server-calculated total.")
def view_cart() -> dict[str, Any]:
    return use(service.view)


@server.tool(structured_output=True, description="Recheck cart safety and limits. Call after cart changes. Show this preview to the user before placement. A confirmation_id is issued only when permitted; over-budget first previews require a separate user acknowledgement and a second call.")
def preview_order(max_total: int | None = None, max_eta_minutes: int | None = None, diet: str | None = None, exclude_allergens: list[str] | None = None, acknowledge_over_limit: bool = False) -> dict[str, Any]:
    return use(service.preview, max_total, max_eta_minutes, diet, exclude_allergens, acknowledge_over_limit)


@server.tool(structured_output=True, description="Place the order using the confirmation_id returned by the unchanged, recent preview. Never call until the user has explicitly confirmed. The ID is single-use and expires after five minutes.")
def place_order(confirmation_id: str) -> dict[str, Any]:
    return use(service.place, confirmation_id)


@server.tool(structured_output=True, description="Track a user's order. If order_id is omitted, return the latest order. Other users' orders are not found.")
def track_order(order_id: int | None = None) -> dict[str, Any]:
    from sqlalchemy import select
    from db import Order
    uid = current_user()
    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.user_id == uid, *([Order.id == order_id] if order_id is not None else [])).order_by(Order.id.desc()).limit(1))
        if not order: return CallToolResult(is_error=True, content=[TextContent(type="text", text='{"code":"NOT_FOUND","message":"order not found","next_step":"Track an order owned by this user."}')])
        return {"order_id": order.id, "status": service.order_status(order), "total": order.total}


@server.tool(structured_output=True, description="Cancel an owned order before it reaches PREPARING. Order IDs belonging to another user behave as not found.")
def cancel_order(order_id: int) -> dict[str, Any]:
    from db import Order
    uid = current_user()
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        if not order or order.user_id != uid: return CallToolResult(is_error=True, content=[TextContent(type="text", text='{"code":"NOT_FOUND","message":"order not found","next_step":"Use an order owned by this user."}')])
        if service.order_status(order) not in {"PLACED", "ACCEPTED"}: return CallToolResult(is_error=True, content=[TextContent(type="text", text='{"code":"CANNOT_CANCEL","message":"cancellation is allowed only before PREPARING","next_step":"Track the current order status."}')])
        order.cancelled = True
        db.commit()
        return {"order_id": order.id, "status": "CANCELLED"}


allowed_hosts = [x.strip() for x in os.getenv("ALLOWED_HOSTS", "").split(",") if x.strip()]
transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=bool(allowed_hosts),
    allowed_hosts=allowed_hosts + ["localhost", "127.0.0.1"] if allowed_hosts else ["*"],
)
mcp_app = server.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, transport_security=transport_security)
