import { useCallback, useMemo, useState } from 'react'
import { createClient, publicApi } from '../api/backend.js'

const KEY = 'meowair.session'

function readStored() {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY))
    return s?.token && s.expiresAt > Date.now() ? s : null
  } catch {
    return null
  }
}

function store(session) {
  try {
    if (session) sessionStorage.setItem(KEY, JSON.stringify(session))
    else sessionStorage.removeItem(KEY)
  } catch {
    /* storage unavailable: the session lives only in memory */
  }
}

/** Proxy login session for this browser tab; `api` is null until the user signs in. */
export function useSession() {
  const [session, setSession] = useState(readStored)
  const [notice, setNotice] = useState(null)

  const end = useCallback((message = null) => {
    store(null)
    setSession(null)
    setNotice(message)
  }, [])

  const api = useMemo(
    () => (session ? createClient(session.token, () => end('Your session expired. Please sign in again.')) : null),
    [session, end],
  )

  const login = useCallback(async (email, password) => {
    const { token, expires_in } = await publicApi.login(email, password)
    const next = { token, expiresAt: Date.now() + expires_in * 1000 }
    store(next)
    setSession(next)
    setNotice(null)
  }, [])

  const logout = useCallback(async () => {
    await api?.logout().catch(() => {})
    end()
  }, [api, end])

  return { api, login, logout, notice }
}
