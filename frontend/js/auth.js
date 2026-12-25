import { apiFetch, setToken } from "./api.js";
import { loadConversations, resetChatView } from "./conversations.js";
import { el, showToast } from "./dom.js";
import { switchView } from "./navigation.js";
import { state } from "./state.js";

let authMode = "login";

export function handleUnauthorized() {
  if (state.streamController) {
    state.streamController.abort();
    state.streamController = null;
  }
  setToken(null);
  state.currentUser = null;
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
    state.currentUser = data.user;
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
  el("sidebar-email").textContent = state.currentUser.email;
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

// Resume the previous session if its token is still valid
export async function restoreSession() {
  try {
    const res = await apiFetch("/api/auth/me");
    if (res.ok) {
      state.currentUser = await res.json();
      await enterApp();
    }
  } catch {
    // Stay on the auth screen
  }
}

export function initAuth() {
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

  el("logout-btn").addEventListener("click", async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // Ignore
    }
    handleUnauthorized();
    showToast("Signed out.", "success");
  });
}
