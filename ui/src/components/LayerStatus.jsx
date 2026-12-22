export const LAYER_NAMES = {
  L1: 'Session & ownership',
  L2: 'Egress isolation',
  L3: 'Tool policy',
  L4: 'Purchase guard',
  L5: 'Output DLP',
  L6: 'Prompt guard',
  L7: 'Audit trail',
}

/** Header badge: agent mode and how many layers are on. */
export function StatusBadge({ status }) {
  if (!status) return null
  if (!status.online) return <span className="rounded-full bg-danger-bg px-2 py-0.5 text-[11px] font-medium text-danger">Agent offline</span>
  const on = status.activeLayers.length
  return (
    <span title={status.activeLayers.map((l) => `${l} ${LAYER_NAMES[l]}`).join('\n')} className="hidden items-center gap-1.5 sm:inline-flex">
      <span className="rounded-full bg-chip px-2 py-0.5 text-[11px] font-medium text-muted">
        {status.mode === 'mock' ? 'Mock LLM' : 'Live LLM'}
      </span>
      <span className="rounded-full bg-accent-soft px-2 py-0.5 text-[11px] font-medium text-accent">
        {on}/7 layers
      </span>
    </span>
  )
}

/** One chip per layer, coloured by whether it was active for a request. */
export function LayerChips({ active }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {Object.entries(LAYER_NAMES).map(([id, name]) => {
        const on = active.includes(id)
        return (
          <span key={id} title={name} className={`rounded-full px-2.5 py-1 text-[12px] font-medium ${on ? 'bg-accent-soft text-accent' : 'bg-chip text-muted line-through'}`}>
            {id} {name}
          </span>
        )
      })}
    </div>
  )
}
