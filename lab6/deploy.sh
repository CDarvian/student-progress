#!/usr/bin/env bash
set -euo pipefail
cd /opt/vedomost-release
exec 9>/run/lock/vedomost-release.lock
flock -w 120 9
set -a
source ./.env
set +a
current=$(cat current 2>/dev/null || true)
revision=${1:?Нужен SHA или previous}
mode=pull
if [[ $revision == previous ]]; then revision=$(cat previous); mode=cached; fi
[[ $revision =~ ^[0-9a-f]{40}$ ]] || { echo 'Нужен полный SHA'; exit 2; }
apply() {
  export REVISION="$1"
  if [[ ${2:-pull} == pull ]] || ! docker image inspect "$IMAGE:$REVISION" >/dev/null 2>&1; then
    docker compose pull app || return 1
  fi
  local built
  built=$(docker image inspect "$IMAGE:$REVISION" --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}') || return 1
  [[ $built == "$REVISION" ]] || return 1
  docker compose up -d --wait --wait-timeout 180 || return 1
  python3 smoke.py "http://127.0.0.1:$HTTP_PORT" "$REVISION" || return 1
}
if apply "$revision" "$mode"; then
  if [[ -n $current && $current != "$revision" ]]; then printf '%s\n' "$current" >previous.tmp; mv previous.tmp previous; fi
  printf '%s\n' "$revision" >current.tmp
  mv current.tmp current
else
  echo 'Проверка выпуска завершилась ошибкой' >&2
  if [[ -n $current ]]; then apply "$current" cached || { echo 'Возврат тоже завершился ошибкой' >&2; exit 2; }
  else docker compose stop app || true; fi
  exit 1
fi
