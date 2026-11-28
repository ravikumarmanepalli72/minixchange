-- Run once as the postgres superuser, choosing your own password:
--   sudo -u postgres psql -v pw='your-password' -f webapp/sql/00_setup_role_db.sql
-- Without -v pw the public development default 'minix_dev_pw' is used: fine on a private
-- machine, change it for anything else. The same password goes into DATABASE_URL in .env.
--
-- Creates the application role and database.

\if :{?pw}
\else
\set pw 'minix_dev_pw'
\endif

CREATE ROLE minix LOGIN PASSWORD :'pw' REPLICATION;
CREATE DATABASE minixchange OWNER minix;

-- Debezium CDC (next stage of the architecture) reads the WAL via logical decoding.
-- Takes effect after a restart: sudo systemctl restart postgresql
ALTER SYSTEM SET wal_level = logical;
