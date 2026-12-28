import './style.css'
import './workspace.css'
import { useEffect, useState, useRef } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowUpRight,
  Check,
  Database,
  History,
  LogOut,
  Plus,
  LockKeyhole,
} from 'lucide-react'
import Landing from './Landing'
import { Cloud } from './Cloud'
import { Brand } from './shared'
import { Ask, Ribbon } from './Workspace'
import { Operations, home } from './operations/Operations'
import { roles, roleKeys, type Role } from './operations/sample'
import {
  api,
  fromExample,
  criteria,
  label,
  type Query,
  type Answer,
} from './client'
import { Planning, networkLimit, visitorLimit, dailyLimit, begin, unfamiliar, Steps, fallback, unsupported, type Review } from './Planning'
import { interpret, standard, examples } from './demo'
import { Builder } from './Builder'
import { Destination, Activity, type Policy } from './Ai'
import { useResource } from './operations/resource'
import { Logbook } from './Logbook'
import './product.css'

const online = document.documentElement.hasAttribute('data-public')
const samples = [
  examples[0],
  examples[0].replace('5.7%', '5.8%'),
  examples[0].replace('5.7%', '9%'),
  'What was the average HbA1c after starting metformin?',
]
const sampleRoutes = ['standard', 'near', 'rare', 'unsupported']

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
        <small>Sample data</small>
      </header>
      <main className="wrap">
        <div className="art">
          <Cloud answer={{ kind: 'withheld' }} />
        </div>
        <div className="roles">
          <h1>{activate ? 'Set a password' : 'Sign in'}</h1>
          <p>
            {demo
              ? 'Choose a demo role to explore Quorum with synthetic data.'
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
  const [text, write] = useState(() => online && route === 'ask' ? sessionStorage.getItem('quorum-input') || '' : '')
  useEffect(() => { if (online) sessionStorage.removeItem('quorum-input') }, [])
  const [plan, set] = useState<Query>({})
  const [answer, show] = useState<Answer>()
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const revision = useRef(0)
  const [starting, start] = useState(false)
  const [correction, suggest] = useState('')
  const [privacy, warn] = useState('')
  const [notice, explain] = useState('')
  const [review, ready] = useState<Review>()
  const id = /^draft\/([a-f0-9-]{36})$/.exec(route)?.[1]
  function showExample(index: number) {
    write(samples[index])
    if (index === 3) {
      warn('This service counts people. It cannot calculate an average lab value. Try a threshold or range instead.')
      go('ask')
    } else edit(fromExample({...standard,threshold:[5.7,5.8,9][index]}))
  }
  useEffect(() => {
    const index = sampleRoutes.indexOf(route)
    if (online && index >= 0) showExample(index)
  }, [route])
  async function prepare(value = text) {
    if (starting) return
    const origin = location.hash
    warn('')
    suggest('')
    start(true)
    try {
      if(!ai.data) {warn('Check the AI destination first or build a plan manually.');return}
      const draft = await begin(value,ai.data.version)
      if (draft.reason === 'network_limit' || draft.reason === 'visitor_limit' || draft.reason === 'daily_limit') {
        edit({},draft.reason === 'network_limit' ? networkLimit : draft.reason === 'visitor_limit' ? visitorLimit : dailyLimit)
        return
      }
      if(draft.reason==='changed'){ai.reload();warn('AI settings changed. Check the new destination before continuing.');return}
      if (location.hash !== origin) return
      if (draft.reason === 'unsupported') {
        warn(unsupported)
        return
      }
      if (draft.reason === 'word') {
        const missing=unfamiliar(value,draft.unrecognized)
        warn((missing ? 'Unrecognized wording · '+missing+'. ' : '')+draft.prompt)
        suggest(draft.correction || '')
        return
      }
      if (draft.reason === 'name' && draft.prompt) {
        warn(draft.prompt)
        return
      }
      if (draft.reason === 'screen') {
        warn(
          'This looks personal. Please ask about a group without names or identifying details.',
        )
        return
      }
      if (draft.state === 'thinking' && draft.id) {
        ready(undefined)
        explain('')
        go('draft/' + draft.id)
        return
      }
      const example = draft.reason === 'offline' && interpret(text)
      if (example) edit(fromExample(example))
      else
        edit(
          {},
          draft.reason === 'offline'
            ? 'AI is off or unavailable. Choose your filters below.'
            : fallback,
        )
    } catch {
      if (location.hash === origin) edit({}, fallback)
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
  return (
    <div className="workspace">
      <header>
        <div className="wrap">
          <Brand />
          <nav>
            <a
              href="#ask"
              aria-current={page === 'ask' ? 'page' : undefined}
              onClick={() => { write(''); warn(''); suggest('') }}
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
      <main className={page}>
        {page !== 'plan' && page !== 'draft' && page!=='activity' && <Ribbon />}
        {page==='activity'&&<Activity/>}
        {page==='draft'&& (ai.data?<Destination policy={ai.data}/>:ai.notice)}
        {page === 'ask' && starting && <h1 role="status">Thinking…</h1>}
        {page === 'ask' && !starting && (
          <Ask
            question={text}
            destination={ai.data ? <Destination policy={ai.data}/> : ai.notice}
            suggestions={online ? samples : undefined}
            onExample={online ? q => showExample(samples.indexOf(q)) : undefined}
            prepare={prepare}
            waitingForPolicy={!ai.data}
            privacy={privacy}
            correction={correction}
            correct={() => {write(correction); void prepare(correction)}}
            write={(value) => {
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
              manual={() => edit(plan, 'Manual plan. Review your own definition before running.')}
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
                      <Check size={20} /> The counts agree for these filters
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
                      The first count used the searchable data. The second
                      started again from the stored records. They matched on patient
                      membership. Check the filters below against your question.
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
                          ? 'Some results across the loaded files were held back from value comparisons.'
                          : 'No results were held back for this test across the loaded files.'}
                      </p>
                    ))}
                    {answer.limitations.map((s) => (
                      <p key={s}>{s}</p>
                    ))}
                    <p>
                      Each patient counts once. We withhold counts below ten and
                      check for small differences with earlier groups. Combining
                      answers can still reveal information.
                    </p>
                  </section>
                </>
              ) : (
                <div className="refusal">
                  <LockKeyhole /> This answer could reveal a small group, alone
                  or alongside other counts. Try a broader question.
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
          <Database size={15} /> {online ? 'Invented hospital · 2,000 fictional patients' : 'Loaded synthetic records'}
        </div>
      </main>
    </div>
  )
}

function Product() {
  const [user, set] = useState<User>()
  const [demo, enable] = useState<boolean>()
  const [error, fail] = useState('')
  const [route, move] = useState(location.hash.slice(1))
  async function refresh() {
    const current = await api<User>('/session')
    if (!online) await api('/workspace/' + current.role)
    set(current)
    if (location.hash === '#signin' || location.hash === '#signout')
      go(current.role === 'researcher' ? 'ask' : home[current.role])
  }
  useEffect(() => {
    async function start() {
      try {
        const config = online ? { demo: true } : await api<{ demo: boolean }>('/config')
        try {
          await refresh()
        } catch (e) {
          if (message(e) !== 'Sign in again.') throw e
        }
        enable(config.demo)
      } catch (e) {
        fail(message(e))
      }
    }
    void start()
    function change() {
      move(location.hash.slice(1))
      window.scrollTo(0, 0)
    }
    function expire() {
      set(undefined)
      go('signin')
    }
    window.addEventListener('hashchange', change)
    window.addEventListener('expired', expire)
    return () => {
      window.removeEventListener('hashchange', change)
      window.removeEventListener('expired', expire)
    }
  }, [])
  useEffect(() => {
    if (!user) return
    function check() {
      api<User>('/workspace/' + user!.role)
        .then((now) => {
          if (now.email !== user!.email) location.reload()
        })
        .catch(() => {
          set(undefined)
          go('signin')
        })
    }
    const timer = setInterval(check, 15000)
    window.addEventListener('focus', check)
    return () => {
      clearInterval(timer)
      window.removeEventListener('focus', check)
    }
  }, [user])
  useEffect(() => {
    if (user && route === 'signin') {
      go(user.role === 'researcher' ? 'ask' : home[user.role])
    }
    if (user && route === 'signout' && location.hash === '#signout') {
      api('/logout', {})
        .then(() => {
          if (online) { location.replace('/'); return }
          set(undefined)
          go('signin')
        })
        .catch((e) => fail(message(e)))
    }
  }, [route, user])
  const landing = ['', 'how', 'privacy', 'faq'].includes(route)
  useEffect(() => {
    if (demo === undefined) return
    document.title =
      (landing
        ? 'Private patient counts'
        : user
          ? roles[user.role][0]
          : 'Sign in') + ' · Quorum'
    if (landing && !route) return
    const target =
      document.getElementById(route) ||
      document.querySelector<HTMLElement>('main')
    if (target) {
      target.tabIndex = -1
      target.focus({ preventScroll: true })
      if (landing && route) target.scrollIntoView()
    }
  }, [demo, route, user, landing])
  if (error)
    return (
      <main className="startup" role="alert">
        {error}{' '}
        <button className="text" onClick={() => location.reload()}>
          Try again
        </button>
      </main>
    )
  // The public home can paint while session validation is in flight.
  if (online && landing) {
    location.replace('/')
    return null
  }
  if (landing)
    return (
      <Landing
        demo={demo ?? document.documentElement.hasAttribute('data-demo')}
        signedIn={!!user}
      />
    )
  if (demo === undefined || (user && ['signin', 'signout'].includes(route)))
    return (
      <main className="startup" role="status">
        Opening Quorum…
      </main>
    )
  if (!user) return <SignIn demo={demo} done={refresh} />
  if (user.role === 'researcher')
    return <Research key={user.email} route={route} />
  return (
    <Operations connected demo={demo} role={user.role} route={route}>
      {user.role === 'officer' ? <Logbook /> : null}
    </Operations>
  )
}
createRoot(document.getElementById('root')!).render(<Product />)
