import { useId } from 'react'

/** Shared stylized MeowAir aviator cat centered around (0, 0), facing right. */
function CatSprite({ withTrail = false }) {
  return (
    <g>
      {withTrail && (
        <g className="cat-sparkle" strokeLinecap="round">
          <line x1="-54" y1="-2" x2="-40" y2="-2" stroke="var(--card)" strokeWidth="2.4" opacity="0.9" />
          <line x1="-62" y1="5" x2="-45" y2="5" stroke="var(--card)" strokeWidth="2" opacity="0.7" />
          <path d="M -52 -13 l 1.6 3.6 3.6 1.6 -3.6 1.6 -1.6 3.6 -1.6 -3.6 -3.6 -1.6 3.6 -1.6 z" fill="var(--accent)" opacity="0.85" />
          <circle cx="-44" cy="12" r="2.1" fill="var(--card)" opacity="0.85" />
        </g>
      )}

      {/* Fluttering cape */}
      <path
        className="cat-cape"
        d="M 8 -5 C -8 -14, -22 -12, -37 -6 L -31 1 L -36 7 C -21 6, -7 5, 8 1 Z"
        fill="var(--accent)"
        stroke="var(--ink)"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />

      {/* Tail */}
      <path
        className="cat-tail"
        d="M -23 4 Q -36 0 -35 -10"
        fill="none"
        stroke="var(--ink)"
        strokeWidth="6.5"
        strokeLinecap="round"
      />
      <path
        className="cat-tail"
        d="M -23 4 Q -36 0 -35 -10"
        fill="none"
        stroke="var(--card)"
        strokeWidth="3.2"
        strokeLinecap="round"
      />

      {/* Back legs */}
      <path d="M -21 10 L -31 14" stroke="var(--ink)" strokeWidth="6.5" strokeLinecap="round" />
      <path d="M -21 10 L -31 14" stroke="var(--card)" strokeWidth="3.2" strokeLinecap="round" />

      {/* Body */}
      <ellipse cx="-3" cy="5" rx="21" ry="11" fill="var(--card)" stroke="var(--ink)" strokeWidth="2.3" />
      {/* Tabby back stripes */}
      <path d="M -14 -4 Q -12 1 -14 3" fill="none" stroke="var(--brown)" strokeWidth="2.8" strokeLinecap="round" />
      <path d="M -7 -5.5 Q -5 0 -7 3" fill="none" stroke="var(--brown)" strokeWidth="2.8" strokeLinecap="round" />
      <path d="M 0 -5.5 Q 2 -1 0 2" fill="none" stroke="var(--brown)" strokeWidth="2.5" strokeLinecap="round" />

      {/* Outstretched front paws */}
      <path d="M 10 8 L 25 10" stroke="var(--ink)" strokeWidth="6.2" strokeLinecap="round" />
      <path d="M 10 8 L 25 10" stroke="var(--card)" strokeWidth="3" strokeLinecap="round" />
      <path d="M 12 3 L 28 1" stroke="var(--ink)" strokeWidth="6.5" strokeLinecap="round" />
      <path d="M 12 3 L 28 1" stroke="var(--card)" strokeWidth="3.2" strokeLinecap="round" />

      {/* Scarf knot */}
      <ellipse cx="10" cy="0" rx="5.2" ry="3.2" fill="var(--accent)" stroke="var(--ink)" strokeWidth="1.6" />

      {/* Ears */}
      <path d="M 7 -13 L 10 -25 L 17 -16 Z" fill="var(--card)" stroke="var(--ink)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M 10.2 -15 L 11.4 -21 L 15 -16.2 Z" fill="var(--accent-soft)" />
      <path d="M 17 -16 L 23 -25 L 26 -13 Z" fill="var(--card)" stroke="var(--ink)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M 18.8 -16 L 22.3 -21 L 24 -14.8 Z" fill="var(--accent-soft)" />

      {/* Head */}
      <ellipse cx="17" cy="-6" rx="12.5" ry="11" fill="var(--card)" stroke="var(--ink)" strokeWidth="2.3" />

      {/* Aviator goggles */}
      <line x1="5" y1="-8.5" x2="29" y2="-8.5" stroke="var(--brown)" strokeWidth="2.6" strokeLinecap="round" />
      <circle cx="14.5" cy="-7.5" r="4.6" fill="var(--sea)" stroke="var(--brown)" strokeWidth="2" />
      <circle cx="24" cy="-7.5" r="4.2" fill="var(--sea)" stroke="var(--brown)" strokeWidth="2" />
      <line x1="12.6" y1="-9.5" x2="15.2" y2="-6.2" stroke="var(--card)" strokeWidth="1.4" strokeLinecap="round" />
      <line x1="22.4" y1="-9.3" x2="24.6" y2="-6.4" stroke="var(--card)" strokeWidth="1.4" strokeLinecap="round" />

      {/* Nose & cheerful smile */}
      <path d="M 19.6 -1.8 L 22.6 -1.8 L 21.1 -0.1 Z" fill="var(--accent)" />
      <path d="M 18.5 1.4 Q 20 2.8 21.1 0.8 Q 22.2 2.8 23.8 1.4" fill="none" stroke="var(--ink)" strokeWidth="1.4" strokeLinecap="round" />

      {/* Whiskers */}
      <line x1="26" y1="-0.8" x2="32.5" y2="-2.2" stroke="var(--ink)" strokeWidth="1.1" strokeLinecap="round" opacity="0.7" />
      <line x1="26" y1="1.2" x2="32.5" y2="1.8" stroke="var(--ink)" strokeWidth="1.1" strokeLinecap="round" opacity="0.7" />
    </g>
  )
}

function Cloud({ x, y, scale = 1, className = '' }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <g className={className}>
        <g transform={`scale(${scale})`}>
          <path
            d="M -22 8 H 22 A 9 9 0 0 0 22 -10 H 16 A 12 12 0 0 0 -7 -12 A 10 10 0 0 0 -22 8 Z"
            fill="var(--cloud)"
          />
        </g>
      </g>
    </g>
  )
}

/** Hero flying-cat animation for the flight search loading screen. */
export function FlyingCatScene({ done = false }) {
  const clipId = useId()
  const arcPath = 'M 38 118 Q 180 18 322 118'

  return (
    <svg
      viewBox="0 0 360 156"
      className="h-auto w-full max-w-[360px]"
      role="img"
      aria-label={done ? 'MeowAir flying cat arrived with your best deal' : 'MeowAir flying cat searching for flights'}
    >
      <defs>
        <clipPath id={clipId}>
          <rect x="4" y="4" width="352" height="148" rx="28" />
        </clipPath>
      </defs>

      <rect x="4" y="4" width="352" height="148" rx="28" fill="var(--sea)" />

      <g clipPath={`url(#${clipId})`}>
        {/* Drifting clouds */}
        <Cloud x={300} y={40} scale={0.78} className="cat-cloud-a" />
        <Cloud x={140} y={118} scale={0.62} className="cat-cloud-b" />
        <Cloud x={245} y={92} scale={0.52} className="cat-cloud-a" />

        {/* Curved flight route */}
        <path d={arcPath} fill="none" stroke="var(--sea-ink)" strokeOpacity="0.18" strokeWidth="2.2" />
        <path
          d={arcPath}
          fill="none"
          stroke={done ? 'var(--save)' : 'var(--accent)'}
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeDasharray="7 7"
          className={done ? '' : 'route-draw'}
        />

        {/* Origin & destination markers */}
        <circle cx="38" cy="118" r="5.5" fill="var(--ink)" />
        {done && <circle cx="322" cy="118" r="11" fill="var(--save)" opacity="0.28" className="cat-sparkle" />}
        <circle cx="322" cy="118" r="6" fill={done ? 'var(--save)' : 'var(--accent)'} />

        {/* Soaring cat */}
        <g className={done ? 'cat-landed' : 'cat-soar'}>
          <CatSprite withTrail={!done} />
        </g>
      </g>
    </svg>
  )
}

/** Compact flying-cat strip shown while the live booking agent works. */
export function FlyingCatBanner({ label = 'MeowAir agent is flying through your booking…' }) {
  return (
    <div className="flex items-center gap-3 overflow-hidden rounded-2xl bg-sea px-4 py-2.5 text-sea-ink rise" role="status" aria-live="polite">
      <svg viewBox="0 0 118 44" className="h-9 w-[96px] shrink-0 overflow-hidden" aria-hidden="true">
        <path d="M 8 28 Q 59 14 110 28" fill="none" stroke="var(--accent)" strokeOpacity="0.45" strokeWidth="2" strokeDasharray="4 5" strokeLinecap="round" />
        <g className="cat-glide-mini">
          <g transform="scale(0.56)">
            <CatSprite withTrail />
          </g>
        </g>
      </svg>
      <span className="min-w-0 text-[13px] font-semibold leading-snug">{label}</span>
    </div>
  )
}

/** Tiny inline bobbing cat used during fast re-ranking updates. */
export function FlyingCatMini({ className = 'h-5 w-9 shrink-0' }) {
  return (
    <svg viewBox="-40 -26 78 44" className={className} aria-hidden="true">
      <g className="cat-bob">
        <CatSprite />
      </g>
    </svg>
  )
}
