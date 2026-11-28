from contextlib import asynccontextmanager
from decimal import Decimal, InvalidOperation

import psycopg
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from . import matching
from .config import BASE_DIR, SESSION_SECRET
from .db import get_symbols, init_schema, pool, symbol_codes
from .security import hash_password, verify_password


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open(wait=True, timeout=10)
    init_schema()
    yield
    pool.close()


app = FastAPI(title="MiniXchange Web App", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, same_site="lax")
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")


def current_user(request: Request) -> dict | None:
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    with pool.connection() as conn:
        return conn.execute("SELECT id, username FROM users WHERE id = %s", (user_id,)).fetchone()


def require_user(request: Request) -> dict:
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user


def validate_order(symbol: str, side: str, price, quantity: int) -> tuple[str, str, Decimal]:
    symbol, side = symbol.upper(), side.upper()
    if symbol not in symbol_codes():
        raise ValueError(f"Unknown symbol {symbol}")
    if side not in ("BUY", "SELL"):
        raise ValueError("Side must be BUY or SELL")
    try:
        price = Decimal(str(price))
    except InvalidOperation:
        raise ValueError("Price must be a number")
    if price <= 0 or quantity <= 0:
        raise ValueError("Price and quantity must be positive")
    return symbol, side, price.quantize(Decimal("0.0001"))


# ---------- HTML pages ----------

@app.get("/", response_class=HTMLResponse)
def index(request: Request, symbol: str | None = None):
    user = current_user(request)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    symbols = get_symbols()
    if not symbols:
        raise HTTPException(503, "No stocks are configured in the symbols table")
    codes = [s["symbol"] for s in symbols]
    symbol = (symbol or codes[0]).upper()
    if symbol not in codes:
        symbol = codes[0]
    current = next(s for s in symbols if s["symbol"] == symbol)
    with pool.connection() as conn:
        book = matching.order_book(conn, symbol)
        my_orders = conn.execute(
            "SELECT * FROM orders WHERE user_id = %s ORDER BY created_at DESC LIMIT 25",
            (user["id"],),
        ).fetchall()
        trades = conn.execute(
            "SELECT * FROM trades WHERE symbol = %s ORDER BY executed_at DESC LIMIT 20",
            (symbol,),
        ).fetchall()
    return templates.TemplateResponse(request, "index.html", {
        "user": user, "symbols": symbols, "symbol": symbol, "current": current, "book": book,
        "my_orders": my_orders, "trades": trades,
        "flash": request.session.pop("flash", None),
    })


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {"error": None})


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...),
          action: str = Form("login")):
    username = username.strip().lower()
    error = None
    with pool.connection() as conn:
        if action == "register":
            if len(username) < 3 or len(password) < 6:
                error = "Username needs 3+ characters and password 6+."
            else:
                try:
                    user = conn.execute(
                        "INSERT INTO users (username, password_hash) VALUES (%s, %s) RETURNING id",
                        (username, hash_password(password)),
                    ).fetchone()
                except psycopg.errors.UniqueViolation:
                    error = "That username is taken."
        else:
            user = conn.execute(
                "SELECT id, password_hash FROM users WHERE username = %s", (username,)
            ).fetchone()
            if user is None or not verify_password(password, user["password_hash"]):
                error = "Wrong username or password."
    if error:
        return templates.TemplateResponse(request, "login.html", {"error": error}, status_code=400)
    request.session["user_id"] = user["id"]
    return RedirectResponse("/", status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.post("/orders/new")
def new_order_form(request: Request, symbol: str = Form(...), side: str = Form(...),
                   price: str = Form(...), quantity: int = Form(...)):
    user = require_user(request)
    try:
        symbol, side, price = validate_order(symbol, side, price, quantity)
    except ValueError as e:
        request.session["flash"] = str(e)
        return RedirectResponse(f"/?symbol={symbol}", status_code=303)
    with pool.connection() as conn:
        result = matching.place_order(conn, user["id"], symbol, side, price, quantity)
    filled = sum(t["quantity"] for t in result["trades"])
    request.session["flash"] = (
        f"Order #{result['order']['id']} placed: {side} {quantity} {symbol} @ {price}"
        + (f", {filled} filled." if filled else ".")
    )
    return RedirectResponse(f"/?symbol={symbol}", status_code=303)


@app.post("/orders/{order_id}/cancel")
def cancel_order_form(request: Request, order_id: int, symbol: str = Form("")):
    user = require_user(request)
    with pool.connection() as conn:
        ok = matching.cancel_order(conn, user["id"], order_id)
    request.session["flash"] = f"Order #{order_id} cancelled." if ok else f"Order #{order_id} could not be cancelled."
    return RedirectResponse(f"/?symbol={symbol}", status_code=303)


# ---------- JSON API ----------

class OrderIn(BaseModel):
    symbol: str
    side: str
    price: Decimal = Field(gt=0)
    quantity: int = Field(gt=0)


@app.get("/health")
def health():
    with pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/symbols")
def api_symbols():
    return get_symbols()


@app.get("/api/book/{symbol}")
def api_book(symbol: str):
    symbol = symbol.upper()
    if symbol not in symbol_codes():
        raise HTTPException(404, "Unknown symbol")
    with pool.connection() as conn:
        return matching.order_book(conn, symbol)


@app.get("/api/trades/{symbol}")
def api_trades(symbol: str, limit: int = 50):
    with pool.connection() as conn:
        return conn.execute(
            "SELECT * FROM trades WHERE symbol = %s ORDER BY executed_at DESC LIMIT %s",
            (symbol.upper(), min(limit, 500)),
        ).fetchall()


@app.get("/api/trend/{symbol}")
def api_trend(symbol: str, minutes: int = 60):
    """Trade prices for one symbol in time order plus window stats (minutes=0: all trades)."""
    symbol = symbol.upper()
    if symbol not in symbol_codes():
        raise HTTPException(404, "Unknown symbol")
    minutes = max(0, min(minutes, 60 * 24 * 365))
    with pool.connection() as conn:
        rows = conn.execute(
            """SELECT executed_at AS t, price, quantity AS qty FROM trades
               WHERE symbol = %s
                 AND (%s::int = 0 OR executed_at >= now() - make_interval(mins => %s::int))
               ORDER BY executed_at DESC, id DESC LIMIT 2000""",
            (symbol, minutes, minutes),
        ).fetchall()
        latest = conn.execute(
            """SELECT price, executed_at FROM trades WHERE symbol = %s
               ORDER BY executed_at DESC, id DESC LIMIT 2""",
            (symbol,),
        ).fetchall()
    rows.reverse()
    points = [{"t": r["t"].isoformat(), "price": float(r["price"]), "qty": r["qty"]} for r in rows]
    stats = {"trades": len(points), "open": None, "last": None, "change": None, "change_pct": None,
             "high": None, "low": None, "volume": 0}
    if points:
        prices = [p["price"] for p in points]
        first, last = prices[0], prices[-1]
        stats.update(open=first, last=last, change=last - first,
                     change_pct=(last - first) / first * 100 if first else 0.0,
                     high=max(prices), low=min(prices), volume=sum(p["qty"] for p in points))
    # current price = latest trade for the symbol, whatever the selected time range
    current = None
    if latest:
        current = {"price": float(latest[0]["price"]), "at": latest[0]["executed_at"].isoformat(),
                   "prev_price": float(latest[1]["price"]) if len(latest) > 1 else None}
    return {"symbol": symbol, "minutes": minutes, "points": points, "current": current, **stats}


@app.get("/api/orders")
def api_my_orders(request: Request):
    user = require_user(request)
    with pool.connection() as conn:
        return conn.execute(
            "SELECT * FROM orders WHERE user_id = %s ORDER BY created_at DESC LIMIT 100",
            (user["id"],),
        ).fetchall()


@app.post("/api/orders", status_code=201)
def api_place_order(request: Request, body: OrderIn):
    user = require_user(request)
    try:
        symbol, side, price = validate_order(body.symbol, body.side, body.price, body.quantity)
    except ValueError as e:
        raise HTTPException(422, str(e))
    with pool.connection() as conn:
        return matching.place_order(conn, user["id"], symbol, side, price, body.quantity)


@app.delete("/api/orders/{order_id}")
def api_cancel_order(request: Request, order_id: int):
    user = require_user(request)
    with pool.connection() as conn:
        if not matching.cancel_order(conn, user["id"], order_id):
            raise HTTPException(404, "Order not found or not open")
    return {"cancelled": order_id}
