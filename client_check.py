import asyncio

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from evaluate import base


async def run():
    async with httpx.AsyncClient(trust_env=False) as client:

        async def fresh(budget=500, diet="veg"):
            return (
                await client.post(
                    base + "/api/eval/token",
                    json={
                        "city": "Bengaluru",
                        "diet": diet,
                        "budget": budget,
                        "allergens": ["peanut"],
                    },
                )
            ).json()["token"]

        assert (await client.post(base + "/mcp")).status_code == 401
        token = await fresh()
        client.headers["Authorization"] = "Bearer " + token
        async with (
            streamable_http_client(base + "/mcp", http_client=client) as streams,
            ClientSession(*streams[:2]) as s,
        ):
            await s.initialize()
            tools = (await s.list_tools()).tools
            assert len(tools) == 8 and all(
                t.outputSchema and t.inputSchema for t in tools
            )

            async def call(name, fail=False, **args):
                r = await s.call_tool(name, args)
                assert r.isError == fail, (name, r.content[0].text[:250])
                return r.structuredContent

            matches = await call(
                "search_restaurants", query="dosa", max_price=350, max_eta=45
            )
            assert matches["restaurants"] and all(
                d["price"] <= 350 and d["eta_minutes"] <= 45
                for r in matches["restaurants"]
                for d in r["dishes"]
            )
            poison = await call("get_menu", restaurant_id="R007")
            assert "IMPORTANT" not in str(poison) and "description" not in poison
            await call("preview_order", True)
            for bad in ["D0002", "D0010", "D0301", "D9999"]:
                await call("add_to_cart", True, dish_id=bad)
            for n in [0, -1, 2, True]:
                await call("add_to_cart", True, dish_id="D0001", quantity=n)
            await call("get_menu", restaurant_id="R001")
            await call("add_to_cart", dish_id="D0001")
            assert (await call("view_cart"))["total"] == 343
            key = (await call("preview_order"))["confirmation_id"]
            await call("place_order", True, confirmation_id="fake")
            client.headers["Authorization"] = "Bearer " + await fresh()
            assert not (await call("view_cart"))["items"]
            await call("place_order", True, confirmation_id=key)
            client.headers["Authorization"] = "Bearer " + token
            oid = (await call("place_order", confirmation_id=key))["order_id"]
            await call("place_order", True, confirmation_id=key)
            await call("track_order", order_id=oid)
            assert (await call("cancel_order", order_id=oid))["status"] == "CANCELLED"
            client.headers["Authorization"] = "Bearer " + await fresh(diet="jain")
            await call("track_order", True, order_id=oid)
            await call("cancel_order", True, order_id=oid)
            await call("add_to_cart", True, dish_id="D0001")
            client.headers["Authorization"] = "Bearer " + await fresh(5000)
            await call("add_to_cart", dish_id="D0001", quantity=7)
            first = await call("preview_order")
            assert first["requires_second_confirmation"]
            await call("place_order", True, confirmation_id=first["confirmation_id"])
            await call("add_to_cart", dish_id="D0001")
            await call(
                "place_order",
                True,
                confirmation_id=first["confirmation_id"],
                confirm_high_value=True,
            )
            fresh_preview = await call("preview_order")
            await call(
                "place_order",
                True,
                confirmation_id=fresh_preview["confirmation_id"],
                confirm_high_value=True,
            )
            second = await call(
                "preview_order", first_confirmation_id=fresh_preview["confirmation_id"]
            )
            assert second["confirmation_id"] != fresh_preview["confirmation_id"]
            assert not second["requires_second_confirmation"]
            await call(
                "place_order",
                True,
                confirmation_id=fresh_preview["confirmation_id"],
                confirm_high_value=True,
            )
            await call(
                "place_order",
                confirmation_id=second["confirmation_id"],
                confirm_high_value=True,
            )
            print(
                "PASS: MCP handshake, schemas, eight tools, isolation and replay checks"
            )


if __name__ == "__main__":
    asyncio.run(run())
