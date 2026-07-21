// =====================================================================
// Student Ledger — front-end logic
// Talks to the FastAPI backend at /api/students and /api/stats
// =====================================================================

const API_BASE = "/api";

const COURSES = [
  "Computer Science",
  "Business",
  "Design",
  "Mathematics",
  "Engineering",
  "Literature",
];

// Deterministic accent colour per course, drawn from the ledger palette.
const COURSE_COLORS = {
  "Computer Science": "#1F3A2E",
  "Business": "#C9972C",
  "Design": "#7A2E2E",
  "Mathematics": "#3C6E58",
  "Engineering": "#8A6A2C",
  "Literature": "#5B4A7C",
};

// ---- DOM refs ---------------------------------------------------------
const el = {
  status: document.getElementById("api-status"),
  statTotal: document.getElementById("stat-total"),
  statGpa: document.getElementById("stat-gpa"),
  statCourses: document.getElementById("stat-courses"),
  statTop: document.getElementById("stat-top"),

  search: document.getElementById("search-input"),
  courseFilter: document.getElementById("course-filter"),
  clearFilters: document.getElementById("clear-filters"),
  newEntryBtn: document.getElementById("new-entry-btn"),

  formCard: document.getElementById("form-card"),
  form: document.getElementById("student-form"),
  formTitle: document.getElementById("form-title"),
  formError: document.getElementById("form-error"),
  closeForm: document.getElementById("close-form"),
  cancelForm: document.getElementById("cancel-form"),
  submitBtn: document.getElementById("submit-btn"),

  fId: document.getElementById("student-id"),
  fName: document.getElementById("f-name"),
  fEmail: document.getElementById("f-email"),
  fAge: document.getElementById("f-age"),
  fCourse: document.getElementById("f-course"),
  fGpa: document.getElementById("f-gpa"),

  ledgerBody: document.getElementById("ledger-body"),
  emptyState: document.getElementById("empty-state"),
  toast: document.getElementById("toast"),
};

let toastTimer = null;

// ---- Init ---------------------------------------------------------------
populateCourseOptions();
loadStats();
loadStudents();

el.search.addEventListener("input", debounce(loadStudents, 250));
el.courseFilter.addEventListener("change", loadStudents);
el.clearFilters.addEventListener("click", () => {
  el.search.value = "";
  el.courseFilter.value = "";
  loadStudents();
});
el.newEntryBtn.addEventListener("click", () => openForm());
el.closeForm.addEventListener("click", closeForm);
el.cancelForm.addEventListener("click", closeForm);
el.form.addEventListener("submit", handleSubmit);

// ---- Helpers --------------------------------------------------------------
function debounce(fn, wait) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), wait);
  };
}

function initials(name) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");
}

function courseColor(course) {
  return COURSE_COLORS[course] || "#1F3A2E";
}

function gpaClass(gpa) {
  if (gpa >= 3.5) return "gpa-badge--high";
  if (gpa < 2.5) return "gpa-badge--low";
  return "";
}

function showToast(message, isError = false) {
  el.toast.textContent = message;
  el.toast.classList.toggle("error", isError);
  el.toast.hidden = false;
  requestAnimationFrame(() => el.toast.classList.add("show"));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.toast.classList.remove("show");
    setTimeout(() => (el.toast.hidden = true), 200);
  }, 2600);
}

function setStatus(ok) {
  el.status.classList.remove("is-live", "is-down");
  if (ok === true) {
    el.status.classList.add("is-live");
    el.status.innerHTML = '<span class="dot"></span> ledger online';
  } else if (ok === false) {
    el.status.classList.add("is-down");
    el.status.innerHTML = '<span class="dot"></span> connection lost';
  }
}

function populateCourseOptions() {
  for (const course of COURSES) {
    el.courseFilter.appendChild(new Option(course, course));
    el.fCourse.appendChild(new Option(course, course));
  }
}

// ---- API calls ------------------------------------------------------------
async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  setStatus(true);
  let body = null;
  try {
    body = await res.json();
  } catch (_) {
    /* no body */
  }
  if (!res.ok) {
    const detail = (body && body.detail) || `Request failed (${res.status})`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return body;
}

async function loadStats() {
  try {
    const stats = await apiFetch("/stats");
    el.statTotal.textContent = stats.total_students;
    el.statGpa.textContent = stats.average_gpa.toFixed(2);
    el.statCourses.textContent = stats.courses_offered;
    el.statTop.textContent = stats.top_course || "—";
  } catch (err) {
    setStatus(false);
  }
}

async function loadStudents() {
  const params = new URLSearchParams();
  if (el.search.value.trim()) params.set("search", el.search.value.trim());
  if (el.courseFilter.value) params.set("course", el.courseFilter.value);

  try {
    const students = await apiFetch(`/students?${params.toString()}`);
    renderStudents(students);
  } catch (err) {
    setStatus(false);
    showToast(err.message, true);
  }
}

// ---- Rendering --------------------------------------------------------------
function renderStudents(students) {
  el.ledgerBody.innerHTML = "";
  el.emptyState.hidden = students.length !== 0;

  for (const s of students) {
    const row = document.createElement("div");
    row.className = "ledger-row";
    row.innerHTML = `
      <span class="col col--badge">
        <span class="badge" style="background:${courseColor(s.course)}">${initials(s.name)}</span>
      </span>
      <span class="col col--name">
        <span class="student-name">${escapeHtml(s.name)}</span>
        <span class="student-email">${escapeHtml(s.email)}</span>
      </span>
      <span class="col col--course"><span class="course-tag">${escapeHtml(s.course)}</span></span>
      <span class="col col--age">${s.age}</span>
      <span class="col col--gpa"><span class="gpa-badge ${gpaClass(s.gpa)}">${s.gpa.toFixed(2)}</span></span>
      <span class="col col--actions">
        <button class="btn btn--ghost btn--sm" data-action="edit" data-id="${s.id}">Edit</button>
        <button class="btn btn--danger btn--sm" data-action="delete" data-id="${s.id}">Delete</button>
      </span>
    `;
    el.ledgerBody.appendChild(row);
  }
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

el.ledgerBody.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const id = Number(btn.dataset.id);

  if (btn.dataset.action === "edit") {
    editStudent(id);
  } else if (btn.dataset.action === "delete") {
    deleteStudent(id, btn);
  }
});

async function editStudent(id) {
  try {
    const student = await apiFetch(`/students/${id}`);
    openForm(student);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function deleteStudent(id, btn) {
  const row = btn.closest(".ledger-row");
  const name = row.querySelector(".student-name")?.textContent || "this student";
  if (!confirm(`Remove ${name} from the ledger? This can't be undone.`)) return;

  try {
    await apiFetch(`/students/${id}`, { method: "DELETE" });
    showToast(`${name} removed from the ledger.`);
    loadStudents();
    loadStats();
  } catch (err) {
    showToast(err.message, true);
  }
}

// ---- Form (create / edit) --------------------------------------------------
function openForm(student = null) {
  el.form.reset();
  el.formError.hidden = true;

  if (student) {
    el.formTitle.textContent = `Edit Entry — #${student.id}`;
    el.submitBtn.textContent = "Update Entry";
    el.fId.value = student.id;
    el.fName.value = student.name;
    el.fEmail.value = student.email;
    el.fAge.value = student.age;
    el.fCourse.value = student.course;
    el.fGpa.value = student.gpa;
  } else {
    el.formTitle.textContent = "New Ledger Entry";
    el.submitBtn.textContent = "Save Entry";
    el.fId.value = "";
    el.fCourse.value = COURSES[0];
  }

  el.formCard.hidden = false;
  el.formCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
  el.fName.focus();
}

function closeForm() {
  el.formCard.hidden = true;
  el.form.reset();
}

async function handleSubmit(e) {
  e.preventDefault();
  el.formError.hidden = true;

  const payload = {
    name: el.fName.value.trim(),
    email: el.fEmail.value.trim(),
    age: Number(el.fAge.value),
    course: el.fCourse.value,
    gpa: el.fGpa.value ? Number(el.fGpa.value) : 0,
  };

  const id = el.fId.value;
  const isEdit = Boolean(id);

  el.submitBtn.disabled = true;
  try {
    if (isEdit) {
      await apiFetch(`/students/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Entry updated.");
    } else {
      await apiFetch("/students", { method: "POST", body: JSON.stringify(payload) });
      showToast("New student added to the ledger.");
    }
    closeForm();
    loadStudents();
    loadStats();
  } catch (err) {
    el.formError.textContent = err.message;
    el.formError.hidden = false;
  } finally {
    el.submitBtn.disabled = false;
  }
}