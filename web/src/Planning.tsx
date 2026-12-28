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
  confirmed?: boolean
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
  summary?: string[]
  confirmed?: boolean
  unrecognized?: [number,number][]
  conflicts?: string[]
  revise?: boolean
  choice_only?: boolean
  correction?: string
  reason?: 'network_limit' | 'visitor_limit' | 'daily_limit' | 'word' | 'screen' | 'offline' | 'name' | 'unsupported' | 'changed'
}

export const unsupported = 'Not possible with these filters. Try one test value or range, the first or latest usable day, or a minimum number of records or days.'
export const networkLimit = 'This network has used its AI allowance for today. Try again after midnight UTC, or keep going with the form.'
export const visitorLimit = 'You’ve used your 30 AI questions. You can still build and run any plan using the form.'
export const dailyLimit = 'Today’s shared AI allowance is used up. Try AI again after midnight UTC, or build a plan below.'
export const fallback =
  'I couldn’t prepare a plan. Choose your filters below. Review them before running.'

export function unfamiliar(text:string, spans?: [number,number][]) {
  const chars=Array.from(text.normalize('NFKC').replace(/[≥≤]/g, c=>c==='≥'?'>=':'<=').trim().replace(/\s+/g,' '))
  return spans?.map(([a,b])=>chars.slice(a,b).join('')).filter(Boolean).join(', ')
}

export async function begin(question: string,version:number) {
  return api<Draft>('/drafts', { question,version })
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
  const [unrecognized,setUnrecognized]=useState('')
  const [answer, submit] = useState<{reply?:string,confirm?:boolean}>()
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
            ...answer,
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
            confirmed: current.confirmed,
            partial: current.state === 'gave_up',
          })
          return
        }
        if (current.state === 'gave_up')
          return manual(
            current.reason === 'network_limit' ? networkLimit :
            current.reason === 'daily_limit' ? dailyLimit :
            current.reason === 'visitor_limit' ? visitorLimit :
            current.steps?.includes('Planning service unavailable')
              ? 'The approved AI service did not respond successfully. No backup was used. Build a plan manually or try later.'
              : current.reason === 'unsupported'
              ? 'Not possible. ' + (current.missing?.[0] || 'Try a patient count using the available filters.')
              : current.missing?.length
                ? 'Incomplete plan. ' + current.missing.join(' ')
              : current.id
                ? fallback
                : 'This draft is no longer available. Check Earlier questions before running again.',
          )
        setUnrecognized(unfamiliar(answer?.reply || '', current.unrecognized) || '')
        if(current.unrecognized && answer?.reply) write(answer.reply)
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
        {!waiting ? 'Thinking…' : draft.revise && !draft.summary ? 'Check the wording' :
          draft.revise || draft.choice_only ? 'Please confirm' : 'One more detail'}
      </h1>
      <p>
        {draft?.question || 'Checking the reviewed vocabulary and filters.'}
      </p>
      <div role="status">
        <Steps steps={draft?.steps || []} />
      </div>
      {waiting && draft.revise ? (
        <section className="composer clarification review-choice" aria-label="Confirm interpretation">
          <strong>{draft.prompt}</strong>
          {!!draft.conflicts?.length && <p>Words to check · {draft.conflicts.map(word => <mark key={word}>{word}</mark>)}</p>}
          {draft.summary && <>
            <h2>Use these filters?</h2>
            <ul>{draft.summary.map((line,i)=><li key={i}>{line}</li>)}</ul>
            <p>Confirming opens the plan for review. It won’t run the count.</p>
            <button className="button" type="button" onClick={()=>submit({confirm:true})}>Confirm these filters <ArrowRight size={18}/></button>
          </>}
          <div className="end">
          <a href="#ask">Revise the question</a>
          <button type="button" className="text" onClick={() => manual('Check each filter before running.')}>Build a plan</button>
          </div>
        </section>
      ) : waiting ? (
        <form
          className="composer clarification"
          onSubmit={(event) => {
            event.preventDefault()
            if (reply.trim()) {
              submit({reply:reply.trim()})
              write('')
            }
          }}
        >
          {draft.choice_only ? <p>{draft.prompt}</p> : <label htmlFor="reply">{draft.prompt}</label>}
          {unrecognized && <p role="alert">Unrecognized wording · <mark>{unrecognized}</mark></p>}
          {!!draft.choices?.length && (
            <div className="reply-choices" role="group" aria-label="Suggested replies">
              {draft.choices.map((choice) => (
                <button
                  key={choice}
                  type="button"
                  onClick={() => {
                    write('')
                    submit({reply:choice})
                  }}
                >
                  {unrecognized ? `Use corrected reply · ${choice}` : choice}
                </button>
              ))}
            </div>
          )}
          {draft.choice_only ? <a href="#ask">Revise the question</a> : <>
          <textarea
            id="reply"
            placeholder="Type your answer…"
            required
            maxLength={500}
            value={reply}
            onChange={(e) => {setUnrecognized('');write(e.target.value)}}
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
