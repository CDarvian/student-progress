# Лабораторная №4: контейнеры

Все материалы №4 находятся в `lab3/containers`; материалы №3 в `lab3` сохранены.
Корневой Makefile и `.github/workflows/containers.yml` подключают новый контур.

Полная пошаговая демонстрация: [DEFENSE.md](DEFENSE.md).
Фактические результаты: [RESULTS.md](RESULTS.md).
Эксплуатационная политика: [POLICY.md](POLICY.md).

```text
127.0.0.1:8080 → nginx (101) → app1 (10001) ─┐
                            → app2 (10001) ─┼→ db (999) → pgdata
                                           └→ общие сессии в PostgreSQL
migrate (10001) → Alembic → DML-права → bootstrap admin → завершение 0
recovery profile: db-restore (999) → отдельный restoredata
```

`backend` — внутренняя сеть. `frontend` соединяет только Nginx с опубликованным
портом. У приложений и БД нет host ports. Числа в скобках — UID процессов.
Миграции выполняет отдельная задача с реквизитами владельца БД; приложение
получает только DML-роль `progress_app`. Реквизиты владельца приложению не передаются.

## Быстрый старт на Linux VM

Требуются Linux VM, Docker Engine с Compose v2 (рекомендуется 2.30+), Git, Make,
Python 3.12+ с venv. Рекомендуемый размер VM: 4 vCPU, 3 GiB RAM, 12 GiB свободного диска.
Все команды выполняются из корня клона на VM:

```bash
bash lab3/scripts/setup.sh --dependencies-only
make container-init
make container-policy
make container-check
make container-up
curl -i http://127.0.0.1:8080/api/health
```

`container-init` создаёт `lab3/containers/.env` с тремя случайными паролями,
правами 0600 и HTTP_PORT=8080; существующий файл не заменяется. Приложение
доступно через `http://127.0.0.1:8080`; логин `admin`, пароль в локальном файле.
Для браузера на рабочем компьютере используется SSH tunnel, см. DEFENSE.
Корневой `.env` и рабочая БД предыдущих работ не используются.

`container-check` не принимает macOS как среду полного прогона. Он создаёт
одноразовый Compose project со случайным именем, случайные пароли и свободный
loopback-порт. Проверка не использует демонстрационный `progresslab4`.
После выполнения удаляет только свои контейнеры, volumes и временные теги.
Полный прогон собирает образ дважды, во второй раз без cache, проверяет все
восемь таблиц после пересоздания, обновления и восстановления в новый volume,
SIGTERM, балансировку, общую сессию и доступность при отказе app1.
После восстановления повторно выполняет миграции и читает данные DML-ролью.

Успех записывается в `lab3/reports/containers/passed.json`: Linux platform,
пройденные этапы, длительность, SHA-256 входных файлов и локальных настроек.
Секретов в отчёте нет. `container-up` отказывается выполнять build/up без
такого успеха или после изменения исходников, Dockerfile, Compose, lock,
конфигурации Nginx, скриптов или `.env`. В CI используется та же команда,
а не сокращённая проверка синтаксиса.

## Эксплуатационные команды

| Команда | Результат |
| --- | --- |
| `make container-policy` | Статическая политика и отрицательные проверки; Docker не нужен |
| `make container-check` | Полный обязательный прогон на Linux VM |
| `make container-up` | Проверяет отпечаток успешного прогона, собирает и применяет окружение |
| `make container-down` | Останавливает окружение, volumes сохраняются |
| `make container-backup FILE=lab3/backups/demo.dump` | pg_dump custom, новый файл 0600 |
| `make container-restore FILE=lab3/backups/demo.dump` | pg_restore в новый restoredata и миграции |

Существующий файл резервной копии не заменяется. Существующий recovery volume
не перезаписывается. `container-restore` не переключает рабочее приложение на
восстановленную БД автоматически: целостность проверяется отдельно.
Используются pg_dump/pg_restore из того же закреплённого образа PostgreSQL 16,
поэтому версия клиентских утилит совпадает с сервером. Остановка приложения:
SIGTERM приходит непосредственно Uvicorn (PID 1), его graceful timeout 15 секунд,
Compose ждёт 25 секунд; проверка требует exit=0 и сообщение shutdown complete.

Образы закреплены и версией, и manifest digest. Python lock фиксирует прямые
и транзитивные зависимости с SHA-256; pip запускается с `--require-hashes`.
Сборка не выполняет `apt upgrade` и не разрешает плавающие версии.
Это воспроизводимость состава окружения для выбранной архитектуры; побайтовое
равенство image ID при независимых сборках не заявляется (метаданные времени).
Обновления выполняются отдельным изменением digest/lock с полным повтором проверок.

## Ограничения ресурсов

| Сервис | RAM | CPU | PID | Обоснование |
| --- | --- | --- | --- | --- |
| app1, app2 (каждый) | 256 MiB | 0.5 | 128 | Один Uvicorn worker, небольшие запросы; память ограничивает ошибочный рост |
| migrate | 256 MiB | 0.5 | 128 | Короткая задача Alembic и bootstrap, не работает параллельно с запуском API |
| db | 512 MiB | 1.0 | 128 | Учебная БД; shared_buffers по умолчанию 128 MiB плюс соединения и операции |
| nginx | 64 MiB | 0.25 | 128 | Один worker, 256 connections, малые JSON и статика |
| db-restore | 512 MiB | 1.0 | 128 | Только при recovery; запас на восстановление учебного дампа |

Лимиты заданы service-level `mem_limit`, `cpus`, `pids_limit`, действуют в обычном
Compose без Swarm и проверяются через Docker inspect. Для всех сервисов удалены
capabilities, включены no-new-privileges и read-only rootfs, временные записи
идут в ограниченные tmpfs. Журналы json-file ротируются: 10 MiB × 3 файла
на контейнер, чтобы ограничить расход диска. Нагрузочный SLA и production sizing не заявляются;
при росте данных нужны измерения `docker stats`, времени ответа и OOM-событий.

## Горизонтальное масштабирование

Два отдельных сервиса удобны для защиты: легко остановить один и проверить
заголовок `X-Instance-ID: app1/app2` в любом HTTP-ответе. Nginx использует
round-robin, Docker DNS с повторным разрешением имён и passive failover:
max_fails=1, fail_timeout=5s, не более двух попыток на запрос. Уже отправленные
неидемпотентные запросы не разрешены к безусловному повтору: параметр
`non_idempotent` не включён. После старта app1 он возвращается в балансировку.
Одна успешная healthcheck Compose сама по себе не исключает upstream из Nginx;
исключение выполняют параметры upstream при ошибке реального запроса.

Сессии и CSRF-токены хранятся в PostgreSQL, sticky sessions не нужны. Миграции
выделены в одну задачу, повторный запуск сериализуется advisory lock. Статические
файлы одинаковы в образах; локальных загрузок и фоновых singleton jobs сейчас нет.
Рост ограничивают единая PostgreSQL, синхронные подключения на запрос, CPU password
hashing, общая схема и число соединений. Для произвольного N потребуется менять
список upstream/Compose или вводить service discovery. Nginx, БД и сама VM остаются
едиными точками отказа. Проверяется отказ реплики приложения; отказ VM/БД не покрыт.
Для production нужны TLS, COOKIE_SECURE=true, ротация секретов, отдельный backup
storage, метрики и проверенный сценарий HA PostgreSQL.

Официальные справочники: [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/),
[Compose networks](https://docs.docker.com/reference/compose-file/networks/),
[Nginx upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html),
[Nginx retries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream).
