import hashlib
import json
import math
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    model_validator,
)

DATA = Path(__file__).parent / "data/twiggy_genie_v1"


def load(name):
    return {i["id"]: i for i in json.loads((DATA / (name + ".json")).read_text())}


restaurants = load("restaurants")
for r in restaurants.values():
    r.pop("description", None)
dishes = load("dishes")
centres = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.878),
    "Delhi": (28.614, 77.209),
    "Pune": (18.52, 73.857),
    "Chennai": (13.083, 80.271),
    "Hyderabad": (17.385, 78.487),
}
Diet = Literal["veg", "nonveg", "jain", "eggetarian"]
allergy = {"egg", "peanut", "tree_nut", "dairy", "soy", "shellfish", "gluten", "fish"}


def normalize(s):
    s = s.lower().strip().replace(" ", "_").replace("-", "_").removesuffix("s")
    return {
        "milk": "dairy",
        "soya": "soy",
        "wheat": "gluten",
        "prawn": "shellfish",
        "treenut": "tree_nut",
        "almond": "tree_nut",
        "cashew": "tree_nut",
        "walnut": "tree_nut",
        "pistachio": "tree_nut",
        "hazelnut": "tree_nut",
        "groundnut": "peanut",
        "shrimp": "shellfish",
        "crab": "shellfish",
    }.get(s, s)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Strict):
    city: str = "Bengaluru"
    address: str = Field(default="City centre", min_length=1, max_length=180)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    diet: Diet = "veg"
    allergens: list[str] = []
    budget: int = Field(1000, ge=1, le=100000, strict=True)

    @model_validator(mode="after")
    def check(self):
        self.city = self.city.title().replace("Bangalore", "Bengaluru")
        if self.city not in centres:
            raise ValueError("Unsupported city")
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both coordinates")
        self.allergens = sorted(
            {
                a
                for x in self.allergens
                for a in (
                    ["tree_nut", "peanut"] if normalize(x) == "nut" else [normalize(x)]
                )
            }
        )
        if set(self.allergens) - allergy:
            raise ValueError("Unknown allergen. Cannot verify ingredients.")
        return self


class Rule(ValueError):
    pass


def require(ok, msg):
    if not ok:
        raise Rule(msg)


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def nonce():
    return secrets.token_urlsafe(32)


@contextmanager
def db(*, read_only=False):
    c = sqlite3.connect(os.getenv("DB_PATH", "twiggy.db"), timeout=8)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA foreign_keys=ON")
        if read_only:
            c.execute("PRAGMA query_only=ON")
            c.execute("BEGIN")
        else:
            c.execute("BEGIN IMMEDIATE")
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with db() as c:
        c.executescript("""
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,profile TEXT NOT NULL,cart TEXT DEFAULT '{}',pending TEXT,memory TEXT DEFAULT '{}',invite TEXT UNIQUE,until REAL);
 CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,uid INTEGER REFERENCES users,expires REAL);
 CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,uid INTEGER REFERENCES users,receipt TEXT,created REAL,cancelled INTEGER DEFAULT 0);
 CREATE INDEX IF NOT EXISTS history ON orders(uid,created);
 CREATE TABLE IF NOT EXISTS cart_limits(uid INTEGER PRIMARY KEY REFERENCES users, rules TEXT NOT NULL);
 """)


actor = ContextVar("actor")


def restrict(p, rules):
    """Intersect request-only constraints with the profile, never broaden it."""
    diets = ("jain", "veg", "eggetarian", "nonveg")
    return Profile.model_validate(
        {
            **p.model_dump(),
            "diet": min(p.diet, rules.get("diet", "nonveg"), key=diets.index),
            "allergens": p.allergens + rules.get("allergens", []),
            "budget": min(p.budget, rules.get("budget", 100000)),
        }
    )


def basket_rules(c):
    row = c.execute(
        "select rules from cart_limits where uid=?", (actor.get(),)
    ).fetchone()
    return json.loads(row[0]) if row else {}


def user(c, *, original=False):
    row = c.execute("select * from users where id=?", (actor.get(),)).fetchone()
    p = Profile.model_validate_json(row["profile"])
    if not original:
        rules = basket_rules(c)
        if rules:
            p = restrict(p, rules)
    return p, json.loads(row["cart"]), row


def invalidate(c, cart):
    if not cart:
        c.execute("delete from cart_limits where uid=?", (actor.get(),))
    c.execute(
        "update users set cart=?,pending=null,memory='{}' where id=?",
        (json.dumps(cart), actor.get()),
    )


def travel(p, r):
    a, b = centres[p.city] if p.lat is None else (p.lat, p.lng)
    x, y, u, v = map(math.radians, (a, b, r["lat"], r["lng"]))
    h = (
        math.sin((x - u) / 2) ** 2
        + math.cos(x) * math.cos(u) * math.sin((y - v) / 2) ** 2
    )
    return math.ceil(12742 * math.asin(min(1, math.sqrt(h))) * 3)


def fits(d, diet):
    return (
        diet == "nonveg"
        or d["veg_type"] == "veg"
        and (diet != "jain" or d["jain_friendly"])
        or diet == "eggetarian"
        and d["veg_type"] == "egg"
    )


def safe(d, p):
    return (
        fits(d, p.diet)
        and not set(p.allergens).intersection(d["allergens"])
        and not ("egg" in p.allergens and d["veg_type"] == "egg")
        and not ("fish" in p.allergens and "fish" in d["name"].lower())
    )


class Dish(BaseModel):
    id: str
    restaurant_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    spice_level: int
    rating: float
    prep_minutes: int
    eta_minutes: int


class Restaurant(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    travel_minutes: int
    eta_minutes: int
    min_price: int
    dishes: list[Dish]


class Results(BaseModel):
    restaurants: list[Restaurant]


class Menu(BaseModel):
    restaurant_id: str
    name: str
    is_open: bool
    dishes: list[Dish]


class Line(Dish):
    quantity: int


class Cart(BaseModel):
    items: list[Line]
    total: int
    budget: int
    over_budget: bool
    eta_minutes: int
    restaurant: str | None


class Preview(Cart):
    confirmation_id: str
    expires_at: float
    requires_second_confirmation: bool
    address: str


class Order(BaseModel):
    order_id: str
    status: str
    cart: Cart
    created: float
    address: str


def item(d, p):
    return Dish(
        **d, eta_minutes=d["prep_minutes"] + travel(p, restaurants[d["restaurant_id"]])
    )


def quote(cart, p):
    lines = []
    for k, n in cart.items():
        d = dishes.get(k)
        require(d and safe(d, p), "Diet or allergen conflict. Choose another dish.")
        r = restaurants[d["restaurant_id"]]
        require(
            r["city"] == p.city and r["is_open"],
            "Restaurant closed or outside your city.",
        )
        require(1 <= n <= 50, "Choose 1 to 50 portions.")
        lines.append(Line(**item(d, p).model_dump(), quantity=n))
    require(
        len({i.restaurant_id for i in lines}) <= 1,
        "One kitchen per cart. Clear it or swap first.",
    )
    total = sum(i.price * i.quantity for i in lines)
    return Cart(
        items=lines,
        total=total,
        budget=p.budget,
        over_budget=total > p.budget,
        eta_minutes=max((i.eta_minutes for i in lines), default=0),
        restaurant=r["name"] if lines else None,
    )


def search_restaurants(
    query: str = "",
    cuisine: str = "",
    city: str = "",
    diet: Diet = "nonveg",
    veg: bool = False,
    max_price: int = 100000,
    min_rating: float = 0,
    max_eta: int = 10000,
    min_spice: int = 0,
    max_spice: int = 5,
    allergens: list[str] | None = None,
    restaurant_id: str = "",
) -> Results:
    """Open kitchens in profile city. Filters intersect profile. Price in INR per dish, rating for kitchen, ETA in minutes. Query matches all words across dish, cuisine and kitchen."""
    with db() as c:
        p, _, _ = user(c)
    extra = Profile(diet=diet, allergens=allergens or [])
    max_price = min(max_price, p.budget)
    out = []
    for r in restaurants.values():
        if (
            not r["is_open"]
            or r["city"] != p.city
            or city
            and city.title() != p.city
            or cuisine.lower() not in r["cuisine"].lower()
            or r["rating"] < min_rating
            or restaurant_id
            and restaurant_id != r["id"]
        ):
            continue
        matched = []
        for d in menus[r["id"]]:
            if (
                d["price"] > max_price
                or not min_spice <= d["spice_level"] <= max_spice
                or veg
                and not fits(d, "veg")
                or not safe(d, p)
                or not safe(d, extra)
            ):
                continue
            label = " ".join((r["name"], r["cuisine"], d["name"])).lower()
            if not all(w in label for w in query.lower().split()):
                continue
            i = item(d, p)
            if i.eta_minutes <= max_eta:
                matched.append(i)
        if matched:
            out.append(
                Restaurant(
                    **r,
                    dishes=sorted(matched, key=lambda i: -i.rating),
                    travel_minutes=travel(p, r),
                    eta_minutes=min(i.eta_minutes for i in matched),
                    min_price=min(i.price for i in matched),
                )
            )
    return Results(restaurants=sorted(out, key=lambda r: -r.rating))


menus = {
    k: [d for d in dishes.values() if d["restaurant_id"] == k] for k in restaurants
}


def get_menu(restaurant_id: str) -> Menu:
    """Profile-compatible menu including availability. Only order within profile city."""
    with db() as c:
        p, _, _ = user(c)
    r = restaurants.get(restaurant_id)
    require(r, "Unknown restaurant")
    return Menu(
        restaurant_id=restaurant_id,
        name=r["name"],
        is_open=r["is_open"],
        dishes=[item(d, p) for d in menus[restaurant_id] if safe(d, p)],
    )


def change(
    c, k, n, mode="add", replace=None, limit=None, diet="nonveg", allergens=None
):
    p, cart, _ = user(c)
    require(not replace or mode == "add", "Use add for an atomic replacement.")
    if mode == "clear":
        cart = {}
    else:
        require(k in dishes, "Unknown dish")
        if replace:
            require(replace in cart, "No such item in cart")
            del cart[replace]
        if mode == "remove":
            require(k in cart, "No such item in cart")
            del cart[k]
        else:
            require(type(n) == int and n > 0, "Positive integer quantity required")
            cart[k] = n + (cart.get(k, 0) if mode == "add" else 0)
    if cart and (limit is not None or diet != "nonveg" or allergens):
        require(limit is None or limit > 0, "The requested budget must be positive.")
        requested = Profile(
            diet=diet, allergens=allergens or [], budget=min(limit or 100000, 100000)
        )
        rules = restrict(requested, basket_rules(c)).model_dump(
            include={"diet", "allergens", "budget"}
        )
        p = restrict(p, rules)
        c.execute(
            "insert or replace into cart_limits values (?,?)",
            (actor.get(), json.dumps(rules)),
        )
    if not cart:
        p, _, _ = user(c, original=True)
    q = quote(cart, p)
    require(
        q.total <= min(p.budget, limit if limit is not None else p.budget),
        f"₹{q.total} exceeds your ₹{p.budget} limit. Reduce quantity or clear the cart to reset meal-specific limits."
        + (" Two approvals required above ₹2,000." if q.total > 2000 else ""),
    )
    invalidate(c, cart)
    return q


def add_to_cart(
    dish_id: str,
    quantity: StrictInt = 1,
    action: Literal["add", "set", "remove", "clear"] = "add",
    replace_dish_id: str | None = None,
    max_total: StrictInt | None = None,
    diet: Diet = "nonveg",
    allergens: list[str] | None = None,
) -> Cart:
    """Add, set quantity, remove, or clear (dish_id=''). Atomic swap with replace_dish_id. Additional diet, allergens and max_total apply until the basket is emptied or ordered. Profile restrictions always apply."""
    with db() as c:
        return change(
            c, dish_id, quantity, action, replace_dish_id, max_total, diet, allergens
        )


def view_cart() -> Cart:
    """Read current basket in rupees."""
    with db() as c:
        p, b, _ = user(c)
        return quote(b, p)


def verified_preview(row, token, cart, profile, quote_now):
    """Validate a capability at each step, inside the same transaction as its use."""
    require(row["pending"], "Preview first")
    saved = json.loads(row["pending"])
    require(len(saved) == 6, "Preview again")
    key, expiry, old, original, expected, second = saved
    require(
        secrets.compare_digest(key, digest(token))
        and time.time() < expiry
        and cart == old
        and original == profile.model_dump(),
        "Invalid or expired confirmation",
    )
    require(
        quote_now.model_dump() == expected and not quote_now.over_budget and cart,
        "Cart changed",
    )
    return expiry, second


def preview_order(first_confirmation_id: str | None = None) -> Preview:
    """Show cart and ask for yes. If requires_second_confirmation, after yes call preview_order(first_confirmation_id=returned ID), then ask again. Only the new ID is valid for high-value placement."""
    with db() as c:
        p, b, row = user(c)
        require(b, "Cart empty")
        q = quote(b, p)
        require(not q.over_budget, "Over budget")
        key = nonce()
        expires = time.time() + 300
        second = first_confirmation_id is not None
        if second:
            expires, already = verified_preview(row, first_confirmation_id, b, p, q)
            require(q.total > 2000 and not already, "No additional preview requested")
        c.execute(
            "update users set pending=?, memory='{}' where id=?",
            (
                json.dumps(
                    [digest(key), expires, b, p.model_dump(), q.model_dump(), second]
                ),
                actor.get(),
            ),
        )
        return Preview(
            **q.model_dump(),
            confirmation_id=key,
            expires_at=expires,
            requires_second_confirmation=q.total > 2000 and not second,
            address=p.address + ", " + p.city,
        )


STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def status(row):
    i = min(
        4,
        int(
            max(0, time.time() - row["created"])
            / max(1, float(os.getenv("STEP_SECONDS", "15")))
        ),
    )
    return Order(
        **json.loads(row["receipt"]),
        order_id=row["id"],
        created=row["created"],
        status="CANCELLED" if row["cancelled"] else STAGES[i],
    )


def lookup(c, k=None):
    row = c.execute(
        "select * from orders where uid=? and (? is null or id=?) order by created desc limit 1",
        (actor.get(), k, k),
    ).fetchone()
    require(row, "No matching order")
    return status(row)


def place_order(confirmation_id: str, confirm_high_value: StrictBool = False) -> Order:
    """Only after explicit approval. Above INR 2000 use the second preview ID and confirm_high_value=true after a second yes. Single-use, five minutes from first preview."""
    with db() as c:
        p, b, row = user(c)
        q = quote(b, p)
        _, second = verified_preview(row, confirmation_id, b, p, q)
        require(
            q.total <= 2000 or (second and confirm_high_value is True),
            "Above INR 2000 call preview_order(first_confirmation_id=first ID) after yes, then ask again and use the new ID with confirm_high_value=true.",
        )
        k = nonce()[:16]
        c.execute(
            "insert into orders(id,uid,receipt,created) values(?,?,?,?)",
            (
                k,
                actor.get(),
                json.dumps(
                    {"cart": q.model_dump(), "address": p.address + ", " + p.city}
                ),
                time.time(),
            ),
        )
        invalidate(c, {})
        c.execute("update users set invite=null where id=?", (actor.get(),))
        return lookup(c, k)


def track_order(order_id: str | None = None) -> Order:
    """Track own order. Defaults to latest."""
    with db() as c:
        return lookup(c, order_id)


def cancel_order(order_id: str) -> Order:
    """Cancel before preparation."""
    with db() as c:
        require(lookup(c, order_id).status in STAGES[:2], "Cancellation window closed")
        c.execute("update orders set cancelled=1 where id=?", (order_id,))
        return lookup(c, order_id)


TOOLS = {
    f.__name__: f
    for f in (
        search_restaurants,
        get_menu,
        view_cart,
        add_to_cart,
        preview_order,
        place_order,
        track_order,
        cancel_order,
    )
}


def make_mcp():
    """Create a fresh SDK session manager per application lifespan."""
    server = FastMCP(
        "Twiggy",
        stateless_http=True,
        max_request_body_size=32768,
        json_response=True,
        streamable_http_path="/",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
    for fn in TOOLS.values():
        server.add_tool(fn)
    return server
