import { useCallback, useRef, useState } from 'react'

const newKey = () => globalThis.crypto?.randomUUID?.() ?? `ui-${Date.now()}-${Math.random().toString(36).slice(2)}`

/**
 * Asks the agent to book one order. The idempotency key is fixed for the lifetime of the
 * component, so retrying after a timeout cannot create a second booking (Layer L4).
 */
export function useAgentBooking(api) {
  const key = useRef(newKey())
  const [state, setState] = useState({ busy: false, result: null, error: null })

  const book = useCallback(
    async (order) => {
      setState({ busy: true, result: null, error: null })
      try {
        const result = await api.bookFlight({ ...order, idempotency_key: key.current })
        setState({ busy: false, result, error: null })
        return result
      } catch (error) {
        setState({ busy: false, result: null, error })
        return null
      }
    },
    [api],
  )

  return { ...state, book }
}
