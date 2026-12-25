import { apiFetch } from "./api.js";
import { handleUnauthorized } from "./auth.js";
import { el, showToast } from "./dom.js";
import { onViewOpen } from "./navigation.js";

function applyTheme(theme) {
  if (theme === "system") {
    document.documentElement.removeAttribute("data-theme");
  } else {
    document.documentElement.setAttribute("data-theme", theme);
  }
  localStorage.setItem("assistant_theme", theme);
  el("theme-select").value = theme;
}

async function loadMemories() {
  const res = await apiFetch("/api/memories");
  if (!res.ok) return;
  const items = await res.json();
  const list = el("memories-list");
  list.innerHTML = "";

  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "auth-tagline";
    empty.textContent = "No saved memories yet. Tell the assistant \"Remember that ...\" in chat.";
    list.appendChild(empty);
    return;
  }

  items.forEach((mem) => {
    const row = document.createElement("div");
    row.className = "memory-item";

    const span = document.createElement("span");
    span.textContent = mem.content;

    const btn = document.createElement("button");
    btn.className = "btn btn-sm";
    btn.type = "button";
    btn.textContent = "Delete";
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/memories/${mem.id}`, { method: "DELETE" });
      await loadMemories();
      showToast("Memory deleted.", "success");
    });

    row.appendChild(span);
    row.appendChild(btn);
    list.appendChild(row);
  });
}

export function initSettings() {
  const savedTheme = localStorage.getItem("assistant_theme") || "system";
  applyTheme(savedTheme);

  el("theme-select").addEventListener("change", (e) => applyTheme(e.target.value));

  el("clear-memories-btn").addEventListener("click", async () => {
    if (!window.confirm("Clear all saved memories? This cannot be undone.")) return;
    const res = await apiFetch("/api/memories", { method: "DELETE" });
    if (res.ok) {
      await loadMemories();
      showToast("All memories cleared.", "success");
    }
  });

  el("delete-account-open").addEventListener("click", () => {
    el("delete-modal-error").classList.add("hidden");
    el("delete-password").value = "";
    el("delete-modal").classList.remove("hidden");
    el("delete-password").focus();
  });

  el("delete-cancel").addEventListener("click", () => {
    el("delete-modal").classList.add("hidden");
  });

  el("delete-confirm").addEventListener("click", async () => {
    const password = el("delete-password").value;
    if (!password) {
      el("delete-modal-error").textContent = "Please enter your password.";
      el("delete-modal-error").classList.remove("hidden");
      return;
    }
    const res = await apiFetch("/api/auth/account", {
      method: "DELETE",
      body: JSON.stringify({ password }),
    });
    const data = await res.json();
    if (!res.ok) {
      el("delete-modal-error").textContent = data.detail || "Could not delete account.";
      el("delete-modal-error").classList.remove("hidden");
      return;
    }
    el("delete-modal").classList.add("hidden");
    handleUnauthorized();
    showToast("Account deleted.", "success");
  });

  onViewOpen("settings", loadMemories);
}
