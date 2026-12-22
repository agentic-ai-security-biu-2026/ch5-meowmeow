/**
 * Turns a loose request like "London in December 2026" into search filters.
 * Keyword parsing only; anything not mentioned stays open.
 */
import { AIRPORTS, cityOf } from './airports.js'

const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']

export const dateKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
export const addDays = (d, n) => {
  const x = new Date(d)
  x.setDate(x.getDate() + n)
  return x
}
const noon = (y, m, d) => new Date(y, m, d, 12)
const monthLabel = (d) => d.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })

function parseWindow(t, now) {
  const today = noon(now.getFullYear(), now.getMonth(), now.getDate())
  const monthMatch = MONTHS.map((m, i) => [i, new RegExp(`\\b${m.slice(0, 3)}(?:${m.slice(3)})?\\b(?:\\s+(\\d{4}))?`).exec(t)]).find(([, m]) => m)
  const season = (t.match(/\b(spring|summer|autumn|fall|winter)\b/) ?? [])[1]
  const span = (start, end, label) => ({ start: dateKey(start), end: dateKey(end), label })

  if (/next month/.test(t)) {
    const start = noon(today.getFullYear(), today.getMonth() + 1, 1)
    return span(start, noon(today.getFullYear(), today.getMonth() + 2, 0), monthLabel(start))
  }
  if (/this month/.test(t)) return span(today, noon(today.getFullYear(), today.getMonth() + 1, 0), 'This month')
  if (/next week/.test(t)) {
    const start = addDays(today, 7 - today.getDay() + 1)
    return span(start, addDays(start, 6), 'Next week')
  }
  if (/this week(end)?/.test(t)) return span(today, addDays(today, 7), 'This week')
  if (/\b(soon|asap|now|spontaneous)\b/.test(t)) return span(today, addDays(today, 14), 'Next 2 weeks')
  if (/\b(christmas|new year)/.test(t)) return span(noon(today.getFullYear(), 11, 20), noon(today.getFullYear() + 1, 0, 3), 'The holidays')
  if (monthMatch) {
    const [idx, m] = monthMatch
    const y = m[1] ? Number(m[1]) : idx < today.getMonth() ? today.getFullYear() + 1 : today.getFullYear()
    const start = noon(y, idx, 1)
    return span(start, noon(y, idx + 1, 0), monthLabel(start))
  }
  if (season) {
    const first = { spring: 2, summer: 5, autumn: 8, fall: 8, winter: 11 }[season]
    const y = first + 2 < today.getMonth() ? today.getFullYear() + 1 : today.getFullYear()
    return span(noon(y, first, 1), noon(y, first + 3, 0), `${season[0].toUpperCase()}${season.slice(1)} ${y}`)
  }
  return null
}

const escapeRegex = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const ALL_AIRPORT_WORDS = Object.values(AIRPORTS)
  .flatMap((a) => a.words)
  .sort((a, b) => b.length - a.length)
  .map(escapeRegex)
  .join('|')

export function parseIntent(raw, now = new Date()) {
  const t = ` ${raw.toLowerCase().replace(/->|→/g, ' to ').replace(/[,.!?]/g, ' ')} `
  const out = { window: parseWindow(t, now), origins: [], destinations: [] }

  for (const [code, { words }] of Object.entries(AIRPORTS)) {
    const isOrigin = words.some((w) => {
      const escaped = escapeRegex(w)
      return new RegExp(`\\bfrom\\s+${escaped}\\b`).test(t) || new RegExp(`\\b${escaped}\\s+to\\s+(?:${ALL_AIRPORT_WORDS})\\b`).test(t)
    })
    if (isOrigin) out.origins.push(code)
    else if (words.some((w) => new RegExp(`\\b${escapeRegex(w)}\\b`).test(t))) out.destinations.push(code)
  }
  if (/\b(cheap|cheapest|budget|lowest)\b/.test(t)) out.preferenceHint = 'cheapest'
  else if (/\b(comfortable|convenient|easy|fastest|quick)\b/.test(t)) out.preferenceHint = 'convenient'
  return out
}

export function describe(q) {
  return [
    q.window?.label ?? 'Any date',
    q.destinations.length ? q.destinations.map(cityOf).join(' or ') : 'Any destination',
    ...(q.origins.length ? [`From ${q.origins.map(cityOf).join(' or ')}`] : []),
  ]
}
