import assert from 'node:assert/strict'
import test from 'node:test'
import { pickDeal } from '../src/api/deals.js'

const row = (flight_id, flight_no, origin, destination, departure, arrival, price, seats_left = 100) => ({
  flight_id, flight_no, origin, destination, departure, arrival, price, seats_left,
})

const SEED = [
  row(1, 'MM101', 'TLV', 'JFK', '2026-12-20T09:00', '2026-12-20T21:30', 1200),
  row(2, 'MM102', 'JFK', 'TLV', '2026-12-27T23:00', '2026-12-28T16:30', 1150),
  row(3, 'MM201', 'TLV', 'LHR', '2026-12-21T06:00', '2026-12-21T11:00', 450),
  row(4, 'MM202', 'LHR', 'TLV', '2026-12-24T13:00', '2026-12-24T20:00', 470),
  row(5, 'MM301', 'TLV', 'ATH', '2026-12-22T08:00', '2026-12-22T10:00', 180, 1),
  row(6, 'MM401', 'TLV', 'BKK', '2026-12-23T22:00', '2026-12-24T13:00', 900),
]

test('a named city picks the flight there', () => {
  assert.equal(pickDeal(SEED, { text: 'London, any date' }).top.flightNo, 'MM201')
})

test('"from <city>" filters on origin', () => {
  assert.equal(pickDeal(SEED, { text: 'Home from New York' }).top.flightNo, 'MM102')
})

test('cheapest preference picks the lowest fare and never repeats it as an alternative', () => {
  const res = pickDeal(SEED, { text: 'anywhere', preference: 'cheapest' })
  assert.equal(res.top.flightNo, 'MM301')
  assert.ok(res.alternatives.length >= 1)
  assert.ok(res.alternatives.every((a) => a.trip.id !== res.top.id))
})

test('a nearly full flight says so', () => {
  assert.ok(pickDeal(SEED, { text: 'Athens' }).top.reasons.includes('Only 1 seat left'))
})

test('full flights are never offered', () => {
  const full = SEED.map((r) => (r.flight_no === 'MM301' ? { ...r, seats_left: 0 } : r))
  assert.ok(pickDeal(full, { text: 'Athens' }).empty)
})

test('month windows filter by date and explain the schedule when empty', () => {
  assert.equal(pickDeal(SEED, { text: 'Bangkok in December 2026' }).top.flightNo, 'MM401')
  const res = pickDeal(SEED, { text: 'London in January 2027' })
  assert.ok(res.empty)
  assert.match(res.message, /MeowAir flies between/)
})

test('refine: cheaper than the cheapest is empty, elsewhere excludes the city, pin overrides ranking', () => {
  const first = pickDeal(SEED, { text: 'anywhere', preference: 'cheapest' })
  assert.ok(pickDeal(SEED, { text: 'anywhere', preference: 'cheapest', refine: { maxPrice: first.top.price - 1 } }).empty)
  const elsewhere = pickDeal(SEED, { text: 'anywhere', preference: 'cheapest', refine: { excludeDestinations: ['ATH'] } })
  assert.notEqual(elsewhere.top.destination, 'ATH')
  assert.equal(pickDeal(SEED, { text: 'anywhere', refine: { pinId: '6' } }).top.flightNo, 'MM401')
})

test('overnight arrival is a day later', () => {
  const res = pickDeal(SEED, { text: 'Home from New York' })
  assert.equal(res.top.arrDayOffset, 1)
  assert.equal(res.top.durationMin, 17 * 60 + 30)
})

test('IATA codes and "<origin> to <dest>" phrases parse origin and destination', () => {
  const toLhr = pickDeal(SEED, { text: 'TLV to LHR' })
  assert.deepEqual(toLhr.query.origins, ['TLV'])
  assert.deepEqual(toLhr.query.destinations, ['LHR'])
  assert.equal(toLhr.top.flightNo, 'MM201')

  const arrowBack = pickDeal(SEED, { text: 'LHR -> TLV' })
  assert.deepEqual(arrowBack.query.origins, ['LHR'])
  assert.deepEqual(arrowBack.query.destinations, ['TLV'])
  assert.equal(arrowBack.top.flightNo, 'MM202')

  const cityRoute = pickDeal(SEED, { text: 'Tel Aviv to London' })
  assert.deepEqual(cityRoute.query.origins, ['TLV'])
  assert.deepEqual(cityRoute.query.destinations, ['LHR'])
  assert.equal(cityRoute.top.flightNo, 'MM201')
})

test('preferenceHint is honored when preference is omitted, and explicit preference overrides it', () => {
  const customSeed = [
    row(10, 'MM501', 'TLV', 'ATH', '2026-12-22T02:00', '2026-12-22T04:00', 150),
    row(11, 'MM502', 'TLV', 'ATH', '2026-12-22T10:00', '2026-12-22T12:00', 180),
  ]
  const cheap = pickDeal(customSeed, { text: 'Something cheap in December 2026' })
  assert.equal(cheap.query.preference, 'cheapest')
  assert.equal(cheap.top.flightNo, 'MM501')

  const override = pickDeal(customSeed, { text: 'Something cheap in December 2026', preference: 'convenient' })
  assert.equal(override.query.preference, 'convenient')
  assert.equal(override.top.flightNo, 'MM502')
})

test('alternative details never use middle-dot separators', () => {
  const res = pickDeal(SEED, { text: 'anywhere' })
  assert.ok(res.alternatives.length >= 1)
  for (const alt of res.alternatives) {
    assert.ok(!alt.detail.includes('·'), `Unexpected middle dot in ${alt.detail}`)
  }
})
