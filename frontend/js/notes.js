import { apiFetch } from "./api.js";
import { el, showToast } from "./dom.js";
import { onViewOpen } from "./navigation.js";

let editingNoteId = null;

async function loadNotes(searchQuery = "") {
  const url = searchQuery
    ? `/api/notes/search?q=${encodeURIComponent(searchQuery)}`
    : "/api/notes";
  const res = await apiFetch(url);
  if (!res.ok) return;
  const notes = await res.json();
  const grid = el("notes-grid");
  const empty = el("notes-empty");
  grid.innerHTML = "";

  if (notes.length === 0) {
    empty.textContent = searchQuery
      ? "No notes matched your search."
      : "No notes yet. Click \"New note\" to create one.";
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");

  notes.forEach((n) => {
    const card = document.createElement("div");
    card.className = "note-card";

    const header = document.createElement("div");
    header.className = "note-card-header";
    const title = document.createElement("h4");
    title.className = "note-title";
    title.textContent = n.title;
    header.appendChild(title);

    if (typeof n.score === "number") {
      const score = document.createElement("span");
      score.className = "note-score";
      score.textContent = `${Math.round(n.score * 100)}% match`;
      header.appendChild(score);
    }

    const body = document.createElement("div");
    body.className = "note-body";
    body.textContent = n.body;

    const tags = document.createElement("div");
    tags.className = "note-tags";
    tags.textContent = n.tags ? `Tags: ${n.tags}` : "";

    const actions = document.createElement("div");
    actions.className = "note-actions";

    const editBtn = document.createElement("button");
    editBtn.className = "btn btn-sm";
    editBtn.type = "button";
    editBtn.textContent = "Edit";
    editBtn.addEventListener("click", () => {
      editingNoteId = n.id;
      el("note-modal-title").textContent = "Edit note";
      el("note-title-input").value = n.title;
      el("note-body-input").value = n.body;
      el("note-tags-input").value = n.tags || "";
      el("note-modal").classList.remove("hidden");
    });

    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-sm";
    delBtn.type = "button";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      const dRes = await apiFetch(`/api/notes/${n.id}`, { method: "DELETE" });
      if (dRes.ok) {
        showToast("Note deleted.", "success");
        loadNotes(el("notes-search-input").value.trim());
      }
    });

    actions.appendChild(editBtn);
    actions.appendChild(delBtn);
    card.appendChild(header);
    card.appendChild(body);
    if (n.tags) card.appendChild(tags);
    card.appendChild(actions);
    grid.appendChild(card);
  });
}

export function initNotes() {
  el("new-note-btn").addEventListener("click", () => {
    editingNoteId = null;
    el("note-modal-title").textContent = "New note";
    el("note-title-input").value = "";
    el("note-body-input").value = "";
    el("note-tags-input").value = "";
    el("note-modal").classList.remove("hidden");
    el("note-title-input").focus();
  });

  el("note-cancel-btn").addEventListener("click", () => {
    el("note-modal").classList.add("hidden");
  });

  el("note-save-btn").addEventListener("click", async () => {
    const title = el("note-title-input").value.trim();
    const body = el("note-body-input").value;
    const tags = el("note-tags-input").value.trim();
    if (!title) {
      showToast("Note title is required.", "error");
      return;
    }
    const method = editingNoteId ? "PATCH" : "POST";
    const path = editingNoteId ? `/api/notes/${editingNoteId}` : "/api/notes";
    const res = await apiFetch(path, {
      method,
      body: JSON.stringify({ title, body, tags }),
    });
    if (res.ok) {
      el("note-modal").classList.add("hidden");
      showToast("Note saved.", "success");
      loadNotes(el("notes-search-input").value.trim());
    } else {
      showToast("Could not save note.", "error");
    }
  });

  el("notes-search-btn").addEventListener("click", () => {
    const q = el("notes-search-input").value.trim();
    el("notes-clear-search").classList.toggle("hidden", !q);
    loadNotes(q);
  });

  el("notes-search-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      el("notes-search-btn").click();
    }
  });

  el("notes-clear-search").addEventListener("click", () => {
    el("notes-search-input").value = "";
    el("notes-clear-search").classList.add("hidden");
    loadNotes();
  });

  onViewOpen("notes", loadNotes);
}
