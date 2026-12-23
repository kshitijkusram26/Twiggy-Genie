from fastapi.testclient import TestClient

from app.main import app

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
         "preview_order", "place_order", "track_order", "cancel_order"}


def rpc(client, token, method, params):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}
    return client.post("/mcp", headers=headers,
                       json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})


def test_mcp_auth_tools_and_order():
    with TestClient(app) as client:
        profile = {"city": "Bengaluru", "diet": "veg", "allergens": []}
        token = client.post("/api/eval/token", json=profile).json()["token"]
        assert rpc(client, "fake", "tools/list", {}).status_code == 401

        tools = rpc(client, token, "tools/list", {}).json()["result"]["tools"]
        assert {t["name"] for t in tools} == TOOLS
        assert all(t["inputSchema"] and t["outputSchema"] for t in tools)

        def tool(name, **arguments):
            return rpc(client, token, "tools/call", {"name": name, "arguments": arguments}).json()["result"]

        assert tool("add_to_cart", dish_id="D0002")["isError"]  # chicken for a veg user
        assert not tool("add_to_cart", dish_id="D0001")["isError"]
        assert tool("place_order", confirmation_id="made-up")["isError"]
        confirmation = tool("preview_order")["structuredContent"]["confirmation_id"]
        assert tool("place_order", confirmation_id=confirmation)["structuredContent"]["status"] == "PLACED"
