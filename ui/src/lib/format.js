export const money = (n) => `$${Math.round(n).toLocaleString('en-US')}`

export const hm = (min) => `${Math.floor(min / 60)}h${min % 60 ? ` ${String(min % 60).padStart(2, '0')}m` : ''}`

const parse = (k) => new Date(`${k.slice(0, 10)}T12:00:00`)
export const shortDate = (k) => parse(k).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })

/** "2026-12-21T06:00" -> "Mon, Dec 21, 06:00" */
export const dateTime = (iso) => `${shortDate(iso)}, ${iso.slice(11, 16)}`
