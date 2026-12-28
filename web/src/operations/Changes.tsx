import { useEffect, useState } from 'react'
import {
  Archive, ArrowDownToLine, Database, History, MonitorCog, RefreshCw,
  ShieldAlert, ShieldCheck, TestTubes, UserRound,
} from 'lucide-react'
import { api } from '../client'
import { localTime } from '../localTime'
import './changes.css'

type Entry = {
  action: string
  happened: string
  actor: string | null
  target: string | null
  detail: string | null
  draft_hours: number | null
  sent_hours: number | null
}
type Page = { intact: boolean; items: Entry[]; next: number | null }

const names: Record<string, string> = {
  officer: 'privacy officer', admin: 'administrator', manager: 'data manager',
  researcher: 'researcher', inside: 'Hospital AI', openai: 'OpenAI', muse: 'Muse', groq: 'Groq',
}
function event(e: Entry): [typeof Archive, string] {
  const member = e.target ?? 'a member'
  const choice = names[e.detail ?? '']
  switch (e.action) {
    case 'upgrade': return [History, 'Started the change log during an upgrade']
    case 'load': return [Database, 'Loaded and checked the data']
    case 'reset': return [History, 'Reset the shared answer history']
    case 'backup': case 'nightly': return [Archive, 'Started a backup']
    case 'saved': case 'scheduled': return [Archive, 'Saved a verified backup']
    case 'restore': return [ArrowDownToLine, 'Restored the server from a backup']
    case 'bootstrap': return [UserRound, 'Made ' + member + ' the first administrator']
    case 'invite': return [UserRound, 'Invited ' + member + ' as ' + choice]
    case 'accept': return [UserRound, 'Accepted an invitation']
    case 'role': return [UserRound, 'Changed the role of ' + member + ' to ' + choice]
    case 'block': return [UserRound, 'Blocked access for ' + member]
    case 'unblock': return [UserRound, 'Restored access for ' + member]
    case 'register': return [MonitorCog, 'Saved the connection to ' + choice]
    case 'remove': return [MonitorCog, 'Removed the connection to ' + choice]
    case 'stop': return [MonitorCog, 'Turned off AI']
    case 'policy': return [MonitorCog, (choice ? 'Allowed ' + choice : 'Disabled AI') +
      ' · Keep drafts for ' + e.draft_hours + ' h and sent text for ' + e.sent_hours + ' h']
    case 'correct': return [TestTubes, 'Approved the protein unit correction']
    case 'undo': return [TestTubes, 'Undid the protein unit correction']
    default: return [History, 'Unrecognized change']
  }
}

export function Changes() {
  const [page, setPage] = useState<Page>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  async function load(before?: number) {
    setBusy(true)
    setError('')
    try {
      const result = await api<Page>('/changes' + (before ? '?before=' + before : ''))
      setPage(prev => before && result.intact && prev
        ? { ...result, items: [...prev.items, ...result.items] }
        : result)
    } catch (e) {
      setPage(undefined)
      setError(e instanceof Error ? e.message : 'Could not check the change log.')
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => { void load() }, [])
  return <>
    <div className="op-heading">
      <div>
        <h1>Change log</h1>
        <p>Newest first, in your time zone</p>
      </div>
      <button className="change-refresh" disabled={busy} onClick={() => void load()}>
        <RefreshCw size={16} aria-hidden /> {error ? 'Try again' : 'Refresh'}
      </button>
    </div>
    {error && <p role="alert">{error}</p>}
    {busy && <p role="status">Checking the change log…</p>}
    {page && !page.intact && (
      <div className="change-warning" role="alert">
        <ShieldAlert size={26} aria-hidden />
        <div><strong>The change log may have been altered.</strong>
          <p>Entries are missing or no longer match. Ask the server operator to compare a trusted backup before relying on this log.</p>
        </div>
      </div>
    )}
    {page?.intact && <section className="changes" aria-label="Recorded changes">
      <div className="change-status"><ShieldCheck size={19} aria-hidden /> No gaps or edits detected</div>
      {!page.items.length && <p>No changes to show yet.</p>}
      <ol>
        {page.items.map((e, index) => {
          const [Icon, description] = event(e)
          const who = e.actor || (['nightly','scheduled'].includes(e.action) ? 'the nightly schedule' : 'the operator')
          return <li key={index}>
            <span className="change-icon"><Icon size={20} aria-hidden /></span>
            <div><strong>{description}</strong><p>By {who}</p></div>
            <time dateTime={e.happened}>{localTime(e.happened)}</time>
          </li>
        })}
      </ol>
      {page.next && <button className="button" disabled={busy}
        onClick={() => void load(page.next!)}>Load older changes</button>}
    </section>}
  </>
}
