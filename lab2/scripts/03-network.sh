#!/usr/bin/env bash
# Только из консоли свежей ВМ. NAT конфигурация остаётся в исходном netplan.
source "$(dirname "$0")/common.sh"
ROLE=${1:?Укажите app или db}
case "$ROLE" in app) ADDRESS=$APP_IP;; db) ADDRESS=$DB_IP;; *) exit 1;; esac
[[ "$LAB_IF" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 1
ip link show "$LAB_IF" >/dev/null
command -v netplan >/dev/null || { echo 'Нужен Ubuntu Server с netplan.'; exit 1; }
install -d -m 700 /root/lab2-network-backup
cp -a /etc/netplan/. /root/lab2-network-backup/
cat > /etc/netplan/99-lab2.yaml <<EOF
network:
  version: 2
  ethernets:
    $LAB_IF:
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      addresses: [$ADDRESS/24]
EOF
chmod 600 /etc/netplan/99-lab2.yaml
netplan generate
netplan try --timeout 60
ip -br address
