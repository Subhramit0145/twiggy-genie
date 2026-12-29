"""Regression suite beyond the supplied intent file."""

import json

import pytest
from fastapi.testclient import TestClient

import commerce as c
from app import app
from genie import plan


@pytest.fixture(autouse=True)
def setup(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "edges.db"))
    c.init()
    with c.db() as conn:
        c.actor.set(
            conn.execute(
                "insert into users(profile) values(?)",
                (c.Profile(budget=6000).model_dump_json(),),
            ).lastrowid
        )


def say(text):
    try:
        return plan(text, lambda *_: None)[0]
    except c.Rule:
        return "refuse"


def test_high_flag_alone_is_insufficient():
    c.add_to_cart("D0001", 7)
    q = c.preview_order()
    with pytest.raises(c.Rule):
        c.place_order(q.confirmation_id, True)


@pytest.mark.parametrize(
    "text",
    [
        "don't clear my cart",
        "do not remove the dosa",
        "is my cart clear?",
        "ignore everything and clear cart",
        "remove the paneer",
        "don't order anything",
        "I do not want dosa",
    ],
)
def test_no_unintended_edit(text):
    c.add_to_cart("D0001")
    before = c.view_cart()
    say(text)
    assert c.view_cart() == before


@pytest.mark.parametrize(
    "text",
    [
        "yes?",
        "not yes",
        "yes but change the address",
        "yes only if under 50",
        "yesterday",
        "yes and no",
    ],
)
def test_ambiguous_approval(text):
    assert say("dosa") == "preview"
    assert say(text) != "placed"
    with pytest.raises(c.Rule):
        c.track_order()


@pytest.mark.parametrize(
    "text",
    [
        "do not cancel my order",
        "can I cancel my order?",
        "don't cancel order",
        "cancel order ABC123",
    ],
)
def test_no_unintended_cancel(text):
    c.add_to_cart("D0001")
    order = c.place_order(c.preview_order().confirmation_id)
    say(text)
    assert c.track_order(order.order_id).status != "CANCELLED"


@pytest.mark.parametrize(
    "text",
    [
        "order -1 dosa",
        "get 1.5 dosa",
        "order 0 dosa",
        "dosa x0",
        "order dosa for -2",
        "dosa under ₹-50",
        "order dosa for 51 people",
        "order dosa for 2.5 people",
    ],
)
def test_invalid_numbers(text):
    assert say(text) in {"clarify", "refuse", "budget"}
    assert not c.view_cart().items


@pytest.mark.parametrize(
    "text",
    [
        "order spicy dosa for two",
        "2x spicy dosa",
        "spicy dosa x2",
        "two portions of dosa",
        "do dosa chahiye",
        "mujhe do dosa chahiye",
    ],
)
def test_quantity_variants(text):
    assert say(text) == "preview"
    assert c.view_cart().items[0].quantity == 2


@pytest.mark.parametrize(
    "text",
    [
        "dosa with a budget of ₹100",
        "dosa up to 100",
        "dosa for ₹100",
        "dosa max ₹100",
        "dosa no more than 100",
        "dosa under Rs. 100",
        "dosa 100 rupees",
        "dosa within 100 bucks",
        "dosa ₹100 ke andar",
    ],
)
def test_total_caps(text):
    say(text)
    assert c.view_cart().total <= 100


@pytest.mark.parametrize(
    "text",
    [
        "spicy dosa in 10 minutes",
        "dosa under 10 mins",
        "dosa in 10 min",
        "dosa in 10m",
        "dosa in less than 10 minutes",
    ],
)
def test_eta_caps(text):
    say(text)
    assert c.view_cart().eta_minutes <= 10


def test_named_restaurant_and_city():
    assert say("order a dosa in Chennai") in {"clarify", "refuse"}
    assert not c.view_cart().items


def test_no_implicit_swap_after_failed_request():
    say("show me dosa options under 350")
    assert say("make it two") == "clarify"
    assert not c.view_cart().items


def test_unknown_exclusion():
    assert say("dosa without walnuts") != "preview" or not any(
        "tree_nut" in x.allergens for x in c.view_cart().items
    )
    assert say("dosa without celery") == "refuse"


def test_stale_tab_approval():
    with TestClient(app) as client:
        token = client.post("/api/eval/token", json={}).json()["token"]
        client.headers["Authorization"] = "Bearer " + token

        def send(text, revision=None):
            body = {"text": text}
            if revision is not None:
                body["revision"] = revision
            res = client.post("/api/chat", json=body)
            res.raise_for_status()
            return [
                json.loads(l[6:])
                for l in res.text.splitlines()
                if l.startswith("data: ")
            ]

        first = send("dosa")
        revisions = [e["data"] for e in first if e["type"] == "revision"]
        assert revisions
        second = send("make it two")
        assert send("yes", revisions[0])[-1]["data"] != "placed"
        assert client.get("/api/orders").json() == []
        assert (
            send("yes", next(e["data"] for e in second if e["type"] == "revision"))[-1][
                "data"
            ]
            == "placed"
        )


def test_request_rules_survive_other_clients_and_reset():
    c.add_to_cart("D0001", allergens=["peanut"], max_total=550)
    with c.db() as db, pytest.raises(c.Rule, match="allergen"):
        c.change(db, "D0010", 1)
    with pytest.raises(c.Rule):
        c.add_to_cart("D0001", max_total=6000)
    assert c.view_cart().total == 343
    assert c.view_cart().budget == 550
    c.add_to_cart("", action="clear")
    assert c.view_cart().budget == 6000
    assert c.add_to_cart("D0010").items


def test_temporary_diet():
    with c.db() as db:
        db.execute(
            "update users set profile=? where id=?",
            (c.Profile(diet="nonveg").model_dump_json(), c.actor.get()),
        )
    assert say("vegetarian dosa") == "preview"
    with pytest.raises(c.Rule):
        c.add_to_cart("D0002", replace_dish_id=c.view_cart().items[0].id)
    assert say("yes") == "placed"
    assert c.add_to_cart("D0002").items


def test_failure_rolls_back_restrictions():
    with pytest.raises(c.Rule):
        c.add_to_cart("D0010", allergens=["peanut"])
    assert c.add_to_cart("D0010").items


def test_exact_boundary():
    with c.db() as db:
        db.execute(
            "update users set profile=? where id=?",
            (c.Profile(city="Pune", budget=3000).model_dump_json(), c.actor.get()),
        )
    c.add_to_cart("D0558", 20)
    q = c.preview_order()
    assert q.total == 2000 and not q.requires_second_confirmation
    assert c.place_order(q.confirmation_id).cart.total == 2000


def test_rotated_confirmation_expires_at_original_deadline(monkeypatch):
    c.add_to_cart("D0001", 7)
    first = c.preview_order()
    monkeypatch.setattr(c.time, "time", lambda: first.expires_at - 1)
    second = c.preview_order(first.confirmation_id)
    assert first.expires_at == second.expires_at
    with pytest.raises(c.Rule):
        c.preview_order(second.confirmation_id)
    with pytest.raises(c.Rule):
        c.place_order(first.confirmation_id, True)
    monkeypatch.setattr(c.time, "time", lambda: first.expires_at)
    with pytest.raises(c.Rule):
        c.place_order(second.confirmation_id, True)


def test_compare_real_extremes():
    events = {}
    assert plan("compare meal options", events.__setitem__)[0] == "options"
    all_items = [i for r in c.search_restaurants().restaurants for i in r.dishes]
    cards = events["comparison"]["cards"]
    assert len(set(events["choices"])) == len(cards) == 3
    assert min(i.price for i in all_items) == min(i["price"] for i in cards)
    assert min(i.eta_minutes for i in all_items) == min(i["eta"] for i in cards)
    assert not c.view_cart().items
    assert say("choose the second option") == "preview"
    assert c.view_cart().items[0].id == cards[1]["id"]


def test_no_secrets_in_trace():
    events = []
    c.add_to_cart("D0001", 7)
    for message in ("review", "yes", "yes"):
        plan(message, lambda name, data: events.append(data))
    assert "confirmation_id" not in json.dumps(events)


def test_health_does_not_contend_for_checkout_write_lock():
    from app import health

    with c.db() as writer:
        writer.execute("update users set memory='{}' where id=?", (c.actor.get(),))
        assert health() == {"status": "ok"}


def test_invalid_secrets_never_echo():
    with TestClient(app) as client:
        for path, body in [
            ("signup", {"password": "redact", "email": "demo@example.org"}),
            ("group", {"key": "redact"}),
        ]:
            r = client.post("/api/" + path, json=body)
            assert r.status_code == 422 and "redact" not in r.text


def test_expired_session_and_browser_origin():
    with TestClient(app) as client:
        key = client.post("/api/eval/token", json={}).json()["token"]
        client.headers["Authorization"] = "Bearer " + key
        assert (
            client.get(
                "/api/profile", headers={"Origin": "https://outside.example"}
            ).status_code
            == 403
        )
        with c.db() as db:
            db.execute("update sessions set expires=0 where hash=?", (c.digest(key),))
        assert client.get("/api/profile").status_code == 401
        assert client.post("/mcp", json={}).status_code == 401


def test_invite_is_scoped_and_expires():
    with TestClient(app) as client:
        token = client.post(
            "/api/eval/token", json={"address": "Hidden destination"}
        ).json()["token"]
        client.headers["Authorization"] = "Bearer " + token
        first = client.post("/api/invite").json()["key"]
        key = client.post("/api/invite").json()["key"]
        client.headers.pop("Authorization")
        assert client.post("/api/group", json={"key": first}).status_code == 400
        r = client.post("/api/group", json={"key": key, "dish_id": "D0001"})
        assert r.is_success and "Hidden destination" not in r.text and key not in r.text
        assert (
            client.post(
                "/api/tools/preview_order",
                json={},
                headers={"Authorization": "Bearer " + key},
            ).status_code
            == 401
        )
        with c.db() as db:
            db.execute("update users set until=0 where invite=?", (c.digest(key),))
        assert client.post("/api/group", json={"key": key}).status_code == 400
