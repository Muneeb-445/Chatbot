/** A time to wait, such as "about 19 min" or "about 5 h 40 min". */
export function formatWait(milliseconds: number) {
  const minutes = Math.ceil(milliseconds / 60_000)
  if (minutes <= 1) return 'about a minute'
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  const parts = [hours > 0 && `${hours} h`, rest > 0 && `${rest} min`]
  return `about ${parts.filter(Boolean).join(' ')}`
}
