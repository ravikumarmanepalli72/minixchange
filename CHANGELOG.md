# Changelog

Newest first. Add new work under **Unreleased**, then move it under a dated heading when it is
merged.

## Unreleased
- Added `README.Setup.MD`, a step-by-step setup guide for a new machine.
- `00_setup_role_db.sql` accepts the database password (`-v pw=...`); the dev default still works.
- Removed references to personal helper scripts and a fixed repo location from the docs, `run.sh`
  and `install.sh`.
- Added `README.Technologies.MD` (all software used, with versions and status) and
  `make versions` to check it against the machine.
- Price trend panel shows the current price (latest trade, with an up/down arrow vs the previous trade);
  stats are now Open, High, Low, Change, Volume, Trades.
- `symbols` now has two name columns: `short_name` (shown on the page) and `full_name`
  (renamed from `company_name`, shown as a tooltip). The Price trend title shows the short name, e.g. `Price trend · F (Ford)`.

## 2026-11-27
- Stocks now come from the `symbols` table (columns: symbol, company_name, sector, active)
  instead of the `SYMBOLS` environment variable.
- Added 11 stocks: banking (JPM, BAC, WFC, GS), automobile (F, GM, TM) and pharma (PFE, JNJ,
  MRK, LLY). Stock tabs are grouped by sector.
- Grafana Symbol filter reads the `symbols` table.
- Trading page: live price-trend chart in a left panel (`/api/trend/{symbol}`), original
  Place order / Order book / Recent trades cards kept.
- Added git, Makefile, README, ROADMAP and this changelog.

## 2026-11-21
- Web app (FastAPI, HTML5, Postgres): accounts, limit orders, matching, order book, JSON API.
- Postgres schema: `users`, `orders`, `trades`; read-only role `grafana_ro`.
- Podman container and `compose.yaml` for the web app.
- Grafana dashboard `minixchange-live` (13 panels) with provisioning and `install.sh`.
