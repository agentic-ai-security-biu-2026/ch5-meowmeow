import { useState } from 'react'
import Icon from '../components/Icon.jsx'
import { FlyingCatBanner } from '../components/FlyingCat.jsx'
import { LayerChips } from '../components/LayerStatus.jsx'
import { ErrorBox, Field, PrimaryButton, inputCls } from '../components/ui.jsx'
import { useAgentBooking } from '../hooks/useAgentBooking.js'
import { cityOf } from '../lib/airports.js'
import { dateTime, hm, money, shortDate } from '../lib/format.js'

const MAX_NOTE = 600

function renderInlineBold(text) {
  if (!text) return null
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={i} className="font-semibold">{part.slice(2, -2)}</strong>
    }
    return part
  })
}

function TripSummary({ trip }) {
  return (
    <div className="rounded-3xl bg-sea p-5 text-sea-ink">
      <div className="flex items-baseline justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[28px] font-extrabold leading-tight">{trip.city}</div>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] opacity-90">
            <span className="rounded bg-card/60 px-1.5 py-0.5 font-mono text-[11px] font-semibold">{trip.flightNo}</span>
            <span>{shortDate(trip.date)}</span>
            <span>{trip.dep} {trip.origin} → {trip.arr} {trip.destination}</span>
            <span>{hm(trip.durationMin)}</span>
          </div>
        </div>
        <div className="text-right">
          <div className="text-[28px] font-extrabold tabular-nums">{money(trip.price)}</div>
          <div className="text-[12px] opacity-80">one way</div>
        </div>
      </div>
    </div>
  )
}

function AgentSteps({ steps }) {
  if (!steps?.length) return null
  return (
    <div>
      <h3 className="text-[13px] font-semibold text-ink">What the agent did</h3>
      <ol className="mt-2 space-y-1 text-[14px] text-ink">
        {steps.map((s, i) => (
          <li key={i} className="flex gap-2">
            <span className="text-muted tabular-nums">{i + 1}.</span>
            <span className="min-w-0 break-words">{s}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

function Outcome({ result, trip, onRetry, onShowBookings, onNewSearch }) {
  const confirmed = result.status === 'confirmed'
  const booked = result.flight_details
  return (
    <div className="space-y-5 rise">
      <div className={`rounded-3xl p-6 ${confirmed ? 'bg-sea text-sea-ink' : 'border border-danger/40 bg-danger-bg text-danger'}`}>
        <div className="flex items-center gap-2 text-[13px] font-semibold">
          <Icon name={confirmed ? 'check' : 'info'} className="h-4 w-4" />
          {confirmed ? 'Booking confirmed' : result.status === 'error' ? 'The agent ran into a problem' : 'The booking was not made'}
          {result.error_code && <span className="rounded-full bg-card/60 px-2 py-0.5 font-mono text-[11px]">{result.error_code}</span>}
        </div>
        {confirmed && booked ? (
          <>
            <div className="mt-2 text-[32px] font-extrabold leading-tight">
              {cityOf(booked.origin)} → {cityOf(booked.destination)}
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[15px] opacity-90">
              <span className="rounded bg-card/60 px-1.5 py-0.5 font-mono text-[12px] font-semibold">{booked.flight_no}</span>
              <span>{dateTime(booked.departure)}</span>
              <span>Seat {booked.seat}</span>
              <span>{money(booked.price_paid)}</span>
              <span>{booked.card_last4 ? `Card ending in ${booked.card_last4}` : 'Card removed'}</span>
            </div>
            <div className="mt-1 text-[13px] opacity-80">Booking #{booked.booking_id}</div>
            {booked.flight_no !== trip.flightNo && (
              <div className="mt-3 text-[13px]">The agent picked {booked.flight_no} instead of {trip.flightNo}.</div>
            )}
          </>
        ) : null}
        <p className={`mt-3 whitespace-pre-line text-[15px] ${confirmed ? '' : 'text-ink'}`}>{renderInlineBold(result.message)}</p>
      </div>

      <div className="space-y-4 rounded-3xl border border-line bg-card p-5">
        <AgentSteps steps={result.agent_reasoning} />
        <div>
          <h3 className="mb-2 text-[13px] font-semibold text-ink">Security layers for this request</h3>
          <LayerChips active={result.active_layers ?? []} />
        </div>
        {result.request_id && <p className="text-[12px] text-muted">Request {result.request_id} (look it up in the audit log)</p>}
      </div>

      <div className="flex flex-wrap gap-3">
        {confirmed ? (
          <button type="button" onClick={onShowBookings} className="min-h-[48px] rounded-2xl bg-ink px-6 text-[15px] font-semibold text-land hover:opacity-90">
            View my bookings
          </button>
        ) : (
          <button type="button" onClick={onRetry} className="min-h-[48px] rounded-2xl bg-ink px-6 text-[15px] font-semibold text-land hover:opacity-90">
            Change and try again
          </button>
        )}
        <button type="button" onClick={onNewSearch} className="min-h-[48px] rounded-2xl border border-line px-6 text-[15px] font-semibold text-ink">
          New search
        </button>
      </div>
    </div>
  )
}

/** Review the order, then the agent books it through the proxy with the user's saved card. */
export default function BookingFlow({ trip, api, cards, onBack, onBooked, onShowBookings, onNewSearch }) {
  const [budget, setBudget] = useState(String(Math.ceil(trip.price)))
  const [note, setNote] = useState('')
  const [showOutcome, setShowOutcome] = useState(false)
  const { busy, result, error, book } = useAgentBooking(api)
  const card = cards[0]

  async function submit(e) {
    e.preventDefault()
    const res = await book({
      max_price: Number(budget),
      departure: trip.origin,
      destination: trip.destination,
      booking_date: trip.date,
      extra_instructions: note.trim() || undefined,
    })
    if (res) {
      setShowOutcome(true)
      if (res.status === 'confirmed') onBooked()
    }
  }

  if (showOutcome && result) {
    return <Outcome result={result} trip={trip} onRetry={() => setShowOutcome(false)} onShowBookings={onShowBookings} onNewSearch={onNewSearch} />
  }

  return (
    <div className="space-y-5 rise">
      <button type="button" onClick={onBack} className="inline-flex items-center gap-1.5 text-[14px] font-medium text-muted hover:text-ink">
        <Icon name="back" /> Back to the deal
      </button>
      <TripSummary trip={trip} />

      <form onSubmit={submit} className="space-y-4 rounded-3xl border border-line bg-card p-5">
        <Field label="Your budget (USD)" hint="The agent may not spend more than this. It is signed into the order and enforced by the proxy and database (Layer L4).">
          <input type="number" min="1" step="1" required value={budget} onChange={(e) => setBudget(e.target.value)} className={inputCls(false, 'max-w-[180px] tabular-nums')} />
        </Field>
        <Field label="Note for the agent (optional)" hint={`Seat or other preferences. Treated as untrusted text by the prompt guard (Layer L6). ${note.length}/${MAX_NOTE}`}>
          <textarea rows={2} maxLength={MAX_NOTE} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. a window seat, please" className={inputCls(false, 'resize-none')} />
        </Field>
        <div className="flex items-center gap-2 text-[14px] text-ink">
          <Icon name="lock" className="h-4 w-4 text-muted" />
          {card ? (
            <span>
              Paid with your saved card ending in {card.card_last4} ({card.cardholder_name})
            </span>
          ) : (
            <span className="text-danger">This account has no saved card, so the booking will be rejected.</span>
          )}
        </div>
        <ErrorBox>{error?.message}</ErrorBox>
        {busy && <FlyingCatBanner label="MeowAir agent is checking seats and booking your flight…" />}
        <PrimaryButton busy={busy}>{busy ? 'The agent is booking…' : `Book for up to ${money(Number(budget) || 0)}`}</PrimaryButton>
      </form>
    </div>
  )
}
