#!/usr/bin/env bash
set -eu
exec sudo -n /opt/vedomost-release/deploy.sh "${SSH_ORIGINAL_COMMAND:?Нужна версия}"
