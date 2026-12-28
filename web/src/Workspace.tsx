import { useEffect, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  ArrowUpLeft,
  History,
  LogOut,
  RotateCcw,
  SlidersHorizontal,
  Database,
  Plus,
  LoaderCircle,
  LockKeyhole,
} from 'lucide-react'
import { Brand, Decision, Definition } from './shared'
import { PlanFields } from './PlanFields'
import { Cloud } from './Cloud'
import {
  examples,
  interpret,
  asksAboutPerson,
  ambiguous,
  needsLimit,
  why,
  standard,
  describe,
  refusal,
  type Answer,
  type Plan,
} from './demo'
import './workspace.css'
import { published, requestCount } from './sample'
import { roles, type Role } from './operations/sample'
import { Operations, home } from './operations/Operations'

type Entry = { question: string; plan: Plan; answer: Answer }
const titles = {
  signin: 'Sign in',
  ask: 'Ask a question',
  plan: 'Review your plan',
  result: 'Your count',
  history: 'Earlier questions',
}
type Page = keyof typeof titles
const operations = {
  signin: 'Opening the demo',
  ask: 'Loading sample data',
  plan: 'Preparing your plan',
  result: 'Counting patients',
  history: 'Loading earlier questions',
}
const errors = {
  signin: 'The demo could not start.',
  ask: 'Sample data is unavailable.',
  plan: 'The plan could not be prepared.',
  result: 'The count could not be completed.',
  history: 'Earlier questions could not be loaded.',
}
const empty = {
  signin: 'No demo roles available',
  ask: 'No sample data available',
  plan: 'No plan yet',
  result: 'No count yet',
  history: 'No earlier questions',
}
function go(to: string) {
  location.hash = to
}
export function Ribbon() {
  return (
    <svg
      className="ribbon"
      viewBox="0 0 800 140"
      aria-hidden="true"
      preserveAspectRatio="none"
    >
      {Array.from({ length: 25 }, (_, i) => (
        <path
          key={i}
          d={`M-20 ${120 - i * 2} C150 ${125 - i * 5} 208 ${15 + i * 5} 390 ${80 + i * 1.4} S637 ${190 - i * 9} 820 ${20 + i * 4}`}
          fill="none"
          stroke={i === 17 ? '#ffa500' : '#0049ff'}
          strokeWidth={i === 17 ? 4 : 2}
          strokeDasharray="0.1 9"
          strokeLinecap="round"
        />
      ))}
    </svg>
  )
}
function SignIn({ choose }: { choose: (role: Role) => void }) {
  return (
    <div className="signin">
      <header className="wrap">
        <Brand />
        <a className="text" href="#">
          <ArrowLeft /> Home
        </a>
      </header>
      <main className="wrap">
        <div className="art">
          <Cloud answer={published[0]} />
        </div>
        <div className="roles">
          <h1>Sign in</h1>
          <p>Choose a demo role to explore Quorum with sample data.</p>
          {(Object.keys(roles) as Role[]).map((key) => (
            <button key={key} onClick={() => choose(key)}>
              <span>
                <strong>{roles[key][0]}</strong>
                <small>{roles[key][1]}</small>
              </span>
              <ArrowUpRight />
            </button>
          ))}
        </div>
      </main>
    </div>
  )
}
export function Ask({
  question,
  write,
  review,
  manual,
  prepare,
  waitingForPolicy = false,
  thinking = false,
  privacy,
  destination,
  definitions,
  choose,
  correction,
}: {
  question: string
  write: (s: string) => void
  review: (p: Plan) => void
  manual: () => void
  prepare?: () => void
  waitingForPolicy?: boolean
  thinking?: boolean
  destination?: React.ReactNode
  privacy?: string
  definitions?: string[]
  choose?: (question: string) => void
  correction?: string
}) {
  const [clarify, setClarify] = useState(false)
  const [issue, setIssue] = useState('')
  function update(s: string) {
    setClarify(false)
    write(s)
    setIssue('')
  }
  return (
    <>
      <h1>
        What would you
        <br /> like to <em>know?</em>
      </h1>
      {destination}
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          if (waitingForPolicy || thinking) return
          const p = interpret(question)
          if (!question.trim())
            setIssue('Enter a question or choose an example below.')
          else if (prepare) prepare()
          else if (!p && asksAboutPerson(question))
            setIssue(
              'Request refused. Ask about a group and leave out names.',
            )
          else if (needsLimit(question)) {
            setClarify(true)
            requestAnimationFrame(() =>
              document
                .querySelector<HTMLButtonElement>('.choices button')
                ?.focus(),
            )
          } else if (!p)
            setIssue(
              'The demo couldn’t understand the whole question. Try an example or build a plan.',
            )
          else review(p)
        }}
      >
        <textarea
          aria-label="Research question"
          readOnly={thinking}
          placeholder="How many patients…"
          value={question}
          onChange={(e) => update(e.target.value)}
          maxLength={500}
          onKeyDown={(e) => {
            if (
              e.key === 'Enter' &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault()
              e.currentTarget.form?.requestSubmit()
            }
          }}
        />
        {clarify && (
          <fieldset className="choices">
            <legend>Which HbA1c limit should “high” mean here?</legend>
            {[5.7, 6.5, 7].map((limit) => (
              <button
                type="button"
                key={limit}
                onClick={() => {
                  const p = interpret('HbA1c above ' + limit + '%')!
                  update(describe(p))
                  review(p)
                }}
              >
                Above {limit.toFixed(1)}%
              </button>
            ))}
            <small>Sample limits. You can change the value in your plan.</small>
          </fieldset>
        )}
        {(privacy || issue) && (
          <p className={correction || definitions?.length ? 'word-choice' : 'issue'} role="alert">
            {privacy || issue}
            {definitions?.map(question => (
              <button key={question} type="button" className="text" onClick={() => choose?.(question)}>
                {question}
              </button>
            ))}
            {correction && <strong>{correction}</strong>}
            {correction && <button type="button" className="text" onClick={() => choose?.(correction)}>Use corrected wording</button>}
          </p>
        )}
        <div className="end">
          <button className="text" type="button" onClick={manual}>
            <SlidersHorizontal size={18} />
            Build a plan
          </button>
          {thinking ? (
            <span className="button thinking" role="status">
              Thinking… <LoaderCircle size={20} aria-hidden="true" />
            </span>
          ) : (
            <button className="button" disabled={waitingForPolicy}>
              Review plan
              <ArrowRight />
            </button>
          )}
        </div>
      </form>
      <small className="note">
        Use made-up questions only. Leave out names and personal details.
      </small>
      <div className="examples">
        <h2>Try an example</h2>
        {[...examples, ambiguous].map((q) => (
          <button
            key={q}
            disabled={thinking}
            onClick={() => {
              update(q)
              document.querySelector('textarea')?.focus()
            }}
          >
            {q}
            <ArrowUpLeft size={20} />
          </button>
        ))}
      </div>
    </>
  )
}
function HistoryList({
  entries,
  open,
}: {
  entries: Entry[]
  open: (e: Entry) => void
}) {
  return (
    <>
      <h1>Earlier questions</h1>
      <p>Saved until you leave or reload the demo.</p>
      <div className="entries">
        {entries.map((e, i) => (
          <button key={i} onClick={() => open(e)}>
            <span>{e.question}</span>
            {e.answer.kind === 'released' ? (
              <strong>{e.answer.count.toLocaleString('en-US')} patients</strong>
            ) : (
              <small>
                {e.answer.kind === 'mismatch'
                  ? 'Calculations disagree'
                  : refusal}
              </small>
            )}
            <ArrowUpRight size={20} />
          </button>
        ))}
      </div>
    </>
  )
}

export default function Workspace({ route }: { route: string }) {
  const [role, setRole] = useState<Role | null>(null)
  const [question, write] = useState('')
  const [plan, edit] = useState<Plan | null>(null)
  const [record, show] = useState<Entry | null>(null)
  const [entries, save] = useState<Entry[]>([])
  const [pending, queue] = useState<Omit<Entry, 'answer'> | null>(null)
  const [failed, setFailed] = useState(false)
  const [retry, reset] = useState(0)
  const [ready, finish] = useState('')
  const page: Page =
    role === 'researcher' && Object.hasOwn(titles, route)
      ? (route as Page)
      : 'signin'
  // Deterministic previews for local QA. No outside request or persistent session.
  const fixture = retry
    ? ''
    : new URLSearchParams(location.search).get('simulate')
  const phase = fixture?.startsWith(page + '-')
    ? fixture.slice(page.length + 1)
    : ''
  const key = page + retry
  const busy =
    ready !== key ||
    phase === 'loading' ||
    (page === 'result' && !!pending && !phase && !failed)
  const missing =
    phase === 'empty' ||
    (page === 'history' && !entries.length) ||
    (page === 'plan' && !plan) ||
    (page === 'result' && !record && !pending)
  useEffect(() => {
    if (page === 'signin' && route === 'signin') {
      setRole(null)
      write('')
      edit(null)
      show(null)
      queue(null)
      save([])
    }
    if (page !== 'result') {
      queue(null)
      setFailed(false)
    }
    finish(key)
  }, [key, page, route, phase])
  useEffect(() => {
    if (page !== 'result' || phase || !pending || failed) return
    const controller = new AbortController()
    requestCount(pending.plan, controller.signal)
      .then((answer) => {
        if (controller.signal.aborted) return
        const entry = { ...pending, answer }
        save((list) => [entry, ...list])
        show(entry)
        queue(null)
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [page, pending, phase, failed])
  useEffect(() => {
    if (role && role !== 'researcher') return
    document.title = titles[page] + ' · Quorum demo'
    if (!busy)
      document
        .querySelector<HTMLElement>('main')
        ?.focus({ preventScroll: true })
  }, [page, role, busy])
  function review(p: Plan) {
    edit(p)
    show(null)
    go('plan')
  }
  function fresh() {
    write('')
    edit(null)
    show(null)
    if (phase) reset(retry + 1)
    go('ask')
  }
  function choose(r: Role) {
    setRole(r)
    go(r === 'researcher' ? 'ask' : home[r])
  }
  if (role && role !== 'researcher' && route !== 'signin')
    return <Operations key={role} role={role} route={route} />
  if (page === 'signin' && !phase) return <SignIn choose={choose} />
  const back = (
    <button className="text" onClick={fresh}>
      <Plus size={18} />
      New question
    </button>
  )
  function content() {
    if (busy)
      return (
        <div className="notice" role="status">
          <LoaderCircle className="spin" />
          <h1>{operations[page]}…</h1>
          {phase && (
            <button className="text" onClick={() => reset(retry + 1)}>
              Continue demo
            </button>
          )}
        </div>
      )
    if (phase === 'error' || (page === 'result' && failed))
      return (
        <div className="notice" role="alert">
          <h1>{errors[page]}</h1>
          <p>
            {page === 'result' ? 'Your plan is still here. ' : ''}Try again to
            resume the demo.
          </p>
          <button
            className="button"
            onClick={() => {
              setFailed(false)
              reset(retry + 1)
            }}
          >
            <RotateCcw size={17} />
            Try again
          </button>
        </div>
      )
    if (missing)
      return (
        <div className="notice">
          <h1>{empty[page]}</h1>
          {page === 'ask' || page === 'signin' ? (
            <button className="button" onClick={() => reset(retry + 1)}>
              Reload demo <RotateCcw size={17} />
            </button>
          ) : (
            <>
              <p>Start with a question about the sample patients.</p>
              {back}
            </>
          )}
        </div>
      )
    if (page === 'history')
      return (
        <HistoryList
          entries={entries}
          open={(entry) => {
            show(entry)
            write(entry.question)
            edit(entry.plan)
            go('result')
          }}
        />
      )
    if (page === 'plan' && plan) {
      const blank = !plan.diabetes && plan.drug === 'either' && !plan.lab
      return (
        <>
          <h1>Review your plan</h1>
          <p>{question || 'Choose who to count.'}</p>
          <form
            className="panel"
            onSubmit={(e) => {
              e.preventDefault()
              if (blank) return
              show(null)
              queue({
                plan,
                question: question || describe(plan),
              })
              go('result')
            }}
          >
            <PlanFields
              plan={plan}
              change={(p) => {
                edit(p)
                show(null)
                write(
                  Number.isFinite(p.age + p.threshold) &&
                    (p.lab || p.diabetes || p.drug !== 'either')
                    ? describe(p)
                    : '',
                )
              }}
            />
            {blank ? (
              <p className="issue" role="alert">
                Choose a diagnosis, medicine or test.
              </p>
            ) : (
              <small>Every filter must match. Each person counts once.</small>
            )}
            <div className="end">
              <a className="text" href="#ask">
                <ArrowLeft />
                Edit question
              </a>
              <button className="button" disabled={blank}>
                Run count
                <ArrowRight />
              </button>
            </div>
          </form>
        </>
      )
    }
    if (page === 'result' && record) {
      const answer = record.answer
      const released = answer.kind === 'released'
      return (
        <>
          <h1>{released ? 'Your count' : 'Count withheld'}</h1>
          <div className="panel answer">
            {answer.kind !== 'withheld' && <Decision answer={record.answer} />}
            {answer.kind === 'withheld' && (
              <div className="refusal">
                <LockKeyhole size={22} />
                <span>{why} Quorum also withholds every count below ten.</span>
              </div>
            )}
            {released && (
              <>
                <Definition plan={record.plan} />
                <div className="proof">
                  <h2>Checked twice</h2>
                  <p>
                    A separate pass over the sample histories also counted{' '}
                    <strong>
                      {answer.recount.toLocaleString('en-US')} patients
                    </strong>
                    .
                  </p>
                  <p>
                    Across the whole sample,{' '}
                    <strong>
                      {answer.held.toLocaleString('en-US')} lab results
                    </strong>{' '}
                    were held back because their units were unknown.
                  </p>
                </div>
                <details>
                  <summary>
                    View the query <Plus size={20} />
                  </summary>
                  <p>
                    Sample data. Day zero is the first prescription day. Each person counts once.
                  </p>
                  <pre>{answer.query}</pre>
                </details>
              </>
            )}
            <div className="end">
              {back}
              <button
                className="button"
                onClick={() => {
                  edit(record.plan)
                  go('plan')
                }}
              >
                Edit plan
                <ArrowRight />
              </button>
            </div>
          </div>
        </>
      )
    }
    return (
      <Ask
        question={question}
        write={write}
        review={review}
        manual={() => {
          write('')
          review(standard)
        }}
      />
    )
  }
  return (
    <div className="workspace">
      <header>
        <div className="wrap">
          <Brand />
          {role === 'researcher' && (
            <nav>
              <a
                aria-current={page !== 'history' ? 'page' : undefined}
                href="#ask"
              >
                <Plus />
                Ask
              </a>
              <a
                aria-current={page === 'history' ? 'page' : undefined}
                href="#history"
              >
                <History />
                Earlier questions
              </a>
            </nav>
          )}
          <div className="identity">
            {role && <span>{roles[role][0]}</span>}
            <a aria-label="Sign out" title="Sign out" href="#signin">
              <LogOut size={19} />
            </a>
          </div>
        </div>
      </header>
      <main tabIndex={-1} className={page}>
        <Ribbon />
        {content()}
        <div className="source">
          <Database size={15} /> Sample data · Demo session
        </div>
      </main>
    </div>
  )
}
