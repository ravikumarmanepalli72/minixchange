"""Price-time priority matching for limit orders.

Each order is placed and matched inside one transaction. A per-symbol advisory
lock serialises matching for that symbol, so two concurrent orders can never
fill against the same resting order. Trades execute at the resting order's price.
"""
from decimal import Decimal

from psycopg import Connection


def place_order(conn: Connection, user_id: int, symbol: str, side: str,
                price: Decimal, quantity: int) -> dict:
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (symbol,))

        order = conn.execute(
            """INSERT INTO orders (user_id, symbol, side, price, quantity, remaining_qty)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING *""",
            (user_id, symbol, side, price, quantity, quantity),
        ).fetchone()

        if side == "BUY":
            opposite, price_cond, price_order = "SELL", "price <= %s", "price ASC"
        else:
            opposite, price_cond, price_order = "BUY", "price >= %s", "price DESC"

        resting = conn.execute(
            f"""SELECT * FROM orders
                WHERE symbol = %s AND side = %s AND status IN ('OPEN', 'PARTIAL')
                  AND {price_cond}
                ORDER BY {price_order}, created_at ASC, id ASC""",
            (symbol, opposite, price),
        ).fetchall()

        remaining = quantity
        trades = []
        for r in resting:
            if remaining == 0:
                break
            fill = min(remaining, r["remaining_qty"])
            remaining -= fill
            r_left = r["remaining_qty"] - fill
            conn.execute(
                """UPDATE orders SET remaining_qty = %s, status = %s, updated_at = now()
                   WHERE id = %s""",
                (r_left, "FILLED" if r_left == 0 else "PARTIAL", r["id"]),
            )
            buy, sell = (order, r) if side == "BUY" else (r, order)
            trades.append(conn.execute(
                """INSERT INTO trades (symbol, price, quantity, buy_order_id, sell_order_id,
                                       buyer_id, seller_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *""",
                (symbol, r["price"], fill, buy["id"], sell["id"],
                 buy["user_id"], sell["user_id"]),
            ).fetchone())

        if remaining != quantity:
            status = "FILLED" if remaining == 0 else "PARTIAL"
            order = conn.execute(
                """UPDATE orders SET remaining_qty = %s, status = %s, updated_at = now()
                   WHERE id = %s RETURNING *""",
                (remaining, status, order["id"]),
            ).fetchone()

    return {"order": order, "trades": trades}


def cancel_order(conn: Connection, user_id: int, order_id: int) -> bool:
    with conn.transaction():
        # Same lock as place_order, so a cancel can't interleave with a match.
        conn.execute(
            """SELECT pg_advisory_xact_lock(hashtext(symbol)) FROM orders
               WHERE id = %s AND user_id = %s""",
            (order_id, user_id),
        )
        row = conn.execute(
            """UPDATE orders SET status = 'CANCELLED', updated_at = now()
               WHERE id = %s AND user_id = %s AND status IN ('OPEN', 'PARTIAL')
               RETURNING id""",
            (order_id, user_id),
        ).fetchone()
    return row is not None


def order_book(conn: Connection, symbol: str, depth: int = 10) -> dict:
    def side(s: str, direction: str) -> list[dict]:
        return conn.execute(
            f"""SELECT price, SUM(remaining_qty) AS quantity, COUNT(*) AS orders
                FROM orders
                WHERE symbol = %s AND side = %s AND status IN ('OPEN', 'PARTIAL')
                GROUP BY price ORDER BY price {direction} LIMIT %s""",
            (symbol, s, depth),
        ).fetchall()

    return {"symbol": symbol, "bids": side("BUY", "DESC"), "asks": side("SELL", "ASC")}
