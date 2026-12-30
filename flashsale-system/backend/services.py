import time, uuid
import mysql.connector
from database import get_pool
from event_manager import events

def products():
    conn = get_pool().get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT product_id, product_name, description, price, stock FROM products ORDER BY product_id")
        rows = cur.fetchall()
        cur.close()
        for row in rows: row["price"] = float(row["price"])
        return rows
    finally:
        conn.rollback()
        conn.close()

def orders(limit=50):
    conn = get_pool().get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT order_id, request_id, customer_id, product_id, quantity, unit_price, status, created_at FROM orders ORDER BY order_id DESC LIMIT %s", (limit,))
        rows = cur.fetchall()
        cur.close()
        for row in rows:
            row["unit_price"] = float(row["unit_price"])
            row["created_at"] = row["created_at"].isoformat() if row["created_at"] else None
        return rows
    finally:
        conn.rollback()
        conn.close()

def place_order(request_id, customer_id, product_id, quantity):
    started = time.perf_counter()
    tx = "TX-" + uuid.uuid4().hex[:8].upper()
    events.emit("request", f"Purchase request for product #{product_id}", tx=tx, request_id=request_id)
    conn = get_pool().get_connection()
    cur = None
    try:
        conn.start_transaction()
        cur = conn.cursor(dictionary=True)
        # Return existing order on retry. The unique key is the final idempotency guard.
        cur.execute("SELECT order_id, request_id, customer_id, product_id, quantity, unit_price, status, created_at FROM orders WHERE request_id=%s", (request_id,))
        existing = cur.fetchone()
        if existing:
            conn.commit()
            events.emit("idempotent", "Duplicate request; returning original order", tx=tx)
            existing["unit_price"] = float(existing["unit_price"])
            existing["created_at"] = existing["created_at"].isoformat() if existing["created_at"] else None
            return {"success": True, "duplicate": True, "order": existing,
                    "latency_ms": round((time.perf_counter()-started)*1000, 2)}

        events.emit("transaction", "BEGIN — transaction started", tx=tx)
        events.emit("lock", f"Requesting row lock for product #{product_id}", tx=tx, product_id=product_id)
        cur.execute("SELECT stock, price, product_name FROM products WHERE product_id=%s FOR UPDATE", (product_id,))
        p = cur.fetchone()
        if not p:
            conn.rollback()
            events.emit("rollback", "ROLLBACK — product not found", tx=tx)
            return {"success": False, "error": "Product not found"}
        events.emit("lock_acquired", f"Row lock acquired: {p['product_name']}", tx=tx, product_id=product_id)
        if int(p["stock"]) < quantity:
            conn.rollback()
            events.emit("rollback", "ROLLBACK — insufficient stock; inventory unchanged", tx=tx)
            return {"success": False, "error": "Out of stock"}

        cur.execute("UPDATE products SET stock=stock-%s WHERE product_id=%s AND stock >= %s", (quantity, product_id, quantity))
        if cur.rowcount != 1:
            conn.rollback()
            events.emit("rollback", "ROLLBACK — stock reservation failed", tx=tx)
            return {"success": False, "error": "Stock reservation failed"}
        events.emit("sql", f"UPDATE products — reserved {quantity} unit(s)", tx=tx,
                    product_id=product_id, stock_after=int(p["stock"])-quantity)
        cur.execute("INSERT INTO orders (request_id, customer_id, product_id, quantity, unit_price, status) VALUES (%s,%s,%s,%s,%s,'CONFIRMED')",
                    (request_id, customer_id, product_id, quantity, p["price"]))
        order_id = cur.lastrowid
        events.emit("sql", "INSERT INTO orders — order record created", tx=tx, order_id=order_id)
        conn.commit()
        latency = round((time.perf_counter()-started)*1000, 2)
        events.emit("commit", "COMMIT — order confirmed", tx=tx, order_id=order_id, latency_ms=latency)
        return {"success": True, "duplicate": False, "order": {
            "order_id": order_id, "request_id": request_id, "customer_id": customer_id,
            "product_id": product_id, "quantity": quantity, "unit_price": float(p["price"]),
            "status": "CONFIRMED"}, "latency_ms": latency}
    except mysql.connector.Error as exc:
        conn.rollback()
        events.emit("error", f"MySQL error: {exc.msg}", tx=tx)
        # If a simultaneous retry won the unique request_id race, return its order.
        if exc.errno == 1062:
            cur2 = conn.cursor(dictionary=True)
            cur2.execute("SELECT order_id, request_id, customer_id, product_id, quantity, unit_price, status, created_at FROM orders WHERE request_id=%s", (request_id,))
            row = cur2.fetchone()
            cur2.close()
            if row:
                row["unit_price"] = float(row["unit_price"])
                row["created_at"] = row["created_at"].isoformat() if row["created_at"] else None
                return {"success": True, "duplicate": True, "order": row,
                        "latency_ms": round((time.perf_counter()-started)*1000, 2)}
        raise
    finally:
        if cur: cur.close()
        conn.close()
