import './style.css'
import './workspace.css'
import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowUpRight,
  Database,
  History,
  LogOut,
  Plus,
  LockKeyhole,
} from 'lucide-react'
import { Cloud } from './Cloud'
import { Brand } from './shared'
import { Ask, Ribbon } from './Workspace'
import { Operations, home } from './operations/Operations'
import { roles, roleKeys, type Role } from './operations/sample'
import { api, fromExample, summary, type Query, type Answer } from './client'
import { Builder } from './Builder'
import { Logbook } from './Logbook'
import './product.css'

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
  const [text, write] = useState('')
  const [plan, set] = useState<Query>({})
  const [answer, show] = useState<Answer>()
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  function edit(query: Query) {
    set(query)
    show(undefined)
    fail('')
    go('plan')
  }
  async function run() {
    wait(true)
    fail('')
    try {
      const result = await api<Answer>('/questions', plan)
      if (location.hash === '#plan') {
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
    route === 'history'
      ? 'history'
      : route === 'result' && answer
        ? 'result'
        : route === 'plan'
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
              onClick={() => write('')}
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
            <a href="#signin" aria-label="Sign out">
              <LogOut size={19} />
            </a>
          </div>
        </div>
      </header>
      <main className={page}>
        <Ribbon />
        {page === 'ask' && (
          <Ask
            question={text}
            write={write}
            review={(p) => edit(fromExample(p))}
            manual={() => edit({})}
          />
        )}
        {page === 'history' && <Logbook open={edit} />}
        {page === 'plan' && (
          <Builder
            plan={plan}
            change={set}
            busy={busy}
            error={error}
            run={run}
          />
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
                    <h2>Checked twice</h2>
                    <p>
                      Two independent calculations matched the same patients in
                      the loaded synthetic records.
                    </p>
                    {answer.limitations?.map((s) => (
                      <p key={s}>{s}</p>
                    ))}
                  </div>
                </>
              ) : (
                <div className="refusal">
                  <LockKeyhole /> Privacy rules prevent release. Small groups
                  and comparisons that could reveal them are protected.
                </div>
              )}
              <p className="criteria">{summary(plan)}</p>
              <details>
                <summary>View the plan</summary>
                <pre>{JSON.stringify(plan, null, 2)}</pre>
              </details>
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
          <Database size={15} /> Sample data · Loaded synthetic records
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
    await api('/workspace/' + current.role)
    set(current)
    if (!location.hash || location.hash === '#signin')
      go(current.role === 'researcher' ? 'ask' : home[current.role])
  }
  useEffect(() => {
    async function start() {
      try {
        const config = await api<{ demo: boolean }>('/config')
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
    document.title = (user ? roles[user.role][0] : 'Sign in') + ' · Quorum'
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
    if (user && route === 'signin' && location.hash === '#signin') {
      api('/logout', {})
        .then(() => set(undefined))
        .catch((e) => fail(message(e)))
    }
  }, [route, user])
  if (error)
    return (
      <main className="startup" role="alert">
        {error}{' '}
        <button className="text" onClick={() => location.reload()}>
          Try again
        </button>
      </main>
    )
  if (demo === undefined || (user && route === 'signin'))
    return (
      <main className="startup" role="status">
        Opening Quorum…
      </main>
    )
  if (!user) return <SignIn demo={demo} done={refresh} />
  if (user.role === 'researcher') return <Research route={route} />
  return (
    <Operations connected role={user.role} route={route}>
      {user.role === 'officer' ? <Logbook /> : null}
    </Operations>
  )
}
createRoot(document.getElementById('root')!).render(<Product />)
