# Проверки исходников и ограничения проверки

Тесты выполняются на отдельной временной PostgreSQL-БД. Задайте TEST_DATABASE_URL привилегированного владельца выделенной БД с именем, заканчивающимся `_lab2_test`. Fixture **удаляет public со всеми объектами внутри этой тестовой БД**. Не указывайте рабочую БД. Без TEST_DATABASE_URL интеграционные тесты пропускаются; такой запуск не подтверждает перенос СУБД.

```bash
python -m pip install -r requirements-dev.txt
read -r -s -p 'DSN отдельной тестовой БД: ' TEST_DATABASE_URL
export TEST_DATABASE_URL
python -m pytest -q
python -m ruff check app tests scripts lab2/scripts run.py
python -m ruff format --check app tests scripts lab2/scripts run.py
node --check app/static/app.js
for script in lab2/scripts/*.sh; do bash -n "$script"; done
git diff --check
python scripts/check_repository.py
```

Тесты создают непривилегированную роль для API и проверяют авторизацию, CSRF, ограничения целостности, пересдачи, отчёты, параллельные запросы, отказ/восстановление подключения, запрет DDL и повторяемость создания администратора и демоданных. Тестовые пароли публичны только для одноразовой БД тестов и никогда не используются на серверах лабораторной.

GitHub Actions поднимает временный PostgreSQL 16 и запускает проверки Python 3.12 и 3.14. Service container в CI не относится к развертыванию лабораторной: приложение на ВМ устанавливается без контейнеров.

Локальная проверка исходников не проверяет netplan, systemd, SSH, iptables и загрузку двух Linux-ВМ. Эти проверки проводятся по DEFENSE.md на стенде, результаты записываются в RESULTS.md.
