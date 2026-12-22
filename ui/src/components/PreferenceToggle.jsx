export const PREFERENCES = [
  { id: 'cheapest', label: 'Cheapest', hint: 'Lowest fare' },
  { id: 'balanced', label: 'Balanced', hint: 'Best value for the time in the air' },
  { id: 'convenient', label: 'Most convenient', hint: 'Shortest flight, sensible hours' },
]

export default function PreferenceToggle({ value, onChange, size = 'md' }) {
  const current = PREFERENCES.find((p) => p.id === value)
  return (
    <div>
      <div role="radiogroup" aria-label="What matters most" className="inline-flex rounded-full bg-chip p-1">
        {PREFERENCES.map((p) => (
          <button
            key={p.id}
            type="button"
            role="radio"
            aria-checked={value === p.id}
            onClick={() => onChange(p.id)}
            className={`rounded-full font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
              size === 'sm' ? 'px-3 py-1.5 text-[13px]' : 'px-4 py-2 text-sm'
            } ${value === p.id ? 'bg-card text-ink shadow-sm' : 'text-muted hover:text-ink'}`}
          >
            {p.label}
          </button>
        ))}
      </div>
      {size !== 'sm' && <p className="mt-2 text-[13px] text-muted">{current?.hint}</p>}
    </div>
  )
}
