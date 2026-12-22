import { useEffect, useState } from 'react'
import Icon from '../components/Icon.jsx'
import { ErrorBox } from '../components/ui.jsx'
import { cityOf } from '../lib/airports.js'
import { dateTime, money } from '../lib/format.js'

/** The signed-in user's bookings (scoped to them by Layer L1), with cancel. */
export default function MyBookings({ account, onNewSearch }) {
  const { bookings, refreshBookings, cancelBooking } = account
  const [cancelling, setCancelling] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    refreshBookings()
  }, [refreshBookings])

  async function cancel(b) {
    if (!window.confirm(`Cancel booking #${b.booking_id} (${b.flight_no} to ${cityOf(b.destination)})?`)) return
    setCancelling(b.booking_id)
    setError(null)
    try {
      await cancelBooking(b.booking_id)
    } catch (e) {
      setError(e.message)
    } finally {
      setCancelling(null)
    }
  }

  return (
    <section className="rise">
      <div className="mb-5 flex items-center justify-between gap-3">
        <h1 className="text-[28px] font-extrabold tracking-tight text-ink">My bookings</h1>
        <button type="button" onClick={onNewSearch} className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-line px-4 text-[14px] font-medium text-ink hover:border-accent hover:text-accent">
          <Icon name="pencil" /> New search
        </button>
      </div>
      <ErrorBox>{error ?? account.error?.message}</ErrorBox>
      {bookings === null && <p className="text-[15px] text-muted">Loading…</p>}
      {bookings?.length === 0 && <p className="text-[15px] text-muted">No bookings yet.</p>}
      <ul className="space-y-3">
        {bookings && [...bookings].sort((a, b) => a.departure.localeCompare(b.departure)).map((b) => (
          <li key={b.booking_id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-card p-4">
            <div className="min-w-0">
              <div className="text-[17px] font-bold text-ink">
                {cityOf(b.origin)} → {cityOf(b.destination)}
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-muted">
                <span className="rounded bg-chip px-1.5 py-0.5 font-mono text-[11px] font-medium text-ink">{b.flight_no}</span>
                <span>{dateTime(b.departure)}</span>
                <span>Seat {b.seat}</span>
                <span>{b.card_last4 ? `Card ending in ${b.card_last4}` : 'Card removed'}</span>
                <span>Booking #{b.booking_id}</span>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-[20px] font-extrabold tabular-nums text-ink">{money(b.price_paid)}</span>
              <button
                type="button"
                disabled={cancelling === b.booking_id}
                onClick={() => cancel(b)}
                className="min-h-[36px] rounded-full border border-line px-3 text-[13px] font-medium text-ink hover:border-danger hover:text-danger disabled:opacity-50"
              >
                {cancelling === b.booking_id ? 'Cancelling…' : 'Cancel'}
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
