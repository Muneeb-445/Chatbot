import { apiFetch } from "./api.js";
import { appendUserBubble, createAssistantBubble, renderAssistantMeta } from "./messages.js";
import { el } from "./dom.js";
import { renderSafeMarkdown } from "./markdown.js";
import { switchView } from "./navigation.js";
import { state } from "./state.js";

export function resetChatView() {
  state.currentConversationId = null;
  state.lastFailedMessage = "";
  el("chat-title").textContent = "New conversation";
  el("chat-feed").querySelectorAll(".msg-row").forEach((row) => row.remove());
  el("chat-empty").classList.remove("hidden");
  el("chat-retry-banner").classList.add("hidden");
  el("chat-input").value = "";
}

export async function loadConversations() {
  const userId = state.currentUser?.id;
  const res = await apiFetch("/api/conversations");
  if (!res.ok || state.currentUser?.id !== userId) return;
  const convs = await res.json();
  const list = el("recent-conversations");
  list.innerHTML = "";

  convs.forEach((c) => {
    const item = document.createElement("div");
    item.className = `recent-item ${c.id === state.currentConversationId ? "active" : ""}`;

    const titleSpan = document.createElement("span");
    titleSpan.className = "recent-title";
    titleSpan.textContent = c.title;
    titleSpan.addEventListener("click", () => openConversation(c.id));

    const delBtn = document.createElement("button");
    delBtn.className = "recent-del";
    delBtn.type = "button";
    delBtn.title = "Delete conversation";
    delBtn.textContent = "x";
    delBtn.addEventListener("click", async (e) => {
      e.stopPropagation();
      await apiFetch(`/api/conversations/${c.id}`, { method: "DELETE" });
      if (state.currentConversationId === c.id) startNewConversation();
      await loadConversations();
    });

    item.appendChild(titleSpan);
    item.appendChild(delBtn);
    list.appendChild(item);
  });
}

function startNewConversation() {
  resetChatView();
  loadConversations();
}

async function openConversation(convId) {
  const userId = state.currentUser?.id;
  const res = await apiFetch(`/api/conversations/${convId}`);
  if (!res.ok || state.currentUser?.id !== userId) return;
  const conv = await res.json();
  state.currentConversationId = conv.id;
  el("chat-title").textContent = conv.title;
  switchView("chat");

  const feed = el("chat-feed");
  feed.querySelectorAll(".msg-row").forEach((n) => n.remove());
  el("chat-empty").classList.toggle("hidden", conv.messages.length > 0);

  conv.messages.forEach((m) => {
    if (m.role === "user") {
      appendUserBubble(m.content);
    } else if (m.role === "assistant") {
      const { row, bubble } = createAssistantBubble();
      bubble.innerHTML = renderSafeMarkdown(m.content);
      try {
        const meta = JSON.parse(m.metadata_json || "{}");
        renderAssistantMeta(row, meta);
      } catch {
        // Ignore malformed metadata
      }
    }
  });
  loadConversations();
}

export function initConversations() {
  el("new-chat-btn").addEventListener("click", () => {
    switchView("chat");
    startNewConversation();
  });
}
