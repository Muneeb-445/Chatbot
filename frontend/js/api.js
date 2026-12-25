const TOKEN_KEY = "assistant_access_token";
let memoryToken = sessionStorage.getItem(TOKEN_KEY) || null;

let onUnauthorized = () => {};

// Called whenever the server rejects the session
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

export function notifyUnauthorized() {
  onUnauthorized();
}

export function setToken(token) {
  memoryToken = token;
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
}

export function getToken() {
  return memoryToken || sessionStorage.getItem(TOKEN_KEY);
}

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...options, headers });
  if (res.status === 401 && path !== "/api/auth/login" && path !== "/api/auth/register") {
    onUnauthorized();
    throw new Error("Your session expired. Please sign in again.");
  }
  return res;
}
