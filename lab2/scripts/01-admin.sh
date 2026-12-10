#!/usr/bin/env bash
# Выполняется из КОНСОЛИ ВМ, не по SSH.
source "$(dirname "$0")/common.sh"
KEY_FILE=${1:?Укажите путь к скопированному публичному ключу .pub}
[[ -s "$KEY_FILE" ]] || exit 1
ssh-keygen -l -f "$KEY_FILE" >/dev/null
apt-get update
apt-get install -y openssh-server sudo curl netcat-openbsd iptables iptables-persistent python3
id "$ADMIN_USER" &>/dev/null || useradd -m -U -s /bin/bash "$ADMIN_USER"
usermod -aG sudo "$ADMIN_USER"
install -d -o "$ADMIN_USER" -g "$ADMIN_USER" -m 700 "/home/$ADMIN_USER/.ssh"
install -o "$ADMIN_USER" -g "$ADMIN_USER" -m 600 "$KEY_FILE" "/home/$ADMIN_USER/.ssh/authorized_keys"
echo "Задайте ЛОКАЛЬНЫЙ пароль $ADMIN_USER для sudo (не пароль SSH):"
passwd "$ADMIN_USER"
systemctl enable --now ssh.service
printf '\nПроверьте вход по ключу в НОВОМ терминале; затем выполняйте 02-ssh.sh.\n'
