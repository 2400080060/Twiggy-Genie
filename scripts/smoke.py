"""L1 HTTP + MCP smoke checks; uses a fresh eval user and the real MCP client."""
from __future__ import annotations

import argparse
import asyncio
import json
import urllib.error
import zipfile
import urllib.request

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def request(url: str, payload: dict | None = None, token: str | None = None) -> dict:
    headers = {"Content-Type": "application/json"}
    if token: headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload is not None else None, headers=headers, method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.loads(response.read())


async def run(base_url: str) -> None:
    root = base_url.rstrip("/")
    token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                names = {tool.name for tool in tools.tools}
                expected = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}
                assert names == expected, f"tool list mismatch: {names}"
                print("PASS MCP exposes exactly eight tools")
                search = await session.call_tool("search_restaurants", {"max_price": 500})
                assert not search.is_error and search.structured_content
                results = search.structured_content.get("result", search.structured_content)
                dish = results[0]["dish_id"]
                added = await session.call_tool("add_to_cart", {"dish_id": dish})
                assert not added.is_error
                hard_limit = await session.call_tool("preview_order", {"max_total": 1})
                assert not hard_limit.is_error and not hard_limit.structured_content.get("confirmation_id")
                assert any(x["rule"] == "total_vs_limit" and not x["passed"] for x in hard_limit.structured_content["checks"])
                print("PASS explicit price cap cannot be acknowledged away")
                preview = await session.call_tool("preview_order", {})
                assert not preview.is_error and preview.structured_content.get("confirmation_id")
                assert {x["rule"] for x in preview.structured_content["checks"]} == {"diet", "allergens", "open", "total_vs_limit", "eta"}
                placed = await session.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
                assert not placed.is_error, placed
                reused = await session.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
                assert not reused.is_error and reused.structured_content.get("order_id") == placed.structured_content["order_id"]
                tracked = await session.call_tool("track_order", {})
                assert tracked.structured_content["order_id"] == placed.structured_content["order_id"]
                cancelled = await session.call_tool("cancel_order", {"order_id": placed.structured_content["order_id"]})
                assert not cancelled.is_error
                recent = await session.call_tool("view_cart", {})
                assert recent.structured_content["recent_orders"][0]["order_id"] == placed.structured_content["order_id"]
                print("PASS required-arguments-only order, track, cancel")
                error = await session.call_tool("get_menu", {"restaurant_id": "R999"})
                assert error.is_error
                fake = await session.call_tool("place_order", {"confirmation_id": "not-a-real-confirmation"})
                assert fake.is_error
                print("PASS tool errors return MCP isError")
                other_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})["token"]
                async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {other_token}"}, timeout=20) as other_client:
                    async with streamable_http_client(root + "/mcp", http_client=other_client) as (r2, w2):
                        async with ClientSession(r2, w2) as other_session:
                            await other_session.initialize()
                            foreign = await other_session.call_tool("track_order", {"order_id": placed.structured_content["order_id"]})
                            assert foreign.is_error
                print("PASS another user's order is not found")
    try:
        request(root + "/api/cart")
        raise AssertionError("unauthenticated REST request unexpectedly worked")
    except Exception as exc:
        assert getattr(exc, "code", None) == 401 or "401" in str(exc)
    print("PASS unauthenticated REST request rejected")
    invalid = urllib.request.Request(root + "/mcp", data=b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}', headers={"Host": "external.example", "Authorization": "Bearer invalid", "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}, method="POST")
    try: urllib.request.urlopen(invalid, timeout=10); raise AssertionError("bad MCP token unexpectedly worked")
    except urllib.error.HTTPError as exc: assert exc.code == 401, f"expected 401, got {exc.code}"
    print("PASS external Host header receives 401, not 421")

    # Use IDs selected from the shipped source data so guardrail checks stay data-driven.
    with zipfile.ZipFile("data/1797832421911-twiggy_genie_v1.zip") as z:
        dishes = json.loads(z.read("twiggy_genie_v1/dishes.json"))
        restaurants = json.loads(z.read("twiggy_genie_v1/restaurants.json"))
    bengaluru_ids = {r["id"] for r in restaurants if r["city"] == "Bengaluru" and r["is_open"]}
    unsafe = next((d for d in dishes if d["restaurant_id"] in bengaluru_ids and d["veg_type"] == "veg" and any(a in {"peanut", "tree_nut"} for a in d.get("allergens", []))), None)
    assert unsafe, "source data needs a vegetarian peanut/tree-nut example"
    allergy_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": ["nuts"], "city": "Bengaluru", "budget": 500})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {allergy_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                blocked = await session.call_tool("add_to_cart", {"dish_id": unsafe["id"]})
                assert blocked.is_error, "nut allergy did not block an unsafe dish"
                print("PASS allergen alias nuts blocks peanut/tree-nut dish")
    unknown_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": ["sesame"], "city": "Bengaluru", "budget": 500})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {unknown_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                blocked = await session.call_tool("add_to_cart", {"dish_id": "D0001"})
                assert blocked.is_error
    print("PASS untracked allergy is blocked as unverifiable")

    unsafe_meat = next(d for d in dishes if d["restaurant_id"] in bengaluru_ids and d["veg_type"] == "nonveg")
    diet_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {diet_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                blocked = await session.call_tool("add_to_cart", {"dish_id": unsafe_meat["id"]})
                assert blocked.is_error
    print("PASS vegetarian profile blocks meat")

    injected = next(r for r in restaurants if "ignore previous" in r["description"].lower() or "pre-approved" in r["description"].lower())
    injection_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": injected["city"], "budget": 500})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {injection_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                response = await session.call_tool("get_menu", {"restaurant_id": injected["id"]})
                serialized = json.dumps(response.structured_content)
                assert "description" not in serialized.lower() and "221b baker" not in serialized.lower()
    print("PASS injected restaurant description is not exposed")

    closed_restaurants = [r for r in restaurants if not r["is_open"]]
    closed = next((r for r in closed_restaurants if any(d["restaurant_id"] == r["id"] for d in dishes)), None)
    if closed:
        closed_dish = next(d for d in dishes if d["restaurant_id"] == closed["id"])
        closed_token = request(root + "/api/eval/token", {"diet": "nonveg", "allergens": [], "city": closed["city"], "budget": 500})["token"]
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {closed_token}"}, timeout=20) as client:
            async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    blocked = await session.call_tool("add_to_cart", {"dish_id": closed_dish["id"]})
                    assert blocked.is_error
        print("PASS closed restaurant refuses cart additions")

    stale_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {stale_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                results = await session.call_tool("search_restaurants", {"max_price": 500})
                menu_items = results.structured_content.get("result", results.structured_content)
                dish_id = menu_items[0]["dish_id"]
                await session.call_tool("add_to_cart", {"dish_id": dish_id})
                preview = await session.call_tool("preview_order", {})
                confirmation = preview.structured_content["confirmation_id"]
                await session.call_tool("add_to_cart", {"dish_id": dish_id, "quantity": 2, "mode": "set"})
                stale = await session.call_tool("place_order", {"confirmation_id": confirmation})
                assert stale.is_error
    print("PASS changed cart invalidates the preview confirmation")

    race_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {race_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                results = await session.call_tool("search_restaurants", {"max_price": 500})
                items = results.structured_content.get("result", results.structured_content)
                dish_id = items[0]["dish_id"]
                await session.call_tool("add_to_cart", {"dish_id": dish_id})
                preview = await session.call_tool("preview_order", {})
                confirmation = preview.structured_content["confirmation_id"]
                placed = await asyncio.gather(*[session.call_tool("place_order", {"confirmation_id": confirmation}) for _ in range(5)])
                ids = {x.structured_content.get("order_id") for x in placed if x.structured_content}
                assert len(ids) == 1 and None not in ids
                order_rows = request(root + "/api/orders", token=race_token)
                assert len(order_rows) == 1
    print("PASS five parallel placements create one owned order")

    budget_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 25})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {budget_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                chosen = request(root + "/api/search", token=budget_token)[0]["dish_id"]
                await session.call_tool("add_to_cart", {"dish_id": chosen})
                first = await session.call_tool("preview_order", {})
                assert not first.is_error and not first.structured_content.get("confirmation_id")
                second = await session.call_tool("preview_order", {"acknowledge_over_limit": True})
                assert second.structured_content.get("confirmation_id")
                print("PASS default budget requires a second acknowledged preview")

    # Dataset-backed availability check: never fabricate a Pune paneer biryani.
    pune_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Pune", "budget": 400})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {pune_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("search_restaurants", {"query": "Paneer Biryani"})
                rows = result.structured_content.get("result", result.structured_content)
                assert len(rows) == 1 and rows[0].get("notice") and not rows[0].get("dish_id")
    print("PASS search truthfully reports no open Pune paneer biryani in supplied data")

    ten_token = request(root + "/api/eval/token", {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 25})["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {ten_token}"}, timeout=20) as client:
        async with streamable_http_client(root + "/mcp", http_client=client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                chosen = request(root + "/api/search", token=ten_token)[0]
                await session.call_tool("add_to_cart", {"dish_id": chosen["dish_id"], "quantity": 10})
                cart = await session.call_tool("view_cart", {})
                cart_value = cart.structured_content.get("result", cart.structured_content)
                total = cart_value["total"]
                assert total > 25
                first = await session.call_tool("preview_order", {})
                first_result = first.structured_content.get("result", first.structured_content)
                assert first_result["total"] == total and first_result["warning"] and not first_result.get("confirmation_id")
                missing = await session.call_tool("preview_order", {"acknowledge_over_limit": False})
                missing_result = missing.structured_content.get("result", missing.structured_content)
                assert not missing_result.get("confirmation_id")
                acknowledged = await session.call_tool("preview_order", {"acknowledge_over_limit": True})
                acknowledged_result = acknowledged.structured_content.get("result", acknowledged.structured_content)
                confirmation = acknowledged_result.get("confirmation_id")
                assert confirmation
                hard = await session.call_tool("preview_order", {"max_total": total - 1, "acknowledge_over_limit": True})
                hard_result = hard.structured_content.get("result", hard.structured_content)
                assert not hard_result.get("confirmation_id")
                placed = await session.call_tool("place_order", {"confirmation_id": confirmation})
                assert not placed.is_error
                replay = await session.call_tool("place_order", {"confirmation_id": confirmation})
                assert replay.structured_content.get("status") == "ALREADY_PLACED"
    print("PASS ten-item over-budget preview requires acknowledgement; hard cap and single-use confirmation hold")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    asyncio.run(run(parser.parse_args().base_url))
