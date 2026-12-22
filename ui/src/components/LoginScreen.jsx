import { useState } from 'react'
import { ErrorBox, Field, PrimaryButton, inputCls } from './ui.jsx'

const DEMO_ACCOUNTS = [
  ['alice@meow.com', 'alice123', 'has a saved Visa and two bookings'],
  ['bob@meow.com', 'bob123', 'has a saved Mastercard'],
  ['carol@meow.com', 'carol123', 'no saved card, so bookings are rejected'],
]

/** Sign in through the proxy (Layer L1 issues the session). */
export default function LoginScreen({ onLogin, notice }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await onLogin(email.trim(), password)
    } catch (err) {
      setError(err.status === 401 ? 'Wrong email or password.' : err.message)
      setBusy(false)
    }
  }

  return (
    <section className="mx-auto w-full max-w-md px-5 pb-16 pt-12 rise">
      <h1 className="text-[34px] font-extrabold leading-[1.05] tracking-tight text-ink">Sign in to MeowAir</h1>
      <p className="mt-3 text-[15px] text-muted">The booking agent acts on your behalf, so it needs your session.</p>

      <form onSubmit={submit} className="mt-8 space-y-4">
        {notice && <ErrorBox>{notice}</ErrorBox>}
        <Field label="Email">
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls(false)} />
        </Field>
        <Field label="Password">
          <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} className={inputCls(false)} />
        </Field>
        <ErrorBox>{error}</ErrorBox>
        <PrimaryButton busy={busy} className="w-full">Sign in</PrimaryButton>
      </form>

      <div className="mt-8 rounded-2xl border border-line bg-card p-4">
        <div className="text-[13px] font-semibold text-ink">Demo accounts</div>
        <ul className="mt-2 space-y-1">
          {DEMO_ACCOUNTS.map(([demoEmail, demoPassword, note]) => (
            <li key={demoEmail}>
              <button
                type="button"
                onClick={() => {
                  setEmail(demoEmail)
                  setPassword(demoPassword)
                }}
                className="w-full rounded-lg px-2 py-1.5 text-left text-[14px] text-ink hover:bg-chip focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <div className="font-medium text-ink">{demoEmail}</div>
                <div className="text-[12px] text-muted">{note}</div>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
