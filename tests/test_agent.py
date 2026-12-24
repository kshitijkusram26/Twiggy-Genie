import json

from fastapi.testclient import TestClient

from app import agent
from app.main import app


def fake_llm(dish_id):
    async def ask(messages, tools):
        assert "place_order" not in [t["function"]["name"] for t in tools]
        if messages[-1]["role"] == "tool":
            return {"choices": [{"message": {"content": "done"}}]}
        call = {"id": "1", "type": "function",
                "function": {"name": "add_to_cart", "arguments": json.dumps({"dish_id": dish_id})}}
        return {"choices": [{"message": {"tool_calls": [call]}}]}
    return ask


def say(client, headers, text):
    body = client.post("/api/chat", headers=headers, json={"message": text}).text
    events = [json.loads(line[6:]) for line in body.split("\n\n") if line]
    return next(e["text"] for e in events if e["type"] == "reply")


def user(client):
    profile = {"city": "Bengaluru", "diet": "nonveg"}
    token = client.post("/api/eval/token", json=profile).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_order_needs_yes(monkeypatch):
    monkeypatch.setattr(agent, "ask_llm", fake_llm("D0001"))
    with TestClient(app) as client:
        me = user(client)
        assert "Reply 'yes'" in say(client, me, "a dosa")
        assert say(client, me, "yes").startswith("Order #")


def test_allergen_said_in_chat_is_blocked(monkeypatch):
    monkeypatch.setattr(agent, "ask_llm", fake_llm("D0003"))  # contains gluten
    with TestClient(app) as client:
        me = user(client)
        say(client, me, "food without gluten")
        assert client.get("/api/cart", headers=me).json()["items"] == []
