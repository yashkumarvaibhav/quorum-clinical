import type { Answer, Plan } from './demo'

declare const __LANDING__: null | {
  slider: Record<number, Answer>
  changed: Answer
}
declare const __PUBLISHED__: Answer[]
export const published = __PUBLISHED__

export async function requestCount(
  plan: Plan | 'change-recount',
  signal?: AbortSignal,
): Promise<Answer> {
  if (__LANDING__) {
    if (plan === 'change-recount') return __LANDING__.changed
    const answer = __LANDING__.slider[plan.threshold * 10]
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
