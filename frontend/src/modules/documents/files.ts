const KB = 1024
const MB = KB * 1024

/** The limit of the server: MAX_UPLOAD_MB in backend/app/core/config.py */
export const MAX_UPLOAD_MB = 20

/** Why the server would refuse this file, or null. Checked first, to not send 20 MB for nothing. */
export function findFileProblem({ name, size }: File): string | null {
  if (!name.toLowerCase().endsWith('.pdf')) return 'Only PDF files can be added.'
  if (size === 0) return 'This file is empty.'
  if (size > MAX_UPLOAD_MB * MB) return `This file is larger than ${MAX_UPLOAD_MB} MB.`
  return null
}

/** "24 KB" or "1.8 MB" */
export function formatSize(bytes: number) {
  if (bytes >= MB) return `${(bytes / MB).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / KB))} KB`
}
