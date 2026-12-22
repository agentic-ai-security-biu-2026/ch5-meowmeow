import { useCallback, useEffect, useState } from 'react'

/** The signed-in user's profile, saved cards and bookings, loaded through the proxy. */
export function useAccount(api) {
  const [user, setUser] = useState(null)
  const [cards, setCards] = useState([])
  const [bookings, setBookings] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!api) {
      setUser(null)
      setCards([])
      setBookings(null)
      setError(null)
      return undefined
    }
    let live = true
    Promise.all([api.me(), api.cards()])
      .then(([me, saved]) => {
        if (!live) return
        setUser(me)
        setCards(saved)
      })
      .catch((e) => live && setError(e))
    return () => {
      live = false
    }
  }, [api])

  const refreshBookings = useCallback(async () => {
    if (!api) return
    try {
      setBookings(await api.bookings())
      setError(null)
    } catch (e) {
      setError(e)
    }
  }, [api])

  const cancelBooking = useCallback(
    async (bookingId) => {
      await api.cancelBooking(bookingId)
      await refreshBookings()
    },
    [api, refreshBookings],
  )

  return { user, cards, bookings, error, refreshBookings, cancelBooking }
}
