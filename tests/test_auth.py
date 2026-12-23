import uuid

from fastapi.testclient import TestClient

from app.main import app

PROFILE = {"city": "Pune", "diet": "veg", "allergens": ["peanuts"], "budget": 500}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_eval_token_creates_user_with_profile():
    with TestClient(app) as client:
        token = client.post("/api/eval/token", json=PROFILE).json()["token"]
        me = client.get("/api/profile", headers=bearer(token)).json()
    assert me["diet"] == "veg" and me["allergens"] == ["peanut"]


def test_signup_login_and_bad_credentials():
    login = {"email": f"{uuid.uuid4().hex}@test.com", "password": "password123"}
    with TestClient(app) as client:
        assert client.post("/api/signup", json=login | {"profile": PROFILE}).status_code == 200
        assert client.post("/api/signup", json=login | {"profile": PROFILE}).status_code == 409
        assert client.post("/api/login", json=login).status_code == 200
        assert client.post("/api/login", json=login | {"password": "wrongpass1"}).status_code == 401
        assert client.get("/api/profile").status_code == 401
        assert client.get("/api/profile", headers=bearer("fake")).status_code == 401
