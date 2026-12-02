# MiniXchange: Java risk service (contract and plan)

A small Java web service that the trading web app calls **before it places an order**, to answer
"would this order be accepted right now, and if not, why?". It is also the worked example of the
website calling a Java web service. **Status: contract and a running skeleton (health check only); the order check is not built yet.**

The contract is [openapi.yaml](openapi.yaml). View it with any OpenAPI viewer (for example paste it
into https://editor.swagger.io, or later serve it from the service itself).

## How it fits

```
Browser (trading page)
   │ 1. fetch() to the web app, as today
   ▼
FastAPI web app :8000        the only thing the browser talks to; owns the login session
   │ 2. server-to-server REST/JSON, header X-API-Key, X-Request-Id
   ▼
Java risk service :8082      Spring Boot; rules and limits
   │ 3. read-only SQL
   ▼
Postgres :5432               symbols, orders, trades, risk_limits
```

## Run it

```bash
cp riskservice/.env.example riskservice/.env     # fill in RISK_DB_PASSWORD and RISK_API_KEY
make risk-up                                     # builds the image (Maven runs inside it) and starts it
make risk-health                                 # {"status":"UP"}  (HTTP 200)
make risk-logs                                   # follow the log;  make risk-down stops it
```

Nothing needs installing on the machine: the Containerfile compiles and tests the code with Maven on
Java 21, then runs it on a small JRE as a non-root user. It listens on `127.0.0.1:8082` only. Until the
read-only role from build step 5 exists, it connects as the app role `minix` (like Airflow did at first).

## Decisions

| Decision | Why |
|---|---|
| Browser never calls Java | No CORS to configure, one login (the web app's session), the Java port stays on localhost. `userId` comes from the session, never from the page. |
| A rejected order is `200` with `allowed: false` | A business decision is not a failure. `400` means a bad request, `401` bad key, `404` unknown user or symbol, `503` the database is unreachable. |
| All failed rules are returned, not just the first | The page can show every reason at once. |
| Prices are strings with up to 4 decimals | Matches `NUMERIC(18,4)`; JSON numbers would lose precision. Python side uses `Decimal`. |
| The check is advisory | It does not reserve anything, so two orders can pass at the same time. The matching engine stays the authority; limits that must never be breached get enforced there too. |
| Limits live in the database | Per the project rule that reference data comes from tables, not code: the service reads `symbols` and a `risk_limits` table, so changing a limit is an `UPDATE`. |
| Errors use `application/problem+json` (RFC 9457) | One predictable error shape, with `requestId` for log lookup. |

## The `risk_limits` table (created in `webapp/sql/01_schema.sql`)

One default row (symbol empty) and optional rows per symbol; the symbol's row wins.

| Column | Meaning | Default to seed |
|---|---|---|
| `symbol` | `NULL` for the default row, else a `symbols.symbol` | `NULL` |
| `max_quantity` | most shares in one order | 10 000 |
| `max_notional` | most price x quantity in one order | 1 000 000 |
| `price_band_percent` | allowed distance from the last trade price | 10.00 |
| `max_open_orders` | most OPEN or PARTIAL orders per user | 50 |

The seeded numbers are starting values for the demo, meant to be tuned.

## Open question: what if the Java service is down?

The web app needs a policy when the call times out or returns `503`:

- **Fail closed (recommended):** reject the order with "risk check unavailable, try again". Safe for an exchange.
- **Fail open:** place the order anyway. Keeps trading alive, but skips the rules.

Decide before the web app client is built; the plan below assumes fail closed, with a 2 second timeout
and no retry on the order check (a retry could hide a slow service) but one retry on the symbol summary.

## Build plan

Each step is one branch and one pull request, as in the rest of the project (see [ROADMAP.md](../ROADMAP.md)).

1. **Database (done):** `risk_limits` table and seed, added to the schema the web app applies on startup.
2. **Skeleton (done):** Maven project, Java 21, Spring Boot, Actuator health, configuration from environment
   (database URL, `RISK_API_KEY`), a Containerfile, its own `riskservice/compose.yaml` on port 8082 with host
   networking (like `rustfs/`), `make risk-up` / `risk-down`. Check: `/actuator/health` returns `UP`.
3. **Order check:** the six rules from the contract, validation with field-level `400` errors, problem
   responses. Check: every example in `openapi.yaml` returns exactly the documented body.
4. **Symbol summary:** read-only query on `trades`, `null` prices when there were no trades.
5. **Security and tracing:** `X-API-Key` filter on everything except health, `X-Request-Id` in logs and
   responses. Use a read-only database role, as Airflow does.
6. **Web app client:** a small module that calls the service with the timeout and fail policy above;
   the order route calls it first and returns the reasons on rejection.
7. **Trading page:** show "Order accepted" or the list of reasons next to the order form, without reloading.
8. **Tests:** unit tests for each rule (edge values: quantity exactly at the limit, no trades yet, own
   resting order at the same price); a contract test that validates responses against `openapi.yaml`;
   one end-to-end test through the web app.
9. **Docs:** setup guide section, technologies list statuses to "In use", ports table, changelog.

## Rules, in short

`SYMBOL_INACTIVE`, `QUANTITY_LIMIT`, `NOTIONAL_LIMIT`, `PRICE_BAND`, `OPEN_ORDER_LIMIT`, `SELF_TRADE`.
`SELF_TRADE` also closes the roadmap item "Block a user from trading against their own orders".
Full descriptions are in the contract.
