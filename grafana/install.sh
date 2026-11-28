#!/usr/bin/env bash
# Install the MiniXchange live dashboard into the local Grafana.
#   sudo ./grafana/install.sh     (from the project root, or: make grafana)
#
# 1. Creates a read-only Postgres role "grafana_ro" (new random password each run).
#    It can read orders and trades, and users without password_hash.
# 2. Provisions the datasource and dashboard into /etc/grafana and /var/lib/grafana.
# 3. Restarts grafana-server.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Run with sudo: sudo $0" >&2
    exit 1
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
PW="$(openssl rand -hex 24)"

echo "Creating read-only role grafana_ro..."
sudo -u postgres psql -q -v ON_ERROR_STOP=1 -v pw="$PW" -d minixchange <<'SQL'
SELECT 'CREATE ROLE grafana_ro LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'grafana_ro')\gexec
ALTER ROLE grafana_ro PASSWORD :'pw';
GRANT CONNECT ON DATABASE minixchange TO grafana_ro;
GRANT USAGE ON SCHEMA public TO grafana_ro;
GRANT SELECT ON orders, trades, symbols TO grafana_ro;
GRANT SELECT (id, username, created_at) ON users TO grafana_ro;
SQL

echo "Provisioning datasource and dashboard..."
install -d -o root -g grafana -m 755 /etc/grafana/provisioning/datasources /etc/grafana/provisioning/dashboards
sed "s/__GRAFANA_RO_PASSWORD__/$PW/" "$HERE/provisioning/datasources/minixchange.yaml" \
    > /etc/grafana/provisioning/datasources/minixchange.yaml
chown root:grafana /etc/grafana/provisioning/datasources/minixchange.yaml
chmod 640 /etc/grafana/provisioning/datasources/minixchange.yaml
install -o root -g grafana -m 640 "$HERE/provisioning/dashboards/minixchange.yaml" \
    /etc/grafana/provisioning/dashboards/minixchange.yaml

install -d -o grafana -g grafana -m 755 /var/lib/grafana/dashboards/minixchange
install -o grafana -g grafana -m 644 "$HERE"/dashboards/*.json /var/lib/grafana/dashboards/minixchange/

echo "Restarting Grafana..."
systemctl restart grafana-server
for _ in $(seq 1 30); do
    if curl -fs localhost:3000/api/health >/dev/null; then
        echo "Done. Open http://localhost:3000/d/minixchange-live"
        exit 0
    fi
    sleep 1
done
echo "Grafana did not come back within 30s. Check: journalctl -u grafana-server -n 50" >&2
exit 1
