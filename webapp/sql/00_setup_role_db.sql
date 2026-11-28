-- Run once as the postgres superuser:
--   sudo -u postgres psql -f sql/00_setup_role_db.sql
--
-- Creates the application role and database. Change the password here and in .env.

CREATE ROLE minix LOGIN PASSWORD 'minix_dev_pw' REPLICATION;
CREATE DATABASE minixchange OWNER minix;

-- Debezium CDC (next stage of the architecture) reads the WAL via logical decoding.
-- Takes effect after a restart: sudo pg_ctlcluster 18 main restart
ALTER SYSTEM SET wal_level = logical;
