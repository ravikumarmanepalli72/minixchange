# MiniXchange: Web App (OLTP layer)

A FastAPI app with server-rendered HTML5 pages. Users register, place limit orders,
and orders are matched by price-time priority. Everything is stored in Postgres in
the tables `users`, `orders` and `trades`. In the architecture, Debezium later
streams these tables into Kafka.

## First-time setup

```bash
~/start_postgres.sh
sudo -u postgres psql -f sql/00_setup_role_db.sql   # role + database + wal_level=logical
sudo pg_ctlcluster 18 main restart                   # apply wal_level for Debezium
cp .env.example .env                                 # then edit SESSION_SECRET
```

The app creates its tables on startup (`sql/01_schema.sql`).

## Run

```bash
./run.sh            # http://localhost:8000  (add --reload while developing)
```

## Endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/` | Trading page (login required) |
| GET/POST | `/login` | Log in or create an account |
| GET | `/health` | DB connectivity check |
| GET | `/api/symbols` | Tradable symbols |
| GET | `/api/book/{symbol}` | Aggregated bids/asks |
| GET | `/api/trades/{symbol}` | Recent trades |
| GET/POST | `/api/orders` | List / place orders for the session user (JSON) |
| DELETE | `/api/orders/{id}` | Cancel an open order |

## Container (Podman)

From `~/minixchange`: `podman-compose up -d --build` (stack defined in `../compose.yaml`).
Use `podman-compose`, not `podman compose`, which may call Docker Desktop's `docker-compose`.
