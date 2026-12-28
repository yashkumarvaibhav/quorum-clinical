import type { Answer, Plan } from './demo'

declare const __PUBLISHED__: Answer[]
type Snapshot = {
  published: Answer[]
  slider: Record<number, Answer>
  changed: Answer
  population: number | null
  protein: {panels: number; originalGap: number; proposedGap: number} | null
}
const json = typeof document === 'undefined' ? null : document.getElementById('examples')?.textContent
export const snapshot: Snapshot | undefined = json ? JSON.parse(json) : undefined
// Signed-out hospital pages use a separate, public illustration. Demo
// pages receive only the answers reserved for the active files.
const illustration = typeof document === 'undefined' ? null : document.getElementById('illustration')?.textContent
const page: Snapshot | undefined = snapshot ?? (illustration ? JSON.parse(illustration) : undefined)
export const published = page?.published ?? __PUBLISHED__

export async function requestCount(
  plan: Plan | 'change-recount',
  signal?: AbortSignal,
): Promise<Answer> {
  if (page) {
    if (plan === 'change-recount') return page.changed
    const answer = page.slider[Math.round(plan.threshold * 10)]
    if (!answer) throw new Error('Unknown sample question')
    return answer
  }
  const timeout = AbortSignal.timeout(8000)
  const response = await fetch('/sample/count', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(plan),
    signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
  })
  if (!response.ok) throw new Error('Sample count unavailable')
  const a = await response.json()
  if (a.kind === 'withheld' || a.kind === 'mismatch') return { kind: a.kind }
  if (
    a.kind !== 'released' ||
    !Number.isSafeInteger(a.count) ||
    a.count < 10 ||
    a.count !== a.recount ||
    !Number.isSafeInteger(a.held) ||
    a.held < 0 ||
    typeof a.query !== 'string'
  )
    throw new Error('Invalid sample count')
  return a
}
