-- Run locally on DB as postgres: sudo -u postgres psql -X -v ON_ERROR_STOP=1 -f scripts/init_db.sql
DO $$ BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='vedomost_app') THEN
  CREATE ROLE vedomost_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
 END IF;
END $$;
SELECT 'CREATE DATABASE vedomost OWNER postgres'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname='vedomost')\gexec
REVOKE ALL ON DATABASE vedomost FROM PUBLIC;
GRANT CONNECT ON DATABASE vedomost TO vedomost_app;
\connect vedomost
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO vedomost_app;
\ir ../app/schema.sql
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vedomost_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO vedomost_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
 GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO vedomost_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
 GRANT USAGE ON SEQUENCES TO vedomost_app;
