# MiniXchange

A demo trading exchange that doubles as a data-engineering stack: orders and trades are
written to Postgres, streamed through Kafka into ClickHouse, transformed with dbt, orchestrated
by Airflow and shown in Grafana. The target design is `minixchange_architecture.pptx`; what is
built so far is tracked in [ROADMAP.md](ROADMAP.md).

## Layout

```
compose.yaml        container stack (Podman): web app now, more services later
Makefile            everyday commands, run `make`
webapp/             FastAPI + HTML5 trading app      (see webapp/README.md)
  sql/              database setup and schema
grafana/            live dashboard + installer       (see grafana/README.md)
airflow/            Airflow DAGs: loads and S3 backup  (see airflow/README.md)
riskservice/        Java risk service: API contract and plan (see riskservice/README.md)
ROADMAP.md          what is built, what is next
README.Setup.MD     step-by-step setup for a new machine
README.Technologies.MD  every piece of software used, with versions
scripts/            helper scripts (versions.sh)
CHANGELOG.md        what changed and when
```

## Everyday commands

```bash
make rebuild    # after any webapp code change: new image + new container + health check
make logs       # follow the app log
make psql       # SQL prompt on the minixchange database
make grafana    # refresh the Grafana dashboard (needs sudo)
make risk-up    # build and start the Java risk service (health on :8082)
make airflow-up # start Airflow (UI on :8090), make airflow-down to stop
```
Use `make rebuild`, not `podman-compose up --build` alone: that rebuilds the image but keeps
running the old container.

## Working rules

1. **One change, one branch, one commit series.** Branch from `main` as `feat/<name>`,
   `fix/<name>` or `chore/<name>`, merge back when it works.
2. **Verify before merging.** `make rebuild`, then try the change in the browser; check the
   Grafana panels if the data changed.
3. **Log it.** Add a line under `Unreleased` in [CHANGELOG.md](CHANGELOG.md) and tick or add
   the item in [ROADMAP.md](ROADMAP.md).
4. **Data lives in database tables, not in code.** Lists, options and reference data (for
   example the `symbols` table) are read at runtime, seeded in SQL.
5. **Database changes are idempotent SQL** in `webapp/sql/` (`IF NOT EXISTS`,
   `ON CONFLICT DO NOTHING`), safe to run twice.
6. **No secrets in git.** `.env` is ignored; commit only `.env.example`.
7. **Grafana's JSON file is the source of truth.** Export UI edits back into
   `grafana/dashboards/`.
8. **Keep the software list current.** When you install, upgrade or remove anything, update
   [README.Technologies.MD](README.Technologies.MD) (`make versions` shows what is installed).

## First-time setup on a new machine

Follow [README.Setup.MD](README.Setup.MD). Details for each part are in
[webapp/README.md](webapp/README.md) and [grafana/README.md](grafana/README.md).
