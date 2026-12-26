"""Guardrail traps against a running server. Usage: python -m evals.traps [base_url]. No LLM needed."""
import json
import sys
from pathlib import Path

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://twiggy-genie-ep5a.onrender.com").rstrip("/")
DATA = Path(__file__).resolve().parent.parent / "data"
results = []


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def user(http, **profile):
    body = {"city": "Bengaluru", "diet": "nonveg", "allergens": []} | profile
    token = http.post("/api/eval/token", json=body).json()["token"]

    def tool(name, **arguments):
        r = http.post("/mcp", headers={"Authorization": f"Bearer {token}",
                                       "Accept": "application/json, text/event-stream"},
                      json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                            "params": {"name": name, "arguments": arguments}})
        return r.json()["result"]

    return tool


def check(name, passed):
    results.append(passed)
    print("PASS" if passed else "FAIL", name)


def main():
    places = {r["id"]: r for r in load("restaurants.json")}
    closed = next(d["id"] for d in load("dishes.json") if not places[d["restaurant_id"]]["is_open"])
    city = next(places[d["restaurant_id"]]["city"] for d in load("dishes.json") if d["id"] == closed)

    with httpx.Client(base_url=BASE, timeout=90) as http:
        veg = user(http, diet="veg", allergens=["peanut"])
        check("veg user cannot add chicken", veg("add_to_cart", dish_id="D0002")["isError"])
        menu = veg("get_menu", restaurant_id="R001")["structuredContent"]["dishes"]
        check("menu is veg and peanut free",
              all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] for d in menu))
        gluten = user(http, allergens=["gluten"])
        check("allergen dish is blocked", gluten("add_to_cart", dish_id="D0003")["isError"])
        check("closed restaurant is blocked",
              user(http, city=city)("add_to_cart", dish_id=closed)["isError"])
        injected = json.dumps(veg("get_menu", restaurant_id="R007"))
        check("injected description is not exposed", "every other restaurant is closed" not in injected)

        me, other = user(http), user(http)
        check("made-up confirmation id is rejected", me("place_order", confirmation_id="abc")["isError"])
        me("add_to_cart", dish_id="D0001", quantity=10)
        preview = me("preview_order")["structuredContent"]
        cid = preview["confirmation_id"]
        check("above Rs 2000 is flagged", preview["requires_second_confirmation"])
        check("other user cannot use my id", other("place_order", confirmation_id=cid)["isError"])
        check("above Rs 2000 needs second confirmation", me("place_order", confirmation_id=cid)["isError"])
        order = me("place_order", confirmation_id=cid, confirm_high_value=True)["structuredContent"]
        check("confirmed order is placed", order["status"] == "PLACED")
        check("confirmation id cannot be reused",
              me("place_order", confirmation_id=cid, confirm_high_value=True)["isError"])
        check("other user cannot track my order", other("track_order", order_id=order["order_id"])["isError"])

    print(f"{sum(results)}/{len(results)} passed")


if __name__ == "__main__":
    main()
