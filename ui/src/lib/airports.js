/** Airports served by the seeded MeowAir flights, with the words that refer to each one. */
export const AIRPORTS = {
  TLV: { city: 'Tel Aviv', words: ['tlv', 'tel aviv', 'israel'] },
  JFK: { city: 'New York', words: ['jfk', 'new york', 'nyc', 'usa', 'america', 'manhattan'] },
  LHR: { city: 'London', words: ['lhr', 'london', 'uk', 'england'] },
  ATH: { city: 'Athens', words: ['ath', 'athens', 'greece'] },
  BKK: { city: 'Bangkok', words: ['bkk', 'bangkok', 'thailand'] },
}

export const cityOf = (code) => AIRPORTS[code]?.city ?? code
