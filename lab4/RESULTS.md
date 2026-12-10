# Фактические результаты лабораторной №4

Дата: 11.12.2026, Europe/Moscow. Материалы находятся в `lab4`.
Предыдущая лабораторная в `lab3` сохранена; переиспользованы её миграции Alembic.

## Полный прогон на Linux VM

Проверенный feature-head: `472c6dc240c74bcd0392c08167e3cb2529307423`.
[Containers: success](https://github.com/CDarvian/student-progress/actions/runs/48672758642).
[Повторный прогон того же head: success](https://github.com/CDarvian/student-progress/actions/runs/48672748100).

В `lab4-container-evidence` сохранены `vm.txt` и `passed.json`:

- Ubuntu 24.04 x86_64, Linux 7.0.0-1018-aws, `systemd-detect-virt --vm` → `amazon`.
- Docker Engine 28.0.4, Compose v2.38.2, Python runner 3.12.
- Полный gate в зафиксированном прогоне: 91,0 секунды.
- После gate отдельный шаг `make container-up` успешно применил проверенное
  окружение; запрос через опубликованный Nginx вернул HTTP 200, database=ok.
- Сборка и запуск выполнялись на Linux VM; macOS не выдаётся за Linux-проверку.

Успешные этапы полного gate:

1. Сборка закреплённого образа, healthy db/app1/app2/nginx, миграции и bootstrap.
2. UID пользователя и PID 1 не равен 0; лимиты RAM/CPU/PID и ротация логов применены;
   порты приложений и БД не опубликованы.
3. Runtime-пароли отсутствуют в metadata/history образа, файлы `.env*` отсутствуют
   в файловой системе приложения.
4. Запросы возвращают оба `X-Instance-ID`; одна сессия читается через обе реплики.
5. Созданы непустые users/sessions/groups/students/subjects/enrollments/grades;
   снимки всех восьми таблиц, включая alembic_version, совпали после force-recreate.
6. Выполнены новая сборка без cache и обновление на отдельный тег v2;
   снимки всех таблиц сохранились, приложение реально использует новый тег.
7. app1 остановлен SIGTERM: exit=0, OOM=false, shutdown complete;
   12 последовательных health-запросов и существующая сессия обслужены app2.
8. pg_dump custom восстановлен pg_restore в другой новый volume;
   снимки всех таблиц совпали. Повторные миграции и чтение восстановленных
   данных DML-ролью прошли.
9. app1 снова запущен и автоматически вернулся в upstream; оба ID видны снова.

Одноразовый Compose project, оба тестовых volume и временные теги удалены gate.
Пароли и содержимое дампов не публикуются в отчётах или Git.

## Общие проверки проекта

[Checks Python 3.12/3.14: success](https://github.com/CDarvian/student-progress/actions/runs/48672758513).
Локально `make verify` после переноса: **79 passed**, без skip/xfail,
branch coverage **96,69%** при обязательном пороге 80%; Ruff, Bandit,
проверка репозитория и JavaScript прошли. Четыре контрольные мутации — **4/4 KILLED**.
`make container-policy` — **7 тестов**, включая множество отрицательных конфигураций.
Дополнительно Bandit проверил `lab4/runtime.py` и `lab4/policy.py`: замечаний нет.

Локальная среда регрессии: macOS arm64, Python 3.14.0, отдельный временный PostgreSQL
16.16 на 127.0.0.1:55434, БД progress_lab3_test. Рабочая БД и корневой `.env`
не использовались. Контейнерные сценарии проверялись отдельно на Linux VM.

Дополнительно по GIT_PROCESS проверен интерфейс в браузере на отдельной локальной
progress_lab4_demo: вход администратора открыл рабочее пространство, а
`/api/health` отобразил status=ok, database=ok, version=0.3.0. Это локальная
проверка интерфейса; она не подменяет контейнерный прогон на Linux VM.

## Контролируемое изменение окружения

Baseline `8618d24` прошёл полный gate:
[успешный baseline](https://github.com/CDarvian/student-progress/actions/runs/48671108927).
Только после этого в `e16025d` добавлена ротация json-file журналов: 10 MiB × 3
на контейнер. После изменения повторены полный gate и защищённый запуск;
итоговые успешные прогоны указаны выше. Отрицательные тесты подтверждают,
что `container-up` при отсутствующем или устаревшем отчёте не вызывает Docker.
Изменение исходников во время проверки также запрещает выдачу разрешения.

Прогоны выявили и помогли исправить три проблемы проверяющего сценария:
изменение динамического host port при пересоздании, время обновления DNS Nginx
после смены IP контейнеров и время возврата passive upstream после старта реплики.
Теперь адрес повторно запрашивается через inspect, а завершение обновления и
возврат узла проверяются с ограниченным ожиданием. Проверки запросов во время
отказа app1 выполняются строго, без скрытых повторов со стороны клиента gate.

## Соответствие заданию

| Требование | Реализация и подтверждение |
| --- | --- |
| 1–2. Dockerfile, ignore, воспроизводимость | Версии + digest, полный Python lock с SHA-256, require-hashes, две сборки |
| 3–5. Не root, env, остановка | USER/Compose user, env вне образа, UID PID 1, SIGTERM exit=0 |
| 6–8. Compose, сеть, volume, health, порты | compose.yaml, backend internal, pgdata, depends_on, опубликован только Nginx |
| 9. Данные после пересоздания/обновления | Равенство снимков всех восьми таблиц после каждого этапа |
| 10. Миграции, backup/restore | Отдельный migrate, pg_dump/pg_restore, новый restoredata, повторный upgrade |
| 11. Ресурсы | Service-level RAM/CPU/PID, реальные inspect-проверки; обоснование в README |
| 12–13. Автоматическая приёмка и запреты | make container-check, policy.py, отрицательные тесты, POLICY.md |
| 14. Изменение после успешной проверки | Baseline → ротация → полный gate → container-up; отпечаток входных файлов |
| Дополнительное задание | Nginx, две реплики, round-robin, X-Instance-ID, отказ/возврат, passive failover |
| Ограничения масштабирования | README: общая БД, соединения, hashing, фиксированный upstream, Nginx/VM |
| Защита | DEFENSE.md: подготовка VM, все команды и ожидаемые результаты |

## Git-процесс

[Issue №19](https://github.com/CDarvian/student-progress/issues/19).
[Feature-PR №20 → develop](https://github.com/CDarvian/student-progress/pull/20)
принят после зелёных Checks и Containers, merge `e76a4ef8751218d8f6b418a321d82a74adf2b017`.
Несколько осмысленных коммитов сохранены, squash и переписывание истории не использовались.
Изменения пути `lab3/containers` → `lab4` выполнены по уточнению задания до приёмки PR.

[Release-PR №21 → main](https://github.com/CDarvian/student-progress/pull/21)
подготовлен из `release/0.4.0`, созданной от принятого develop.
Версия сдачи — `v0.4.0`: аннотированный тег ставится только на проверенный main
после приёмки release-PR и успешного CI; затем выполняется обратный PR main → develop.
Итоговый статус выпуска и CI конкретных commit SHA виден в связанном PR и тегах репозитория.
Самопроверка автора не является независимым review; окончательная приёмка — на защите.
