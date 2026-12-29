import asyncio
import hashlib
import json
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError, validate_call
from starlette.routing import Route

from commerce import (
    TOOLS,
    Profile,
    Rule,
    Strict,
    actor,
    change,
    db,
    digest,
    init,
    invalidate,
    make_mcp,
    nonce,
    quote,
    require,
    search_restaurants,
    status,
    user,
    view_cart,
)
from genie import plan


@asynccontextmanager
async def lifespan(app):
    init()
    mcp = make_mcp()
    app.state.transport = mcp.streamable_http_app()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
locks = [asyncio.Lock() for _ in range(128)]
hits = defaultdict(deque)


@app.get("/healthz")
def health():
    with db(read_only=True) as conn:
        conn.execute("select 1 from users limit 1")
    return {"status": "ok"}


@app.middleware("http")
async def protect(req: Request, next):
    path = req.url.path
    origin = req.headers.get("origin")
    if origin and origin not in (
        "https://" + req.headers.get("host", ""),
        "http://" + req.headers.get("host", ""),
    ):
        return JSONResponse({"detail": "Origin denied"}, 403)
    if int(req.headers.get("content-length", "0")) > 32768:
        return JSONResponse({"detail": "Request too large"}, 413)
    if path in ("/api/signup", "/api/login", "/api/eval/token", "/api/group"):
        bucket = hits[(req.client.host, path.split("/")[2])]
        now = time.monotonic()
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= (120 if "eval" in path or "group" in path else 20):
            return JSONResponse({"detail": "Try later"}, 429)
        bucket.append(now)
    elif path.startswith(("/api/", "/mcp")):
        token = req.headers.get("authorization", "")
        with db(read_only=True) as c:
            row = c.execute(
                "select uid from sessions where hash=? and expires>?",
                (digest(token[7:]), time.time()),
            ).fetchone()
        if token[:7].lower() != "bearer " or not row:
            return JSONResponse(
                {"detail": "Sign in required"},
                401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        actor.set(row[0])
    resp = await next(req)
    if (
        path in ("/", "/app.js", "/style.css", "/fonts/dm.ttf")
        and resp.status_code == 200
    ):
        resp.headers["X-Twiggy-Shell"] = "1"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.exception_handler(Rule)
async def fail(req, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.exception_handler(RequestValidationError)
async def invalid_input(req, error):
    # FastAPI's default validation envelope can echo passwords or invite keys.
    return JSONResponse(
        {"detail": [{"loc": err["loc"], "msg": err["msg"]} for err in error.errors()]},
        422,
    )


class Login(Strict):
    email: str = Field(max_length=180, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class Signup(Login):
    profile: Profile = Profile()


def password(s, salt):
    return hashlib.scrypt(
        s.encode(), salt=salt.encode(), n=2**15, r=8, p=1, maxmem=67108864
    ).hex()


def session(c, uid):
    t = nonce()
    c.execute(
        "insert into sessions values(?,?,?)", (digest(t), uid, time.time() + 86400)
    )
    return {"token": t}


@app.post("/api/eval/token")
def fresh(profile: Profile):
    with db() as c:
        return session(
            c,
            c.execute(
                "insert into users(profile) values(?)", (profile.model_dump_json(),)
            ).lastrowid,
        )


@app.post("/api/signup")
def signup(body: Signup):
    salt = nonce()
    hashed = salt + ":" + password(body.password, salt)
    with db() as c:
        row = c.execute(
            "insert or ignore into users(email,password,profile) values(?,?,?)",
            (body.email.lower(), hashed, body.profile.model_dump_json()),
        )
        require(row.rowcount, "Email already registered")
        return session(c, row.lastrowid)


@app.post("/api/login")
def login(body: Login):
    with db() as c:
        row = c.execute(
            "select * from users where email=?", (body.email.lower(),)
        ).fetchone()
    salt, stored = row["password"].split(":") if row else ("dummy", "")
    require(
        secrets.compare_digest(password(body.password, salt), stored),
        "Invalid credentials",
    )
    with db() as c:
        return session(c, row["id"])


@app.post("/api/logout")
def logout(req: Request):
    with db() as c:
        c.execute(
            "delete from sessions where hash=?",
            (digest(req.headers["authorization"][7:]),),
        )
    return {"ok": True}


@app.put("/api/profile")
def update(profile: Profile):
    with db() as c:
        _, b, _ = user(c)
        require(
            not quote(b, profile).over_budget,
            "Clear the cart before reducing this budget.",
        )
        c.execute(
            "update users set profile=?,invite=null where id=?",
            (profile.model_dump_json(), actor.get()),
        )
        invalidate(c, b)
    return profile


@app.get("/api/profile")
def me():
    with db() as c:
        p, _, row = user(c, original=True)
        return {"profile": p, "email": row["email"]}


@app.get("/api/orders")
def orders():
    with db() as c:
        return [
            status(row)
            for row in c.execute(
                "select * from orders where uid=? order by created desc limit 20",
                (actor.get(),),
            )
        ]


validated = {k: validate_call(f, config={"strict": True}) for k, f in TOOLS.items()}


@app.post("/api/tools/{name}")
async def tool(name: str, body: dict):
    if name not in validated:
        raise HTTPException(404)
    try:
        return validated[name](**body)
    except ValidationError:
        raise HTTPException(422, "Invalid tool arguments")


@app.post("/api/invite")
def invite():
    key = nonce()
    with db() as c:
        c.execute(
            "update users set invite=?,until=? where id=?",
            (digest(key), time.time() + 1800, actor.get()),
        )
    return {"key": key}


@app.delete("/api/invite")
def revoke():
    with db() as c:
        c.execute("update users set invite=null where id=?", (actor.get(),))
    return {"ok": True}


class Guest(Strict):
    key: str = Field(min_length=40, max_length=50)
    dish_id: str = ""


@app.post("/api/group")
async def group(body: Guest):
    key = body.key
    with db() as c:
        row = c.execute(
            "select id from users where invite=? and until>?",
            (digest(key), time.time()),
        ).fetchone()
        require(row, "Invite expired")
        actor.set(row[0])
        if body.dish_id:
            change(c, body.dish_id, 1)
    q = view_cart()
    return {
        "cart": q,
        "menu": search_restaurants(
            restaurant_id=q.items[0].restaurant_id if q.items else "",
            max_price=q.budget - q.total,
        ),
    }


class Message(Strict):
    text: str = Field(min_length=1, max_length=500)
    revision: str | None = Field(None, max_length=50)


def event(name, data):
    return "data: " + json.dumps({"type": name, "data": data}) + "\n\n"


@app.post("/api/chat")
async def chat(body: Message):
    async def stream():
        async with locks[actor.get() % 128]:
            events = []
            try:
                kind, msg = plan(
                    body.text,
                    lambda name, data: events.append(event(name, data)),
                    body.revision,
                )
            except Rule as e:
                kind, msg = "refuse", str(e)
            for e in events:
                yield e
            words = msg.split(" ")
            for index in range(0, len(words), 3):
                yield event("text", " ".join(words[index : index + 3]) + " ")
                await asyncio.sleep(0.012)
            yield event("done", kind)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/live")
async def live(req: Request):
    token = digest(req.headers["authorization"][7:])

    async def stream():
        last = None
        while True:
            with db() as c:
                if not c.execute(
                    "select 1 from sessions where hash=? and expires>?",
                    (token, time.time()),
                ).fetchone():
                    break
            snapshot = event(
                "snapshot",
                {
                    "cart": view_cart().model_dump(),
                    "orders": [o.model_dump() for o in orders()],
                },
            )
            yield snapshot if last != snapshot else ": ping\n\n"
            last = snapshot
            await asyncio.sleep(2)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


async def handle(scope, receive, send):
    await app.state.transport(
        {**scope, "path": "/", "raw_path": b"/", "root_path": ""}, receive, send
    )


class Endpoint:
    async def __call__(self, scope, receive, send):
        await handle(scope, receive, send)


app.router.routes.append(Route("/mcp", Endpoint()))
app.mount("/", StaticFiles(directory="web", html=True))
