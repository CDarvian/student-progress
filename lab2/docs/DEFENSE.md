# Проверка лабораторной работы 2 на защите

Все команды ниже предполагают адреса из основной инструкции. При изменении подсети замените их. APP и DB открывайте в отдельных терминалах. Перед началом убедитесь, что создана хотя бы одна учебная группа; после перезагрузки она должна сохраниться.

## Перезагрузка обеих машин

На APP и на DB выполните `sudo reboot`. SSH отключится — это ожидаемо. Дождитесь загрузки, подключитесь снова по ключам. Порядок включения машин не должен требовать ручного старта приложения.

```bash
# APP
systemctl is-enabled vedomost
systemctl is-active vedomost
systemctl is-enabled netfilter-persistent
curl --noproxy '*' -i --max-time 5 http://192.168.56.10:8000/api/health
sudo ss -lntp
# DB
systemctl is-enabled postgresql@16-main
systemctl is-active postgresql@16-main
sudo iptables -S
sudo ip6tables -S
```

Ожидаются enabled/active и HTTP 200. С компьютера откройте сайт и проверьте сохранённую группу. Повторите отрицательную проверку 5432 с компьютера: правила должны сохраниться после reboot.

## Остановка БД и диагностика

На DB останавливайте **кластер**, а не только служебный umbrella-unit:

```bash
sudo systemctl stop postgresql@16-main
pg_lsclusters
sudo ss -lntp | grep ':5432' || true
```

На APP:

```bash
systemctl is-active vedomost
curl --noproxy '*' -i --max-time 8 http://192.168.56.10:8000/api/health
sudo journalctl -u vedomost -n 30 --no-pager
```

Ожидаются active и HTTP 503 с `database: error`; журнал содержит `Database health check failed`. Приложение не заменяет сбой БД успешным ответом. Запросы учебных данных при отказе тоже не смогут работать; интерфейс сообщает об ошибке.

На DB восстановите базу:

```bash
sudo systemctl start postgresql@16-main
pg_lsclusters
```

Повторите curl на APP: ожидается HTTP 200 **без рестарта приложения**.

## Процесс порт и журналы

На APP:

```bash
systemctl show vedomost -p MainPID -p User
ps -eo user,pid,ppid,args | grep '[u]vicorn'
sudo ss -lntp | grep ':8000'
sudo journalctl -u vedomost -b -n 40 --no-pager
```

Объяснение: systemctl показывает управляемую службу; ps — Linux-процесс и пользователя; ss — привязанный TCP-порт и PID; journalctl — журнал текущей загрузки. Пользователь процесса `vedomost`, не root. На DB аналогично: `pg_lsclusters`, `sudo ss -lntp | grep ':5432'`, `sudo journalctl -u postgresql@16-main -n 30`; сообщения самого PostgreSQL также находятся в `/var/log/postgresql/postgresql-16-main.log`.

## Аварийное завершение и автоматический рестарт

На APP:

```bash
systemctl show vedomost -p MainPID -p NRestarts
sudo systemctl kill --signal=SIGKILL --kill-whom=main vedomost
sleep 7
systemctl show vedomost -p MainPID -p NRestarts
systemctl is-active vedomost
curl --noproxy '*' -fsS http://192.168.56.10:8000/api/health
sudo journalctl -u vedomost -n 25 --no-pager
```

Ожидаются новый PID, увеличение NRestarts, active и HTTP 200. SIGKILL здесь используется специально для демонстрации сбоя. После `sudo systemctl stop vedomost` рестарта не происходит; после проверки восстановите `sudo systemctl start vedomost`.

## Изменение параметра службы и восстановление

Изменим `RestartSec` с 5 до 10 секунд, не затрагивая пароль и сетевой доступ. На APP:

```bash
sudo mkdir -p /etc/systemd/system/vedomost.service.d
printf '[Service]\nRestartSec=10s\n' | sudo tee /etc/systemd/system/vedomost.service.d/90-defense.conf
sudo systemctl daemon-reload
sudo systemctl restart vedomost
systemctl show vedomost -p RestartUSec
sudo systemctl cat vedomost
```

Ожидается `RestartUSec=10s`. Затем удалите **только созданный для проверки** override:

```bash
sudo rm /etc/systemd/system/vedomost.service.d/90-defense.conf
sudo systemctl daemon-reload
sudo systemctl restart vedomost
systemctl show vedomost -p RestartUSec
curl --noproxy '*' -fsS http://192.168.56.10:8000/api/health
```

Ожидается `RestartUSec=5s` и HTTP 200. `daemon-reload` перечитывает определения systemd, а restart применяет их к новому процессу. Не используйте `systemctl revert`: он мог бы удалить другие настройки.

## Недоступность БД с постороннего узла

Сначала на APP выполните `nc -vz -w 3 192.168.56.20 5432`: соединение успешно. Затем на компьютере клиента или на третьей ВМ с `.30` выполните ту же команду: соединение неуспешно, обычно timeout. В macOS для ограничения тайм-аута подключения при необходимости используйте `nc -vz -G 3 192.168.56.20 5432`.

На DB покажите:

```bash
sudo iptables -L INPUT -n -v --line-numbers
sudo -u postgres psql -d vedomost -c 'SELECT * FROM pg_hba_file_rules;'
```

В iptables разрешён источник `.10/32` на 5432; остальные источники попадают под политику DROP. В pg_hba дополнительно проверяются IP, имя БД, роль и SCRAM. SSH на DB от клиента при этом разрешён.

## Финальное восстановление

DB запущена, APP active, health 200, временный `90-defense.conf` удалён, RestartSec снова 5 секунд, firewall сохранён. Заполните RESULTS.md реальными наблюдениями и приложите подтверждения без секретов.
