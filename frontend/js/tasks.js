import { apiFetch } from "./api.js";
import { el, showToast } from "./dom.js";
import { onViewOpen } from "./navigation.js";

let activeTaskTab = "today";
let editingTaskId = null;

async function loadTasks() {
  const res = await apiFetch("/api/tasks");
  if (!res.ok) return;
  const allTasks = await res.json();
  const now = new Date();
  const todayStr = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");

  const isTodayOrOverdue = (t) => t.status !== "done" && Boolean(t.due_date && t.due_date <= todayStr);
  const isOverdue = (t) => t.status !== "done" && Boolean(t.due_date && t.due_date < todayStr);
  const isUpcoming = (t) => t.status !== "done" && (!t.due_date || t.due_date > todayStr);
  const isDone = (t) => t.status === "done";

  const todayCount = allTasks.filter(isTodayOrOverdue).length;
  const overdueCount = allTasks.filter(isOverdue).length;
  const upcomingCount = allTasks.filter(isUpcoming).length;
  const doneCount = allTasks.filter(isDone).length;
  const totalCount = allTasks.length;

  el("stat-total").textContent = String(totalCount);
  el("stat-today").textContent = String(todayCount);
  el("stat-overdue").textContent = String(overdueCount);
  el("stat-overdue-wrap").classList.toggle("has-overdue", overdueCount > 0);

  el("tab-count-today").textContent = String(todayCount);
  el("tab-count-upcoming").textContent = String(upcomingCount);
  el("tab-count-done").textContent = String(doneCount);

  const circumference = 2 * Math.PI * 19; // ~119.38
  const ratio = totalCount > 0 ? doneCount / totalCount : 0;
  el("task-ring-arc").style.strokeDashoffset = String(circumference * (1 - ratio));
  el("task-ring-text").textContent = `${doneCount}/${totalCount}`;

  const filtered = allTasks.filter((t) => {
    if (activeTaskTab === "done") return isDone(t);
    if (activeTaskTab === "today") return isTodayOrOverdue(t);
    return isUpcoming(t);
  });

  const list = el("task-list");
  const empty = el("task-empty");
  list.innerHTML = "";

  if (filtered.length === 0) {
    empty.textContent =
      activeTaskTab === "done"
        ? "No completed tasks yet."
        : "No tasks here. Create one or ask the assistant!";
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");

  filtered.forEach((t) => {
    const row = document.createElement("div");
    row.className = `task-row ${t.status === "done" ? "done" : ""}`;

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = t.status === "done";
    cb.addEventListener("change", async () => {
      await apiFetch(`/api/tasks/${t.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: cb.checked ? "done" : "open" }),
      });
      loadTasks();
    });

    const main = document.createElement("div");
    main.className = "task-row-main";
    const title = document.createElement("div");
    title.className = "task-row-title";
    title.textContent = t.title;
    main.appendChild(title);
    if (t.description) {
      const desc = document.createElement("div");
      desc.className = "task-row-desc";
      desc.textContent = t.description;
      main.appendChild(desc);
    }

    row.appendChild(cb);
    row.appendChild(main);

    if (t.due_date) {
      const chip = document.createElement("span");
      const isOverdue = t.status === "open" && t.due_date < todayStr;
      chip.className = `due-chip ${isOverdue ? "overdue" : ""}`;
      chip.textContent = isOverdue ? `Overdue · ${t.due_date}` : t.due_date;
      row.appendChild(chip);
    }

    const editBtn = document.createElement("button");
    editBtn.className = "btn btn-sm";
    editBtn.type = "button";
    editBtn.textContent = "Edit";
    editBtn.addEventListener("click", () => {
      editingTaskId = t.id;
      el("task-modal-title").textContent = "Edit task";
      el("task-title-input").value = t.title;
      el("task-desc-input").value = t.description || "";
      el("task-due-input").value = t.due_date || "";
      el("task-modal").classList.remove("hidden");
    });

    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-sm";
    delBtn.type = "button";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      await apiFetch(`/api/tasks/${t.id}`, { method: "DELETE" });
      showToast("Task deleted.", "success");
      loadTasks();
    });

    row.appendChild(editBtn);
    row.appendChild(delBtn);
    list.appendChild(row);
  });
}

export function initTasks() {
  document.querySelectorAll(".task-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      activeTaskTab = tab.dataset.taskTab;
      document.querySelectorAll(".task-tab").forEach((t) =>
        t.classList.toggle("active", t.dataset.taskTab === activeTaskTab)
      );
      loadTasks();
    });
  });

  el("new-task-btn").addEventListener("click", () => {
    editingTaskId = null;
    el("task-modal-title").textContent = "New task";
    el("task-title-input").value = "";
    el("task-desc-input").value = "";
    el("task-due-input").value = "";
    el("task-modal").classList.remove("hidden");
    el("task-title-input").focus();
  });

  el("task-cancel-btn").addEventListener("click", () => {
    el("task-modal").classList.add("hidden");
  });

  el("task-save-btn").addEventListener("click", async () => {
    const title = el("task-title-input").value.trim();
    const description = el("task-desc-input").value.trim();
    const due_date = el("task-due-input").value || null;
    if (!title) {
      showToast("Task title is required.", "error");
      return;
    }
    const method = editingTaskId ? "PATCH" : "POST";
    const path = editingTaskId ? `/api/tasks/${editingTaskId}` : "/api/tasks";
    const res = await apiFetch(path, {
      method,
      body: JSON.stringify({ title, description, due_date }),
    });
    if (res.ok) {
      el("task-modal").classList.add("hidden");
      showToast("Task saved.", "success");
      loadTasks();
    } else {
      showToast("Could not save task.", "error");
    }
  });

  onViewOpen("tasks", loadTasks);
}
