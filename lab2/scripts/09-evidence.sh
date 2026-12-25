#!/usr/bin/env bash
# Запуск на своей ВМ: sudo bash lab2/scripts/09-evidence.sh app (или db).
set -euo pipefail
role=${1:?Укажите app или db}
case "$role" in app|db) ;; *) exit 2 ;; esac
date -Is
hostname
cat /etc/os-release
uptime -s
systemctl get-default
ip -br address
ss -ltn
/usr/sbin/sshd -T | grep -E '^(passwordauthentication|permitrootlogin|pubkeyauthentication) '
iptables -S INPUT
if [[ $role == app ]]; then
  systemctl is-enabled vedomost.service
  systemctl show vedomost -p ActiveState -p User -p MainPID -p NRestarts -p RestartUSec
else
  systemctl is-active postgresql@16-main.service
  runuser -u postgres -- psql -X -d vedomost -Atc 'SELECT current_database(),version()'
fi
