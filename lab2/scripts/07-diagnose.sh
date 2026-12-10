#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
ROLE=${1:?Укажите app или db}
echo '=== Сеть и порты ==='
ip -br address
ss -lntup
echo '=== SSH ==='
/usr/sbin/sshd -T | grep -E '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication|allowusers) '
echo '=== Firewall ==='
iptables -L INPUT -n -v --line-numbers
ip6tables -S
systemctl is-enabled netfilter-persistent || true
if [[ "$ROLE" == app ]]; then
    systemctl status vedomost --no-pager || true
    systemctl show vedomost -p User -p MainPID -p NRestarts -p Restart -p RestartUSec
    ps -eo user,pid,ppid,args | grep '[u]vicorn' || true
    curl --noproxy '*' -i --max-time 5 "http://$APP_IP:$APP_PORT/api/health" || true
    journalctl -u vedomost -n 25 --no-pager
    stat -c '%U:%G %a %n' /opt/vedomost /etc/vedomost /etc/vedomost/app.env
elif [[ "$ROLE" == db ]]; then
    systemctl status postgresql@16-main --no-pager || true
    pg_lsclusters
    runuser -u postgres -- psql -X -d vedomost -c '\du vedomost_app' -c '\dp' -c 'SELECT * FROM pg_hba_file_rules;'
else exit 1; fi
