# Соответствие заданию лабораторной работы 2

| № | Требование | Реализация и подтверждение |
| --- | --- | --- |
| 1 | Две Linux-машины без GUI | Ubuntu Server 24.04 APP и DB; консоль и multi-user.target, раздел 3 инструкции |
| 2 | Сеть, постоянные IP и SSH-ключи | Частная /24, netplan, 03-network.sh, 01-admin.sh; вход новым терминалом после reboot |
| 3 | Root SSH запрещён, отдельные пользователи | 02-ssh.sh; labadmin для sudo, vedomost без login для APP; postgres для DB |
| 4 | Права каталогов и файлов | Код root без записи для сервиса; /etc/vedomost 750 и app.env 640 |
| 5 | Среда выполнения и СУБД | Python venv, FastAPI/Uvicorn/Psycopg, PostgreSQL 16; 04-db.sh и 05-app.sh |
| 6 | БД и пользователь с минимальными правами | vedomost/vedomost_app; CONNECT, USAGE, DML; владельцем объектов остаётся postgres; 08-check-db-rights.py |
| 7 | Без контейнеров | Python-процесс и штатный PostgreSQL на двух ВМ; Docker нужен только как служебная среда GitHub Actions, на ВМ не устанавливается |
| 8 | systemd start/stop/restart/autostart | deploy/vedomost.service, enable и команды systemctl |
| 9 | Перезапуск после сбоя | Restart=on-failure, RestartSec=5s, проверка SIGKILL |
| 10 | Firewall через iptables | 06-firewall.sh; APP 8000 клиенту, DB 5432 только APP; IPv6 фильтруется, правила сохраняются |
| 11 | Настройки отдельно от кода | /etc/vedomost/app.env, EnvironmentFile; lab.conf — только параметры скриптов |
| 12 | Повторяемые команды | Нумерованные сценарии lab2/scripts и последовательность в README |
| 13 | Не root, лишних портов нет, паролей нет в Git | User=vedomost, ss/iptables, .gitignore; случайные пароли создаются на ВМ |

Скрипты рассчитаны на выделенные новые ВМ. Это повторяемый сценарий установки, а не универсальный инструмент управления чужими конфигурациями. Полное соответствие подтверждается после фактической настройки машин и выполнения DEFENSE.md.
