import './workspace.css'
import { useEffect, useState, useRef } from 'react'
import {
  ArrowUpRight,
  Check,
  Database,
  History,
  LogOut,
  Plus,
  LockKeyhole,
} from 'lucide-react'
import { Cloud } from './Cloud'
import { Brand } from './shared'
import { Ask, Ribbon } from './Workspace'
import { Operations } from './operations/Operations'
import { roles, roleKeys, type Role } from './operations/sample'
import {
  api, RateLimit,
  fromExample,
  criteria,
  label,
  type Query,
  type Answer,
} from './client'
import { Planning, visitorLimit, dailyLimit, begin, unfamiliar, Steps, fallback, unsupported, type Review } from './Planning'
import { interpret } from './demo'
import { Builder } from './Builder'
import { Destination, Activity, type Policy } from './Ai'
import { useResource } from './operations/resource'
import { Logbook } from './Logbook'
import './product.css'

import { source } from './source'

type User = { role: Role; email: string }
function message(e: unknown) {
  return e instanceof Error && e.name === 'Error'
    ? e.message
    : 'The service did not respond. Please try again.'
}
function go(page: string) {
  location.hash = page
}

function SignIn({ demo, done }: { demo: boolean; done: () => Promise<void> }) {
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [activate, toggle] = useState(false)
  const [success, show] = useState(false)
  async function submit(body: unknown) {
    wait(true)
    fail('')
    show(false)
    try {
      await api(demo ? '/demo' : activate ? '/accept' : '/login', body)
      if (activate) {
        toggle(false)
        show(true)
      } else await done()
    } catch (e) {
      fail(message(e))
    } finally {
      wait(false)
    }
  }
  return (
    <div className="signin">
      <header className="wrap">
        <Brand />
        <small>{source}</small>
      </header>
      <main className="wrap">
        <div className="art">
          <Cloud answer={{ kind: 'withheld' }} />
        </div>
        <div className="roles">
          <h1>{activate ? 'Set a password' : 'Sign in'}</h1>
          <p>
            {demo
              ? 'Choose a role to try Quorum with made-up records.'
              : activate
                ? 'Use the one-time code from your administrator.'
                : 'Use your hospital account to open your workspace.'}
          </p>
          {demo ? (
            roleKeys.map((role) => (
              <button
                key={role}
                disabled={busy}
                onClick={() => submit({ role })}
              >
                <span>
                  <strong>{roles[role][0]}</strong>
                  <small>{roles[role][1]}</small>
                </span>
                <ArrowUpRight />
              </button>
            ))
          ) : (
            <form
              key={String(activate)}
              className="login"
              onSubmit={(e) => {
                e.preventDefault()
                void submit(Object.fromEntries(new FormData(e.currentTarget)))
              }}
            >
              {activate ? (
                <label>
                  Invitation code
                  <input
                    name="invitation"
                    type="password"
                    autoComplete="off"
                    required
                    maxLength={43}
                  />
                </label>
              ) : (
                <label>
                  Email
                  <input
                    name="email"
                    type="email"
                    autoComplete="username"
                    required
                    maxLength={254}
                  />
                </label>
              )}
              <label>
                {activate
                  ? 'New password · at least 15 characters'
                  : 'Password'}
                <input
                  name="password"
                  type="password"
                  autoComplete={activate ? 'new-password' : 'current-password'}
                  required
                  minLength={activate ? 15 : 1}
                  maxLength={256}
                />
              </label>
              <button className="button" disabled={busy}>
                {activate ? 'Activate account' : 'Sign in'}
              </button>
              <button
                type="button"
                className="text"
                disabled={busy}
                onClick={() => {
                  toggle(!activate)
                  fail('')
                  show(false)
                }}
              >
                {activate ? 'Return to sign in' : 'Use an invitation'}
              </button>
            </form>
          )}
          {busy && <p role="status">Please wait…</p>}
          {success && (
            <p role="status">Account activated. Sign in with your email.</p>
          )}
          {error && (
            <p role="alert" className="issue">
              {error}
            </p>
          )}
        </div>
      </main>
    </div>
  )
}

function Research({ route }: { route: string }) {
  const ai=useResource<Policy>(route==='history'||route==='activity'?'':'/ai','AI destination')
  const [text, write] = useState('')
  const [plan, set] = useState<Query>({})
  const [answer, show] = useState<Answer>()
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const revision = useRef(0)
  const [starting, start] = useState(false)
  const [clarifying, clarify] = useState(false)
  const [definitions, offer] = useState<string[]>([])
  const [correction, suggest] = useState('')
  const [privacy, warn] = useState('')
  const [notice, explain] = useState('')
  const [review, ready] = useState<Review>()
  const id = /^draft\/([a-f0-9-]{36})$/.exec(route)?.[1]
  async function prepare(value = text) {
    if (starting) return
    const origin = location.hash
    warn('')
    suggest('')
    offer([])
    start(true)
    try {
      if(!ai.data) {warn('Wait for the AI settings or build a plan by hand.');return}
      const draft = await begin(value,ai.data.version)
      if (draft.reason === 'visitor_limit' || draft.reason === 'daily_limit') {
        edit({},draft.reason === 'visitor_limit' ? visitorLimit : dailyLimit())
        return
      }
      if(draft.reason==='changed'){ai.reload();warn('AI settings changed. Check where your question will go before trying again.');return}
      if (location.hash !== origin) return
      if (draft.reason === 'unsupported') {
        warn(unsupported)
        return
      }
      if (draft.reason === 'word') {
        const missing=unfamiliar(value,draft.unrecognized)
        warn((missing ? 'Unrecognized wording · '+missing+'. ' : '')+draft.prompt)
        offer(draft.choices || [])
        suggest(draft.correction || '')
        return
      }
      if (draft.reason === 'name' && draft.prompt) {
        warn(draft.prompt)
        return
      }
      if (draft.reason === 'screen') {
        warn(
          'This looks personal. Ask about a group and leave out names and private details.',
        )
        return
      }
      if (draft.state === 'thinking' && draft.id) {
        ready(undefined)
        explain('')
        clarify(false)
        go('draft/' + draft.id)
        return
      }
      const example = draft.reason === 'offline' && interpret(text)
      if (example) edit(fromExample(example))
      else
        edit(
          {},
          draft.reason === 'offline'
            ? 'AI is off or unavailable. Use the form below to choose who to count.'
            : fallback,
        )
    } catch (error) {
      if (location.hash === origin) edit({}, error instanceof RateLimit ? error.message : fallback)
    } finally {
      start(false)
    }
  }
  function revise(query: Query) {
    revision.current++
    set(query)
    show(undefined)
    fail('')
  }
  function edit(query: Query, reason = '') {
    ready(undefined)
    explain(reason)
    revise(query)
    go('plan')
  }
  async function run() {
    if (id && (!review || review.partial || plan !== review.original)) return
    const submitted = revision.current
    wait(true)
    fail('')
    try {
      const result = await api<Answer>(
        id ? '/questions?draft=' + id : '/questions',
        plan,
      )
      if (
        result.status === 'released' &&
        (!result.verified ||
          result.count !== result.recount ||
          !Number.isSafeInteger(result.count) ||
          result.count < 10)
      )
        throw new Error('We could not verify this count. Please try again.')
      if (location.hash === '#' + route && submitted === revision.current) {
        ready(undefined)
        show(result)
        go('result')
      }
    } catch (e) {
      fail(message(e))
    } finally {
      wait(false)
    }
  }
  const page =
    route==='activity'?'activity':route === 'history'
      ? 'history'
      : route === 'result' && answer
        ? 'result'
        : id && id !== review?.id
          ? 'draft'
          : route === 'plan' || id
            ? 'plan'
            : 'ask'
  const composing = page === 'ask' || (page === 'draft' && !clarifying)
  useEffect(() => {
    if (id && !composing) {
      const main = document.querySelector('main')
      main?.focus({ preventScroll: true })
      window.scrollTo(0, 0)
    }
  }, [id, composing, page])
  return (
    <div className="workspace">
      <header>
        <div className="wrap">
          <Brand />
          <nav>
            <a
              href="#ask"
              aria-current={composing ? 'page' : undefined}
              onClick={() => { write(''); warn(''); suggest(''); offer([]) }}
            >
              <Plus /> Ask
            </a>
            <a
              href="#history"
              aria-current={page === 'history' ? 'page' : undefined}
            >
              <History /> Earlier questions
            </a>
          </nav>
          <div className="identity">
            <span>Researcher</span>
            <a href="#signout" aria-label="Sign out">
              <LogOut size={19} />
            </a>
          </div>
        </div>
      </header>
      <main className={composing ? 'ask' : page}>
        {(composing || page === 'history' || page === 'result') && <Ribbon />}
        {page==='activity'&&<Activity/>}
        {page==='draft' && !composing && (ai.data?<Destination policy={ai.data}/>:ai.notice)}
        {composing && (
          <Ask
            question={text}
            destination={ai.data ? <Destination policy={ai.data}/> : ai.notice}
            prepare={prepare}
            waitingForPolicy={!ai.data}
            thinking={starting || page === 'draft'}
            privacy={privacy}
            definitions={definitions}
            choose={(question) => {write(question); void prepare(question)}}
            correction={correction}
            write={(value) => {
              offer([])
              suggest('')
              warn('')
              write(value)
            }}
            review={(p) => edit(fromExample(p))}
            manual={() => edit({})}
          />
        )}
        {page === 'history' && <><a className="op-link" href="#activity">View AI activity ↗</a><Logbook open={edit} /></>}
        {page === 'draft' && id && (
          <Planning
            key={id}
            id={id}
            onQuestion={write}
            onClarify={clarify}
            manual={(reason) => edit({}, reason || fallback)}
            finish={(draft) => {
              revise(draft.original)
              explain('')
              ready(draft)
            }}
          />
        )}
        {page === 'plan' && (
          <>
            {notice && !id && text && <p className="draft-question">{text}</p>}
            {notice && <p role="status">{notice}</p>}
            <Builder
              review={id ? review : undefined}
              steps={id && review ? <Steps steps={review.steps} /> : undefined}
              plan={plan}
              change={revise}
              manual={() => edit(plan, 'You chose these filters. Check them before you count.')}
              busy={busy}
              error={error}
              run={run}
            />
          </>
        )}
        {page === 'result' && answer && (
          <>
            <h1>
              {answer.status === 'released' ? 'Your count' : 'Count withheld'}
            </h1>
            <div className="panel answer">
              {answer.status === 'released' ? (
                <>
                  <div className="total">
                    <strong>{answer.count?.toLocaleString('en-US')}</strong>{' '}
                    patients
                  </div>
                  <div className="proof">
                    <h2>
                      <Check size={20} /> Both counts found the same patients
                    </h2>
                    <div className="checks">
                      <div>
                        First count{' '}
                        <strong>{answer.count.toLocaleString('en-US')}</strong>
                      </div>
                      <div>
                        Independent recount{' '}
                        <strong>
                          {answer.recount.toLocaleString('en-US')}
                        </strong>
                      </div>
                    </div>
                    <p>
                      We counted twice, using two different methods. Check that the filters below match your question.
                    </p>
                  </div>
                  <section className="limits">
                    <h2>How to read this count</h2>
                    {Array.from(
                      new Set(
                        [
                          plan.anchor,
                          ...(plan.all || []),
                          ...(plan.any || []),
                        ].flatMap((r) => (r?.lab ? [r.lab] : [])),
                      ),
                    ).map((lab) => (
                      <p key={lab}>
                        {label({ lab })} ·{' '}
                        {answer.held_tests.includes(lab)
                          ? 'Some values in these files were held back. We left them out of comparisons.'
                          : 'No values were held back for this test.'}
                      </p>
                    ))}
                    {answer.limitations.map((s) => (
                      <p key={s}>{s}</p>
                    ))}
                    <p>
                      We count each person once. We hide counts below 10 and check for small changes from earlier groups. Combining answers can still reveal private details.
                    </p>
                  </section>
                </>
              ) : (
                <div className="refusal">
                  <LockKeyhole /> {answer.reason === 'Too close to another group.'
                    ? 'This answer would be too close to an earlier answer or a known group. Together they could reveal a few people. This is privacy protection at work.'
                    : 'Quorum hid this count to protect a small group. Try a broader question.'}
                </div>
              )}
              <ul className="definition">
                {criteria(plan).map((line, i) => (
                  <li key={i}>
                    <Check size={18} />
                    {line}
                  </li>
                ))}
              </ul>
              <div className="end">
                <a className="text" href="#ask" onClick={() => write('')}>
                  New question
                </a>
                <button className="button" onClick={() => edit(plan)}>
                  Edit plan
                </button>
              </div>
            </div>
          </>
        )}
        <div className="source">
          <Database size={15} /> {source}
        </div>
      </main>
    </div>
  )
}

export default function Workbench({user, route, demo, refresh}: {
  user?: User
  route: string
  demo: boolean
  refresh: () => Promise<void>
}) {
  if (!user) return <SignIn demo={demo} done={refresh} />
  if (user.role === 'researcher')
    return <Research key={user.email} route={route} />
  return (
    <Operations connected demo={demo} role={user.role} route={route}>
      {user.role === 'officer' ? <Logbook /> : null}
    </Operations>
  )
}
