import './style.css'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import Landing from './Landing'
import { api, RateLimit } from './client'
import { roles, type Role } from './operations/sample'
import { demoMode } from './source'

const loadWorkspace = () => import('./Workbench')
const Workbench = lazy(loadWorkspace)
const home = {manager: 'loads', officer: 'decisions', admin: 'members'}

type User = { role: Role; email: string }
function message(e: unknown) {
  return e instanceof Error && e.name === 'Error'
    ? e.message
    : 'The service did not respond. Please try again.'
}
function go(page: string) {
  location.hash = page
}

function Product() {
  const [opening, choose] = useState<Role>()
  async function enter(role: Role) {
    if (opening) return
    choose(role)
    try {
      await Promise.all([api('/demo', {role}), loadWorkspace()])
      await refresh()
      go(role === 'researcher' ? 'ask' : home[role])
    } catch (e) {
      fail(message(e))
    } finally {
      choose(undefined)
    }
  }
  const [user, set] = useState<User>()
  const [demo, enable] = useState<boolean>()
  const [error, fail] = useState('')
  const [route, move] = useState(location.hash.slice(1))
  const revision = useRef(0)
  async function refresh() {
    const snapshot = ++revision.current
    const current = await api<User>('/session')
    if (snapshot !== revision.current) return
    set(current)
    if (location.hash === '#signin' || location.hash === '#signout')
      go(current.role === 'researcher' ? 'ask' : home[current.role])
  }
  useEffect(() => {
    async function start() {
      try {
        try {
          await refresh()
        } catch (e) {
          if (message(e) !== 'Sign in again.') throw e
        }
        enable(demoMode)
      } catch (e) {
        fail(message(e))
      }
    }
    void start()
    const root = document.getElementById('root')!
    root.dataset.ready = 'true'
    const pending = root.dataset.role as Role | undefined
    delete root.dataset.role
    if (demoMode && pending && Object.hasOwn(roles, pending)) void enter(pending)
    function change() {
      move(location.hash.slice(1))
      if (!location.hash.startsWith('#draft/')) window.scrollTo(0, 0)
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
        .catch((error) => {
          if (error instanceof RateLimit) return fail(error.message)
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
    if ((landing && !route) || route.startsWith('draft/')) return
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
  if (landing)
    return (
      <Landing
        demo={demoMode}
        signedIn={!!user}
        enter={demoMode ? enter : undefined}
        opening={opening}
      />
    )
  const loading = <main className="startup" role="status">Opening Quorum…</main>
  if (demo === undefined || (user && ['signin', 'signout'].includes(route))) return loading
  return (
    <Suspense fallback={loading}>
      <Workbench demo={demo} user={user} route={route} refresh={refresh} />
    </Suspense>
  )
}
createRoot(document.getElementById('root')!).render(<Product />)
