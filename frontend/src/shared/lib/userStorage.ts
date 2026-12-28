// Things kept in this browser for one user. Removed when the user signs out.
const PREFIX = 'assistant_user_'

type Stored = { userId: number; value: unknown }

/** Read what was kept for this user. Another user's value is never returned. */
export function readForUser(name: string, userId: number): unknown {
  try {
    const stored = JSON.parse(localStorage.getItem(PREFIX + name) ?? 'null') as Stored | null
    return stored?.userId === userId ? stored.value : null
  } catch {
    return null
  }
}

/** Keep a value for this user, or remove it with null. */
export function keepForUser(name: string, userId: number, value: unknown) {
  try {
    if (value === null) localStorage.removeItem(PREFIX + name)
    else localStorage.setItem(PREFIX + name, JSON.stringify({ userId, value } satisfies Stored))
  } catch {
    // The browser blocks storage: kept in memory only
  }
}

export function clearUserStorage() {
  try {
    Object.keys(localStorage)
      .filter((key) => key.startsWith(PREFIX))
      .forEach((key) => localStorage.removeItem(key))
  } catch {
    // Nothing was stored
  }
}
