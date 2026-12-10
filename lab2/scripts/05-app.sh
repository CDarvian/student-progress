#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
apt-get update
apt-get install -y python3 python3-venv python3-pip postgresql-client curl openssl
id vedomost &>/dev/null || useradd --system --user-group --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin vedomost
[[ $(id -u vedomost) -ne 0 ]] || exit 1
usermod -L -s /usr/sbin/nologin vedomost
install -d -o root -g root -m 755 /opt/vedomost
install -d -o root -g vedomost -m 750 /etc/vedomost
# Only application sources; never copy .env, .git, local data or tests.
[[ "$ROOT_DIR" != /opt/vedomost ]] || { echo 'Запускайте из ~/student-progress'; exit 1; }
cp -R "$ROOT_DIR/app" /opt/vedomost/
install -d -m 755 /opt/vedomost/scripts
install -m 644 "$ROOT_DIR/scripts/bootstrap_admin.py" /opt/vedomost/scripts/
install -m 644 "$ROOT_DIR/scripts/seed_demo.py" /opt/vedomost/scripts/
install -m 644 "$ROOT_DIR/scripts/__init__.py" /opt/vedomost/scripts/
install -m 644 "$ROOT_DIR/requirements.txt" /opt/vedomost/
python3 -m venv /opt/vedomost/.venv
/opt/vedomost/.venv/bin/python -m pip install -r /opt/vedomost/requirements.txt
chown -R root:root /opt/vedomost
chmod -R go-w /opt/vedomost
if [[ ! -f /etc/vedomost/app.env ]]; then
    read -r -s -p 'Вставьте пароль БД из /root/lab2-db.secret сервера DB: ' DB_PASSWORD </dev/tty
    echo
    [[ "$DB_PASSWORD" =~ ^[a-f0-9]{48}$ ]] || { echo 'Ожидаются 48 hex-символов.'; exit 1; }
    ADMIN_PASSWORD=$(openssl rand -hex 16)
    umask 077
    cat > /etc/vedomost/app.env <<EOF
DATABASE_URL=postgresql://vedomost_app:$DB_PASSWORD@$DB_IP:5432/vedomost
ADMIN_LOGIN=admin
ADMIN_PASSWORD=$ADMIN_PASSWORD
APP_HOST=$APP_IP
APP_PORT=$APP_PORT
UVICORN_LOG_LEVEL=info
LOG_LEVEL=INFO
COOKIE_SECURE=false
SESSION_HOURS=8
EOF
    unset DB_PASSWORD ADMIN_PASSWORD
fi
chown root:vedomost /etc/vedomost/app.env
chmod 640 /etc/vedomost/app.env
# bootstrap reads /etc/vedomost/app.env itself; nothing is passed in argv.
(cd /opt/vedomost && runuser -u vedomost -- env APP_ENV_FILE=/etc/vedomost/app.env PYTHONDONTWRITEBYTECODE=1 /opt/vedomost/.venv/bin/python -m scripts.bootstrap_admin)
install -o root -g root -m 644 "$LAB_DIR/deploy/vedomost.service" /etc/systemd/system/vedomost.service
systemd-analyze verify /etc/systemd/system/vedomost.service
systemctl daemon-reload
systemctl enable vedomost.service
systemctl restart vedomost.service
for attempt in $(seq 1 20); do
    if curl --noproxy '*' -fsS --max-time 5 "http://$APP_IP:$APP_PORT/api/health"; then
        echo; echo 'Готово. Пароль интерфейса: sudo grep ^ADMIN_PASSWORD= /etc/vedomost/app.env'; exit 0
    fi
    sleep 1
done
journalctl -u vedomost -n 30 --no-pager
exit 1
