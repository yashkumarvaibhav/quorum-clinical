import { useEffect, useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { api, remember, type Concept, type Query } from './client'

export type Review = {
  id: string
  question: string
  original: Query
  steps: string[]
  sources: Record<string, [number, number][]>
  missing: string[]
  partial: boolean
  hints: string[]
}

type Draft = {
  state: 'thinking' | 'needs_answer' | 'ready' | 'gave_up'
  id?: string
  pending?: boolean
  revision?: number
  question?: string
  prompt?: string
  steps: string[]
  labels?: Concept[]
  plan?: Query
  choices?: string[]
  sources?: Review['sources']
  missing?: string[]
  partial?: Query
  hints?: string[]
  conflicts?: string[]
  revise?: boolean
  correction?: string
  reason?: 'word' | 'screen' | 'offline' | 'name' | 'unsupported'
}

export const unsupported = 'Not possible. I can count a test above or below one cutoff, but cannot select a range or the first result after another event.'
export const fallback =
  'I couldn’t prepare a plan. Choose your filters below. Review them before running.'

export async function begin(question: string) {
  return api<Draft>('/drafts', { question })
}

export function Steps({ steps }: { steps: string[] }) {
  if (!steps.length) return null
  return (
    <ol className="plan-steps" aria-label="Planning steps">
      {steps.map((step, i) => (
        <li key={i}>{step}</li>
      ))}
    </ol>
  )
}

export function Planning({
  id,
  finish,
  manual,
  onQuestion,
}: {
  id: string
  finish: (review: Review) => void
  onQuestion: (question: string) => void
  manual: (message?: string) => void
}) {
  const [draft, show] = useState<Draft>()
  const [reply, write] = useState('')
  const [answer, submit] = useState<string>()
  const waiting = draft?.state === 'needs_answer' && !answer
  useEffect(() => {
    let cancelled = false
    const path = '/drafts/' + id
    async function next() {
      try {
        if (waiting) return
        let current: Draft
        if (!draft || draft.pending) {
          current = await api<Draft>(path)
        } else {
          current = await api<Draft>(path + '/step', {
            revision: draft.revision,
            reply: answer,
          })
        }
        if (cancelled) return
        if (current.question) onQuestion(current.question)
        const plan = current.state === 'ready' ? current.plan : current.partial
        if (plan && current.question) {
          current.labels?.forEach(remember)
          finish({
            id,
            question: current.question,
            original: plan,
            steps: current.steps,
            sources: current.sources || {},
            hints: current.hints || [],
            missing: current.missing || [],
            partial: current.state === 'gave_up',
          })
          return
        }
        if (current.state === 'gave_up')
          return manual(
            current.reason === 'unsupported'
              ? 'Not possible. ' + (current.missing?.[0] || 'Try a patient count using the available filters.')
              : current.missing?.length
                ? 'Incomplete plan. ' + current.missing.join(' ')
              : current.id
                ? fallback
                : 'This draft is no longer available. Check Earlier questions before running again.',
          )
        submit(undefined)
        show(current)
      } catch {
        if (!cancelled) manual()
      }
    }
    const timer = window.setTimeout(next, draft?.pending ? 300 : 0)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [id, draft, answer, waiting, manual, finish, onQuestion])

  return (
    <>
      <h1 aria-live="polite">
        {waiting ? 'Please confirm' : 'Thinking…'}
      </h1>
      <p>
        {draft?.question || 'Checking the reviewed vocabulary and filters.'}
      </p>
      <div role="status">
        <Steps steps={draft?.steps || []} />
      </div>
      {waiting && draft.revise ? (
        <aside className="missing-filters" role="alert">
          <p>{draft.prompt}</p>
          {!!draft.conflicts?.length && <p>Words to check · {draft.conflicts.map(word => <mark key={word}>{word} </mark>)}</p>}
          <a href="#ask">Revise the question</a>
          <button type="button" className="text" onClick={() => manual('Check each filter before running.')}>Build a plan</button>
        </aside>
      ) : waiting ? (
        <form
          className="composer clarification"
          onSubmit={(event) => {
            event.preventDefault()
            if (reply.trim()) {
              submit(reply.trim())
              write('')
            }
          }}
        >
          {draft.choices?.includes("Any recorded prescription") ? <p>{draft.prompt}</p> : <label htmlFor="reply">{draft.prompt}</label>}
          {!!draft.choices?.length && (
            <div className="reply-choices" role="group" aria-label="Suggested replies">
              {draft.choices.map((choice) => (
                <button
                  key={choice}
                  type="button"
                  onClick={() => {
                    write('')
                    submit(choice)
                  }}
                >
                  {choice}
                </button>
              ))}
            </div>
          )}
          {draft.choices?.includes("Any recorded prescription") ? <a href="#ask">Revise the question</a> : <>
          <textarea
            id="reply"
            required
            maxLength={500}
            value={reply}
            onChange={(e) => write(e.target.value)}
          />
          <div className="end">
            <button
              type="button"
              className="text"
              onClick={() => manual('Choose your criteria below.')}
            >
              Build a plan
            </button>
            <button className="button" disabled={!reply.trim()}>
              Continue <ArrowRight />
            </button>
          </div></>}
        </form>
      ) : (
        <button
          type="button"
          className="text"
          onClick={() => manual('Choose your criteria below.')}
        >
          Build a plan
        </button>
      )}
      <small className="note">
        Only use made-up group criteria. Leave out names and personal details.
      </small>
    </>
  )
}
