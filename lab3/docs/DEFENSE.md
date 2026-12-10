# Подробная инструкция по демонстрации ЛР №3

Все команды выполняются **из корня репозитория**. Рассчитывайте на 15–20 минут защиты.
Приложение и данные используйте учебные. Для проверок нужна отдельная одноразовая БД;
рабочая БД второй лабораторной не участвует в разрушительных демонстрациях.

## 1. Подготовить окружение до защиты

Установите Python 3.12+, PostgreSQL 16 с клиентскими утилитами, Node.js 22+, Git и make.
Проверьте:

```bash
python3 --version
psql --version
pg_dump --version
pg_restore --version
node --version
git --version
make --version
```

На macOS при отсутствии psql в PATH:

```bash
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
```

На Linux с установленным PostgreSQL 16 создайте тестовую БД:

```bash
sudo -u postgres createdb progress_lab3_test
sudo -u postgres psql -d postgres
```

В psql задайте тестовому владельцу пароль через `\password postgres`, затем `\q`.
Это отдельный тестовый сервер: тестам нужны права создания БД и ролей. Роль веб-приложения
таких прав не получает. В CI тот же стенд создаётся автоматически.

```bash
bash lab3/scripts/setup.sh --dependencies-only
cp lab3/.env.example lab3/.env.test
```

В `lab3/.env.test` задайте TEST_DATABASE_URL тестового владельца, например
`postgresql://postgres:YOUR_TEST_PASSWORD@127.0.0.1/progress_lab3_test`.
Не копируйте туда DATABASE_URL рабочей базы. Суффикс имени БД должен быть `_lab3_test`.
На macOS используйте роль локального владельца кластера и его адрес/порт.

Для приложения настройте корневой `.env` по lab3/README.md и запустите `make setup`.
Установка не перезаписывает существующий `.env`. Для миграций задайте MIGRATION_DATABASE_URL
владельца схемы; DATABASE_URL оставьте непривилегированной роли приложения.
Первоначальные права и БД создаются по инструкции Lab 2. На чистом стенде можно сначала
выполнить scripts/init_db.sh; Alembic принимает его исходную схему без удаления данных.

## 2. Показать структуру и единый сценарий (1–2 минуты)

```bash
git status --short --branch
ls lab3
cat Makefile
cat lab3/requirements.txt
cat lab3/requirements.lock
```

Объясните: `app/` — единственное приложение; `lab3/` содержит инструменты и документацию.
Версии библиотек, включая Alembic, pytest-cov, Bandit и транзитивные зависимости,
зафиксированы в lock-файле. `make setup` — повторяемая установка и миграция.
Отдельные DATABASE_URL и TEST_DATABASE_URL защищают рабочие данные от тестовой очистки.

## 3. Запустить обязательный набор (1–2 минуты)

```bash
make verify
```

Ожидается нулевой код возврата, все тесты passed, покрытие не ниже 80%, четыре KILLED.
Покажите файлы:

```bash
ls lab3/reports
cat lab3/reports/mutations.json
```

Откройте `lab3/reports/htmlcov/index.html` браузером; покажите покрытие services.py.
JUnit XML содержит статусы тестов; coverage.xml предназначен для CI, HTML — для человека;
bandit.json — результаты SAST. Отчёты CI находятся в artifacts запуска Checks.
Сводные фактические показатели приведены в RESULTS.md.

### Что делает каждый шаг make verify

| Шаг | Что объяснить преподавателю |
| --- | --- |
| `make lint` | Ruff находит ошибки/неиспользуемые импорты, проверяет стиль; format --check не переписывает код |
| `make sast` | Bandit ищет статические признаки небезопасного кода до запуска; конкретные subprocess-исключения объяснены в QUALITY_POLICY.md |
| `make check` | node --check и bash -n проверяют синтаксис, git diff --check — whitespace; check_repository — запрещённые локальные файлы и конфликты; policy — запрет ослабления тестов |
| `make test` | Unit без БД, реальные HTTP/БД-тесты, миграции и восстановление; JUnit и branch coverage; skip/xfail дают ошибку |
| `make mutation` | Меняет четыре условия в временной копии; зелёная baseline обязательна, мутированная версия должна провалить assertions |

Полный контур останавливается на первой ошибке. Нельзя показать только зелёный unit-набор
и объявить всё изменение проверенным. Корневая `.github/workflows/ci.yml` вызывает make verify.

## 4. Показать обнаружение изменения условия (2 минуты)

Сначала покажите `make mutation`: оригинальные файлы он не меняет.
Для живой демонстрации преподаватель может поменять **один** оператор в app/services.py:

```python
if previous["value"] != 2:
```

Заменить `!=` на `==`, затем:

```bash
make verify
```

Ожидается провал тестов: пересдача после положительной оценки оказывается разрешённой,
а после двойки запрещённой. Есть отдельные случаи 3/4/5 и успешная пересдача после 2.
Верните оператор редактором (не применяйте общий git reset/checkout к чужим изменениям)
и снова запустите **make verify**. Можно проверить и границу `>` → `>=` у даты:
тогда тест разрешённой сегодняшней даты обязан упасть.

## 5. Показать чистую БД и последовательное обновление (3 минуты)

Автоматические тесты дают воспроизводимый протокол. Runner загружает lab3/.env.test:

```bash
make test
```

В JUnit/терминале найдите:

- `test_clean_database_and_repeat_upgrade`: пустая БД → 001 → 002 → 003; повторный upgrade.
- `test_upgrade_populated_baseline`: в 001 создаются преподаватель, группа, студент,
  дисциплина, запись и двойка; переход через 002 к 003 сохраняет их и даёт archived=false.
- `test_upgrade_existing_lab2_schema`: принимает существующую схему Lab 2 без alembic_version.

Для ручной SQL-демонстрации создайте **новую БД** `progress_lab3_demo` тем же владельцем.
Не используйте одноимённую существующую БД с нужными данными. В отдельном терминале
экспортируйте её DSN без изменения `.env` (в примере локальная аутентификация владельца):

```bash
createdb progress_lab3_demo
export DATABASE_URL=postgresql:///progress_lab3_demo
export MIGRATION_DATABASE_URL="$DATABASE_URL"
.venv/bin/python -c 'import os; from lab3.scripts.migrate import upgrade; upgrade(os.environ["DATABASE_URL"], "001")'
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -c "INSERT INTO groups(name) VALUES ('Before migration')"
psql "$DATABASE_URL" -X -c 'TABLE alembic_version'
.venv/bin/python -c 'import os; from lab3.scripts.migrate import upgrade; upgrade(os.environ["DATABASE_URL"], "002")'
psql "$DATABASE_URL" -X -c 'TABLE alembic_version'
.venv/bin/python -m lab3.scripts.migrate
psql "$DATABASE_URL" -X -c 'TABLE alembic_version' -c 'TABLE groups' -c '\d subjects'
```

Ожидается: ревизии 001, 002, 003; группа Before migration сохранилась;
subjects содержит archived с NOT NULL и DEFAULT false. Это реальная PostgreSQL, не mock.
Для TCP-аутентификации задайте свой host/port/user в DSN и createdb; пароль не вставляйте
в демонстрационный отчёт. Следующий раздел продолжайте в этом же терминале.

## 6. Создать копию, намеренно повредить и восстановить (3 минуты)

Приложение, подключённое к демонстрационной БД, должно быть остановлено.
Убедитесь командой ниже, что адресуетесь к **progress_lab3_demo**:

```bash
psql "$DATABASE_URL" -X -c 'SELECT current_database(),current_user'
mkdir -p lab3/backups
make backup FILE=lab3/backups/defense.dump
pg_restore --list lab3/backups/defense.dump
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -c "UPDATE groups SET name='DAMAGED'"
psql "$DATABASE_URL" -X -c 'TABLE groups'
make restore FILE=lab3/backups/defense.dump
psql "$DATABASE_URL" -X -c 'TABLE groups' -c 'TABLE alembic_version'
```

Ожидается: DAMAGED после UPDATE и снова Before migration после restore, ревизия 003.
Для повторного показа выберите **новое имя дампа** — существующий файл не перезаписывается.
Автоматический `test_backup_damage_restore_and_identity` дополнительно удаляет оценки,
меняет имя студента, вставляет лишнюю группу и сравнивает все строки восьми таблиц,
проверяет identity и ограничения БД. `test_invalid_archive_leaves_database_unchanged`
подтверждает, что нечитаемый архив не изменяет данные.
Дамп содержит персональные данные и хеши паролей: он остаётся локально с правами 0600.
После показа закройте отдельный терминал с демонстрационными переменными.

## 7. Показать новую функцию в браузере (3 минуты)

В обычном терминале приложения:

```bash
make migrate
make run
```

Откройте http://127.0.0.1:8000 (или свой HOST/PORT), войдите администратором.

1. Создайте преподавателя, группу, студента, дисциплину, запись и оценку 2.
2. В «Дисциплины» нажмите «Изменить», выберите статус «Архивная», сохраните.
3. Убедитесь, что в таблице появился архивный статус, а ведомость и оценка доступны.
4. Попробуйте изменить/удалить оценку и создать новую — сервер отклонит запрос с 409.
   Попытка добавить новую запись на архивную дисциплину также отклоняется.
5. Преподаватель не может изменить архивный статус дисциплины (403).
6. Администратор возвращает статус «Активная»; допустимое изменение оценки снова проходит.
7. Дополнительно: в «Студенты» проверьте поиск по имени и зачётке, в обзоре — счётчики.

Реализация: app/schemas.py → app/services.py → API/UI; схема — миграция 003.
Сервер проверяет правила независимо от кнопок. test_subject_archive проверяет эти действия
через HTTP, в том числе сохранение статуса при PUT от старого клиента без поля archived.

## 8. Показать GitFlow и запреты (1–2 минуты)

```bash
git log --oneline --graph --decorate -18
git tag -n
git status --short
cat lab3/docs/QUALITY_POLICY.md
```

Откройте Issue №15, feature-PR в develop, вкладки Files changed и Checks, release-PR в main,
обратный PR main → develop и аннотированный тег v0.3.0, если выпуск уже принят.
Ссылки и фактический статус берите из RESULTS.md/репозитория; не объявляйте черновик принятым.
Функциональный коммит архивирования должен следовать за коммитом базового контура;
его результат make verify описан в RESULTS.md. Самопроверка выполнена автором,
независимое review не заявляется. Окончательную оценку даёт преподаватель.

## Если демонстрация не запускается

- `TEST_DATABASE_URL is required`: заполните lab3/.env.test; рабочий .env не заменяет его.
- Ошибка суффикса: создайте отдельную БД *_lab3_test; не обходите защиту.
- Connection refused: проверьте сервер, host/port и pg_isready.
- Permission denied на CREATE ROLE/DATABASE: тестовый владелец не имеет нужных прав.
- Нет pg_dump/pg_restore: добавьте клиентские утилиты в PATH; версия клиента должна совпадать с основной версией сервера (16).
- FileExistsError на backup: задайте новое имя FILE.
- Нет archived: выполните make migrate владельцем схемы до запуска нового приложения.
- Красный тест после правки: исправьте код и повторите полный make verify; порог не снижать.
