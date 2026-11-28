# MiniXchange: Grafana live dashboard

Dashboard **MiniXchange: live trading** (`uid: minixchange-live`) reads the web app's
Postgres tables directly and refreshes every 5 seconds.

```bash
make grafana     # from the project root; same as: sudo ./grafana/install.sh
                 # re-run after editing the dashboard JSON
```
Then open http://localhost:3000/d/minixchange-live.

| Row | Panels |
|---|---|
| Stats | Trades, shares, notional, orders placed (time range); open orders; registered traders |
| Charts | Trade price by symbol, shares per minute, orders per minute by side, shares by symbol |
| Tables | Live trade tape, latest orders, order book (top 5 levels per side) |

The `Symbol` variable filters every panel. Its list comes from the `symbols` table in Postgres,
so a new stock appears in the dropdown after you reload the dashboard.

Grafana connects as `grafana_ro`, a read-only role that can't see `users.password_hash`.
`install.sh` gives it a new random password on every run.

The JSON file is the source of truth. If you change the dashboard in the Grafana UI, export
its JSON into `dashboards/`, or the next install with a changed file can replace your edits.

When the Kafka → ClickHouse pipeline exists, point these panels at the ClickHouse
datasource instead (the plugin is already installed).
