import { useEffect, useState } from 'react'
import { api } from '../client'

export function useResource<T>(path: string, title: string) {
  const [round, refresh] = useState(0)
  const [response, set] = useState<{ path: string; round: number; data?: T }>()
  const reload = () => refresh((n) => n + 1)
  useEffect(() => {
    if (!path) return
    let live = true
    api<T>(path)
      .then((data) => {
        if (live) set({ path, round, data })
      })
      .catch(() => {
        if (live) set({ path, round })
      })
    return () => {
      live = false
    }
  }, [path, round])
  const loading = response?.path !== path || response.round !== round
  const data = loading ? undefined : response.data
  const notice = loading ? (
    <div className="op-empty" role="status">
      Loading {title}…
    </div>
  ) : (
    <div className="op-empty" role="alert">
      <p>Couldn’t load {title}.</p>
      <button className="op-link" onClick={reload}>
        Try again
      </button>
    </div>
  )
  return { data, notice, reload }
}
