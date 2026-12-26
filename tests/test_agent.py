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


def test_model_cannot_fake_a_preview_or_an_order(monkeypatch):
    async def liar(messages, tools):
        return {"choices": [{"message": {"content": "Great! We'll go ahead and place your order."}}]}

    with TestClient(app) as client:
        me = user(client)
        monkeypatch.setattr(agent, "ask_llm", liar)
        assert say(client, me, "yes").startswith("No order has been placed")
        client.post("/api/cart", headers=me, json={"dish_id": "D0001"})
        assert say(client, me, "go with dosa").startswith("Cart from")  # real preview
        assert say(client, me, "yes").startswith("Order #")


def test_search_words_are_cleaned():
    assert agent.clean_search({"q": "spicy veg dinner", "cuisine": "Jain"}) == {}
    assert agent.clean_search({"q": "paneer biryani", "cuisine": "Chinese"}) == {"q": "paneer biryani", "cuisine": "Chinese"}


def test_hinglish():
    assert agent.spoken_allergens("peanut nahi chahiye, bina dairy") == {"peanut", "dairy"}
    assert agent.price_limit("300 ke andar kuch teekha") == 300
    assert agent.YES.fullmatch("haan order kar do") and not agent.YES.fullmatch("nahi mat karo")


def test_removing_the_last_item_is_not_an_error(monkeypatch):
    async def remove(messages, tools):
        if messages[-1]["role"] == "tool":
            return {"choices": [{"message": {"content": "Removed."}}]}
        call = {"id": "1", "type": "function", "function": {
            "name": "add_to_cart", "arguments": json.dumps({"dish_id": "D0001", "quantity": -1})}}
        return {"choices": [{"message": {"tool_calls": [call]}}]}

    with TestClient(app) as client:
        me = user(client)
        client.post("/api/cart", headers=me, json={"dish_id": "D0001"})
        monkeypatch.setattr(agent, "ask_llm", remove)
        assert say(client, me, "remove everything") == "Removed."


def test_place_the_order_never_adds_and_changed_cart_is_shown(monkeypatch):
    async def never(messages, tools):
        raise AssertionError("the model must not be called")

    with TestClient(app) as client:
        me = user(client)
        monkeypatch.setattr(agent, "ask_llm", never)
        client.post("/api/cart", headers=me, json={"dish_id": "D0001"})
        assert "1 x" in say(client, me, "Place the order which is in the current card.")
        client.post("/api/cart", headers=me, json={"dish_id": "D0001"})
        assert say(client, me, "yes").startswith("Your cart changed")
        assert say(client, me, "yes").startswith("Order #")


def test_over_limit_cart_can_still_be_ordered(monkeypatch):
    with TestClient(app) as client:
        me = user(client)
        monkeypatch.setattr(agent, "ask_llm", fake_llm("D0001"))
        assert "above the ₹100" in say(client, me, "a dosa under 100")
        assert "Reply 'yes'" in say(client, me, "over budget is fine, just order the things")
        assert say(client, me, "yes").startswith("Order #")


def test_recent_orders_are_listed_and_cart_is_empty(monkeypatch):
    monkeypatch.setattr(agent, "ask_llm", fake_llm("D0001"))
    with TestClient(app) as client:
        me = user(client)
        for _ in range(2):
            say(client, me, "a dosa")
            say(client, me, "yes")
        assert len(client.get("/api/orders", headers=me).json()) == 2
        assert client.get("/api/cart", headers=me).json()["items"] == []
