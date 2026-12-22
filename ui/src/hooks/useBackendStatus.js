import { useEffect, useState } from 'react'
import { publicApi } from '../api/backend.js'

/** The agent's mode (mock or live LLM) and which security layers are active; null while loading. */
export function useBackendStatus() {
  const [status, setStatus] = useState(null)

  useEffect(() => {
    let live = true
    publicApi
      .agentHealth()
      .then((h) => live && setStatus({ online: true, mode: h.mode, model: h.model, activeLayers: h.active_layers ?? [], disabledLayers: h.disabled_layers ?? [] }))
      .catch(() => live && setStatus({ online: false, activeLayers: [], disabledLayers: [] }))
    return () => {
      live = false
    }
  }, [])

  return status
}
