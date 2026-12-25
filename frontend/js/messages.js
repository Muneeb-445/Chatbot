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
    if (payload.action === "delete_task" && payload.target_id) {
      const res = await apiFetch(`/api/tasks/${payload.target_id}`, { method: "DELETE" });
      if (res.ok) {
        bar.remove();
        showToast("Task deleted.", "success");
      }
    } else if (payload.action === "delete_tasks" && Array.isArray(payload.target_ids) && payload.target_ids.length > 0) {
      const res = await apiFetch("/api/tasks/bulk-delete", {
        method: "POST",
        body: JSON.stringify({ task_ids: payload.target_ids }),
      });
      if (res.ok) {
        const data = await res.json();
        bar.remove();
        showToast(`Deleted ${data.deleted_count} task(s).`, "success");
      }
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
