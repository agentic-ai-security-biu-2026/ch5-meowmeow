import { FlyingCatScene } from './FlyingCat.jsx'
import Icon from './Icon.jsx'

/** The short "finding the deal" moment. `line` is the current status text. */
export default function LoadingState({ line, done }) {
  return (
    <section className="mx-auto flex min-h-[60vh] w-full max-w-md flex-col items-center justify-center px-5 text-center" role="status" aria-live="polite">
      <div className="flex w-full justify-center">
        <FlyingCatScene done={done} />
      </div>
      <div key={line} className="status-in mt-6 flex items-center gap-2 text-[17px] font-semibold text-ink">
        {done ? <Icon name="check" className="h-5 w-5 text-save" /> : <span className="spin inline-block h-4 w-4 rounded-full border-2 border-accent border-t-transparent" />}
        {line}
      </div>
      <p className="mt-2 text-[13px] text-muted">Checking MeowAir's live schedule</p>
    </section>
  )
}
