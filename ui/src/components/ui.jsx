export const inputCls = (error, extra = '') =>
  `w-full rounded-xl border bg-card px-3 py-2.5 text-[16px] text-ink outline-none transition placeholder:text-muted/60 focus:ring-2 ${
    error ? 'border-danger focus:ring-danger/20' : 'border-line focus:border-accent focus:ring-accent/15'
  } ${extra}`

export function Field({ label, error, hint, className = '', children }) {
  return (
    <label className={`block ${className}`}>
      <span className="mb-1 block text-[13px] font-medium text-ink">{label}</span>
      {children}
      {error ? <span className="mt-1 block text-[13px] text-danger">{error}</span> : hint ? <span className="mt-1 block text-[12px] text-muted">{hint}</span> : null}
    </label>
  )
}

export function PrimaryButton({ busy, children, className = '', ...props }) {
  return (
    <button
      type="submit"
      disabled={busy}
      className={`inline-flex min-h-[48px] items-center justify-center gap-2 rounded-2xl bg-accent px-6 text-[15px] font-semibold text-white transition hover:brightness-110 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 disabled:opacity-60 ${className}`}
      {...props}
    >
      {busy && <span className="spin inline-block h-4 w-4 rounded-full border-2 border-white border-t-transparent" />}
      {children}
    </button>
  )
}

export function ErrorBox({ children }) {
  if (!children) return null
  return (
    <div role="alert" className="rounded-2xl border border-danger/40 bg-danger-bg px-4 py-3 text-[14px] text-danger rise">
      {children}
    </div>
  )
}

export function focusFirstError(formEl) {
  requestAnimationFrame(() => formEl?.querySelector('.border-danger')?.focus())
}
