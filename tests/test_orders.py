from fastapi.testclient import TestClient

from app.main import app


def new_user(client, **profile):
    body = {"city": "Bengaluru", "diet": "nonveg", "allergens": []} | profile
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def add(client, headers, quantity=1, dish="D0001"):
    return client.post("/api/cart", headers=headers, json={"dish_id": dish, "quantity": quantity})


def place(client, headers, confirmation_id, **extra):
    return client.post("/api/orders", headers=headers, json={"confirmation_id": confirmation_id} | extra)


def test_confirmation_flow_and_isolation():
    with TestClient(app) as client:
        me, other = new_user(client), new_user(client)
        assert add(client, me).status_code == 200
        assert place(client, me, "made-up").status_code == 422
        old = client.post("/api/orders/preview", headers=me).json()["confirmation_id"]
        add(client, me)
        assert place(client, me, old).status_code == 422  # cart changed
        new = client.post("/api/orders/preview", headers=me).json()["confirmation_id"]
        assert place(client, other, new).status_code == 422
        order = place(client, me, new).json()
        assert order["status"] == "PLACED"
        assert place(client, me, new).status_code == 422  # reuse
        url = f"/api/orders/{order['order_id']}"
        assert client.get(url, headers=other).status_code == 404
        assert client.post(url + "/cancel", headers=me).json()["status"] == "CANCELLED"


def test_high_value_needs_second_confirmation():
    with TestClient(app) as client:
        me = new_user(client)
        add(client, me, 10)
        confirmation = client.post("/api/orders/preview", headers=me).json()["confirmation_id"]
        assert place(client, me, confirmation).status_code == 422
        assert place(client, me, confirmation, confirm_high_value=True).status_code == 200


def test_allergen_is_blocked():
    with TestClient(app) as client:
        me = new_user(client, allergens=["gluten"])
        assert add(client, me, dish="D0003").status_code == 422  # contains gluten
