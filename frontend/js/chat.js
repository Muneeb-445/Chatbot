import { getToken, notifyUnauthorized } from "./api.js";
import { loadConversations } from "./conversations.js";
import { uploadPdfFile } from "./documents.js";
import { el } from "./dom.js";
import { renderSafeMarkdown } from "./markdown.js";
import {
  appendConfirmationBar,
  appendTaskCard,
  appendUserBubble,
  createAssistantBubble,
  renderAssistantMeta,
} from "./messages.js";
import { state } from "./state.js";

function setStreamingState(streaming) {
  el("chat-send-btn").classList.toggle("hidden", streaming);
  el("chat-stop-btn").classList.toggle("hidden", !streaming);
  el("chat-input").disabled = streaming;
}

async function sendChatMessage(messageText) {
  const trimmed = messageText.trim();
  if (!trimmed) return;

  el("chat-retry-banner").classList.add("hidden");
  state.lastFailedMessage = "";
  appendUserBubble(trimmed);

  const { row, bubble } = createAssistantBubble();
  let fullText = "";

  state.streamController = new AbortController();
  setStreamingState(true);

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getToken()}`,
      },
      body: JSON.stringify({
        conversation_id: state.currentConversationId,
        message: trimmed,
      }),
      signal: state.streamController.signal,
    });

    if (res.status === 401) {
      notifyUnauthorized();
      return;
    }

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "Failed to send message.");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";

      for (const frame of frames) {
        let eventType = "message";
        let dataLine = "";
        for (const line of frame.split("\n")) {
          if (line.startsWith("event: ")) eventType = line.slice(7).trim();
          else if (line.startsWith("data: ")) dataLine = line.slice(6);
        }
        if (!dataLine) continue;
        const payload = JSON.parse(dataLine);

        if (eventType === "conversation") {
          state.currentConversationId = payload.id;
          el("chat-title").textContent = payload.title;
          loadConversations();
        } else if (eventType === "step") {
          let stepEl = row.querySelector(".step-indicator");
          if (!stepEl) {
            stepEl = document.createElement("div");
            stepEl.className = "step-indicator";
            row.insertBefore(stepEl, bubble);
          }
          stepEl.textContent = payload.label;
        } else if (eventType === "token") {
          row.querySelector(".step-indicator")?.remove(); // that step is over
          fullText += payload.text || "";
          bubble.innerHTML = renderSafeMarkdown(fullText);
          el("chat-feed").scrollTop = el("chat-feed").scrollHeight;
        } else if (eventType === "task_created") {
          appendTaskCard(row, payload.task);
        } else if (eventType === "confirmation") {
          appendConfirmationBar(row, payload);
        } else if (eventType === "error") {
          throw new Error(payload.message || "Assistant error.");
        } else if (eventType === "done") {
          const stepEl = row.querySelector(".step-indicator");
          if (stepEl) stepEl.remove();
          if (Array.isArray(payload.citations) && payload.citations.length > 0) {
            renderAssistantMeta(row, { citations: payload.citations });
          }
          if (!fullText) bubble.innerHTML = renderSafeMarkdown("(Done)");
        }
      }
    }
  } catch (err) {
    if (err.name === "AbortError") {
      if (!fullText) bubble.innerHTML = renderSafeMarkdown("*Stopped.*");
    } else {
      row.remove();
      state.lastFailedMessage = trimmed;
      el("chat-error-text").textContent = err.message || "Connection error.";
      el("chat-retry-banner").classList.remove("hidden");
    }
  } finally {
    state.streamController = null;
    setStreamingState(false);
    el("chat-input").focus();
  }
}

export function initChat() {
  el("chat-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = el("chat-input").value;
    if (!text.trim()) return;
    el("chat-input").value = "";
    el("chat-input").style.height = "auto";
    sendChatMessage(text);
  });

  el("chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      el("chat-form").requestSubmit();
    }
  });

  el("chat-input").addEventListener("input", () => {
    const inp = el("chat-input");
    inp.style.height = "auto";
    inp.style.height = Math.min(inp.scrollHeight, 160) + "px";
  });

  el("chat-stop-btn").addEventListener("click", () => {
    if (state.streamController) state.streamController.abort();
  });

  el("chat-retry-btn").addEventListener("click", () => {
    if (state.lastFailedMessage) sendChatMessage(state.lastFailedMessage);
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => sendChatMessage(chip.dataset.prompt || ""));
  });

  el("chat-attach-btn").addEventListener("click", () => {
    el("chat-pdf-input").click();
  });

  el("chat-pdf-input").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await uploadPdfFile(file);
    e.target.value = "";
  });
}
