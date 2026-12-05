# Подтверждения выполнения ЛР №1

Дата подготовки: 06.12.2026 (Москва). Репозиторий:
[CDarvian/student-progress](https://github.com/CDarvian/student-progress), приватный.
Для просмотра преподавателю потребуется доступ, предоставляемый владельцем репозитория.

## Путь отдельной функции: ведомость

| Этап | Подтверждение |
| --- | --- |
| Задача с критериями | [Issue #3](https://github.com/CDarvian/student-progress/issues/3) |
| Ветка от develop | feature/progress-report |
| API и тесты | [89c5acf](https://github.com/CDarvian/student-progress/commit/89c5acf) |
| Интерфейс и фильтры | [a6977b7](https://github.com/CDarvian/student-progress/commit/a6977b7) |
| Документация | [9261b1c](https://github.com/CDarvian/student-progress/commit/9261b1c) |
| Исправление мобильной сетки | [6b42855](https://github.com/CDarvian/student-progress/commit/6b42855) |
| Просмотр изменений и CI | [PR #4, описание и комментарий самопроверки](https://github.com/CDarvian/student-progress/pull/4) |
| Слияние в develop | [d86fc58](https://github.com/CDarvian/student-progress/commit/d86fc58) |
| Подготовка выпуска | [PR #7: release/0.1.0 → main](https://github.com/CDarvian/student-progress/pull/7) |
| Сдаваемая версия | [v0.1.0](https://github.com/CDarvian/student-progress/tree/v0.1.0) на main |

Базовая система оформлена в [Issue #1](https://github.com/CDarvian/student-progress/issues/1)
и [PR #2](https://github.com/CDarvian/student-progress/pull/2).
Правила приёмки — [GIT_PROCESS.md](GIT_PROCESS.md). Самопроверка автора выполнена;
независимое одобрение другим разработчиком не заявляется. Окончательная приёмка — на защите.

## Реальный конфликт слияния

[PR #5](https://github.com/CDarvian/student-progress/pull/5) и
[PR #6](https://github.com/CDarvian/student-progress/pull/6) меняют одну строку правил
самопроверки в GIT_PROCESS.md. После принятия #5 команда `git merge origin/develop`
в feature/review-policy вернула content conflict и exit code 1.

Протокол: [CONFLICT_TRANSCRIPT.txt](CONFLICT_TRANSCRIPT.txt).
Разрешение: [merge-коммит 34cd023](https://github.com/CDarvian/student-progress/commit/34cd023).
Он сохраняет требования запуска pytest и чтения diff. Родители: 6688a2b и 6be41fd.

```sh
git show --no-patch --format=fuller 34cd023
git show --remerge-diff 34cd023 -- docs/GIT_PROCESS.md
git log --oneline --graph --all --decorate
```

Команда с --remerge-diff требует Git 2.35+; в более старой версии показать родителей
через `git show 34cd023^1:docs/GIT_PROCESS.md` и `git show 34cd023^2:docs/GIT_PROCESS.md`.

## Проверки приложения

Набор из 17 автоматических тестов проверяет: сессии и CSRF, роли, CRUD, внешние ключи, дубли,
группы при записи, последовательность и даты пересдач, предел попыток, сохранение данных,
параллельные чтения, конкурирующую запись, расчёт ведомости, фильтры, отказ БД и повторный
запуск загрузки демоданных. Команды и результаты доступны в GitHub Actions соответствующих PR.

В браузере проверены вход администратора, обзор, открытие журнала, сохранение группы,
отказ третьей пересдачи после положительной оценки, ведомость с последней оценкой 4.00,
строки без оценок, фильтр семестра и мобильный экран 390 px. Таблицы прокручиваются
внутри панелей; ширина документа на мобильном экране равна ширине viewport.

Word-версия ТЗ отрисована; просмотрены все 7 страниц. Не заполнены только предусмотренные
поля учебной группы и согласования. Согласование темы и защита преподавателем ещё не проведены.

## Секреты и локальные файлы

```sh
git check-ignore -v .env data/progress.sqlite3 .venv/
git ls-files .env data/ .venv/
python scripts/check_repository.py
```

Список отслеживаемых локальных файлов должен быть пустым.
Проверка репозитория контролирует пути и маркеры конфликтов; просмотр diff необходим
для проверки содержимого. Пароль администратора хранится только в локальном .env,
рабочая БД не включается в репозиторий.

## Проверка выпуска

```sh
git fetch origin --tags
git rev-parse v0.1.0^{} origin/main
git merge-base --is-ancestor v0.1.0 origin/develop
git status --short
```

Хеши тега и origin/main первой сдаваемой версии должны совпадать; develop должен
включать выпуск. Актуальное состояние PR и CI подтверждается в GitHub, а не текстом отчёта.
Во время будущей защиты новое изменение выполняется по DEFENSE.md без переноса v0.1.0.
