#!/usr/bin/env bash
set -euo pipefail
LAB_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
ROOT_DIR=$(cd -- "$LAB_DIR/.." && pwd)
[[ $EUID -eq 0 ]] || { echo 'Запустите через sudo.' >&2; exit 1; }
[[ -f "$LAB_DIR/deploy/lab.conf" ]] || { echo 'Сначала cp lab2/deploy/lab.conf.example lab2/deploy/lab.conf'; exit 1; }
source "$LAB_DIR/deploy/lab.conf"
[[ "$ADMIN_USER" =~ ^[a-z][a-z0-9_-]*$ && "$ADMIN_USER" != root && "$ADMIN_USER" != vedomost && "$ADMIN_USER" != postgres ]] || exit 1
[[ "$APP_PORT" =~ ^[0-9]+$ ]] && ((APP_PORT>1024 && APP_PORT<65536)) || exit 1
python3 - "$APP_IP" "$DB_IP" "$CLIENT_CIDR" <<'CHECK'
import ipaddress,sys
for x in sys.argv[1:3]: ipaddress.IPv4Address(x)
ipaddress.IPv4Network(sys.argv[3])
CHECK
