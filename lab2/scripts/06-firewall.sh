#!/usr/bin/env bash
# Run on fresh dedicated VMs from their hypervisor CONSOLE.
source "$(dirname "$0")/common.sh"
ROLE=${1:?Укажите app или db}
case "$ROLE" in app) SELF_IP=$APP_IP;; db) SELF_IP=$DB_IP;; *) exit 1;; esac
command -v iptables-apply >/dev/null
if { command -v ufw >/dev/null && ufw status | grep -q "^Status: active"; } || systemctl is-active --quiet firewalld; then
    echo 'Обнаружен другой firewall. На свежей учебной ВМ выключите его из консоли и повторите.'; exit 1
fi
install -d -m 700 /root/lab2-firewall-backup
iptables-save > /root/lab2-firewall-backup/before.v4
ip6tables-save > /root/lab2-firewall-backup/before.v6
install -d -m 700 /etc/iptables
umask 077
{
cat <<EOF
*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
-A INPUT -i lo -j ACCEPT
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
-A INPUT -m conntrack --ctstate INVALID -j DROP
-A INPUT -p udp --sport 67 --dport 68 -j ACCEPT
-A INPUT -p icmp --icmp-type echo-request -s $CLIENT_CIDR -d $SELF_IP -j ACCEPT
-A INPUT -p tcp -s $CLIENT_CIDR -d $SELF_IP --dport 22 -m conntrack --ctstate NEW -j ACCEPT
EOF
if [[ "$ROLE" == app ]]; then
    echo "-A INPUT -p tcp -s $CLIENT_CIDR -d $APP_IP --dport $APP_PORT -m conntrack --ctstate NEW -j ACCEPT"
else
    echo "-A INPUT -p tcp -s $APP_IP/32 -d $DB_IP --dport 5432 -m conntrack --ctstate NEW -j ACCEPT"
fi
echo COMMIT
} > /etc/iptables/lab2-candidate.v4
cat > /etc/iptables/lab2-candidate.v6 <<'EOF'
*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
-A INPUT -i lo -j ACCEPT
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
COMMIT
EOF
iptables-restore --test < /etc/iptables/lab2-candidate.v4
ip6tables-restore --test < /etc/iptables/lab2-candidate.v6
echo 'Подтвердите правила буквой y; без подтверждения они откатятся через 60 секунд.'
iptables-apply -t 60 /etc/iptables/lab2-candidate.v4
ip6tables-apply -t 60 /etc/iptables/lab2-candidate.v6
iptables-save > /etc/iptables/rules.v4
ip6tables-save > /etc/iptables/rules.v6
systemctl enable netfilter-persistent
iptables -S
ip6tables -S
