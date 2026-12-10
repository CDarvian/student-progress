# Реляционная модель данных

```mermaid
erDiagram
  USERS ||--o{ SESSIONS : authenticates
  USERS ||--o{ SUBJECTS : teaches
  USERS ||--o{ GRADES : records
  GROUPS ||--o{ STUDENTS : contains
  GROUPS ||--o{ SUBJECTS : studies
  STUDENTS ||--o{ ENROLLMENTS : enrolls
  SUBJECTS ||--o{ ENROLLMENTS : includes
  ENROLLMENTS ||--o{ GRADES : receives
```

| Таблица | Основные поля | Ограничения |
| --- | --- | --- |
| users | id, login, full_name, password_hash, role | UNIQUE(login), role admin/teacher |
| sessions | token_hash, user_id, expires_at, csrf_token | PK(token_hash), FK user_id, ON DELETE CASCADE |
| groups | id, name | UNIQUE(name) |
| students | id, full_name, record_book, group_id | FK group_id, UNIQUE(record_book) |
| subjects | id, name, semester, group_id, teacher_id | FK group/teacher, UNIQUE(name,semester,group_id), semester 1–12 |
| enrollments | id, student_id, subject_id | FK student/subject, UNIQUE(student_id,subject_id) |
| grades | id, enrollment_id, assessment, value, attempt, graded_on, comment, author_id | FK enrollment/author, UNIQUE(enrollment_id,assessment,attempt), value 2–5, attempt 1–3 |

Все FK кроме sessions запрещают удаление используемого родителя. В PostgreSQL внешние ключи действуют на каждом подключении. Бизнес-правила межстрочных дат, групп,
преподавателя и последовательности попыток проверяются в services.py внутри транзакции
с pg_advisory_xact_lock(202602). Прямые изменения SQL вне приложения могут обойти эти межстрочные проверки.

Дата оценки хранится как ISO TEXT; срок сессии — UNIX timestamp DOUBLE PRECISION. Индексы добавлены
для студентов группы и записей дисциплины; уникальные ограничения создают свои индексы.
Производные средние и число задолженностей не хранятся, рассчитываются по последним попыткам.
Физическая схема: [schema.sql](../app/schema.sql). Для редакторов схем: [schema.dbml](../schema.dbml).

## Изменения Lab 3

Текущая схема задаётся цепочкой Alembic lab3/migrations: 001 — исходная схема,
002 — индекс idx_grades_latest, 003 — subjects.archived BOOLEAN NOT NULL DEFAULT FALSE.
Исходный app/schema.sql сохраняется для начальной установки и перехода Lab 2.
Архивирование не удаляет внешние ключи и историю оценок.
