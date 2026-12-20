(() => {
  const TOKEN_KEY = "assistant_access_token";
  let memoryToken = sessionStorage.getItem(TOKEN_KEY) || null;
  let currentUser = null;
  let authMode = "login";
  let currentConversationId = null;
  let streamController = null;
  let lastFailedMessage = "";

  const el = (id) => document.getElementById(id);

  function setToken(token) {
    memoryToken = token;
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  }

  function getToken() {
    return memoryToken || sessionStorage.getItem(TOKEN_KEY);
  }

  function resetChatView() {
    currentConversationId = null;
    lastFailedMessage = "";
    el("chat-title").textContent = "New conversation";
    el("chat-feed").querySelectorAll(".msg-row").forEach((row) => row.remove());
    el("chat-empty").classList.remove("hidden");
    el("chat-retry-banner").classList.add("hidden");
    el("chat-input").value = "";
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderSafeMarkdown(rawText) {
    let source = String(rawText || "")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/?(p|div)>/gi, "\n")
      .replace(/<h1[^>]*>([\s\S]*?)<\/h1>/gi, "\n# $1\n")
      .replace(/<h2[^>]*>([\s\S]*?)<\/h2>/gi, "\n## $1\n")
      .replace(/<h3[^>]*>([\s\S]*?)<\/h3>/gi, "\n### $1\n");

    const escaped = escapeHtml(source);
    const codeBlocks = [];
    let text = escaped.replace(/```([\s\S]*?)```/g, (_m, code) => {
      const idx = codeBlocks.length;
      codeBlocks.push(`<pre><code>${code.trim()}</code></pre>`);
      return `@@CODEBLOCK_${idx}@@`;
    });

    text = text.replace(/`([^`\n]+)`/g, "<code>$1</code>");
    text = text.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
    text = text.replace(/\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

    const lines = text.split("\n");
    const htmlParts = [];
    let inList = false;
    let listType = "";
    let inBlockquote = false;

    const closeList = () => {
      if (inList) {
        htmlParts.push(`</${listType}>`);
        inList = false;
        listType = "";
      }
    };
    const closeBlockquote = () => {
      if (inBlockquote) {
        htmlParts.push("</blockquote>");
        inBlockquote = false;
      }
    };

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const trimmed = line.trim();
      if (!trimmed) {
        closeList();
        closeBlockquote();
        continue;
      }

      if (trimmed.startsWith("@@CODEBLOCK_")) {
        closeList();
        closeBlockquote();
        htmlParts.push(trimmed);
        continue;
      }

      const tableSeparator = (lines[i + 1] || "").trim();
      const isTableSeparator = /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(tableSeparator);
      if (trimmed.includes("|") && isTableSeparator) {
        closeList();
        closeBlockquote();

        const splitTableRow = (row) => row
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((cell) => cell.trim());

        const headers = splitTableRow(trimmed);
        htmlParts.push("<table><thead><tr>");
        headers.forEach((header) => htmlParts.push(`<th>${header}</th>`));
        htmlParts.push("</tr></thead><tbody>");

        i += 2;
        while (i < lines.length) {
          const row = lines[i].trim();
          if (!row.includes("|")) break;
          const cells = splitTableRow(row);
          htmlParts.push("<tr>");
          headers.forEach((_header, idx) => htmlParts.push(`<td>${cells[idx] || ""}</td>`));
          htmlParts.push("</tr>");
          i++;
        }
        i--;
        htmlParts.push("</tbody></table>");
        continue;
      }

      const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
      if (headingMatch) {
        closeList();
        closeBlockquote();
        const level = headingMatch[1].length;
        htmlParts.push(`<h${level}>${headingMatch[2]}</h${level}>`);
        continue;
      }

      if (/^([-*_])\s*\1\s*\1+$/.test(trimmed)) {
        closeList();
        closeBlockquote();
        htmlParts.push("<hr>");
        continue;
      }

      const bulletMatch = trimmed.match(/^[-+*]\s+(.+)$/);
      if (bulletMatch) {
        closeBlockquote();
        if (!inList || listType !== "ul") {
          closeList();
          htmlParts.push("<ul>");
          inList = true;
          listType = "ul";
        }
        htmlParts.push(`<li>${bulletMatch[1]}</li>`);
        continue;
      }

      const orderedMatch = trimmed.match(/^(\d+)[.)]\s+(.+)$/);
      if (orderedMatch) {
        closeBlockquote();
        if (!inList || listType !== "ol") {
          closeList();
          htmlParts.push("<ol>");
          inList = true;
          listType = "ol";
        }
        htmlParts.push(`<li>${orderedMatch[2]}</li>`);
        continue;
      }

      if (trimmed.startsWith("&gt; ") || trimmed.startsWith("> ")) {
        closeList();
        if (!inBlockquote) {
          htmlParts.push("<blockquote>");
          inBlockquote = true;
        }
        htmlParts.push(`<p>${trimmed.replace(/^(&gt;|>)\s*/, "")}</p>`);
        continue;
      }

      closeList();
      closeBlockquote();
      htmlParts.push(`<p>${trimmed}</p>`);
    }
    closeList();
    closeBlockquote();

    let finalHtml = htmlParts.join("");
    codeBlocks.forEach((block, idx) => {
      finalHtml = finalHtml.replace(`@@CODEBLOCK_${idx}@@`, block);
    });
    return finalHtml || "<p></p>";
  }

  function showToast(message, type = "info") {
    const container = el("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
  }

  async function apiFetch(path, options = {}) {
    const headers = new Headers(options.headers || {});
    const token = getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const res = await fetch(path, { ...options, headers });
    if (res.status === 401 && path !== "/api/auth/login" && path !== "/api/auth/register") {
      handleUnauthorized();
      throw new Error("Your session expired. Please sign in again.");
    }
    return res;
  }

  function handleUnauthorized() {
    if (streamController) {
      streamController.abort();
      streamController = null;
    }
    setToken(null);
    currentUser = null;
    resetChatView();
    el("recent-conversations").innerHTML = "";
    el("sidebar-email").textContent = "";
    el("app-shell").classList.add("hidden");
    el("auth-screen").classList.remove("hidden");
    el("auth-email").focus();
  }

  function setAuthMode(mode) {
    authMode = mode;
    const isReg = mode === "register";
    el("tab-login").classList.toggle("active", !isReg);
    el("tab-register").classList.toggle("active", isReg);
    el("tab-login").setAttribute("aria-selected", String(!isReg));
    el("tab-register").setAttribute("aria-selected", String(isReg));
    el("pw-rules").classList.toggle("hidden", !isReg);
    el("confirm-field").classList.toggle("hidden", !isReg);
    el("auth-password").setAttribute("autocomplete", isReg ? "new-password" : "current-password");
    el("auth-submit-text").textContent = isReg ? "Create account" : "Sign in";
    clearAuthErrors();
  }

  function clearAuthErrors() {
    el("auth-error").classList.add("hidden");
    el("email-error").classList.add("hidden");
    el("password-error").classList.add("hidden");
    el("confirm-error").classList.add("hidden");
  }

  function updatePasswordHints() {
    const pw = el("auth-password").value;
    el("rule-len").classList.toggle("met", pw.length >= 8);
    el("rule-letter").classList.toggle("met", /[A-Za-z]/.test(pw));
    el("rule-num").classList.toggle("met", /\d/.test(pw));
  }

  async function handleAuthSubmit(e) {
    e.preventDefault();
    clearAuthErrors();

    const email = el("auth-email").value.trim();
    const password = el("auth-password").value;
    const confirm = el("auth-confirm").value;

    if (!email) {
      el("email-error").textContent = "Please enter your email address.";
      el("email-error").classList.remove("hidden");
      return;
    }

    if (authMode === "register") {
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        el("password-error").textContent = "Use at least 8 characters with a letter and a number.";
        el("password-error").classList.remove("hidden");
        return;
      }
      if (password !== confirm) {
        el("confirm-error").textContent = "Passwords do not match.";
        el("confirm-error").classList.remove("hidden");
        return;
      }
    } else if (!password) {
      el("password-error").textContent = "Please enter your password.";
      el("password-error").classList.remove("hidden");
      return;
    }

    el("auth-submit").disabled = true;
    el("auth-spinner").classList.remove("hidden");

    try {
      const endpoint = authMode === "register" ? "/api/auth/register" : "/api/auth/login";
      const res = await apiFetch(endpoint, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        const detail = typeof data.detail === "string"
          ? data.detail
          : Array.isArray(data.detail)
          ? data.detail[0]?.msg || "Please check your details."
          : "Unable to sign in.";
        el("auth-error").textContent = detail;
        el("auth-error").classList.remove("hidden");
        return;
      }

      setToken(data.access_token);
      currentUser = data.user;
      el("auth-password").value = "";
      el("auth-confirm").value = "";
      await enterApp();
    } catch (err) {
      el("auth-error").textContent = err.message || "Network error. Please try again.";
      el("auth-error").classList.remove("hidden");
    } finally {
      el("auth-submit").disabled = false;
      el("auth-spinner").classList.add("hidden");
    }
  }

  async function enterApp() {
    resetChatView();
    el("recent-conversations").innerHTML = "";
    el("auth-screen").classList.add("hidden");
    el("app-shell").classList.remove("hidden");
    el("sidebar-email").textContent = currentUser.email;
    switchView("chat");
    await loadConversations();
    try {
      const res = await apiFetch("/api/health");
      if (res.ok) {
        const health = await res.json();
        el("settings-mode-line").textContent =
          health.llm_mode === "groq"
            ? "Connected to Groq API."
            : "Running in offline Mock mode (no API key required).";
      }
    } catch {
      // Ignore
    }
  }

  function switchView(viewName) {
    document.querySelectorAll(".view").forEach((v) => v.classList.add("hidden"));
    const target = el(`view-${viewName}`);
    if (target) target.classList.remove("hidden");

    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });

    if (viewName === "settings") {
      loadMemories();
    } else if (viewName === "notes" && window._loadNotes) {
      window._loadNotes();
    } else if (viewName === "documents" && window._loadDocuments) {
      window._loadDocuments();
    } else if (viewName === "tasks" && window._loadTasks) {
      window._loadTasks();
    }
  }

  function applyTheme(theme) {
    if (theme === "system") {
      document.documentElement.removeAttribute("data-theme");
    } else {
      document.documentElement.setAttribute("data-theme", theme);
    }
    localStorage.setItem("assistant_theme", theme);
    el("theme-select").value = theme;
  }

  async function loadConversations() {
    const userId = currentUser?.id;
    const res = await apiFetch("/api/conversations");
    if (!res.ok || currentUser?.id !== userId) return;
    const convs = await res.json();
    const list = el("recent-conversations");
    list.innerHTML = "";

    convs.forEach((c) => {
      const item = document.createElement("div");
      item.className = `recent-item ${c.id === currentConversationId ? "active" : ""}`;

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
        if (currentConversationId === c.id) startNewConversation();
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
    const userId = currentUser?.id;
    const res = await apiFetch(`/api/conversations/${convId}`);
    if (!res.ok || currentUser?.id !== userId) return;
    const conv = await res.json();
    currentConversationId = conv.id;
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

  function appendUserBubble(text) {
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

  function createAssistantBubble() {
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

  function renderAssistantMeta(row, meta) {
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

  function appendTaskCard(row, task) {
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

  function appendConfirmationBar(row, payload) {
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

  function setStreamingState(streaming) {
    el("chat-send-btn").classList.toggle("hidden", streaming);
    el("chat-stop-btn").classList.toggle("hidden", !streaming);
    el("chat-input").disabled = streaming;
  }

  async function sendChatMessage(messageText) {
    const trimmed = messageText.trim();
    if (!trimmed) return;

    el("chat-retry-banner").classList.add("hidden");
    lastFailedMessage = "";
    appendUserBubble(trimmed);

    const { row, bubble } = createAssistantBubble();
    let fullText = "";

    streamController = new AbortController();
    setStreamingState(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({
          conversation_id: currentConversationId,
          message: trimmed,
        }),
        signal: streamController.signal,
      });

      if (res.status === 401) {
        handleUnauthorized();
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
            currentConversationId = payload.id;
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
        lastFailedMessage = trimmed;
        el("chat-error-text").textContent = err.message || "Connection error.";
        el("chat-retry-banner").classList.remove("hidden");
      }
    } finally {
      streamController = null;
      setStreamingState(false);
      el("chat-input").focus();
    }
  }

  async function bootstrap() {
    const savedTheme = localStorage.getItem("assistant_theme") || "system";
    applyTheme(savedTheme);

    el("tab-login").addEventListener("click", () => setAuthMode("login"));
    el("tab-register").addEventListener("click", () => setAuthMode("register"));
    el("auth-password").addEventListener("input", updatePasswordHints);
    el("auth-form").addEventListener("submit", handleAuthSubmit);

    el("toggle-pw").addEventListener("click", () => {
      const input = el("auth-password");
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      el("toggle-pw").textContent = isHidden ? "Hide" : "Show";
    });

    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    el("new-chat-btn").addEventListener("click", () => {
      switchView("chat");
      startNewConversation();
    });

    el("theme-select").addEventListener("change", (e) => applyTheme(e.target.value));

    el("clear-memories-btn").addEventListener("click", async () => {
      if (!window.confirm("Clear all saved memories? This cannot be undone.")) return;
      const res = await apiFetch("/api/memories", { method: "DELETE" });
      if (res.ok) {
        await loadMemories();
        showToast("All memories cleared.", "success");
      }
    });

    el("logout-btn").addEventListener("click", async () => {
      try {
        await apiFetch("/api/auth/logout", { method: "POST" });
      } catch {
        // Ignore
      }
      handleUnauthorized();
      showToast("Signed out.", "success");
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
      if (streamController) streamController.abort();
    });

    el("chat-retry-btn").addEventListener("click", () => {
      if (lastFailedMessage) sendChatMessage(lastFailedMessage);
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

    // Notes wiring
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

    window._loadNotes = loadNotes;

    // Documents wiring
    let docPollTimer = null;

    async function uploadPdfFile(file) {
      const form = new FormData();
      form.append("file", file);
      showToast(`Uploading ${file.name}...`, "info");
      const res = await apiFetch("/api/documents", { method: "POST", body: form });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast(data.detail || "Upload failed.", "error");
        return;
      }
      showToast(`${file.name} uploaded and processing.`, "success");
      loadDocuments();
    }

    async function loadDocuments() {
      const res = await apiFetch("/api/documents");
      if (!res.ok) return;
      const docs = await res.json();
      const list = el("doc-list");
      const empty = el("doc-empty");
      list.innerHTML = "";

      if (docs.length === 0) {
        empty.classList.remove("hidden");
        return;
      }
      empty.classList.add("hidden");

      let anyProcessing = false;
      docs.forEach((d) => {
        if (d.status === "uploading" || d.status === "processing") anyProcessing = true;

        const row = document.createElement("div");
        row.className = "doc-row";

        const info = document.createElement("div");
        info.className = "doc-info";
        const name = document.createElement("div");
        name.className = "doc-name";
        name.textContent = d.filename;
        const meta = document.createElement("div");
        meta.className = "doc-meta";
        const sizeKb = Math.max(1, Math.round(d.file_size / 1024));
        meta.textContent = d.error_message
          ? d.error_message
          : `${sizeKb} KB${d.page_count ? ` · ${d.page_count} pages` : ""}`;
        info.appendChild(name);
        info.appendChild(meta);

        const right = document.createElement("div");
        right.style.display = "flex";
        right.style.alignItems = "center";
        right.style.gap = "8px";

        const badge = document.createElement("span");
        badge.className = `status-badge status-${d.status}`;
        badge.textContent = d.status;
        right.appendChild(badge);

        if (d.status === "ready") {
          const askBtn = document.createElement("button");
          askBtn.className = "btn btn-sm";
          askBtn.type = "button";
          askBtn.textContent = "Ask about this";
          askBtn.addEventListener("click", () => {
            switchView("chat");
            el("chat-input").value = `Summarize ${d.filename} and highlight key points.`;
            el("chat-input").focus();
          });
          right.appendChild(askBtn);
        }

        const delBtn = document.createElement("button");
        delBtn.className = "btn btn-sm";
        delBtn.type = "button";
        delBtn.textContent = "Delete";
        delBtn.addEventListener("click", async () => {
          const dRes = await apiFetch(`/api/documents/${d.id}`, { method: "DELETE" });
          if (dRes.ok) {
            showToast("Document deleted.", "success");
            loadDocuments();
          }
        });
        right.appendChild(delBtn);

        row.appendChild(info);
        row.appendChild(right);
        list.appendChild(row);
      });

      if (docPollTimer) clearTimeout(docPollTimer);
      if (anyProcessing) {
        docPollTimer = setTimeout(loadDocuments, 1500);
      }
    }

    el("doc-dropzone").addEventListener("click", () => el("doc-file-input").click());
    el("doc-file-input").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (file) await uploadPdfFile(file);
      e.target.value = "";
    });
    el("doc-dropzone").addEventListener("dragover", (e) => {
      e.preventDefault();
      el("doc-dropzone").classList.add("dragover");
    });
    el("doc-dropzone").addEventListener("dragleave", () => {
      el("doc-dropzone").classList.remove("dragover");
    });
    el("doc-dropzone").addEventListener("drop", async (e) => {
      e.preventDefault();
      el("doc-dropzone").classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (file) await uploadPdfFile(file);
    });

    window._loadDocuments = loadDocuments;

    // Tasks wiring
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

    window._loadTasks = loadTasks;

    if (getToken()) {
      try {
        const res = await apiFetch("/api/auth/me");
        if (res.ok) {
          currentUser = await res.json();
          await enterApp();
          return;
        }
      } catch {
        // Fall through to auth screen
      }
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
