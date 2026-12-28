/** A failed request. The message is written for the user. */
export class ApiError extends Error {
  /** The HTTP status, or 0 when the server could not be reached. */
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const UNREACHABLE = "Can't reach the server. Check your connection and try again."
const UNKNOWN = 'Something went wrong. Please try again.'

export function unreachable() {
  return new ApiError(0, UNREACHABLE)
}

/**
 * Read FastAPI's error. "detail" is a text for our own errors, and a list for
 * input that has the wrong shape (422).
 */
export async function errorFromResponse(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null)
  const detail = isObject(body) ? body.detail : null

  if (typeof detail === 'string' && detail) return new ApiError(response.status, detail)
  if (Array.isArray(detail) && isObject(detail[0]) && typeof detail[0].msg === 'string') {
    return new ApiError(response.status, detail[0].msg.replace(/^Value error, /, ''))
  }
  // 502-504 without our own text come from a server in front of the API that cannot reach it
  const isGateway = response.status >= 502 && response.status <= 504
  return new ApiError(response.status, isGateway ? UNREACHABLE : UNKNOWN)
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}
