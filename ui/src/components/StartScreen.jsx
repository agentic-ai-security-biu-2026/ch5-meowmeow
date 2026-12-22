import { useEffect, useRef } from 'react'
import Icon from './Icon.jsx'
import PreferenceToggle from './PreferenceToggle.jsx'

export const EXAMPLES = ['London, any date', 'Something cheap in December 2026', 'Home from New York', 'Bangkok, most convenient', 'Athens']

/** Decorative map strip: Tel Aviv with arcs to the cities MeowAir flies to. */
function MapStrip() {
  const cities = [
    { code: 'JFK', x: 40, y: 70 },
    { code: 'LHR', x: 210, y: 34 },
    { code: 'ATH', x: 380, y: 88 },
    { code: 'BKK', x: 520, y: 40 },
  ]
  const tlv = { x: 560, y: 110 }
  return (
    <svg viewBox="0 0 600 140" className="h-auto w-full text-sea-ink" aria-hidden="true">
      <rect x="0" y="0" width="600" height="140" rx="20" fill="var(--sea)" />
      {cities.map((c) => (
        <g key={c.code}>
          <path d={`M ${tlv.x} ${tlv.y} Q ${(tlv.x + c.x) / 2} ${Math.min(tlv.y, c.y) - 70} ${c.x} ${c.y}`} fill="none" stroke="var(--accent)" strokeOpacity="0.7" strokeWidth="1.8" strokeDasharray="4 5" />
          <circle cx={c.x} cy={c.y} r="4.5" fill="currentColor" />
          <text x={c.x} y={c.y + 18} textAnchor="middle" fontSize="12" fontWeight="700" fill="currentColor">{c.code}</text>
        </g>
      ))}
      <circle cx={tlv.x} cy={tlv.y} r="7" fill="var(--accent)" />
      <text x={tlv.x - 12} y={tlv.y + 4} textAnchor="end" fontSize="12" fontWeight="800" fill="currentColor">TLV</text>
    </svg>
  )
}

export default function StartScreen({ text, setText, preference, setPreference, onSubmit }) {
  const ref = useRef(null)
  useEffect(() => ref.current?.focus(), [])

  const submit = (value = text) => {
    if (!value.trim()) {
      ref.current?.focus()
      return
    }
    onSubmit(value.trim())
  }

  return (
    <section className="mx-auto flex w-full max-w-2xl flex-col px-5 pb-16 pt-10 sm:pt-16 rise">
      <h1 className="text-[34px] font-extrabold leading-[1.05] tracking-tight text-ink sm:text-[48px]">When do you feel like flying?</h1>
      <p className="mt-3 max-w-xl text-[17px] leading-relaxed text-muted">
        Say it roughly. We compare MeowAir's live schedule and fares and come back with one deal worth taking. The booking agent then books it for you.
      </p>

      <form
        className="mt-8"
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <div className="flex items-end gap-2 rounded-3xl border border-line bg-card p-2 pl-5 shadow-[0_1px_0_rgba(0,0,0,.02),0_12px_40px_-20px_rgba(19,36,46,.35)] focus-within:border-accent">
          <label htmlFor="intent" className="sr-only">When and for how long</label>
          <textarea
            id="intent"
            ref={ref}
            rows={2}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                submit()
              }
            }}
            placeholder="e.g. London in December, not too early"
            className="min-h-[56px] flex-1 resize-none bg-transparent py-2.5 text-[17px] leading-snug text-ink outline-none placeholder:text-muted/70"
          />
          <button
            type="submit"
            className="inline-flex h-12 shrink-0 items-center gap-2 rounded-2xl bg-accent px-5 text-[15px] font-semibold text-white transition hover:brightness-110 focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-accent disabled:opacity-40"
            disabled={!text.trim()}
          >
            <span className="hidden sm:inline">Find my deal</span>
            <Icon name="arrow" className="h-5 w-5" />
          </button>
        </div>
      </form>

      <div className="mt-4 flex flex-wrap gap-2">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            type="button"
            onClick={() => {
              setText(ex)
              submit(ex)
            }}
            className="min-h-[40px] rounded-full border border-line bg-card px-4 text-[14px] text-ink transition hover:border-accent hover:text-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {ex}
          </button>
        ))}
      </div>

      <div className="mt-10">
        <div className="mb-2 text-[13px] font-semibold text-ink">What matters most?</div>
        <PreferenceToggle value={preference} onChange={setPreference} />
      </div>

      <div className="mt-12">
        <MapStrip />
        <p className="mt-2 text-[13px] text-muted">MeowAir flies between Tel Aviv, London, New York, Athens and Bangkok.</p>
      </div>
    </section>
  )
}
