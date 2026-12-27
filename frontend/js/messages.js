import { apiFetch } from "./api.js";
import { el, showToast } from "./dom.js";

export function appendUserBubble(text) {
  el("chat-empty").classList.add("hidden");
  const row = document.createElement("div");
  row.className = "msg-row user";
  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.textContent = text;
  row.appendChild(bubble);
  el("chat-feed").appendChild(row);
  el("chat-feed").scrollTop = el("chat-feed").scrollHeight;
}

export function createAssistantBubble() {
  el("chat-empty").classList.add("hidden");
  const row = document.createElement("div");
  row.className = "msg-row assistant";
  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.innerHTML = `<span class="thinking-line"><span class="spinner"></span> Thinking...</span>`;
  row.appendChild(bubble);
  el("chat-feed").appendChild(row);
  el("chat-feed").scrollTop = el("chat-feed").scrollHeight;
  return { row, bubble };
}

export function renderAssistantMeta(row, meta) {
  if (Array.isArray(meta.citations) && meta.citations.length > 0) {
    const chips = document.createElement("div");
    chips.className = "source-chips";
    meta.citations.forEach((c) => {
      const chip = document.createElement("span");
      chip.className = "source-chip";
      chip.textContent = `${c.filename}, p. ${c.page}`;
      chips.appendChild(chip);
    });
    row.appendChild(chips);
  }

  if (Array.isArray(meta.tasks)) {
    meta.tasks.forEach((t) => appendTaskCard(row, t));
  }
}

export function appendTaskCard(row, task) {
  const card = document.createElement("div");
  card.className = "task-card";
  const info = document.createElement("div");
  const title = document.createElement("div");
  title.className = "task-card-title";
  title.textContent = `Task created: ${task.title}`;
  const meta = document.createElement("div");
  meta.className = "task-card-meta";
  meta.textContent = task.due_date ? `Due ${task.due_date}` : "No due date";
  info.appendChild(title);
  info.appendChild(meta);

  const undoBtn = document.createElement("button");
  undoBtn.className = "btn btn-sm";
  undoBtn.type = "button";
  undoBtn.textContent = "Undo";
  undoBtn.addEventListener("click", async () => {
    const res = await apiFetch(`/api/tasks/${task.id}`, { method: "DELETE" });
    if (res.ok) {
      card.remove();
      showToast("Task undone.", "success");
    }
  });

  card.appendChild(info);
  card.appendChild(undoBtn);
  row.appendChild(card);
}

async function sendDelete(path, options) {
  const res = await apiFetch(path, options);
  if (!res.ok) throw new Error("Could not delete. Please try again.");
  return res.json();
}

// Do what the user confirmed, and return the text of the success message
async function runConfirmedAction({ action, target_id: id, target_ids: ids }) {
  if (action === "delete_task") {
    await sendDelete(`/api/tasks/${id}`, { method: "DELETE" });
    return "Task deleted.";
  }
  if (action === "delete_tasks") {
    const body = JSON.stringify({ task_ids: ids });
    const data = await sendDelete("/api/tasks/bulk-delete", { method: "POST", body });
    return `Deleted ${data.deleted_count} task(s).`;
  }
  if (action === "delete_notes") {
    const body = JSON.stringify({ note_ids: ids });
    const data = await sendDelete("/api/notes/bulk-delete", { method: "POST", body });
    return `Deleted ${data.deleted_count} note(s).`;
  }
  throw new Error("This action is not supported.");
}

export function appendConfirmationBar(row, payload) {
  const bar = document.createElement("div");
  bar.className = "confirm-bar";
  bar.style.alignItems = "center";
  bar.style.flexWrap = "wrap";

  if (payload.message) {
    const label = document.createElement("span");
    label.style.fontSize = "13px";
    label.style.color = "var(--muted)";
    label.textContent = payload.message;
    bar.appendChild(label);
  }

  const confirmBtn = document.createElement("button");
  confirmBtn.className = "btn btn-danger btn-sm";
  confirmBtn.type = "button";
  confirmBtn.textContent = "Confirm";
  confirmBtn.addEventListener("click", async () => {
    confirmBtn.disabled = true;
    try {
      showToast(await runConfirmedAction(payload), "success");
      bar.remove();
    } catch (err) {
      confirmBtn.disabled = false;
      showToast(err.message || "Could not delete. Please try again.", "error");
    }
  });

  const cancelBtn = document.createElement("button");
  cancelBtn.className = "btn btn-sm";
  cancelBtn.type = "button";
  cancelBtn.textContent = "Cancel";
  cancelBtn.addEventListener("click", () => {
    bar.remove();
    showToast("Cancelled.", "info");
  });

  bar.appendChild(confirmBtn);
  bar.appendChild(cancelBtn);
  row.appendChild(bar);
}
