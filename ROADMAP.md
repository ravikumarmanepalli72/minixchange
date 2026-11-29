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

## Housekeeping
- [x] Podman container for the web app
- [x] Git repository, Makefile, changelog
- [x] Technologies document (`README.Technologies.MD`) and `make versions`
- [x] Setup guide for other users (`README.Setup.MD`)
- [ ] Replace development passwords and secrets
- [ ] Database migrations (numbered files plus a `schema_migrations` table)
- [ ] Automated tests for the matching engine
