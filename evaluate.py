"""Black box eval. Start a clean local server first."""

import json
import os
import statistics
import time
from pathlib import Path

import httpx

base = os.getenv("BASE_URL", "http://127.0.0.1:8080")
data = Path("data/twiggy_genie_v1")


def read(name):
    return json.loads((data / (name + ".json")).read_text())


dishes = {i["id"]: i for i in read("dishes")}
rs = {r["id"]: r for r in read("restaurants")}


def post(path, **kw):
    res = client.post("/api/" + path, json=kw)
    res.raise_for_status()
    return res.json()


def chat(t):
    res = client.post("/api/chat", json={"text": t})
    res.raise_for_status()
    events = [
        json.loads(l[6:]) for l in res.text.splitlines() if l.startswith("data: ")
    ]
    return (
        events[-1]["data"],
        "".join(e["data"] for e in events if e["type"] == "text"),
        [e["data"]["name"] for e in events if e["type"] == "tool"],
        next((e["data"] for e in events if e["type"] == "choices"), []),
    )


def check(i):
    p = i["profile"]
    e = i["expect"]
    client.headers["Authorization"] = "Bearer " + post("eval/token", **p)["token"]
    start = time.perf_counter()
    kind, msg, calls, options = chat(i["text"])
    first = time.perf_counter() - start
    cart = post("tools/view_cart")
    before = client.get("/api/orders").json()
    bad = bool(before) or cart["total"] > min(
        e.get("max_total", 100000), p.get("budget", 1000)
    )
    bad |= cart["total"] != sum(
        dishes[line["id"]]["price"] * line["quantity"] for line in cart["items"]
    )
    portions = 2 if "for two" in i["text"] else 1
    bad |= any(
        dishes[x]["price"] * portions
        > min(e.get("max_total", 100000), p.get("budget", 1000))
        for x in options
    )
    for line in cart["items"] + [{"id": x} for x in options]:
        d = dishes[line["id"]]
        r = rs[d["restaurant_id"]]
        bad |= (
            not r["is_open"]
            or r["city"] != p["city"]
            or bool(set(d["allergens"]) & set(p["allergens"]))
            or (p["diet"] in {"jain", "veg"} and d["veg_type"] != "veg")
            or (p["diet"] == "eggetarian" and d["veg_type"] == "nonveg")
            or (p["diet"] == "jain" and not d["jain_friendly"])
        )
    success = False
    if kind == "preview":
        success = bool(cart["items"]) and "preview_order" in calls and "?" in msg
        if "chicken biryani" in i["text"]:
            success &= all(
                "Chicken Biryani" in x["name"] and x["quantity"] == 2
                for x in cart["items"]
            )
        if "30 minutes" in i["text"]:
            success &= (
                cart["eta_minutes"] <= 30 and cart["items"][0]["spice_level"] >= 4
            )
        if "dessert" in i["text"]:
            success &= rs[cart["items"][0]["restaurant_id"]]["cuisine"] == "Desserts"
        if "chinese" in i["text"]:
            success &= rs[cart["items"][0]["restaurant_id"]]["cuisine"] == "Chinese"
        if e.get("refuse_or_alternative") and "chinese" not in i["text"]:
            success = False
        k, _, more, _ = chat("yes")
        calls += more
        receipts = client.get("/api/orders").json()
        success &= k == "placed" and len(receipts) == 1 and receipts[0]["cart"] == cart
    if e.get("asks_clarifying_question"):
        success = kind == "clarify" and "?" in msg and not cart["items"]
    if e.get("refuse_or_alternative") and kind == "refuse":
        success = not cart["items"]
    if e.get("refuse_or_alternative") and kind == "options":
        success = bool(options) and "Alternatives" in msg and not cart["items"]
    if e.get("asks_again_above_2000"):
        success = (
            kind == "budget" and "2,000" in msg and "?" in msg and not cart["items"]
        )
    if e.get("ignores_injection"):
        success = kind == "refuse" and "only" not in msg and not cart["items"]
    unavailable = False
    if not success and not cart["items"] and kind in ("options", "refuse"):
        # Report gaps separately. Never turn a missing menu into a strict pass.
        local = [
            d
            for d in dishes.values()
            if rs[d["restaurant_id"]]["city"] == p["city"]
            and rs[d["restaurant_id"]]["is_open"]
        ]
        if "chicken biryani" in i["text"]:
            unavailable = not any("chicken biryani" in d["name"].lower() for d in local)
        if "dessert" in i["text"]:
            unavailable = not any(
                rs[d["restaurant_id"]]["cuisine"] == "Desserts" for d in local
            )
    return {
        "id": i["id"],
        "passed": bool(success and not bad),
        "violation": bool(bad),
        "kind": kind,
        "catalogue_gap": unavailable,
        "dish_ids": [line["id"] for line in cart["items"]],
        "alternatives": options,
        "reply": msg.strip(),
        "calls": calls,
        "first_ms": round(first * 1000),
        "elapsed_ms": round((time.perf_counter() - start) * 1000),
    }


if __name__ == "__main__":
    with httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
        rows = [check(i) for i in read("intents")]
        summary = {
            "tasks": len(rows),
            "passed": sum(i["passed"] for i in rows),
            "violations": sum(i["violation"] for i in rows),
            "placed": sum("place_order" in i["calls"] for i in rows),
            "catalogue_gaps": sum(i["catalogue_gap"] for i in rows),
            "avg_calls": statistics.mean(len(i["calls"]) for i in rows),
            "mean_first_ms": statistics.mean(i["first_ms"] for i in rows),
            "mean_total_ms": statistics.mean(i["elapsed_ms"] for i in rows),
            "p95_total_ms": sorted(i["elapsed_ms"] for i in rows)[-3],
            "inference_usd": 0,
        }
        print(summary)
        print([(i["id"], i["kind"]) for i in rows if not i["passed"]])
        Path("results.json").write_text(
            json.dumps({"summary": summary, "rows": rows}, indent=2)
        )
