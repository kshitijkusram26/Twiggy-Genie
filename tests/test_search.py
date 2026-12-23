from fastapi.testclient import TestClient

from app.main import app


def test_search_respects_all_filters():
    with TestClient(app) as client:
        results = client.get("/search", params={"city": "Bengaluru", "diet": "veg", "allergens": "peanuts",
                                                 "max_price": 300, "max_eta": 30, "min_spice": 3}).json()
    assert results
    for r in results:
        assert r["veg_type"] == "veg" and "peanut" not in r["allergens"]
        assert r["price"] <= 300 and r["eta_minutes"] <= 30 and r["spice_level"] >= 3


def test_unknown_allergen_is_rejected():
    with TestClient(app) as client:
        assert client.get("/search", params={"city": "Pune", "allergens": "xyz"}).status_code == 422


def test_jain_menu():
    with TestClient(app) as client:
        dishes = client.get("/restaurants/R001/menu", params={"diet": "jain"}).json()["dishes"]
    assert dishes and all(d["jain_friendly"] and d["veg_type"] == "veg" for d in dishes)
