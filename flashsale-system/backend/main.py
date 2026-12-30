import asyncio, time, uuid, os
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from mysql.connector import Error as MySQLError
from database import get_pool
from event_manager import events
from services import products, orders, place_order

app = FastAPI(title="FlashSale API", version="1.0.0")
_origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class OrderRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    customer_id: int = Field(ge=1)
    product_id: int = Field(ge=1)
    quantity: int = Field(ge=1, le=100)

@app.get("/api/health")
def health():
    conn = get_pool().get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        cur.close()
        return {"status": "ok", "database": "connected"}
    finally:
        conn.rollback()
        conn.close()

@app.get("/api/products")
def get_products():
    try: return products()
    except Exception as exc: raise HTTPException(503, f"Could not load products. Check MySQL/.env: {exc}")

@app.get("/api/orders")
def get_orders():
    try: return orders()
    except Exception as exc: raise HTTPException(503, f"Could not load orders: {exc}")

@app.get("/api/metrics")
def metrics():
    conn = get_pool().get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT COUNT(*) total_orders, COALESCE(SUM(quantity),0) units_sold FROM orders WHERE status='CONFIRMED'")
        a = cur.fetchone()
        cur.execute("SELECT COALESCE(SUM(stock),0) remaining_stock FROM products")
        b = cur.fetchone()
        cur.close()
        return {"total_orders": int(a["total_orders"]), "units_sold": int(a["units_sold"]),
                "remaining_stock": int(b["remaining_stock"])}
    finally:
        conn.rollback()
        conn.close()

@app.post("/api/orders")
def create_order(body: OrderRequest):
    try:
        result = place_order(body.request_id, body.customer_id, body.product_id, body.quantity)
        if not result["success"]: raise HTTPException(409, result["error"])
        return result
    except HTTPException: raise
    except MySQLError as exc: raise HTTPException(503, f"MySQL error: {exc.msg}")

@app.post("/api/simulate")
async def simulate(customers: int=20, product_id: int=1, quantity: int=1, concurrency: int=10):
    if not 1 <= customers <= 200: raise HTTPException(400, "customers must be between 1 and 200")
    if not 1 <= concurrency <= 30: raise HTTPException(400, "concurrency must be between 1 and 30")
    if quantity < 1: raise HTTPException(400, "quantity must be positive")
    events.emit("simulation", f"Started {customers} customer requests", customers=customers)
    sem = asyncio.Semaphore(concurrency)
    results = []
    async def run_one(i):
        async with sem:
            started = time.perf_counter()
            try:
                r = await run_in_threadpool(place_order, "SIM-"+uuid.uuid4().hex, 10000+i, product_id, quantity)
                results.append((bool(r.get("success")), r.get("latency_ms", 0)))
            except Exception:
                results.append((False, round((time.perf_counter()-started)*1000, 2)))
    await asyncio.gather(*(run_one(i) for i in range(customers)))
    lat = sorted(x[1] for x in results)
    successes = sum(1 for x in results if x[0])
    result = {"customers": customers, "successes": successes, "rejected_or_errors": customers-successes,
              "avg_latency_ms": round(sum(lat)/len(lat), 2) if lat else 0,
              "p95_latency_ms": round(lat[min(len(lat)-1, int(.95*len(lat)))], 2) if lat else 0}
    events.emit("simulation_done", "Simulation completed", **result)
    return result

@app.get("/api/events")
def get_events(): return events.history[-100:]

@app.websocket("/ws/events")
async def ws_events(ws: WebSocket):
    await ws.accept()
    q = asyncio.Queue(maxsize=100)
    events.clients.add(q)
    try:
        for item in events.history[-50:]: await ws.send_json(item)
        while True: await ws.send_json(await q.get())
    except WebSocketDisconnect: pass
    finally: events.clients.discard(q)
