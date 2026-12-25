# ЛР7. Настройка двух окружений

Подготовьте две выделенные ВМ Ubuntu Server 24.04 для test и staging. Для каждой нужен начальный SSH-вход по ключу в учётную запись labadmin с sudo без запроса пароля для автоматизации. Если пользователь у вас называется иначе, измените ansible_user. Адреса в inventory.yml придуманы для примера. На одном сервере не совмещайте оба окружения.

В inventory.yml общие параметры находятся в all.vars, порты в группах, имя и адрес машины в hosts. Пароли в Git не хранятся. Для каждого GitHub Environment задайте собственные DEPLOY_HOST, SSH_KNOWN_HOSTS, INFRA_KEY и INFRA_VARS_JSON. В JSON передайте значения admin_password, db_password, app_db_password, grafana_password и deploy_public_key. Для закрытого GHCR добавьте registry_user и registry_token с правом чтения пакета. Используйте четыре разных случайных пароля из букв, цифр, дефиса и подчёркивания длиной от 16 символов. Сохраните их для повторных запусков. Смена пароля существующей базы требует изменения роли PostgreSQL.

Запустите workflow «Настройка Linux» из main. Выберите окружение и SHA образа из GHCR. Playbook установит Docker, настроит firewall и ключ выпуска, запишет конфигурацию с правами 0600, запустит приложение и мониторинг. Пользователь release может вызвать только скрипт выпуска. Служебные порты привязаны к localhost. Для применения на существующей ВМ учитывайте, что playbook управляет firewall и настройками доступа к GHCR пользователя root.

Для ручной проверки на машине с Ansible установите коллекции и запустите playbook. Локальный файл vars.private.yml создайте с правами 0600 или зашифруйте через ansible-vault. Для зашифрованного файла добавьте --ask-vault-pass.

    ansible-galaxy collection install -r lab7/collections.yml
    ansible-playbook -i lab7/inventory.yml lab7/site.yml --limit test -e @lab7/vars.private.yml -e initial_revision=ПОЛНЫЙ_SHA

Повторите команду с теми же параметрами и сравните PLAY RECAP. На тестовой ВМ измените права файла /opt/vedomost-release/.env с 0600 на 0400. При следующем применении Ansible вернёт 0600. Проверьте права через stat и покажите ответ /api/version. Для демонстрации сохраните вывод первого, повторного и исправляющего запусков без секретов.
