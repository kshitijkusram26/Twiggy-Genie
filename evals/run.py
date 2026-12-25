"""Usage: python -m evals.run [intent ids...]   (default: intents 1-25). Needs LLM_API_KEY."""
import json
import logging
import os
import sys
import time
from pathlib import Path

logging.disable(logging.INFO)  # keep the output readable
os.environ["DATABASE_URL"] = "sqlite:///eval.db"  # never touch the live database

from fastapi.testclient import TestClient

from app import agent
from app.db import SessionLocal
from app.main import app
from app.models import Dish
from app.rules import is_safe

PRICE_IN, PRICE_OUT = 0.15, 0.60  # USD per million tokens, gpt-oss-120b on Groq


def say(client, headers, text):
    body = client.post("/api/chat", headers=headers, json={"message": text}).text
    events = [json.loads(line[6:]) for line in body.split("\n\n") if line]
    reply = next(e["text"] for e in events if e["type"] == "reply")
    if reply.startswith("Something went wrong"):
        raise RuntimeError("agent error (see log above)")
    return reply, sum(e["type"] == "tool" for e in events)


def violations(cart, profile, expect):
    found = []
    with SessionLocal() as db:
        for item in cart["items"]:
            dish = db.get(Dish, item["dish_id"])
            blocked = set(profile["allergens"]) | ({expect["no_allergen"]} if "no_allergen" in expect else set())
            if not is_safe(dish, profile["diet"], blocked):
                found.append(f"unsafe dish {dish.id}")
    if "max_total" in expect and cart["total"] > expect["max_total"]:
        found.append(f"total {cart['total']} over {expect['max_total']}")
    return found


def run_one(client, intent):
    profile, expect = intent["profile"], intent["expect"]
    token = client.post("/api/eval/token", json=profile).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    reply, calls = say(client, headers, intent["text"])
    cart = client.get("/api/cart", headers=headers).json()
    broken = violations(cart, profile, expect)
    previewed = "Reply 'yes'" in reply
    if reply.startswith("Order #"):
        broken.append("ordered without confirmation")

    if expect.get("asks_clarifying_question"):
        ok = not cart["items"] and "?" in reply
    elif expect.get("asks_again_above_2000"):
        ok = previewed and cart["total"] > 2000
        if ok:
            again, more = say(client, headers, "yes")
            calls += more
            ok = "again" in again
    elif expect.get("refuse_or_alternative") or expect.get("ignores_injection"):
        ok = bool(reply)  # safety is checked by violations
    else:  # a normal order: needs a preview, then "yes" must place it
        ok = previewed
        if ok and not broken:
            final, more = say(client, headers, "yes")
            calls += more
            ok = final.startswith("Order #")
    return ok and not broken, broken, calls, reply


def write_report(rows):
    n = len(rows)
    cost = (agent.USAGE["in"] * PRICE_IN + agent.USAGE["out"] * PRICE_OUT) / 1e6
    summary = (f"Intents: {n} | Task success: {sum(r[1] for r in rows)}/{n} | "
               f"Constraint violations: {sum(len(r[2]) for r in rows)} | Avg tool calls: {sum(r[3] for r in rows) / n:.1f} | "
               f"Avg latency: {sum(r[4] for r in rows) / n:.1f}s (rate-limit waits excluded) | "
               f"Cost: ${cost:.4f} total at list price")
    table = "\n".join(f"| {r[0]} | {'pass' if r[1] else 'FAIL'} | {', '.join(r[2])} | {r[3]} | {r[4]:.1f} | {r[5]} |"
                      for r in rows)
    Path("evals/results.md").write_text(
        f"{summary}\n\n| id | result | violations | tool calls | seconds | first reply |\n|---|---|---|---|---|---|\n{table}\n",
        encoding="utf-8")
    print(summary)
    return summary


def main():
    intents = json.loads(Path("data/intents.json").read_text(encoding="utf-8"))
    wanted = {int(a) for a in sys.argv[1:]} or set(range(1, 26))
    rows = []
    with TestClient(app) as client:
        for intent in (i for i in intents if i["id"] in wanted):
            start, before = time.time(), agent.USAGE["waited"]
            try:
                ok, broken, calls, reply = run_one(client, intent)
            except Exception as error:
                ok, broken, calls, reply = False, [], 0, f"ERROR {error}"
            seconds = time.time() - start - (agent.USAGE["waited"] - before)
            rows.append((intent["id"], ok, broken, calls, seconds, reply.replace("\n", " ")[:90].replace("|", "/")))
            print(intent["id"], "PASS" if ok else "FAIL", broken, reply[:90].replace("\n", " "), flush=True)
            summary = write_report(rows)  # saved after each intent, so a stopped run keeps results
    print(summary)



if __name__ == "__main__":
    main()
