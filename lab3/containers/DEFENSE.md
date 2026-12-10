# Демонстрация лабораторной №4

Все команды ниже выполняются **на виртуальной машине Linux** из корня репозитория,
если отдельно не указано иное. Терминал macOS используется только для SSH/браузера.
Выделите 15–25 минут на первый pull и сборку; повторный прогон обычно короче.
Сначала прочитайте [README](README.md) и [политику](POLICY.md).

## 1. Подготовить VM

Подойдёт Ubuntu 24.04 LTS, 4 vCPU, 3 GiB RAM, 12 GiB диска, доступ в интернет.
Установите Git, Make, Python, venv, curl:

```bash
sudo apt-get update
sudo apt-get install -y git make python3 python3-venv curl ca-certificates
```

Установите Docker Engine и Compose plugin по
[официальной инструкции Ubuntu](https://docs.docker.com/engine/install/ubuntu/).
Команда `docker compose version` должна работать (Compose v2, рекомендуется 2.30+).
Для работы без sudo настройте доступ пользователя к Docker по инструкции установки
и заново войдите по SSH. Не запускайте `sudo make`: окружение Python и права файлов
должны принадлежать обычному пользователю VM.

```bash
uname -a
systemd-detect-virt
cat /etc/os-release
docker version
docker compose version
docker info --format '{{.OSType}}'
git clone https://github.com/CDarvian/student-progress.git
cd student-progress
# Для воспроизведения принятого выпуска:
git switch --detach v0.4.0
git show --no-patch --format=fuller HEAD
bash lab3/scripts/setup.sh --dependencies-only
```

До публикации тега используется `git switch feature/lab4-containers`.
Покажите преподавателю Linux и тип виртуализации, commit/tag исходников.
В CI те же сборка и запуск выполняются на GitHub-hosted Ubuntu 24.04 VM;
ссылки на фактические прогоны находятся в RESULTS.md.

## 2. Показать исходную конфигурацию

```bash
cat lab3/containers/Dockerfile
cat lab3/containers/Dockerfile.dockerignore
cat lab3/containers/compose.yaml
cat lab3/containers/nginx.conf
make container-policy
```

Поясните: digest у внешних образов, `--require-hashes`, USER 10001, exec CMD Uvicorn,
SIGTERM, нет COPY `.env`, приложения и БД без `ports`, backend internal, volume
pgdata, DML-роль, healthcheck, завершение migrate до старта API.
`container-policy` должен завершиться успешно, включая отрицательные тесты.
Не показывайте `docker compose config` без `--quiet`: он раскрывает пароли.

## 3. Выполнить обязательный gate и запуск

```bash
make container-init
# Повторный init для существующего .env закономерно откажет; файл не удалять.
make container-check
cat lab3/reports/containers/passed.json
make container-up
```

Ожидается последовательность `PASS:` для запуска, UID/лимитов/портов,
балансировки/сессий, пересоздания, обновления, SIGTERM/отказа, восстановления,
возвращения реплики; затем `Container gate PASSED` и код 0.
Gate использует одноразовые данные, демонстрационный запуск создаётся отдельно.
Если gate падает, `container-up` не должен применяться. Причина — в выводе,
полный журнал контейнеров сохраняется в `lab3/reports/containers/failure.log`.
Не удаляйте/не ослабляйте проверки; исправьте причину и повторите gate.

Для ручного исследования определите функцию (только для этого терминала):

```bash
dc() {
  docker compose --project-name progresslab4 \
    --env-file lab3/containers/.env -f lab3/containers/compose.yaml "$@"
}
dc ps -a
curl -i http://127.0.0.1:8080/api/health
```

Ожидается: db/app1/app2/nginx healthy, migrate Exited(0), HTTP 200,
`database=ok`, заголовок `X-Instance-ID`. `version=0.3.0` в JSON — версия API,
которое лабораторная контейнеризует; версия контейнерного выпуска — v0.4.0.

На рабочем компьютере откройте отдельный терминал:

```bash
ssh -N -L 8080:127.0.0.1:8080 USER@VM_IP
```

Откройте `http://127.0.0.1:8080`, войдите как `admin`. Пароль посмотрите локально
на VM в `lab3/containers/.env`, не вставляйте файл в отчёт или Git. После входа
создайте учебную группу, преподавателя, студента, дисциплину и оценку через UI.
Это позволит показать сохранение именно предметных данных, дополнительно к автотесту.

## 4. Проверить пользователей, изоляцию и ограничения

```bash
for service in app1 app2 db nginx; do
  dc exec -T "$service" id
  dc exec -T "$service" sh -c 'sed -n "/^Uid:/p" /proc/1/status'
  docker inspect "$(dc ps -q "$service")" \
    --format 'user={{.Config.User}} memory={{.HostConfig.Memory}} nanoCPU={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}} ports={{json .NetworkSettings.Ports}}'
done
docker network inspect progresslab4_backend --format 'internal={{.Internal}}'
dc port nginx 8080
dc port app1 8000
dc port db 5432
```

Последние две команды должны показать отсутствие опубликованного порта
(Compose может завершиться ненулевым кодом — это ожидаемо). Значение `8000/tcp`
в inspect/EXPOSE без HostPort не публикует порт. UID: app1/app2=10001, db=999,
nginx=101; UID процесса PID 1 тоже не 0. Backend: internal=true.

```bash
dc exec -T db psql -U progress_owner -d progress -Atc \
  "SELECT rolname,rolsuper,rolcreatedb FROM pg_roles WHERE rolname='progress_app';"
dc exec -T db psql -U progress_owner -d progress -Atc \
  'SELECT version_num FROM alembic_version;'
```

Ожидается `progress_app|f|f` и ревизия `003`. Миграции идемпотентны;
повторное их выполнение предусмотрено при следующем проверенном запуске.

## 5. Показать сохранение данных после пересоздания

```bash
dc exec -T db psql -U progress_owner -d progress -v ON_ERROR_STOP=1 -c \
  "INSERT INTO groups(name) VALUES('lab4-defense') ON CONFLICT(name) DO NOTHING;"
dc exec -T db psql -U progress_owner -d progress -c \
  "SELECT id,name FROM groups WHERE name='lab4-defense';"
docker volume inspect progresslab4_pgdata --format '{{.Name}}'
make container-down
make container-up
dc exec -T db psql -U progress_owner -d progress -c \
  "SELECT id,name FROM groups WHERE name='lab4-defense';"
```

ID и имя сохраняются. Проверьте в браузере ранее созданные оценки.
`container-down` не использует `-v`. Полный gate дополнительно сравнивает все
таблицы после `--force-recreate` и новой сборки без cache с отдельным тегом v2.
Покажите эти две строки PASS и соответствующий участок CI журнала.

## 6. Балансировка и отказ одной реплики

```bash
for i in $(seq 1 12); do
  curl -fsS -D - -o /dev/null http://127.0.0.1:8080/api/health | tr -d '\r' | sed -n '/[Xx]-[Ii]nstance-[Ii][Dd]/p'
done
dc stop -t 25 app1
docker inspect "$(dc ps -aq app1)" \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
dc logs --tail 15 app1
for i in $(seq 1 12); do
  curl -fsS -D - -o /dev/null http://127.0.0.1:8080/api/health | tr -d '\r' | sed -n '/[Xx]-[Ii]nstance-[Ii][Dd]/p'
done
```

До остановки видны оба ID; после — только app2 и HTTP 200 без ошибок.
Остановка: exit=0, oom=false, Uvicorn пишет `Application shutdown complete`.
Откройте UI с уже существующей сессией: повторный вход не нужен, сессия в БД.
Объясните `max_fails`, `fail_timeout`, две попытки, запрет безусловных повторов POST.
Верните реплику:

```bash
dc start app1
sleep 8
for i in $(seq 1 12); do
  curl -fsS -D - -o /dev/null http://127.0.0.1:8080/api/health | tr -d '\r' | sed -n '/[Xx]-[Ii]nstance-[Ii][Dd]/p'
done
```

Снова должны быть видны оба ID. Это passive failover, не активная проверка Nginx Plus.

## 7. Backup и восстановление в новый volume

Выберите новое имя файла (существующая копия не перезаписывается):

```bash
make container-backup FILE=lab3/backups/defense-lab4.dump
ls -l lab3/backups/defense-lab4.dump
make container-restore FILE=lab3/backups/defense-lab4.dump
dc --profile recovery ps -a
docker volume inspect progresslab4_pgdata progresslab4_restoredata --format '{{.Name}}'
dc exec -T db-restore psql -U progress_owner -d progress -c \
  "SELECT id,name FROM groups WHERE name='lab4-defense';"
dc exec -T db-restore psql -U progress_owner -d progress -c \
  'SELECT version_num FROM alembic_version;'
```

Два разных volume. В recovery есть группа с тем же ID и ревизия `003`.
Проверьте количество/содержимое students/grades на обеих БД. Исходная БД
при восстановлении не очищается. Запуск повторного restore закономерно откажет:
volume уже существует. Не удаляйте его без проверки/сохранения нужных данных.
Автотест восстанавливает дамп в новый volume и сравнивает все восемь таблиц,
повторяет миграции и читает восстановленные данные через DML-роль.

## 8. Продемонстрировать запрет непроверенного изменения

После успешного gate выполните на демонстрационном клоне безопасную правку
комментария Dockerfile. Перед правкой baseline gate уже должен быть зелёным.

```bash
cp lab3/containers/Dockerfile /tmp/lab4-Dockerfile.before
printf '\n# Defense: checked environment change\n' >> lab3/containers/Dockerfile
make container-up
```

Ожидается отказ: `Run make container-check successfully for these exact sources/settings first`.
Контейнеры не меняются. Теперь проверьте и примените актуальную версию:

```bash
make container-check
make container-up
```

Для показа запретительной политики можно временно заменить в Compose
`user: '10001:10001'` на `user: '0:0'`: `make container-policy` и полный
`make container-check` должны упасть ещё до Docker. Верните файл из сохранённой
копии, не применяя запрещённую версию. Не коммитьте учебную поломку.

Для возврата Dockerfile после демонстрации:

```bash
cp /tmp/lab4-Dockerfile.before lab3/containers/Dockerfile
make container-check
make container-up
```

Не запускайте напрямую `dc up` вместо `container-up`: административный доступ
к Docker позволяет обойти локальный guard; это нарушение принятого процесса.

## 9. Показать GitFlow и завершить демонстрацию

```bash
git log --oneline --graph --decorate -20
git show --no-patch v0.4.0
git status --short
git check-ignore lab3/containers/.env lab3/backups/defense-lab4.dump
make container-down
```

На GitHub покажите Issue, feature-PR в develop, Files changed, зелёные Checks и
Containers, release-PR в main и обратный PR, тег v0.4.0. Ссылки — в RESULTS.md.
Остановка сохраняет оба volume. Не выполняйте `docker system prune --volumes`
и `dc down -v` на окружении с нужными данными.

При вопросе о масштабировании: общие сессии и данные уже в PostgreSQL;
узкие места — единая БД, подключения на запрос, hashing паролей, фиксированный
список upstream, единый Nginx и VM. Отказ одной API-реплики подтверждён;
отказ PostgreSQL/VM требует отдельного решения HA.
