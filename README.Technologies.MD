# MiniXchange: Technologies

Every piece of software the project uses, with the version found on this machine.
Back to the [project README](README.md).

*Last verified: 2026-11-29, Ubuntu 26.04.1 LTS on WSL 2.6.1.0 (Windows host).*
Run `make versions` to print the current versions and compare them with this file.
Paths such as `~/kafka` or `~/de-env` describe the author's machine; they are not part of the repo.

**Status**

| Status | Meaning |
|---|---|
| **In use** | Part of the working MiniXchange system today |
| **Installed** | On this machine, not yet connected to MiniXchange |
| **Planned** | In the architecture slide, not installed yet |

## 1. Platform and containers

| Software | Version | Status | Used for |
|---|---|---|---|
| WSL 2 | 2.6.1.0 (kernel 6.6.87.2) | In use | Linux environment on Windows |
| Ubuntu | 26.04.1 LTS | In use | Distribution that hosts everything below |
| Podman | 5.7.0 | In use | Runs the web app container without root |
| podman-compose | 1.5.0 | In use | Starts the stack from `compose.yaml` |
| Buildah | 1.42.1 | In use | Image builder used by Podman |
| `python:3.12-slim` image | Python 3.12.16 on Debian 13 | In use | Base of the web app image |
| RustFS | latest image | In use | Local S3-compatible storage for the Airflow backups (`make s3-up`, `rustfs/compose.yaml`) |
| AWS S3 | | Planned | Real bucket for the backups (only `airflow/.env` changes) and the ClickHouse hot/cold disk |

## 2. Web app (OLTP layer)

Runs in the container. Versions are pinned in `webapp/requirements.txt`; the same versions are
in the local `.venv` (Python 3.14.4).

| Software | Version | Used for |
|---|---|---|
| Python | 3.12.16 (container), 3.14.4 (host `.venv`) | Application language |
| FastAPI | 0.165.0 | Web framework and JSON API |
| Starlette | 1.10.0 | Underlying ASGI toolkit, signed-cookie sessions |
| Uvicorn | 0.54.0 | ASGI server (with uvloop 0.23.0, httptools 0.9.0, websockets 17.4, watchfiles 1.3.0) |
| Pydantic | 2.14.4 | Request validation |
| Jinja2 | 3.1.6 | Server-rendered HTML templates |
| python-multipart | 0.0.34 | HTML form handling |
| itsdangerous | 2.2.0 | Session cookie signing |
| python-dotenv | 1.2.4 | Reads `.env` settings |
| psycopg (+ binary) | 3.3.9 | PostgreSQL driver |
| psycopg-pool | 3.3.3 | Connection pool |
| HTML5, CSS3, JavaScript | | Pages, styling and the trend chart (plain SVG, no libraries, no CDN) |
| scrypt (Python `hashlib`) | | Password hashing |

## 2b. Risk service (Java web service)

Skeleton running (health only). Contract in `riskservice/openapi.yaml`, plan in `riskservice/README.md`.

| Software | Version | Status | Used for |
|---|---|---|---|
| Java (Eclipse Temurin) | 21 (container image only) | In use | Builds and runs the risk service; not installed on the host |
| Spring Boot | 3.5.16 | In use | REST endpoints, validation, Actuator health |
| Maven | 3.9.x (container image only) | In use | Build of the Java service |

## 3. Databases

| Software | Version | Status | Used for |
|---|---|---|---|
| PostgreSQL | 18.6 | In use | OLTP database `minixchange`: `symbols`, `users`, `orders`, `trades`. Uses advisory locks for order matching and `wal_level=logical` for CDC |
| psql | 18.6 | In use | Command-line client (`make psql`) |
| ClickHouse | 26.11.1.147 | Installed | Analytics store (server is not running yet; `~/start_clickhouse.sh` starts it) |
| clickhouse-connect | 1.8.0 (`airflow/.venv`), 1.9.0 (`~/de-env`) | In use | Python client the Airflow DAG uses to load ClickHouse |
| psycopg | 3.3.5 (`airflow/.venv`) | In use | Reads Postgres inside the Airflow DAG |

## 4. Streaming

| Software | Version | Status | Used for |
|---|---|---|---|
| Apache Kafka | 4.2.1 (Scala 2.13, KRaft mode) | Installed | Message broker, in `~/kafka`, port 9092 |
| Kafbat UI | bundled JAR with its own Java 25.0.5 | Installed | Browse Kafka topics, port 8081 |
| kafka-python | 3.0.11 | Installed | Python producer and consumer |
| Debezium (Kafka Connect) | | Planned | Change data capture from Postgres into Kafka |
| Java (OpenJDK) | 17.0.21.1 | In use for Kafka | Runtime for Kafka |

## 5. Orchestration and transformation

| Software | Version | Status | Used for |
|---|---|---|---|
| Apache Airflow | 3.3.2 (`airflow/.venv`) | In use | Runs the `minixchange_eod_load` DAG (Postgres to ClickHouse); UI on port 8090 |
| Apache Airflow (other installs) | 3.0.6 (`~/airflow_venv`), 3.3.2 (`~/de-env`) | Installed | Practice installs; demo DAGs in `~/airflow_demo` |
| dbt-core | 1.12.5 (`~/de-env`) | Installed | Transformations and tests |
| dbt-duckdb | 1.11.0 | Installed | dbt adapter used for local practice |
| dbt-clickhouse | | Planned | dbt adapter needed for the ClickHouse models |
| ML model (Python) | libraries not chosen yet | Planned | Predicted low and high prices |

## 6. Dashboards and database tools

| Software | Version | Status | Used for |
|---|---|---|---|
| Grafana | 13.2.4 | In use | Live trading dashboard on port 3000 |
| Grafana PostgreSQL data source | installed on demand by Grafana | In use | Dashboard queries against Postgres |
| Grafana ClickHouse data source | 4.22.1 | Installed | For moving the panels to ClickHouse later |
| DBeaver | 26.2.3 (Windows) | Installed | GUI for Postgres and ClickHouse |

## 7. Developer tools

| Software | Version | Used for |
|---|---|---|
| Git | 2.53.0 | Version control |
| GitHub CLI (`gh`) | 2.46.0 | Login and pushing to GitHub |
| GitHub | | Remote repository `ravikumarmanepalli72/minixchange` |
| GNU Make | 4.4.1 | Everyday commands in the `Makefile` |
| curl | 8.18.0 | Health checks |
| OpenSSL | 3.5.5 | Random passwords in the Grafana installer |
| Node.js | 22.22.1 | Development checks of the chart script only; not needed to run the app |

## 8. Ports on this machine

| Port | Service |
|---|---|
| 8000 | MiniXchange web app |
| 5432 | PostgreSQL |
| 3000 | Grafana |
| 8090 | Airflow UI |
| 8123 | ClickHouse HTTP |
| 9092 | Kafka |
| 8081 | Kafbat UI |
| 8082 | Risk service (Java) |
| 9100 / 9101 | RustFS S3 API / console |

## 9. Related project

`~/StockPrices` is a separate Kafka practice project: ClickHouse to Kafka to ClickHouse, with a
FastAPI dashboard (FastAPI 0.162.0, clickhouse-connect 1.11.0, kafka-python 3.0.11). The Kafka,
Kafbat UI and ClickHouse tooling above is shared with it.

## Keeping this file current

When you install, upgrade or remove software, update the matching row, change its status, and
add a line to [CHANGELOG.md](CHANGELOG.md). `make versions` shows what is installed now.
