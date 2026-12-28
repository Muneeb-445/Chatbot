// The same name as in the old frontend
const STORAGE_KEY = 'assistant_access_token'

let token: string | null = readStored()

function readStored() {
  try {
    return sessionStorage.getItem(STORAGE_KEY)
  } catch {
    return null // the browser blocks storage: the session lasts until the page is closed
  }
}

export function getToken() {
  return token
}

export function setToken(next: string | null) {
  token = next
  try {
    if (next) sessionStorage.setItem(STORAGE_KEY, next)
    else sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // Kept in memory only
  }
}
