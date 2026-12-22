/**
 * A simple route line: origin → (stops) → destination, drawn as an arc.
 * `stops` is a list of airport codes shown as dots on the arc.
 */
export default function RouteArc({ from, to, stops = [], animate = false, className = '' }) {
  const W = 320
  const H = 96
  const x0 = 24
  const x1 = W - 24
  const y = 70
  const peak = 14
  const path = `M ${x0} ${y} Q ${W / 2} ${peak - 30} ${x1} ${y}`
  // point on the quadratic curve at t
  const at = (t) => {
    const cx = W / 2
    const cy = peak - 30
    return { x: (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1, y: (1 - t) ** 2 * y + 2 * (1 - t) * t * cy + t ** 2 * y }
  }
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className={className} role="img" aria-label={`Route ${from} to ${to}${stops.length ? ` via ${stops.join(', ')}` : ', nonstop'}`}>
      <path d={path} fill="none" stroke="currentColor" strokeOpacity="0.25" strokeWidth="2" />
      <path d={path} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" strokeDasharray={animate ? undefined : '6 6'} className={animate ? 'route-draw' : ''} />
      {stops.map((s, i) => {
        const p = at((i + 1) / (stops.length + 1))
        return (
          <g key={s + i}>
            <circle cx={p.x} cy={p.y} r="5" fill="var(--card)" stroke="var(--brown)" strokeWidth="2.5" />
            <text x={p.x} y={p.y - 11} textAnchor="middle" fontSize="11" fontWeight="700" fill="var(--brown)">{s}</text>
          </g>
        )
      })}
      <circle cx={x0} cy={y} r="6" fill="currentColor" />
      <circle cx={x1} cy={y} r="6" fill="var(--accent)" />
      <text x={x0} y={y + 18} textAnchor="middle" fontSize="12" fontWeight="800" fill="currentColor">{from}</text>
      <text x={x1} y={y + 18} textAnchor="middle" fontSize="12" fontWeight="800" fill="currentColor">{to}</text>
    </svg>
  )
}
