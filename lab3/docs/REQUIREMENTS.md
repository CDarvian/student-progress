# Соответствие заданию

| № | Реализация / подтверждение |
| --- | --- |
| 1 | `make setup`, единый `scripts/setup.sh` |
| 2 | `lab3/requirements.txt`, корневые requirements с точными версиями |
| 3 | Makefile: setup/run/check/test/migrate/backup/restore |
| 4 | `tests/`, `lab3/tests/test_unit.py`, `test_lifecycle.py`; матрица ниже |
| 5 | Недопустимые типы, границы, права, попытки и даты; четыре мутации |
| 6 | `.env.test`, явный Settings, суффикс БД, UUID-БД и очистка |
| 7 | Ruff, Bandit, JUnit XML, XML/HTML branch coverage |
| 8 | Alembic 001 → 002 → 003 |
| 9 | clean/repeat, populated baseline и схема Lab 2 без alembic_version |
| 10 | Архивирование дисциплины в API и UI, миграция 003 |
| 11 | `make backup`, `make restore`, pg_dump/pg_restore |
| 12 | Удаление grades, изменение students, лишняя строка groups; восстановление и сравнение |
| 13 | `make verify`, тот же запуск в CI |
| 14 | QUALITY_POLICY.md и программная проверка политики |
| 15 | Архивирование — отдельный функциональный коммит после baseline; полный verify до коммита |

## Функциональное покрытие ТЗ

Знаменатель — семь функций Ф-01–Ф-07 раздела 4.2 `docs/TECHNICAL_SPEC.md`.
Автоматизированные сценарии есть для шести серверных функций (6/7 ≈ 85,7%, требование
≥40% выполнено). Ф-06 (обзор и текстовый поиск в UI) проверяется вручную и в числитель
не входит. Это наличие тестов требований, не полный перебор входов. Покрытие кода
измеряется отдельно с учётом ветвлений; порог — 80%.

| Функция | Автоматические сценарии |
| --- | --- |
| Ф-01: вход/сессия/выход | test_health_and_authentication, test_cookie_csrf_logout_and_password_storage, test_session_expiry |
| Ф-02: пользователи | успешный POST /api/users с кодом 201 в фикстуре records при запуске test_teacher_permissions; отказ преподавателю в создании пользователя |
| Ф-03: CRUD и связи | test_crud_integrity_and_validation, test_enrollment_group_and_transfer_rules |
| Ф-04: оценки и права | test_teacher_permissions, test_retake_sequence_and_history |
| Ф-05: поля и история | test_future_date_and_max_attempt, test_retake_sequence_and_history, unit-границы |
| Ф-06: обзор и поиск UI | Ручной сценарий DEFENSE.md, не включён в автоматическое покрытие функций |
| Ф-07: ведомость | test_latest_attempt_and_ungraded_enrollment, test_report_filters |

П-01–П-06 проверяются уникальностью/FK/CHECK, доступом преподавателей, запретом перевода,
последовательностью попыток, датами и test_parallel_duplicate_attempt.

Новая функция Ф-08: администратор архивирует/разархивирует дисциплину; чтение и ведомость
сохраняются, любые записи оценок и новые зачисления в архив запрещены. UI показывает статус.
Обновление ранее заполненной схемы устанавливает archived=false всем дисциплинам.
