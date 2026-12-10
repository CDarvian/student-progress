#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
# Intended for a fresh, dedicated Ubuntu 24.04 VM with one PG cluster.
source /etc/os-release
[[ "$ID:$VERSION_ID" == ubuntu:24.04 ]] || { echo 'Нужен Ubuntu Server 24.04 LTS.'; exit 1; }
apt-get update
apt-get install -y postgresql-16 postgresql-client-16 openssl
[[ $(pg_lsclusters --no-header | wc -l) -eq 1 ]] || { echo 'Ожидался один кластер PostgreSQL.'; exit 1; }
umask 077
if [[ ! -s /root/lab2-db.secret ]]; then openssl rand -hex 24 > /root/lab2-db.secret; fi
chown root:root /root/lab2-db.secret
chmod 600 /root/lab2-db.secret
DB_PASSWORD=$(cat /root/lab2-db.secret)
[[ "$DB_PASSWORD" =~ ^[a-f0-9]{48}$ ]] || { echo 'Неверный формат секрета.'; exit 1; }
PGCONF=/etc/postgresql/16/main
[[ -f "$PGCONF/lab2-original-pg_hba.backup" ]] || cp -a "$PGCONF/pg_hba.conf" "$PGCONF/lab2-original-pg_hba.backup"
cat > "$PGCONF/conf.d/lab2.conf" <<EOF
listen_addresses = '127.0.0.1,$DB_IP'
password_encryption = 'scram-sha-256'
EOF
cat > "$PGCONF/pg_hba.conf" <<EOF
# OS postgres administers locally via peer; no other local user is accepted.
local all postgres peer
host vedomost vedomost_app $APP_IP/32 scram-sha-256
host all all 0.0.0.0/0 reject
host all all ::/0 reject
EOF
chown postgres:postgres "$PGCONF/conf.d/lab2.conf" "$PGCONF/pg_hba.conf"
chmod 640 "$PGCONF/conf.d/lab2.conf" "$PGCONF/pg_hba.conf"
systemctl enable postgresql.service postgresql@16-main.service
systemctl restart postgresql@16-main.service
# Secrets are fed over stdin, never argv or a source-controlled file.
{
cat <<'SQL'
SET password_encryption = 'scram-sha-256';
DO $$ BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='vedomost_app') THEN
  CREATE ROLE vedomost_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
 END IF;
END $$;
SQL
printf "ALTER ROLE vedomost_app PASSWORD '%s';\n" "$DB_PASSWORD"
cat <<'SQL'
SELECT 'CREATE DATABASE vedomost OWNER postgres'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname='vedomost')\gexec
REVOKE ALL ON DATABASE vedomost FROM PUBLIC;
GRANT CONNECT ON DATABASE vedomost TO vedomost_app;
\connect vedomost
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO vedomost_app;
SQL
cat "$ROOT_DIR/app/schema.sql"
cat <<'SQL'
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vedomost_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO vedomost_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
 GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO vedomost_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
 GRANT USAGE ON SEQUENCES TO vedomost_app;
SQL
} | runuser -u postgres -- psql -X -v ON_ERROR_STOP=1 -d postgres
unset DB_PASSWORD
echo 'Готово. Пароль БД хранится только в /root/lab2-db.secret (600).'
echo 'Получите его через sudo cat /root/lab2-db.secret и введите на сервере APP.'
