# Roadmap

Status against `minixchange_architecture.pptx`. Tick items as they are finished and note the
date in [CHANGELOG.md](CHANGELOG.md).

## OLTP layer
- [x] Web app: register/login, place and cancel limit orders, price-time matching
- [x] Postgres tables: `users`, `orders`, `trades`
- [x] `symbols` table (stocks, sectors) driving the app and Grafana filter
- [x] Live price-trend chart on the trading page
- [ ] Block a user from trading against their own orders
- [ ] Price simulator (Python producer writing prices)
- [ ] Prices table in Postgres

## Streaming layer
- [ ] Kafka running (topics: orders, trades, prices)
- [ ] Debezium CDC from Postgres (`wal_level=logical` is already set)

## ClickHouse analytics
- [ ] ClickHouse server running
- [ ] Kafka engine tables, materialized views, raw MergeTree tables
- [ ] Staging and marts
- [ ] S3 storage policy and archive/backups

## Serving, orchestration and tools
- [x] Grafana live dashboard (reads Postgres for now)
- [ ] Move dashboard panels to the ClickHouse datasource
- [ ] dbt models and tests on ClickHouse
- [x] Airflow set up in the repo (`airflow/`, `make airflow-up`)
- [x] Airflow: EOD load DAG (Postgres to ClickHouse raw tables, with count checks)
- [x] Airflow: intraday load DAG every 15 minutes (orders and trades into ClickHouse)
- [ ] Airflow: dbt run after the load
- [x] Airflow: daily backup DAG (Parquet and a `pg_dump` to S3, local RustFS first)
- [ ] Airflow: point the backups at a real AWS S3 bucket
- [ ] ML model: predicted low/high
- [ ] DBeaver connections documented

## Java risk service (web app calls a Java web service)
Contract and plan: [riskservice/](riskservice/README.md). The browser calls the web app, the web app
calls the Java service (server to server), the Java service reads Postgres.
- [x] OpenAPI contract: `POST /api/v1/orders/check`, `GET /api/v1/symbols/{symbol}/summary`, health
- [ ] `risk_limits` table in Postgres (default row plus per-symbol overrides), seeded; no limits in code
- [ ] Spring Boot skeleton: Maven, Java 21, Actuator health, container in the compose stack (port 8082)
- [ ] `POST /api/v1/orders/check` with the six rules, reading `symbols`, `orders`, `trades`, `risk_limits`
- [ ] `GET /api/v1/symbols/{symbol}/summary`
- [ ] API-key check between the services, `X-Request-Id` in both services' logs
- [ ] Web app client: call before placing an order, with timeout and the agreed fail policy
- [ ] Trading page shows the decision and reasons without a page reload
- [ ] Tests: Java unit tests, contract test against `openapi.yaml`, one end-to-end test
- [ ] Setup guide and technologies list updated; `make risk-up` and `make risk-test`

## Housekeeping
- [x] Podman container for the web app
- [x] Git repository, Makefile, changelog
- [x] Technologies document (`README.Technologies.MD`) and `make versions`
- [x] Setup guide for other users (`README.Setup.MD`)
- [ ] Replace development passwords and secrets
- [ ] Database migrations (numbered files plus a `schema_migrations` table)
- [ ] Automated tests for the matching engine
