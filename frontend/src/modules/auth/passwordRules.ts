/** The same rules as the server: validate_password_rules in backend/app/schemas/auth.py */
export const PASSWORD_RULES = [
  { label: '8 characters', test: (password: string) => [...password].length >= 8 },
  { label: 'A letter', test: (password: string) => /[A-Za-z]/.test(password) },
  { label: 'A number', test: (password: string) => /[0-9]/.test(password) },
]

export function isPasswordAllowed(password: string) {
  return PASSWORD_RULES.every((rule) => rule.test(password))
}
