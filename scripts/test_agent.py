"""Verify Groq tool calls use MCP and host-gated confirmation with a stub."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import urllib.request
import httpx
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent
from db import SessionLocal
import service


async def main():
    root = os.getenv("TWIGGY_BASE_URL", "http://127.0.0.1:8080")
    payload = json.dumps({"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}).encode()
    req = urllib.request.Request(root + "/api/eval/token", payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as response: token = json.loads(response.read())["token"]
    add = urllib.request.Request(root + "/api/cart/items", json.dumps({"dish_id": "D0001"}).encode(), headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"}, method="POST")
    with urllib.request.urlopen(add): pass
    with SessionLocal() as db: user = service.token_user(db, token)
    original_post = httpx.AsyncClient.post
    original_key = os.environ.get("GROQ_API_KEY")
    os.environ["GROQ_API_KEY"] = "test-only-stub"
    calls = 0
    fail_once = True
    async def fake_post(client, url, **kwargs):
        nonlocal calls, fail_once
        if "/chat/completions" not in url:
            return await original_post(client, url, **kwargs)
        if fail_once:
            fail_once = False
            raise httpx.ReadTimeout("stub timeout")
        assert all(tool["function"]["name"] != "place_order" for tool in kwargs["json"]["tools"])
        latest_user = kwargs["json"]["messages"][-1].get("content", "").lower()
        if calls % 2 == 0 and "yes, but" not in latest_user:
            body = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [{"id": "call-preview-1", "type": "function", "function": {"name": "preview_order", "arguments": "{}"}}]}}]}
        else:
            body = {"choices": [{"message": {"role": "assistant", "content": "Your preview is ready."}}]}
        calls += 1
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))
    httpx.AsyncClient.post = fake_post
    try:
        first = [event async for event in agent.events(user, token, "Preview my cart", None)]
        trace = next(x for x in first if x.startswith("event: trace"))
        assert "preview_order" in trace and "confirmation_id" not in trace
        conversation_id = json.loads(next(x for x in first if x.startswith("event: conversation")).split("data: ", 1)[1])["conversation_id"]
        second = [event async for event in agent.events(user, token, "confirm", conversation_id)]
        assert any("Order placed" in event for event in second)
        assert calls == 2 and not fail_once
        order_event = next(x for x in second if x.startswith("event: trace") and "place_order" in x)
        order_id = json.loads(order_event.split("data: ", 1)[1])["result"]["order_id"]
        status_req = urllib.request.Request(f"{root}/api/orders/{order_id}/events", headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(status_req, timeout=10) as stream:
            first_status = stream.readline().decode() + stream.readline().decode()
            assert "event: status" in first_status and "PLACED" in first_status
        print("PASS Groq tool loop uses MCP, hides confirmation ID, and host places only after clear yes")
        print("PASS order status is streamed over authenticated SSE")

        payload = json.dumps({"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}).encode()
        req = urllib.request.Request(root + "/api/eval/token", payload, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req) as response: token2 = json.loads(response.read())["token"]
        add = urllib.request.Request(root + "/api/cart/items", json.dumps({"dish_id": "D0001"}).encode(), headers={"Content-Type": "application/json", "Authorization": f"Bearer {token2}"}, method="POST")
        with urllib.request.urlopen(add): pass
        with SessionLocal() as db: user2 = service.token_user(db, token2)
        first = [event async for event in agent.events(user2, token2, "Preview my cart", None)]
        conversation_id = json.loads(next(x for x in first if x.startswith("event: conversation")).split("data: ", 1)[1])["conversation_id"]
        second = [event async for event in agent.events(user2, token2, "yes, but make it two", conversation_id)]
        third = [event async for event in agent.events(user2, token2, "confirm", conversation_id)]
        assert not any("place_order" in x for x in second + third)
        req = urllib.request.Request(root + "/api/orders", headers={"Authorization": f"Bearer {token2}"})
        with urllib.request.urlopen(req) as response: assert json.loads(response.read()) == []
        print("PASS 'yes, but…' invalidates the preview and cannot place the order")
    finally:
        httpx.AsyncClient.post = original_post
        if original_key is None: os.environ.pop("GROQ_API_KEY", None)
        else: os.environ["GROQ_API_KEY"] = original_key


if __name__ == "__main__": asyncio.run(main())
