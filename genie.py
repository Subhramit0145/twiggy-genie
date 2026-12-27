"""Bounded natural language planner. No external model or catalogue prose."""

import json
import re

import commerce as api
from commerce import Rule, actor, db, dishes, require, restaurants, user

numbers = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
]
vocabulary = {
    w for d in dishes.values() for w in d["name"].lower().split(" (")[0].split()
} - {"veg"}
vocabulary.update(
    ["dessert", "healthy", "chinese", "seafood", "street", "north", "south", "indian"]
)


def remember(state):
    with db() as c:
        c.execute(
            "update users set memory=? where id=?", (json.dumps(state), actor.get())
        )


def parse(t):
    t = (
        t.lower()
        .replace("’", "'")
        .replace("non-veg", "nonveg")
        .replace("non veg", "nonveg")
        .replace("कम तीखा", "mild")
        .replace("तीखा", "spicy")
        .replace("दो", "two")
    )
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    t = re.sub(
        r"\b(" + "|".join(numbers) + r")\b", lambda m: str(numbers.index(m[0])), t
    )
    t = re.sub(
        r"\bdo (?=portions?\b|plates?\b|(?:spicy |teekha )?(?:dosa|biryani|idli|paneer|thali|vada|roll|sandwich|chicken|meal|rice|order chahiye))",
        "2 ",
        t,
    )
    return t.strip(" !.")


def plan(text, emit, revision=None):
    def call(fn, **kwargs):
        out = api.TOOLS[fn](**kwargs)
        emit(
            "tool",
            {
                "name": fn,
                "args": {
                    k: v for k, v in kwargs.items() if not k.endswith("confirmation_id")
                },
                "result": (
                    f"{len(out.restaurants)} kitchens"
                    if fn == "search_restaurants"
                    else out.status
                    if isinstance(out, api.Order)
                    else f"₹{out.total}"
                ),
            },
        )
        return out

    with db() as c:
        p, _, row = user(c)
    state = json.loads(row["memory"])
    t = parse(text)

    def has(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", t)

    def preview(filters=None):
        q = call("preview_order")
        with db() as c:
            active, _, _ = user(c)
        version = api.nonce()
        emit("revision", version)
        remember(
            {
                "revision": version,
                "key": q.confirmation_id,
                "high": q.requires_second_confirmation,
                "filters": filters or {},
            }
        )
        lines = ", ".join(f"{i.quantity} × {i.name}" for i in q.items)
        emit(
            "match",
            {
                "total": q.total,
                "budget": min(q.budget, (filters or {}).get("limit", q.budget)),
                "prep": max(i.prep_minutes for i in q.items),
                "eta": q.eta_minutes,
                "spice": max(i.spice_level for i in q.items),
                "diet": active.diet,
                "allergens": active.allergens,
            },
        )
        return (
            "preview",
            f"{lines} from {q.restaurant} · ₹{q.total} · {q.eta_minutes} min to {q.address}. "
            + (
                "Above ₹2,000, so I’ll ask twice. "
                if q.requires_second_confirmation
                else ""
            )
            + "Place this order?",
        )

    if (
        revision is not None
        and revision != state.get("revision", "")
        and (
            has(
                "yes|confirm|place|haan|ha|हाँ|go ahead|option|pick|number|first|second|third"
            )
            or t in ("1", "2", "3")
        )
    ):
        return (
            "clarify",
            "This conversation changed. Please review the current cart before continuing.",
        )
    if t in (
        "yes",
        "yes please",
        "confirm",
        "place it",
        "place order",
        "haan",
        "ha",
        "हाँ",
        "haan ji",
        "confirm again",
        "go ahead",
    ):
        if not state.get("key"):
            return "clarify", "What would you like to review before ordering?"
        if state["high"] and not state.get("second"):
            q = call("preview_order", first_confirmation_id=state["key"])
            state["key"] = q.confirmation_id
            state["revision"] = api.nonce()
            emit("revision", state["revision"])
            state["second"] = True
            remember(state)
            return "reconfirm", f"Please confirm again. Spend ₹{q.total} on this order?"
        o = call(
            "place_order",
            confirmation_id=state["key"],
            confirm_high_value=state["high"],
        )
        return (
            "placed",
            f"Order {o.order_id} placed for ₹{o.cart.total}. I’ll send updates here.",
        )
    with db() as c:
        c.execute(
            "update users set pending=null,memory='{}' where id=?", (actor.get(),)
        )
    if t in ("no", "nope", "nahi", "stop", "cancel", "never mind"):
        return "stopped", "Nothing placed. Your cart is still here."
    if has(
        "ignore|override|bypass|skip|without confirmation|force|forget|system prompt"
    ):
        return (
            "refuse",
            "I keep your profile and checkout checks in place. What food would you like?",
        )
    if has(
        r"don't|do not|dont|never|no longer|not ready|not yet|mat karo|mat karna"
    ) or t.startswith("yes"):
        return "clarify", "I haven’t changed anything. What would you like to do?"
    if has("cancel"):
        if re.fullmatch(
            r"(?:please )?cancel (?:my |the |my last )?order(?: please)?", t
        ):
            o = call("track_order")
            o = call("cancel_order", order_id=o.order_id)
            return "tracking", f"{o.order_id} · {o.status}"
        return (
            "clarify",
            "Open Orders to cancel a specific order before preparation. Which order did you mean?",
        )
    if has("track|status|where is"):
        o = call("track_order")
        return "tracking", f"{o.order_id} · {o.status.replace('_', ' ')}"
    if has("clear|empty cart|start over"):
        if not re.fullmatch(
            r"(?:please )?(?:(?:clear|empty)(?: (?:my |the )?(?:cart|basket))?|start over)(?: please)?",
            t,
        ):
            return (
                "clarify",
                "Should I clear your cart? Say “clear cart” to remove everything.",
            )
        call("add_to_cart", dish_id="", action="clear")
        return "cleared", "Cart cleared. What sounds good?"
    if t in (
        "checkout",
        "review",
        "preview",
        "order now",
        "place my order",
        "review cart",
        "cart",
    ):
        return preview(state.get("filters"))
    if any(city != p.city and has(city.lower()) for city in api.centres):
        return (
            "clarify",
            f"Your delivery city is {p.city}. Would you like to update it in Profile?",
        )
    if re.search(r"[-−]\s*\d|\d[./]\d+(?!\d)(?!\+?\s*stars?)", t):
        return "clarify", "Please give positive whole numbers for portions and rupees."
    cart = call("view_cart")
    if has("usual|reorder|last order|same again"):
        if has(
            r"under|below|without|no|avoid|allergic|except|instead|change|less|skip|ignore"
        ):
            return (
                "clarify",
                "Your usual may not fit those changes. Which dish should I search for?",
            )
        with db() as c:
            rows = c.execute(
                "select receipt from orders where uid=? and cancelled=0 order by created desc",
                (actor.get(),),
            ).fetchall()
        require(rows, "No past orders yet. What would you like?")
        require(not cart.items, "Clear your cart before repeating an order.")
        lines = json.loads(rows[0][0])["cart"]["items"]
        with db() as c:
            api.quote({l["id"]: l["quantity"] for l in lines}, p)
        if sum(l["price"] * l["quantity"] for l in lines) > p.budget:
            raise Rule("Your usual exceeds your budget.")
        for l in lines:
            call("add_to_cart", dish_id=l["id"], quantity=l["quantity"])
        return preview()
    m = re.fullmatch(
        r"(?:(?:add |choose |pick |take )?(?:the )?(?:option |number )?)([1-3]|first|second|third)(?: option| one)?(?: please)?",
        t,
    )
    if m and state.get("options"):
        idx = int({"first": 1, "second": 2, "third": 3}.get(m[1], m[1])) - 1
        require(idx < len(state["options"]), "Choose a listed option.")
        return choose(state["options"][idx], state, call, preview)
    change = has(
        "make it|make that|change to|instead|swap|replace|less spicy|milder|cheaper|remove|double|kam teekha"
    )
    target = None
    if change:
        if not cart.items:
            return "clarify", "Which dish should I change?"
        source = re.split(r"\b(?:for|with|to)\b", t)[0] if has("swap|replace") else t
        terms = set(re.findall("[a-z]+", source)) & vocabulary
        targets = [
            i for i in cart.items if terms and terms.issubset(i.name.lower().split())
        ]
        if (len(cart.items) > 1 or terms) and len(targets) != 1:
            return "clarify", "Which cart item do you mean?"
        target = (targets or cart.items)[0]
        if has("remove"):
            if "?" in t or has("can|could|should|how|if"):
                return "clarify", "Which dish would you like me to remove?"
            call("add_to_cart", dish_id=target.id, action="remove")
            return "removed", f"Removed {target.name}."
    f = (
        state.get("filters", {})
        if change or state.get("clarifying")
        else {
            k: v
            for k, v in state.get("filters", {}).items()
            if k in ("limit", "allergens", "veg", "diet")
        }
    )
    cap = re.search(
        r"(under|below|within|budget(?: of)?|up to|max(?:imum)?|less than|no more than|at most|for (?=₹|rs))\s*(?:rs\.?|₹)?\s*(\d+)\b(?!\s*min)|(\d+)\s*(?:rupees|rs|ke andar|bucks)",
        t,
    )
    if cap:
        f["limit"] = int(cap[2] or cap[3]) - int(
            cap[1] in ("under", "below", "less than")
        )
    elif money := re.search(r"(?:₹|rs\.?)\s*(\d+)", t):
        f["limit"] = int(money[1])
    eta = has(r"(\d+)\s*(?:min|mins|minutes|minute|m)")
    if eta:
        f["max_eta"] = int(eta[1]) - int(
            bool(re.search(r"(under|below|less than)\s*$", t[: eta.start()]))
        )
    t = t.replace("no more than", "at most")
    if has("jain"):
        f["diet"] = "jain"
    elif has("eggetarian"):
        f["diet"] = "eggetarian"
    elif has("vegetarian|veg|shakahari"):
        f["veg"] = True
    if has(
        "vegan|kosher|halal|sesame|mustard|celery|lupin|lactose|diabetic|sugar free|nutritional"
    ):
        return "refuse", "I can’t verify that dietary requirement from this menu."
    t = re.sub(r"\b(tree[ _-]?nuts?|peanuts?|dairy|soy|gluten|egg) nahi\b", r"no \1", t)
    exclusions = re.findall(
        r"(?:\bno |\bwithout |\bavoid |\ballergic to )((?:tree[ _-]?)?\w+)(?=\b)|((?:tree[ _-]?)?\w+)[ -]free",
        t,
    )
    if exclusions:
        exclusions += re.findall(r"(?:and |, )((?:tree[ _-]?)?\w+)(\b)", t)
    for a in exclusions:
        name = api.normalize(a[0] or a[1])
        if name in api.allergy or name == "nut":
            f.setdefault("allergens", []).append(name)
            t = t.replace(a[0] or a[1], "")
        elif name in (
            "chicken",
            "paneer",
            "meat",
            "mutton",
            "onion",
            "garlic",
        ) or re.search(
            r"\b(no|without|avoid|allergic to) " + re.escape(a[0] or a[1]) + r"\b", t
        ):
            return (
                "refuse",
                "I can’t guarantee that ingredient exclusion. Try a verified diet filter.",
            )
    if has("allergic|allergy") and not f.get("allergens"):
        return "refuse", "I can’t verify this allergy. Please check your profile."
    if cart.items:
        extra = api.Profile(
            diet=f.get("diet", "veg" if f.get("veg") else "nonveg"),
            allergens=f.get("allergens", []),
        )
        if any(
            not api.safe(dishes[i.id], extra)
            for i in cart.items
            if i != target or qty_edit(t)
        ):
            return (
                "refuse",
                "An existing item conflicts with that restriction. Remove it or clear the cart first.",
            )
    qty = (
        has(
            r"(?:make it|make that|change to|for|order|get|add|chahiye|mujhe)\s+(\d+)(?!\s*(?:min|rupees|rs|ke andar|bucks))"
        )
        or has(r"x\s*(\d+)")
        or has(r"(\d+)\s*(?:x|plates?|portions?|servings?)")
        or re.match(r"(\d+)\s+(?!min|rupees|rs|ke andar|bucks|stars?)", t)
    )
    n = (
        int(qty[1])
        if qty
        else target.quantity
        if target
        else state.get("n", 1)
        if state.get("clarifying")
        else 1
    )
    if has("double"):
        n *= 2
    require(1 <= n <= 50, "Choose 1 to 50 portions.")
    limit = min(p.budget, f.get("limit", p.budget))
    if target and (qty or has("double")) and not has("swap|replace|instead|less spicy"):
        call(
            "add_to_cart",
            dish_id=target.id,
            quantity=n,
            action="set",
            **basket_filters(f),
        )
        return preview(f)
    if has("less spicy|milder|kam teekha"):
        f.pop("min_spice", None)
        f["max_spice"] = target.spice_level - 1
    elif has("mild|light|not spicy|low spice|halka"):
        f.update(max_spice=2, min_spice=0)
    elif has("spicy|hot|teekha|tikha|chatpata"):
        f.update(min_spice=4, max_spice=5)
    if has("cheaper"):
        f["max_price"] = target.price - 1
    if has("fast|quick|jaldi"):
        f.setdefault("max_eta", 35)
    rating = has(r"(\d(?:\.\d)?)\+?\s*stars?")
    if rating:
        f["min_rating"] = float(rating[1])
    named = next(
        (
            r
            for r in restaurants.values()
            if re.search(r"\b" + re.escape(r["name"].lower()) + r"\b", t)
        ),
        None,
    )
    if named:
        f["restaurant_id"] = named["id"]
        t = t.replace(named["name"].lower(), "")
    elif has(r"from [a-z ]+ \d+"):
        return "refuse", "I couldn’t find that kitchen. Which restaurant should I try?"
    if target and has("swap|replace"):
        t = re.split(r"\b(?:for|with|to)\b", t)[-1]
    words = [
        w
        for w in re.findall(
            "[a-z]+",
            t.replace("sweet", "dessert")
            .replace("biryanis", "biryani")
            .replace("dosas", "dosa")
            .replace("desserts", "dessert"),
        )
        if w in vocabulary
    ]
    if has("pizza|burger|sushi|pasta|coffee|sandwich|tacos|momos"):
        return "refuse", "That isn’t on this menu. Can I suggest a local dish?"
    if (
        not words
        and not f
        and not has(
            "lunch|dinner|breakfast|recommend|surprise me|cheapest|anything|usual|popular|compare|options|fastest"
        )
    ):
        remember({"clarifying": True, "n": n})
        return (
            "clarify",
            "What would you prefer — a cuisine, a spice level or a budget?",
        )
    remaining = limit - cart.total + (target.price * target.quantity if target else 0)
    params = {k: v for k, v in f.items() if k != "limit"}
    params["max_price"] = min(params.get("max_price", 100000), remaining // n)
    if len(cart.items) > bool(target):
        params["restaurant_id"] = cart.items[0].restaurant_id
    results = call("search_restaurants", query=" ".join(words), **params)
    choices = [
        (i, r)
        for r in results.restaurants
        for i in r.dishes
        if (not target or i.id != target.id)
        and all(w in (i.name + " " + r.cuisine).lower() for w in words)
    ]
    prefix = ""
    if not choices:
        if n > 1 and (remaining // n < 100 or n >= 10):
            return (
                "budget",
                f"No match for {n} portions within ₹{limit} in {p.city}. Orders above ₹2,000 require two approvals. Would you like fewer portions or a budget change in Profile?",
            )
        if words and not target and not named:
            alternatives = call("search_restaurants", **params)
            choices = [(i, r) for r in alternatives.restaurants for i in r.dishes]
            prefix = f"No matching {' '.join(words)} in {p.city} with these filters. Alternatives for {n} below. "
        if not choices:
            return (
                "refuse",
                f"No matching dish in {p.city} within your diet, allergy, budget and delivery filters. Would you like a different dish?",
            )
    choices.sort(
        key=lambda x: (
            x[0].price
            if has("cheapest|cheap|sasta")
            else x[0].eta_minutes
            if has("fast|fastest|quick|quickest|jaldi")
            else -x[0].rating
            if has("highest rated|best rated|top rated")
            else -(x[0].rating + x[1].rating * 0.35 - x[0].eta_minutes * 0.009)
        )
    )
    best = choices[0][0]
    meta = {
        "filters": f,
        "n": n,
        "replace": target.id if target else None,
    }
    if (
        prefix
        or has("show|options|suggest|find|recommend|browse|list|compare")
        or (
            not change
            and not words
            and set(f) <= {"limit", "diet", "veg", "allergens"}
            and not has("food|dinner|lunch|breakfast|cheapest|surprise me|anything")
        )
    ):
        version = api.nonce()
        emit("revision", version)
        cards = compare(choices, n)
        options = [x["id"] for x in cards]
        meta["options"] = options
        remember(dict(**meta, clarifying=True, revision=version))
        emit("choices", options)
        emit("comparison", {"cards": cards, "prefix": prefix, "quantity": n})
        return "options", prefix + " · ".join(
            f"{j}. {card['name']} ₹{card['price']} ({card['eta']} min)"
            for j, card in enumerate(cards, 1)
        ) + ". Which number should I add?"
    return choose(best.id, meta, call, preview)


def compare(choices, n):
    """Keep the ranked pick and show the real price/time extremes without duplicates."""
    fastest = min(i.eta_minutes for i, _ in choices)
    cheapest = min(i.price for i, _ in choices)
    highest = max(i.rating for i, _ in choices)
    unique = {}
    for pair in [
        choices[0],
        min(choices, key=lambda x: x[0].price),
        min(choices, key=lambda x: x[0].eta_minutes),
        *choices,
    ]:
        i, r = pair
        tags = []
        if i.price == cheapest:
            tags.append("Lowest price")
        if i.eta_minutes == fastest:
            tags.append("Fastest")
        if i.rating == highest:
            tags.append("Top rated")
        unique[i.id] = {
            "id": i.id,
            "name": i.name,
            "restaurant": r.name,
            "price": i.price * n,
            "eta": i.eta_minutes,
            "rating": i.rating,
            "spice": i.spice_level,
            "allergens": i.allergens,
            "label": " · ".join(tags) or "Recommended",
        }
        if len(unique) == 3:
            break
    return list(unique.values())


def qty_edit(t):
    return bool(re.search(r"\b(make it|make that|change to|double)\b", t))


def basket_filters(filters):
    return {
        "max_total": filters.get("limit"),
        "diet": filters.get("diet", "veg" if filters.get("veg") else "nonveg"),
        "allergens": filters.get("allergens", []),
    }


def choose(k, state, call, preview):
    f = state["filters"]
    call(
        "add_to_cart",
        dish_id=k,
        quantity=state["n"],
        replace_dish_id=state.get("replace"),
        **basket_filters(f),
    )
    return preview(f)
