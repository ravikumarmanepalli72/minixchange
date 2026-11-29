-- Read-only Postgres role for the Airflow loads. Run once as the postgres superuser:
--   sudo -u postgres psql -v pw='your-password' -d minixchange -f airflow/sql/00_airflow_ro_role.sql
-- Then put the same password in airflow/.env (POSTGRES_USER=airflow_ro).
-- It can read orders, trades, symbols and users (but not users.password_hash).

\if :{?pw}
\else
\echo 'Pass a password: -v pw=your-password'
\quit
\endif

SELECT 'CREATE ROLE airflow_ro LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'airflow_ro')\gexec
ALTER ROLE airflow_ro PASSWORD :'pw';
GRANT CONNECT ON DATABASE minixchange TO airflow_ro;
GRANT USAGE ON SCHEMA public TO airflow_ro;
GRANT SELECT ON orders, trades, symbols TO airflow_ro;
GRANT SELECT (id, username, created_at) ON users TO airflow_ro;
