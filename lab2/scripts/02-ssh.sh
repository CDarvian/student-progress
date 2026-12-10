#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
[[ -s "/home/$ADMIN_USER/.ssh/authorized_keys" ]] || exit 1
install -d -m 755 /etc/ssh/sshd_config.d
cat > /etc/ssh/sshd_config.d/00-lab2.conf <<EOF
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
AllowUsers $ADMIN_USER
EOF
/usr/sbin/sshd -t
# Keep the distro socket activation mode; only authentication settings change.
systemctl reload-or-restart ssh.service
/usr/sbin/sshd -T | grep -E '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication|pubkeyauthentication|allowusers) '
echo 'Проверьте: permitrootlogin no; passwordauthentication no; kbdinteractiveauthentication no.'
