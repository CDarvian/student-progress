#!/usr/bin/env bash
set -euo pipefail
git config --global --add safe.directory "$PWD"
git config --global --add safe.directory "$PWD/.git"
bash lab3/scripts/setup.sh --dependencies-only
printf '\nПроверка оформления и безопасности\n'
make lint sast check
docker run -d --name test-db -p 127.0.0.1:5432:5432 \
  -e POSTGRES_PASSWORD=ci-only -e POSTGRES_DB=progress_lab3_test postgres:16.16
trap 'docker rm -f test-db >/dev/null' EXIT
for i in {1..60}; do
  if PGPASSWORD=ci-only psql -h 127.0.0.1 -U postgres -d progress_lab3_test -c 'SELECT 1' >/dev/null 2>&1; then break; fi
  sleep 1
done
PGPASSWORD=ci-only psql -h 127.0.0.1 -U postgres -d progress_lab3_test -c 'SELECT 1'
export TEST_DATABASE_URL=postgresql://postgres:ci-only@127.0.0.1:5432/progress_lab3_test
printf '\nТесты, миграции и восстановление\n'
make test mutation
printf '\nПовторная проверка приложения на Python 3.14\n'
(
  source_dir=$PWD
  git clone --quiet --no-hardlinks "$source_dir" /tmp/progress314
  cd /tmp/progress314
  uv python install 3.14
  mkdir /tmp/python314-bin
  ln -s "$(uv python find 3.14)" /tmp/python314-bin/python3
  export PATH="/tmp/python314-bin:$PATH"
  bash lab3/scripts/setup.sh --dependencies-only
  trap 'mkdir -p "$source_dir/lab3/reports/python314"; cp -r lab3/reports/. "$source_dir/lab3/reports/python314/"' EXIT
  make verify
)
uv venv /tmp/infra-tools
uv pip install --python /tmp/infra-tools/bin/python ansible-core==2.18.6
/tmp/infra-tools/bin/ansible-galaxy collection install -r lab7/collections.yml
/tmp/infra-tools/bin/ansible-playbook --syntax-check -i lab7/inventory.yml lab7/site.yml
docker run --rm --entrypoint promtool -v "$PWD/lab8/monitor:/etc/prometheus:ro" prom/prometheus:v3.4.1 check config /etc/prometheus/prometheus.yml
docker run --rm --entrypoint promtool -w /etc/prometheus -v "$PWD/lab8/monitor:/etc/prometheus:ro" prom/prometheus:v3.4.1 test rules alerts-test.yml
printf '\nПроверка контейнеров\n'
make container-init
make container-check
make container-up
curl --fail --retry 5 --retry-all-errors http://127.0.0.1:8080/api/health
make container-down
scan_dir="$PWD/.ci-scan"
mkdir "$scan_dir"
git archive HEAD | tar -x -C "$scan_dir"
mkdir "$scan_dir/locked-dependencies"
cp lab3/requirements.lock "$scan_dir/locked-dependencies/requirements.txt"
docker run --rm -v "$scan_dir:/src:ro" -v "$PWD/lab3/reports:/out" zricethezav/gitleaks:v8.24.2 detect \
  --source /src --no-git --redact --report-format json --report-path /out/secrets.json
docker run --rm -v "$scan_dir:/src:ro" -v "$PWD/lab3/reports:/out" aquasec/trivy:0.61.1 fs --scanners vuln \
  --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --format json --output /out/dependencies.json /src
docker build --label "org.opencontainers.image.revision=$GIT_SHA" -t "$IMAGE:$GIT_SHA" -f lab4/Dockerfile .
docker run --rm -v "$PWD/lab3/reports:/out" -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.61.1 image \
  --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --format json --output /out/image.json "$IMAGE:$GIT_SHA"
