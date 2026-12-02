# MiniXchange: Setup Guide

How to get MiniXchange running on a new machine. Back to the [project README](README.md).

**You need:** Ubuntu (native, or under WSL 2 with systemd on) and `sudo` access.
**You get:** the trading web app at http://localhost:8000 and, optionally, the live Grafana
dashboard at http://localhost:3000. Versions used by the author are in
[README.Technologies.MD](README.Technologies.MD).

## 1. Install the prerequisites

```bash
sudo apt update
sudo apt install -y git make curl openssl postgresql podman podman-compose python3-venv
```

Grafana is only needed for the dashboard. Install it from Grafana's apt repository
(https://grafana.com/docs/grafana/latest/setup-grafana/installation/debian/).

**WSL only:** `/etc/wsl.conf` must contain

```ini
[boot]
systemd=true
```

Then run `wsl --shutdown` from Windows and open Ubuntu again.

## 2. Get the code

```bash
git clone https://github.com/ravikumarmanepalli72/minixchange.git
cd minixchange
```

## 3. Create the database

Choose a password for the application's database user and use it in this step and the next.

```bash
sudo systemctl enable --now postgresql
sudo -u postgres psql -v pw='your-password' -f webapp/sql/00_setup_role_db.sql
sudo systemctl restart postgresql
```

This creates the user `minix`, the database `minixchange` and turns on `wal_level=logical`
(needed later for Debezium). If you leave out `-v pw=...` the public development password
`minix_dev_pw` is used, which is fine on a private machine only.

## 4. Configure the app

```bash
cp webapp/.env.example webapp/.env
```

Edit `webapp/.env`:

- In `DATABASE_URL`, replace the password with the one from step 3.
- Set `SESSION_SECRET` to a long random value, for example the output of `openssl rand -hex 32`.

The `.env` file is required: the container will not start without it. It is ignored by git.

## 5. Start the web app

```bash
make rebuild
```

This builds the image, starts the container and checks that the app answers. On first start the
app creates its tables and loads the 16 stocks into the `symbols` table. Open
http://localhost:8000 and click **Create account**. There is no default login.

To see a trade, create two accounts (use a private browser window for the second). Let one place
a sell and the other a buy of the same stock at the same price.

## 6. Grafana dashboard (optional)

```bash
make grafana
```

This asks for sudo, creates a read-only database user `grafana_ro` with a random password,
installs the data source and dashboard, and restarts Grafana. Open
http://localhost:3000/d/minixchange-live. On a new Grafana the login is `admin` / `admin` and
Grafana asks you to change the password.

## 7. Airflow end-of-day load (optional)

Needs ClickHouse (https://clickhouse.com/docs/install) running on `localhost:8123`.

```bash
sudo -u postgres psql -v pw='airflow-password' -d minixchange -f airflow/sql/00_airflow_ro_role.sql
cp airflow/.env.example airflow/.env      # fill in POSTGRES_PASSWORD and the ClickHouse settings
make airflow-setup                        # virtual environment + Airflow database
make airflow-up                           # UI on http://localhost:8090
```

Backups to S3 are optional: `cp rustfs/.env.example rustfs/.env`, put the same keys in the `S3_*` lines
of `airflow/.env`, `make s3-up`, then `make airflow-test-backup DAY=2026-11-21`. Look at the result in the
RustFS console: http://localhost:9101/rustfs/console/ (keys from `rustfs/.env`).

Then run one day to see it work: `make airflow-test DAY=2026-11-21` and look at
`minixchange.raw_trades` in ClickHouse. Details are in [airflow/README.md](airflow/README.md).

## 7b. Java risk service (optional)

Needs only Podman: Maven and Java 21 run inside the image build.

```bash
cp riskservice/.env.example riskservice/.env   # fill in RISK_DB_PASSWORD (the app database password) and RISK_API_KEY
make risk-up
make risk-health                               # {"status":"UP"}
```

The `risk_limits` table it will read is created by the web app on startup. Details: [riskservice/README.md](riskservice/README.md).

## 8. Check that it works

```bash
make health     # prints {"status":"ok"}
make versions   # compares your software with README.Technologies.MD
make            # lists every command
```

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| Container exits right after starting; log says `password authentication failed` | The password in `webapp/.env` does not match the one used in step 3. Fix `.env`, or reset the database user: `sudo -u postgres psql -c "ALTER ROLE minix PASSWORD 'your-password';"`, then `make rebuild` |
| `make rebuild` fails with `Env file at .../webapp/.env does not exist` | Step 4 was skipped: `cp webapp/.env.example webapp/.env` and edit it |
| Grafana panels are empty and the Grafana log mentions `permission denied` for a plugin | `/var/lib/grafana/plugins` is not owned by the `grafana` user, so Grafana cannot install its PostgreSQL connector: `sudo chown -R grafana:grafana /var/lib/grafana/plugins && sudo systemctl restart grafana-server` |
| Code changes do not show up | Use `make rebuild`. `podman-compose up --build` rebuilds the image but keeps the old container |
| `podman compose` runs Docker instead | Write `podman-compose` with a hyphen. Docker Desktop's `docker-compose` can be on the WSL path |
| `systemctl` says the system has not been booted with systemd | WSL: add the `[boot]` block from step 1 and run `wsl --shutdown` |
| Airflow tasks fail with `Connection refused` for ClickHouse | ClickHouse is not running, or `CLICKHOUSE_*` in `airflow/.env` is wrong |
| RustFS console (http://localhost:9101/rustfs/console/) does not open | Run `make s3-up` and check `podman ps` shows `minix-rustfs`. Log in with `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY` from `rustfs/.env`. A blank page at `:9101` means the path `/rustfs/console/` is missing |
| Port 8000, 5432 or 3000 already in use | Stop the other service, or change the port in `compose.yaml` (web app) |

## Working on the project

Read the working rules in the [project README](README.md): one branch per change, log it in the
[changelog](CHANGELOG.md), keep data in database tables, no secrets in git. For development with
auto-reload and no container: `cd webapp && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`,
then `make dev` (http://localhost:8001).
