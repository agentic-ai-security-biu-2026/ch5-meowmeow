/**
 * Picks one deal from the flights the proxy returns.
 *
 *   pickDeal(rows, { text, preference, refine }) -> { query, top, alternatives, stats } | { empty, message, query }
 *
 * refine: { maxPrice?, excludeDestinations?: string[], pinId?: string }
 */
import { cityOf } from '../lib/airports.js'
import { describe, parseIntent } from '../lib/intent.js'
import { hm, money, shortDate } from '../lib/format.js'

const dayNumber = (isoDate) => Date.parse(`${isoDate}T00:00:00Z`) / 86400000
const hour = (hhmm) => Number(hhmm.slice(0, 2))
const redEye = (hhmm) => hour(hhmm) < 6 || hour(hhmm) >= 23
const friendly = (f) => hour(f.dep) >= 7 && hour(f.dep) <= 20 && hour(f.arr) >= 7 && hour(f.arr) <= 22

/** A flights-table row from the proxy, in the shape the UI components read. */
export function toFlight(row) {
  const date = row.departure.slice(0, 10)
  const durationMin = Math.round((new Date(row.arrival) - new Date(row.departure)) / 60000)
  const dep = row.departure.slice(11, 16)
  const arr = row.arrival.slice(11, 16)
  return {
    id: String(row.flight_id),
    flightId: row.flight_id,
    flightNo: row.flight_no,
    origin: row.origin,
    destination: row.destination,
    city: cityOf(row.destination),
    originCity: cityOf(row.origin),
    date,
    dep,
    arr,
    arrDayOffset: dayNumber(row.arrival.slice(0, 10)) - dayNumber(date),
    durationMin,
    price: row.price,
    seatsLeft: row.seats_left,
    hassle: durationMin + (redEye(dep) ? 150 : 0) + (redEye(arr) ? 60 : 0),
  }
}

function buildQuery(text, refine) {
  const q = parseIntent(text ?? '')
  if (refine.excludeDestinations?.length) {
    q.destinations = q.destinations.filter((d) => !refine.excludeDestinations.includes(d))
  }
  q.summary = describe(q)
  return q
}

function matches(f, q, refine) {
  if (f.seatsLeft <= 0) return false
  if (q.window && (f.date < q.window.start || f.date > q.window.end)) return false
  if (q.destinations.length && !q.destinations.includes(f.destination)) return false
  if (q.origins.length && !q.origins.includes(f.origin)) return false
  return !refine.excludeDestinations?.includes(f.destination)
}

function rank(flights, preference) {
  const avgPrice = flights.reduce((s, f) => s + f.price, 0) / flights.length
  const avgHassle = flights.reduce((s, f) => s + f.hassle, 0) / flights.length
  const score = (f) => {
    if (preference === 'cheapest') return f.price + f.hassle * 0.01
    if (preference === 'convenient') return f.hassle + f.price * 0.05
    return f.price / avgPrice + (f.hassle / avgHassle) * 0.5
  }
  return [...flights].sort((a, b) => score(a) - score(b))
}

function reasonsFor(top, all, preference) {
  const avg = all.reduce((s, f) => s + f.price, 0) / all.length
  const pct = Math.round((1 - top.price / avg) * 100)
  const out = []
  if (all.length > 1 && pct >= 8) out.push({ kind: 'price', text: `${pct}% below the average fare in your search` })
  if (all.length > 1 && top.price === Math.min(...all.map((f) => f.price))) out.push({ kind: 'price', text: `Lowest fare of ${all.length} flights compared` })
  out.push({ kind: 'comfort', text: `Nonstop, ${hm(top.durationMin)}` })
  if (friendly(top)) out.push({ kind: 'comfort', text: `Convenient hours: leaves ${top.dep}, lands ${top.arr}` })
  if (top.seatsLeft <= 5) out.push({ kind: 'time', text: `Only ${top.seatsLeft} seat${top.seatsLeft > 1 ? 's' : ''} left` })

  const order = preference === 'convenient' ? ['comfort', 'time', 'price'] : ['price', 'comfort', 'time']
  out.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind))
  return {
    badge: out[0].text,
    reasons: (out.length > 1 ? out.slice(1, 4) : out).map((r) => r.text),
    averagePrice: Math.round(avg),
    averageLabel: `Average fare across the ${all.length} flight${all.length > 1 ? 's' : ''} in your search`,
  }
}

function alternativesFor(top, all) {
  const alts = []
  const used = new Set([top.id])
  const add = (f, label, detail, tone) => {
    if (f && !used.has(f.id)) {
      used.add(f.id)
      alts.push({ label, detail, tone, trip: f })
    }
  }
  const diffText = (f) => {
    const diff = f.price - top.price
    return diff > 0 ? `+${money(diff)}` : diff < 0 ? `saves ${money(-diff)}` : 'same price'
  }

  const faster = all.filter((f) => f.durationMin < top.durationMin - 60).sort((a, b) => a.durationMin - b.durationMin)[0]
  if (faster) add(faster, 'Faster option', `${hm(top.durationMin - faster.durationMin)} less in the air, ${diffText(faster)}`, faster.price <= top.price ? 'save' : 'cost')

  const cheapest = [...all].sort((a, b) => a.price - b.price)[0]
  if (cheapest.price < top.price) add(cheapest, cheapest.destination === top.destination ? 'Lowest price' : `${cheapest.city} instead`, `saves ${money(top.price - cheapest.price)}`, 'save')

  const other = all.filter((f) => f.destination !== top.destination).sort((a, b) => a.hassle * 0.4 + a.price - (b.hassle * 0.4 + b.price))[0]
  if (other) add(other, `Try ${other.city}`, `${shortDate(other.date)}, ${diffText(other)}`, other.price <= top.price ? 'save' : 'cost')

  return alts.slice(0, 2)
}

function emptyMessage(rows, query) {
  if (!rows.length) return 'There are no flights in the MeowAir schedule.'
  const dates = rows.map((r) => r.departure.slice(0, 10)).sort()
  const window = query.window ? ' in this window' : ''
  return `No open flights match${window}. MeowAir flies between ${shortDate(dates[0])} and ${shortDate(dates[dates.length - 1])}.`
}

export function pickDeal(rows, { text, preference, refine = {} }) {
  const query = buildQuery(text, refine)
  const effectivePreference = preference ?? query.preferenceHint ?? 'balanced'
  const queryWithPref = { ...query, preference: effectivePreference }
  const all = rows.map(toFlight).filter((f) => matches(f, query, refine))
  if (!all.length) return { empty: true, query: queryWithPref, message: emptyMessage(rows, query) }

  let pool = all
  if (refine.maxPrice) {
    pool = all.filter((f) => f.price <= refine.maxPrice)
    if (!pool.length) return { empty: true, query: queryWithPref, message: `Nothing cheaper than ${money(refine.maxPrice + 1)} matches. The current pick is already the lowest fare.` }
  }

  const top = (refine.pinId && all.find((f) => f.id === refine.pinId)) || rank(pool, effectivePreference)[0]
  return {
    query: queryWithPref,
    top: { ...top, ...reasonsFor(top, all, effectivePreference) },
    alternatives: alternativesFor(top, all),
    stats: {
      flights: all.length,
      dates: new Set(all.map((f) => f.date)).size,
      destinations: new Set(all.map((f) => f.destination)).size,
    },
  }
}
