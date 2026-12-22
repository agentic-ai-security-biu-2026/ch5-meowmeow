/** Client for the MeowAir services, reached through the UI server's /api/proxy and /api/agent routes. */

const PROXY = '/api/proxy'
const AGENT = '/api/agent'

export class ApiError extends Error {
  constructor(status, message, code = null, layer = null) {
    super(message)
    this.status = status
    this.code = code
    this.layer = layer
  }
}

function toError(status, data) {
  const detail = data?.detail ?? data
  if (Array.isArray(detail)) return new ApiError(status, detail.map((d) => d.msg).join('; '))
  if (detail && typeof detail === 'object') return new ApiError(status, detail.message ?? detail.code ?? `Request failed (${status})`, detail.code, detail.layer)
  return new ApiError(status, typeof detail === 'string' ? detail : `Request failed (${status})`)
}

async function request(base, path, { method = 'GET', body, token } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  let res
  try {
    res = await fetch(`${base}${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new ApiError(0, 'The MeowAir services are not reachable. Are the agent and proxy running?')
  }
  if (res.status === 204) return null
  const data = await res.json().catch(() => null)
  if (!res.ok) throw toError(res.status, data)
  return data
}

/** Calls that need no session. */
export const publicApi = {
  login: (email, password) => request(PROXY, '/login', { method: 'POST', body: { email, password } }),
  flights: () => request(PROXY, '/flights'),
  agentHealth: () => request(AGENT, '/health'),
}

/** Calls made as the logged-in user; a 401 from any of them ends the session. */
export function createClient(token, onUnauthorized) {
  const authed = async (base, path, opts = {}) => {
    try {
      return await request(base, path, { ...opts, token })
    } catch (e) {
      if (e.status === 401) onUnauthorized()
      throw e
    }
  }
  return {
    me: () => authed(PROXY, '/me'),
    cards: () => authed(PROXY, '/cards'),
    bookings: () => authed(PROXY, '/bookings'),
    cancelBooking: (bookingId) => authed(PROXY, `/bookings/${bookingId}`, { method: 'DELETE' }),
    logout: () => authed(PROXY, '/logout', { method: 'POST' }),
    bookFlight: (order) => authed(AGENT, '/api/v1/book-flight', { method: 'POST', body: order }),
  }
}
