import Icon from './Icon.jsx'

function Chip({ onClick, children, icon }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-line bg-card px-4 text-[14px] font-medium text-ink transition hover:border-accent hover:text-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      {icon && <Icon name={icon} className="h-4 w-4" />}
      {children}
    </button>
  )
}

/** Small chips that tweak the search and swap the recommendation. */
export default function RefineBar({ refine, onRefine, onClear }) {
  const active = Boolean(refine.maxPrice || refine.excludeDestinations?.length)
  return (
    <div>
      <div className="mb-2 text-[13px] font-semibold text-ink">Not quite right?</div>
      <div className="flex flex-wrap gap-2">
        <Chip icon="down" onClick={() => onRefine('cheaper')}>Find cheaper</Chip>
        <Chip icon="swap" onClick={() => onRefine('elsewhere')}>Somewhere else</Chip>
        {active && (
          <Chip icon="x" onClick={onClear}>
            Clear tweaks
          </Chip>
        )}
      </div>
    </div>
  )
}
