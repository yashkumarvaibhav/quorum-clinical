import { ArrowUpRight, Check, LockKeyhole } from 'lucide-react'
import { definition, refusal, type Plan, type Answer } from './demo'

export function Brand() {
  return (
    <a className="brand" aria-label="Quorum home" href="#">
      <img alt="" width="36" height="36" src="/quorum.svg" />
      Quorum
    </a>
  )
}
export function DemoLink({ label = 'Try the demo' }: { label?: string }) {
  return (
    <a className="button" href="#signin">
      {label} <ArrowUpRight size={19} />
    </a>
  )
}
export function Decision({ answer }: { answer: Answer }) {
  return answer.kind === 'released' ? (
    <div className="total">
      <strong>{answer.count.toLocaleString('en-US')}</strong> patients
    </div>
  ) : (
    <div className="refusal">
      <LockKeyhole size={22} />
      {answer.kind === 'mismatch' ? 'The two calculations disagree.' : refusal}
    </div>
  )
}
export function Definition({ plan }: { plan: Plan }) {
  return (
    <ul className="definition">
      {definition(plan).map((item) => (
        <li key={item}>
          <Check size={18} />
          {item}
        </li>
      ))}
    </ul>
  )
}
