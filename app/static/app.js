"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
let user,
  csrf = "",
  current = "overview",
  data = {},
  editing = null;
const titles = {
  overview: "Обзор",
  students: "Студенты",
  groups: "Группы",
  subjects: "Дисциплины",
  enrollments: "Записи на дисциплины",
  grades: "Журнал оценок",
  report: "Ведомость",
  users: "Пользователи",
};
const icons = {
  overview: "▦",
  students: "♙",
  groups: "▤",
  subjects: "▧",
  enrollments: "↗",
  grades: "▥",
  report: "≡",
  users: "⚙",
};
const kinds = {
  exam: "Экзамен",
  test: "Зачёт с оценкой",
  coursework: "Курсовая работа",
};
const descriptions = {
  overview: "Текущая картина учебного процесса.",
  students: "Студенты и их принадлежность к учебным группам.",
  groups: "Структура учебных групп.",
  subjects: "Дисциплины, семестры и ответственные преподаватели.",
  enrollments: "Связь студентов с изучаемыми дисциплинами.",
  grades: "Результаты аттестаций и история пересдач.",
  report: "Последние результаты аттестаций по группе и семестру.",
  users: "Учётные записи администраторов и преподавателей.",
};
async function api(path, options = {}) {
  const r = await fetch("/api" + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrf,
      ...options.headers,
    },
  });
  const body = r.status === 204 ? null : await r.json();
  if (!r.ok) {
    if (r.status === 401 && path != "/auth/login") showLogin();
    throw new Error(body?.detail || "Не удалось выполнить запрос");
  }
  return body;
}
function toast(message, bad = false) {
  const t = $("#toast");
  t.textContent = message;
  t.className = bad ? "error-toast" : "";
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), 4500);
}
function showLogin() {
  current = "overview";
  user = null;
  csrf = "";
  $("#workspace").hidden = true;
  $("#login-screen").hidden = false;
  $("#editor").close();
}
async function load() {
  const resources = [
    "groups",
    "students",
    "subjects",
    "enrollments",
    "grades",
    "users",
  ];
  const values = await Promise.all(resources.map((k) => api("/" + k)));
  resources.forEach((k, i) => (data[k] = values[i]));
}
async function enter(u) {
  user = u;
  csrf = u.csrf_token;
  await load();
  $("#login-screen").hidden = true;
  $("#workspace").hidden = false;
  $("#user-name").textContent =
    u.full_name +
    " · " +
    (u.role === "admin" ? "Администратор" : "Преподаватель");
  $("#navigation").innerHTML = Object.keys(titles)
    .filter((k) => k !== "users" || user.role === "admin")
    .map(
      (k) =>
        `<button data-page="${k}"><span>${icons[k]}</span>${titles[k]}</button>`,
    )
    .join("");
  $("#navigation").onclick = (e) => {
    const b = e.target.closest("[data-page]");
    if (b) {
      current = b.dataset.page;
      render();
    }
  };
  render();
}
function lookup(table, id, field = "name") {
  return data[table]?.find((x) => x.id === id)?.[field] || "—";
}
function enrollmentLabel(id) {
  const e = data.enrollments.find((e) => e.id === id);
  return e
    ? `${lookup("students", e.student_id, "full_name")} / ${lookup("subjects", e.subject_id)}`
    : "—";
}
function canEditGrade(g) {
  const e = data.enrollments.find((e) => e.id === g.enrollment_id);
  return (
    user.role === "admin" ||
    data.subjects.find((s) => s.id === e?.subject_id)?.teacher_id === user.id
  );
}
function canWrite() {
  return user.role === "admin" || current === "grades";
}
function stats() {
  return `<div class="stats">${[
    ["Студенты", data.students.length, "в учебных группах"],
    ["Дисциплины", data.subjects.length, "в учебном плане"],
    ["Выставлено оценок", data.grades.length, "с учётом пересдач"],
    ["Учебные группы", data.groups.length, "в системе"],
  ]
    .map(
      (x, i) =>
        `<div class="stat ${i === 0 ? "highlight" : ""}"><small>${x[0]}</small><strong>${x[1]}</strong><span>${x[2]}</span></div>`,
    )
    .join("")}</div>`;
}
function overview() {
  return (
    stats() +
    `<div class="overview-cols"><section class="panel"><div class="panel-head"><h2>Последние оценки</h2><span class="badge">Журнал</span></div>${
      data.grades.length
        ? `<div class="table-wrap"><table><thead><tr><th>СТУДЕНТ</th><th>ДИСЦИПЛИНА</th><th>ОЦЕНКА</th></tr></thead><tbody>${data.grades
            .slice(0, 5)
            .map((g) => {
              const e = data.enrollments.find((e) => e.id === g.enrollment_id);
              return `<tr><td>${esc(lookup("students", e?.student_id, "full_name"))}</td><td>${esc(lookup("subjects", e?.subject_id))}</td><td><span class="badge ${g.value === 2 ? "bad" : ""}">${g.value}</span></td></tr>`;
            })
            .join("")}</tbody></table></div>`
        : '<div class="empty"><strong>Журнал пока пуст</strong>Добавьте студентов и дисциплины, затем выставьте первую оценку.</div>'
    }</section><section class="panel"><div class="panel-head"><h2>Учебный план</h2></div><div class="course-list">${
      data.subjects
        .slice(0, 5)
        .map(
          (s) =>
            `<div class="course-item"><div><b>${esc(s.name)}</b><small>${esc(lookup("groups", s.group_id))} · ${esc(lookup("users", s.teacher_id, "full_name"))}</small></div><span class="badge neutral">${s.semester} сем.</span></div>`,
        )
        .join("") || '<div class="empty">Дисциплины ещё не добавлены</div>'
    }</div></section></div><div class="note"><b>Начните с учебной структуры.</b> Создайте группу и преподавателя, добавьте студентов и дисциплины, затем запишите студентов на дисциплины. Пересдача доступна после оценки «2», максимум — три попытки.</div>`
  );
}
const columns = {
  groups: ["Название"],
  students: ["ФИО", "Зачётная книжка", "Группа"],
  subjects: ["Дисциплина", "Группа", "Семестр", "Преподаватель", "Статус"],
  enrollments: ["Студент", "Дисциплина"],
  grades: [
    "Студент / дисциплина",
    "Аттестация",
    "Оценка",
    "Попытка",
    "Дата",
    "Комментарий",
  ],
  users: ["ФИО", "Логин", "Роль"],
};
function cells(k, r) {
  switch (k) {
    case "groups":
      return [r.name];
    case "students":
      return [r.full_name, r.record_book, lookup("groups", r.group_id)];
    case "subjects":
      return [
        r.name,
        lookup("groups", r.group_id),
        r.semester,
        lookup("users", r.teacher_id, "full_name"),
        r.archived ? "Архивная" : "Активная",
      ];
    case "enrollments":
      return [
        lookup("students", r.student_id, "full_name"),
        lookup("subjects", r.subject_id),
      ];
    case "grades":
      return [
        enrollmentLabel(r.enrollment_id),
        kinds[r.assessment],
        r.value,
        r.attempt,
        r.graded_on,
        r.comment,
      ];
    case "users":
      return [
        r.full_name,
        r.login,
        r.role === "admin" ? "Администратор" : "Преподаватель",
      ];
  }
}
function renderRows(search = "") {
  const rows = data[current].filter((r) =>
    cells(current, r)
      .join(" ")
      .toLocaleLowerCase("ru")
      .includes(search.toLocaleLowerCase("ru")),
  );
  $("#rows").innerHTML =
    rows
      .map(
        (r) =>
          `<tr>${cells(current, r)
            .map(
              (v, i) =>
                `<td>${current === "grades" && i === 2 ? `<span class="badge ${r.value === 2 ? "bad" : ""}">${r.value}</span>` : esc(v)}</td>`,
            )
            .join(
              "",
            )}<td>${current !== "users" && (user.role === "admin" || (current === "grades" && canEditGrade(r))) ? `<div class="row-actions"><button data-edit="${r.id}">Изменить</button><button class="danger" data-delete="${r.id}">Удалить</button></div>` : ""}</td></tr>`,
      )
      .join("") ||
    `<tr><td colspan="${columns[current].length + 1}"><div class="empty"><strong>${search ? "Ничего не найдено" : "Здесь пока нет записей"}</strong>${search ? "Попробуйте другой запрос." : "Добавьте первую запись с помощью кнопки выше."}</div></td></tr>`;
}
function render() {
  $("#page-title").textContent = titles[current];
  $("#crumb").textContent = titles[current];
  $("#page-subtitle").textContent = descriptions[current];
  document
    .querySelectorAll("[data-page]")
    .forEach((b) => b.classList.toggle("active", b.dataset.page === current));
  $("#add-button").hidden =
    ["overview", "report"].includes(current) || !canWrite();
  if (current === "report") {
    renderReport();
    return;
  }
  if (current === "overview") {
    $("#content").innerHTML = overview();
    return;
  }
  $("#content").innerHTML =
    `<section class="panel"><div class="panel-head"><h2>${titles[current]} <span class="badge neutral">${data[current].length}</span></h2><input id="search" placeholder="Поиск по записям…" aria-label="Поиск по записям"></div><div class="table-wrap"><table><thead><tr>${columns[current].map((c) => `<th>${c.toUpperCase()}</th>`).join("")}<th></th></tr></thead><tbody id="rows"></tbody></table></div></section>`;
  renderRows();
  $("#search").oninput = (e) => renderRows(e.target.value);
  $("#rows").onclick = async (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    const id = Number(b.dataset.edit || b.dataset.delete);
    if (b.dataset.edit) {
      openEditor(data[current].find((r) => r.id === id));
      return;
    }
    if (!confirm("Удалить запись? Связанные данные могут запрещать удаление."))
      return;
    try {
      await api(`/${current}/${id}`, { method: "DELETE" });
      await load();
      render();
      toast("Запись удалена");
    } catch (e) {
      toast(e.message, true);
    }
  };
}
const field = (key, label, type = "text", extra = "") => ({
  key,
  label,
  type,
  extra,
});
function fieldDefs() {
  const options = (table, label, filter = () => true) =>
    data[table].filter(filter).map((r) => [r.id, label(r)]);
  const groups = options("groups", (r) => r.name),
    students = options("students", (r) => `${r.full_name} (${r.record_book})`),
    subjects = options(
      "subjects",
      (r) => `${r.name} / ${lookup("groups", r.group_id)}`,
    ),
    teachers = options(
      "users",
      (r) => r.full_name,
      (r) => r.role === "teacher",
    );
  switch (current) {
    case "groups":
      return [field("name", "Название группы")];
    case "students":
      return [
        field("full_name", "ФИО"),
        field("record_book", "Номер зачётной книжки"),
        { key: "group_id", label: "Группа", options: groups },
      ];
    case "subjects":
      return [
        field("name", "Название дисциплины"),
        field("semester", "Семестр", "number", 'min="1" max="12"'),
        { key: "group_id", label: "Группа", options: groups },
        { key: "teacher_id", label: "Преподаватель", options: teachers },
        { key: "archived", label: "Статус", options: [["false", "Активная"], ["true", "Архивная"]] },
      ];
    case "enrollments":
      return [
        { key: "student_id", label: "Студент", options: students },
        { key: "subject_id", label: "Дисциплина", options: subjects },
      ];
    case "grades":
      return [
        {
          key: "enrollment_id",
          label: "Студент / дисциплина",
          options: options(
            "enrollments",
            (r) => enrollmentLabel(r.id),
            (r) =>
              user.role === "admin" ||
              data.subjects.find((s) => s.id === r.subject_id)?.teacher_id ===
                user.id,
          ),
        },
        {
          key: "assessment",
          label: "Вид аттестации",
          options: Object.entries(kinds),
        },
        field("value", "Оценка (2–5)", "number", 'min="2" max="5"'),
        field("attempt", "Номер попытки (1–3)", "number", 'min="1" max="3"'),
        field("graded_on", "Дата оценки", "date"),
        field("comment", "Комментарий", "text", 'maxlength="500"'),
      ];
    case "users":
      return [
        field("full_name", "ФИО"),
        field("login", "Логин"),
        field(
          "password",
          "Пароль (не менее 12 символов)",
          "password",
          'minlength="12" autocomplete="new-password"',
        ),
        {
          key: "role",
          label: "Роль",
          options: [
            ["teacher", "Преподаватель"],
            ["admin", "Администратор"],
          ],
        },
      ];
  }
}
function openEditor(row = null) {
  editing = row;
  $("#editor-title").textContent = row ? "Изменение записи" : "Новая запись";
  $("#editor-error").textContent = "";
  $("#editor-fields").innerHTML = fieldDefs()
    .map(
      (f) =>
        `<label>${f.label}${f.options ? `<select name="${f.key}" required><option value="">Выберите…</option>${f.options.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("")}</select>` : `<input name="${f.key}" type="${f.type}" ${f.extra} ${f.key === "comment" ? "" : "required"} ${f.type === "text" && !f.extra ? 'maxlength="120"' : ""}>`}</label>`,
    )
    .join("");
  for (const f of fieldDefs()) {
    const input = $("#editor-form").elements[f.key];
    if (row) input.value = row[f.key];
    else if (f.key === "archived") input.value = "false";
    else if (f.key === "attempt") input.value = 1;
    else if (f.key === "graded_on") {
      const today = new Date();
      input.value = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    }
  }
  $("#editor").showModal();
}
$("#add-button").onclick = () => openEditor();
$("#close-editor").onclick = $("#cancel-editor").onclick = () =>
  $("#editor").close();
$("#editor-form").onsubmit = async (e) => {
  e.preventDefault();
  const button = e.submitter;
  button.disabled = true;
  const payload = Object.fromEntries(new FormData(e.target));
  if ("archived" in payload) payload.archived = payload.archived === "true";
  for (const k of [
    "group_id",
    "teacher_id",
    "student_id",
    "subject_id",
    "enrollment_id",
    "value",
    "attempt",
    "semester",
  ])
    if (k in payload) payload[k] = Number(payload[k]);
  try {
    await api("/" + current + (editing ? "/" + editing.id : ""), {
      method: editing ? "PUT" : "POST",
      body: JSON.stringify(payload),
    });
    $("#editor").close();
    await load();
    render();
    toast("Изменения сохранены");
  } catch (err) {
    $("#editor-error").textContent = err.message;
  } finally {
    button.disabled = false;
  }
};
$("#login-form").onsubmit = async (e) => {
  e.preventDefault();
  e.submitter.disabled = true;
  $("#login-error").textContent = "";
  try {
    const u = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(new FormData(e.target))),
    });
    e.target.reset();
    await enter(u);
  } catch (err) {
    $("#login-error").textContent = err.message;
  } finally {
    e.submitter.disabled = false;
  }
};
$("#logout").onclick = async () => {
  try {
    await api("/auth/logout", { method: "POST" });
    showLogin();
  } catch (e) {
    toast(e.message, true);
  }
};
(async () => {
  try {
    await enter(await api("/auth/me"));
  } catch (e) {
    showLogin();
  }
})();

let reportSerial = 0;
function renderReport() {
  $("#content").innerHTML =
    `<div class="toolbar"><select id="report-group" aria-label="Группа ведомости"><option value="">Все группы</option>${data.groups.map((g) => `<option value="${g.id}">${esc(g.name)}</option>`).join("")}</select><select id="report-semester" aria-label="Семестр ведомости"><option value="">Все семестры</option>${Array.from({ length: 12 }, (_, i) => `<option value="${i + 1}">${i + 1} семестр</option>`).join("")}</select><label><input id="debts-only" type="checkbox"> Только с долгами</label></div><section class="panel"><div class="panel-head"><h2>Результаты обучения</h2><span id="report-count" class="badge neutral"></span></div><div class="table-wrap"><table><thead><tr><th>СТУДЕНТ</th><th>ГРУППА</th><th>ДИСЦИПЛИНА</th><th>СЕМЕСТР</th><th>СРЕДНИЙ БАЛЛ</th><th>ВИДОВ С ОЦЕНКОЙ</th><th>ДОЛГИ</th></tr></thead><tbody id="report-rows"></tbody></table></div></section><div class="note"><b>Как считается ведомость.</b> Для каждого вида аттестации учитывается последняя попытка. Средний балл — среднее этих оценок; долг — последняя оценка «2». Отсутствие оценок показано отдельно и не считается нулём.</div>`;
  $("#debts-only").onchange = loadReport;
  $("#report-group").onchange = $("#report-semester").onchange = loadReport;
  loadReport();
}
async function loadReport() {
  const serial = ++reportSerial,
    params = new URLSearchParams();
  if ($("#debts-only").checked) params.set("debts_only", "true");
  if ($("#report-group").value)
    params.set("group_id", $("#report-group").value);
  if ($("#report-semester").value)
    params.set("semester", $("#report-semester").value);
  $("#report-rows").innerHTML =
    '<tr><td colspan="7"><div class="empty">Загрузка ведомости…</div></td></tr>';
  try {
    const rows = await api("/reports/progress?" + params);
    if (current !== "report" || serial !== reportSerial) return;
    $("#report-count").textContent = rows.length + " записей";
    $("#report-rows").innerHTML =
      rows
        .map(
          (r) =>
            `<tr><td>${esc(r.student_name)}</td><td>${esc(r.group_name)}</td><td>${esc(r.subject_name)}</td><td>${r.semester}</td><td>${r.average === null ? '<span class="badge neutral">Нет оценок</span>' : `<span class="grade">${r.average.toFixed(2)}</span>`}</td><td>${r.assessed_count}</td><td><span class="badge ${r.debt_count ? "bad" : r.assessed_count ? "" : "neutral"}">${r.debt_count || "—"}</span></td></tr>`,
        )
        .join("") ||
      '<tr><td colspan="7"><div class="empty"><strong>Записей нет</strong>Выберите другие фильтры или запишите студентов на дисциплины.</div></td></tr>';
  } catch (e) {
    if (current === "report" && serial === reportSerial) {
      $("#report-rows").innerHTML =
        '<tr><td colspan="7"><div class="empty">Не удалось загрузить ведомость. Попробуйте ещё раз.</div></td></tr>';
      toast(e.message, true);
    }
  }
}
