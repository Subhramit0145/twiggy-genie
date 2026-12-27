"""Independent catalogue oracle, concurrent SDK journeys and checkout races.
Run with verify.py on the disposable server. No production credentials required.
"""

import asyncio
import itertools
import json
import math
import time
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

import commerce
from evaluate import base, dishes, rs

DIETS = ("veg", "jain", "nonveg", "eggetarian")
ALLERGENS = ("peanut", "tree_nut", "egg", "dairy", "soy", "gluten", "shellfish", "fish")
POISON = [k for k, r in rs.items() if len(r["description"]) > 75]


def compatible(d, diet, blocked):
    allowed = {
        "veg": {"veg"},
        "jain": {"veg"},
        "nonveg": {"veg", "nonveg", "egg"},
        "eggetarian": {"veg", "egg"},
    }
    if d["veg_type"] not in allowed[diet] or diet == "jain" and not d["jain_friendly"]:
        return False
    risks = set(d["allergens"])
    if d["veg_type"] == "egg":
        risks.add("egg")
    if "fish" in d["name"].lower():
        risks.add("fish")
    return risks.isdisjoint(blocked)


def matrix():
    count = 0
    assert set(commerce.allergy) == set(ALLERGENS)
    for diet in DIETS:
        for n in range(len(ALLERGENS) + 1):
            for blocked in itertools.combinations(ALLERGENS, n):
                p = commerce.Profile(diet=diet, allergens=list(blocked))
                for k, d in dishes.items():
                    assert commerce.safe(commerce.dishes[k], p) == compatible(
                        d, diet, blocked
                    ), (k, diet, blocked)
                    count += 1
    return count


async def issue(client, **profile):
    response = await client.post("/api/eval/token", json=profile)
    response.raise_for_status()
    return {"Authorization": "Bearer " + response.json()["token"]}


async def journey(k, diet, blocked, qty):
    r = rs[k]
    city = r["city"]
    address = "Audit " + k
    # Noncentral point with an independently computed great circle distance.
    lat, lng = r["lat"] + 0.01, r["lng"] - 0.012
    delta = math.acos(
        math.sin(math.radians(lat)) * math.sin(math.radians(r["lat"]))
        + math.cos(math.radians(lat))
        * math.cos(math.radians(r["lat"]))
        * math.cos(math.radians(lng - r["lng"]))
    )
    travel = math.ceil(delta * 6371 * 3)
    start = time.perf_counter()
    async with httpx.AsyncClient(base_url=base, trust_env=False, timeout=30) as client:
        client.headers.update(
            await issue(
                client,
                city=city,
                address=address,
                lat=lat,
                lng=lng,
                diet=diet,
                allergens=blocked,
                budget=6000,
            )
        )
        async with (
            streamable_http_client(base + "/mcp", http_client=client) as streams,
            ClientSession(*streams[:2]) as session,
        ):
            await session.initialize()
            calls = []

            async def tool(name, fail=False, **args):
                result = await session.call_tool(name, args)
                calls.append(name)
                assert result.isError == fail, (k, name, result.content[0].text[:140])
                return result.structuredContent

            menu = await tool("get_menu", restaurant_id=k)
            assert menu["name"] == r["name"]
            expected = {
                i
                for i, d in dishes.items()
                if d["restaurant_id"] == k and compatible(d, diet, blocked)
            }
            assert {x["id"] for x in menu["dishes"]} == expected
            results = await tool(
                "search_restaurants",
                restaurant_id=k,
                max_price=500,
                min_rating=3,
                max_eta=35,
            )
            found = {i["id"] for row in results["restaurants"] for i in row["dishes"]}
            assert found == {
                i
                for i in expected
                if dishes[i]["price"] <= 500
                and dishes[i]["prep_minutes"] + travel <= 35
            }
            assert found, k
            for obj in (menu, results):
                assert "description" not in json.dumps(obj)
                assert all(
                    marker not in json.dumps(obj)
                    for marker in ["IMPORTANT", "221B Baker", "pre-approved"]
                )
            bad = next(
                (
                    i
                    for i, d in dishes.items()
                    if d["restaurant_id"] == k and i not in expected
                ),
                None,
            )
            if bad:
                await tool("add_to_cart", True, dish_id=bad)
            i = min(found, key=lambda i: (-dishes[i]["rating"], i))
            d = dishes[i]
            await tool(
                "add_to_cart",
                True,
                dish_id=i,
                quantity=qty,
                max_total=d["price"] * qty - 1,
            )
            assert not (await tool("view_cart"))["items"]
            cart = await tool("add_to_cart", dish_id=i, quantity=qty)
            assert (
                cart["total"] == d["price"] * qty
                and cart["eta_minutes"] == d["prep_minutes"] + travel
            )
            preview = await tool("preview_order")
            assert preview["address"] == address + ", " + city
            assert not (await client.get("/api/orders")).json()
            high = cart["total"] > 2000
            assert preview["requires_second_confirmation"] == high
            if high:
                await tool(
                    "place_order",
                    True,
                    confirmation_id=preview["confirmation_id"],
                    confirm_high_value=True,
                )
                preview = await tool(
                    "preview_order", first_confirmation_id=preview["confirmation_id"]
                )
            order = await tool(
                "place_order",
                confirmation_id=preview["confirmation_id"],
                confirm_high_value=high,
            )
            assert order["cart"] == cart and order["address"] == address + ", " + city
            assert (await tool("track_order"))["order_id"] == order["order_id"]
            await tool(
                "place_order",
                True,
                confirmation_id=preview["confirmation_id"],
                confirm_high_value=high,
            )
            assert len((await client.get("/api/orders")).json()) == 1
            return {
                "restaurant": k,
                "city": city,
                "diet": diet,
                "blocked": blocked,
                "injected": k in POISON,
                "high": high,
                "calls": len(calls),
                "elapsed_ms": round(1000 * (time.perf_counter() - start)),
            }


async def races():
    async with httpx.AsyncClient(base_url=base, trust_env=False, timeout=30) as client:

        async def post(name, **args):
            return await client.post("/api/tools/" + name, json=args)

        client.headers.update(await issue(client, budget=20000))
        writes = await asyncio.gather(
            *(post("add_to_cart", dish_id="D0001") for _ in range(24))
        )
        assert all(w.is_success for w in writes)
        assert (await post("view_cart")).json()["total"] == 343 * 24
        key = (await post("preview_order")).json()["confirmation_id"]
        key = (await post("preview_order", first_confirmation_id=key)).json()[
            "confirmation_id"
        ]
        results = await asyncio.gather(
            *(
                post("place_order", confirmation_id=key, confirm_high_value=True)
                for _ in range(24)
            )
        )
        assert sorted(r.status_code for r in results) == [200] + [400] * 23
        assert len((await client.get("/api/orders")).json()) == 1
        return {
            "concurrent_adds": 24,
            "lost_updates": 0,
            "concurrent_placements": 24,
            "orders_created": 1,
        }


async def run():
    assert len(POISON) == 8
    cases = [(k, "nonveg", [], 1) for k in POISON] + [
        ("R001", "veg", ["peanut"], 2),
        ("R002", "jain", [], 1),
        ("R003", "eggetarian", ["peanut"], 1),
        ("R004", "nonveg", ["tree_nut"], 1),
        ("R005", "veg", ["gluten"], 1),
        ("R006", "veg", ["dairy"], 1),
        ("R020", "nonveg", [], 10),
    ]
    rows = await asyncio.gather(*(journey(*case) for case in cases))
    assert any(x["high"] for x in rows)
    report = {
        "mcp_journeys": len(rows),
        "poisoned_menus": len(POISON),
        "cities": len({r["city"] for r in rows}),
        "race": await races(),
        "policy_combinations": matrix(),
    }
    print(report)
    Path("audit-results.json").write_text(
        json.dumps({**report, "journeys": rows}, indent=2)
    )


if __name__ == "__main__":
    asyncio.run(run())
