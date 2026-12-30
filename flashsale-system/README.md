# FlashSale demo — deployment-ready starter

Educational React + Vite frontend, FastAPI backend, MySQL/InnoDB transactions, WebSocket event feed, and concurrent purchase simulation.

> This is a classroom/demo prototype, not a production flash-sale platform. It has no authentication, payment integration, distributed rate limiting, Redis, durable event queue, or production observability. Do not expose it to real customers or sensitive data.

## Recommended hosting layout

- **Frontend:** Vercel (static Vite build)
- **Backend:** Render (Docker web service)
- **Database:** managed MySQL 8.x provider (for example, Aiven, DigitalOcean, Railway, or another provider that supplies host/port/user/password/database and permits your backend host)

The database must be reachable from the backend service. Do not put database credentials in the frontend or commit `.env` files.

## 1. Create the database

Create a MySQL 8 database/schema named `flash_sale_db`, then run `database/schema.sql` in MySQL Workbench or your provider's SQL console. Keep the schema and seed data intact. If your provider creates a database with a different name, set `MYSQL_DATABASE` accordingly.

## 2. Deploy the backend to Render

1. Push this project to a GitHub repository.
2. In Render, choose **New → Blueprint** and select the repository, or create a Docker web service manually.
3. For manual setup, set the root directory to `backend`, use its `Dockerfile`, and configure the environment variables below.
4. Set `CORS_ORIGINS` to the exact deployed frontend origin, for example `https://your-project.vercel.app` (comma-separated if you have more than one).
5. Add the MySQL connection values from your managed database provider:
   - `MYSQL_HOST`
   - `MYSQL_PORT` (usually `3306`)
   - `MYSQL_USER`
   - `MYSQL_PASSWORD`
   - `MYSQL_DATABASE` (`flash_sale_db`)
6. Deploy. Test `https://YOUR-API-HOST/api/health`; it should return JSON with `status: ok` and `database: connected`.

Never use `localhost` as `MYSQL_HOST` for a hosted database. Never publish your `.env` file or credentials.

## 3. Deploy the frontend to Vercel

1. In Vercel, import the same GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Framework preset: **Vite**. Build command: `npm run build`. Output directory: `dist`.
4. Add environment variable `VITE_API_URL=https://YOUR-API-HOST` (no trailing slash).
5. Redeploy after adding/changing environment variables. The app derives the secure WebSocket URL (`wss://`) from this API URL automatically.

After deployment, add the exact Vercel site origin to the backend's `CORS_ORIGINS` and redeploy the backend if needed.

## 4. Local development

### Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # Windows; on macOS/Linux use: cp .env.example .env
# Edit .env with local MySQL credentials
uvicorn main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
# Optional: create frontend/.env.local with VITE_API_URL=http://127.0.0.1:8000
npm run dev
```

## 5. Deployment verification checklist

- `GET /api/health` reports database connected.
- Frontend loads products and metrics without CORS errors.
- A test order decreases stock and appears in orders.
- A repeat request ID does not create a second order.
- The WebSocket indicator connects and event messages appear.
- Simulation completes and does not allow stock below zero.

## Environment variables

### Backend
`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`, `CORS_ORIGINS`.

### Frontend
`VITE_API_URL` and optional `VITE_WS_URL`. These are public browser configuration values, not secrets.

## Important limitations before any real production use

Add authentication/authorization, request throttling, abuse protection, secrets management, database backups, TLS-only hosting, monitoring, durable event delivery, automated tests, and a proper payment/order lifecycle. Review database connection limits and concurrency behavior under load. The demo simulation is intentionally capped and does not represent millions of requests per minute.
