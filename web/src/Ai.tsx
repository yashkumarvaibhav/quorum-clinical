import { localTime as stamp } from './localTime'
import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  ShieldCheck,
  Server,
  Power,
  RefreshCw,
} from 'lucide-react'
import { api } from './client'
import { useResource } from './operations/resource'
import './ai.css'

type Route = {
  service: string
  endpoint: string
  model: string
  available: boolean
}
export type Policy = {
  version: number
  chosen: string | null
  active: Route | null
  connections: Route[]
  options?: Route[]
  needs_local_key?: boolean
  demo: boolean
  draft_hours: number
  sent_hours: number
  cleaned: string | null
}
const names: Record<string, string> = {
  openai: 'OpenAI',
  muse: 'Meta',
  groq: 'Groq',
  inside: 'Hospital AI',
}
function duration(n: number) {
  const days = Math.floor(n / 24)
  const hours = n % 24
  return [
    days ? days + (days === 1 ? ' day' : ' days') : '',
    hours ? hours + (hours === 1 ? ' hour' : ' hours') : '',
  ].filter(Boolean).join(' ')
}

export function Destination({ policy }: { policy: Policy }) {
  const r = policy.active
  return (
    <>
    {policy.needs_local_key && (
      <p>Plain-language questions are off because no key was verified, so restart with <code>--open</code> and enter an OpenAI key to enable them.</p>
    )}
    <div className="ai-route">
      {r ? (
        <details>
          <summary>
            <ShieldCheck size={16} />
            {r.service === 'inside' ? 'Hospital AI' : 'Outside · ' + names[r.service]}
            {!r.available && ' · Offline'}
          </summary>
          <div>
            <strong>{r.model}</strong> · {r.endpoint}
            <p>
              {!r.available
                ? 'This service is offline. You can still build a plan by hand.'
                : r.service === 'inside'
                  ? 'Your hospital’s AI can receive your full question and replies, including unfamiliar words. Leave out personal details.'
                  : 'Only checked words from your question and replies can go to this AI. Quorum never sends patient records.'}
            </p>
            <p>
              Your draft expires within {duration(policy.draft_hours)}. Quorum’s copy of what it sends to AI expires within {duration(policy.sent_hours)}.
            </p>
          </div>
        </details>
      ) : <strong>AI is off</strong>}
      <a href="#activity" aria-label="View AI activity">
        AI activity <ArrowUpRight size={14} />
      </a>
    </div>
    </>
  )
}

export function AiSettings({ admin = false }: { admin?: boolean }) {
  const { data, notice, reload } = useResource<Policy>('/ai', 'AI settings')
  const [busy, wait] = useState(false)
  const [status, say] = useState('')
  async function save(body: object | null) {
    if (!data || busy) return
    wait(true)
    say('')
    try {
      await api(
        body === null
          ? '/officer/ai/stop'
          : admin
            ? '/admin/ai'
            : '/officer/ai',
        {
          version: data.version,
          ...body,
        },
      )
      say(
        admin
          ? 'Saved. The privacy officer chooses which AI the hospital can use.'
          : 'Saved. Start any open questions again.',
      )
    } catch {
      say(
        'We couldn’t confirm the change. Check your settings before trying again.',
      )
    } finally {
      wait(false)
      reload()
    }
  }
  return (
    <section className="ai-panel">
      <div className="op-heading">
        <h1>{admin ? 'AI connections' : 'AI permissions'}</h1>
        <button className="op-link" onClick={reload} disabled={busy}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>
      {status && <p role="status">{status}</p>}
      {data ? (
        <Settings key={data.version} {...{ data, admin, save, busy }} />
      ) : (
        notice
      )}
    </section>
  )
}

function Settings({
  data,
  admin,
  save,
  busy,
}: {
  data: Policy
  admin: boolean
  save: (b: object | null) => void
  busy: boolean
}) {
  const [chosen, pick] = useState(data.chosen)
  const [model, type] = useState(
    data.connections.find((x) => x.service === 'inside')?.model || '',
  )
  const [draft, draftTime] = useState(String(data.draft_hours))
  const [sent, sentTime] = useState(String(data.sent_hours))
  const routes = data.options ?? data.connections
  return (
    <>
      <div className="ai-current">
        {data.active ? <Server /> : <Power />}
        <div>
          <small>
            Current AI · {data.demo ? 'Read-only demo' : 'This hospital'}
          </small>
          <h2>
            {data.active
              ? names[data.active.service] + ' · ' + data.active.model
              : 'AI off'}
          </h2>
          {data.active && (
            <p>
              {data.active.endpoint}{' '}
              {data.active.available ? '' : ' · Unavailable'}
            </p>
          )}
        </div>
        {!admin && !data.demo && data.active && (
          <button
            className="ai-stop"
            disabled={busy}
            onClick={() => save(null)}
          >
            Turn AI off
          </button>
        )}
      </div>
      {data.demo && (
        <p>
          Only this AI service is allowed in the demo. Visitors can’t change it.
        </p>
      )}
      {!data.demo && (
        <p>
          {admin
            ? 'Add an AI service for the privacy officer to approve. Changing the service in use turns AI off. Access keys stay on the server.'
            : 'Choose one service or turn AI off. Quorum won’t switch services on its own. Turning AI off stops new messages. It can’t take back text already sent.'}
        </p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (!admin && !data.demo)
            save({
              service: chosen,
              draft_hours: Number(draft),
              sent_hours: Number(sent),
            })
        }}
      >
        <fieldset disabled={data.demo || busy}>
          <legend>
            {admin ? 'Available connections' : 'Where can questions go?'}
          </legend>
          {!admin && (
            <div className="ai-item">
              <input
                type="radio"
                id="none"
                name="service"
                checked={!chosen}
                onChange={() => pick(null)}
              />
              <div>
                <label htmlFor="none">No AI</label>
                <p>Researchers can still count patients using the form.</p>
              </div>
            </div>
          )}
          {!routes.length && (
            <p>No AI services yet. An admin can add one.</p>
          )}
          {routes.map((r) => {
            const inside = r.service === 'inside'
            const existing = data.connections.find(
              (x) => x.service === r.service,
            )
            return (
              <div className="ai-item" key={r.service}>
                {!admin && (
                  <input
                    type="radio"
                    id={'route-' + r.service}
                    name="service"
                    checked={chosen === r.service}
                    onChange={() => pick(r.service)}
                  />
                )}
                <div>
                  <label htmlFor={'route-' + r.service}>
                    <strong>
                      {inside
                        ? 'Inside the hospital'
                        : 'Outside · ' + names[r.service]}
                      {r.model ? ' · ' + r.model : ''}
                    </strong>
                  </label>
                  <p>
                    {r.endpoint ||
                      'Ask the server administrator to add the hospital AI address (QUORUM_INTERNAL_URL).'}
                  </p>
                  <small>
                    {inside
                      ? 'This AI can receive the full question and replies. Check that it keeps them inside the hospital.'
                      : 'Unknown words are never sent to this service.'}{' '}
                    {!r.available && 'This server can’t use it yet.'}
                  </small>
                  {admin && existing && (
                    <p>
                      Registered · {existing.endpoint} · {existing.model}
                    </p>
                  )}
                  {admin && inside && !data.demo && r.endpoint && (
                    <label>
                      Model name
                      <input
                        id="route-inside"
                        value={model}
                        maxLength={150}
                        onChange={(e) => type(e.target.value)}
                        placeholder="Model served by this address"
                      />
                    </label>
                  )}
                </div>
                {admin && !data.demo && (
                  <div className="ai-actions">
                    {r.endpoint &&
                      (!inside || model.trim()) &&
                      (!existing ||
                        existing.endpoint !== r.endpoint ||
                        (inside && existing.model !== model)) && (
                        <button
                          type="button"
                          className="op-link"
                          onClick={() =>
                            save({
                              service: r.service,
                              model: inside ? model.trim() : r.model,
                            })
                          }
                        >
                          {existing ? 'Replace' : 'Register'} {names[r.service]}
                        </button>
                      )}
                    {existing && (
                      <button
                        type="button"
                        className="op-link"
                        onClick={() =>
                          save({ service: r.service, remove: true })
                        }
                      >
                        Remove {names[r.service]}
                      </button>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </fieldset>
        {!admin && (
          <>
            <fieldset className="ai-time" disabled={data.demo || busy}>
              <legend>Delete text automatically</legend>
              <label>
                Keep drafts for 1 to 24 hours
                <input
                  type="number"
                  required
                  min={1}
                  max={24}
                  value={draft}
                  onChange={(e) => draftTime(e.target.value)}
                />
              </label>
              <label>
                Keep copies sent to AI for up to 7 days
                <select value={sent} onChange={(e) => sentTime(e.target.value)}>
                  {Array.from({ length: 168 }, (_, i) => (
                    <option key={i} value={i + 1}>{duration(i + 1)}</option>
                  ))}
                </select>
              </label>
            </fieldset>
            <p>
              Shorter times apply to saved text too. Longer times only apply to new text. The AI provider may keep its own copy.
            </p>
            <p>
              Last check for expired text ·{' '}
              {data.cleaned ? stamp(data.cleaned) : 'No check completed yet'}
            </p>
            {!data.demo && (
              <button className="button" disabled={busy}>
                Save permissions
              </button>
            )}
          </>
        )}
        {busy && <p role="status">Saving changes…</p>}
      </form>
    </>
  )
}

function RequestBody({ text }: { text: string }) {
  let question = ''
  try {
    const context = JSON.parse(JSON.parse(text).messages[1].content)
    if (typeof context.question === 'string') question = context.question
  } catch {
    /* The exact body below is the authoritative receipt. */
  }
  return (
    <>
      {question && (
        <>
          <h4>Question and replies prepared for AI</h4>
          <p className="ai-quote">{question}</p>
        </>
      )}
      <h4>Full message prepared for AI</h4>
      <pre tabIndex={0}>{text}</pre>
    </>
  )
}

type Entry = {
  id: number
  at: string
  who: string
  event: string
  target: Route & Partial<Policy>
  original?: number
  expires?: string
  outcome?: string
  available: boolean
}
export function Activity({
  officer = false,
  demo = false,
}: {
  officer?: boolean
  demo?: boolean
}) {
  const [prior, page] = useState<number[]>([])
  const { data, notice, reload } = useResource<Entry[]>(
    '/ai/activity' + (prior.length ? '?before=' + prior.at(-1) : ''),
    'AI activity',
  )
  const [opened, show] = useState<{
    id: number
    text: string
    expiry: string
  }>()
  const [busy, wait] = useState(false)
  const [error, fail] = useState(false)
  useEffect(() => {
    if (!opened) return
    const timer = setTimeout(
      () => show(undefined),
      Math.max(0, Math.min(60000, Date.parse(opened.expiry) - Date.now())),
    )
    return () => clearTimeout(timer)
  }, [opened])
  async function open(e: Entry) {
    wait(true)
    fail(false)
    show(undefined)
    try {
      const r = await api<{ body: string }>('/ai/activity/' + e.id, {})
      show({ id: e.id, text: r.body, expiry: e.expires! })
    } catch {
      fail(true)
    } finally {
      wait(false)
    }
  }
  function load(ids: number[]) {
    page(ids)
    show(undefined)
    fail(false)
    reload()
  }
  return (
    <section className="ai-panel">
      <div className="op-heading">
        <h1>AI activity</h1>
        <button className="op-link" onClick={() => load([])} disabled={busy}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>
      <p>
        {officer
          ? 'See which AI the hospital used and who changed its settings.'
          : 'See what Quorum prepared for AI and when you opened it.'}{' '}
        Quorum records who opens a message. It closes on screen after one minute.
      </p>
      {demo && officer && (
        <p>
          In the demo, only the researcher who asked can open the text, and only during that visit.
        </p>
      )}
      {error && (
        <p role="alert">
          This text may have expired. Refresh to check.
        </p>
      )}
      {busy && <p role="status">Opening request…</p>}
      {!data ? (
        notice
      ) : !data.length ? (
        <p className="ai-item">No AI activity yet.</p>
      ) : (
        data.map((e) => {
          const r = e.target
          const chosen = r.connections?.find((v) => v.service === r.chosen)
          return (
            <article key={e.id} className="ai-entry">
              <small>
                #{e.id} · {stamp(e.at)} · {e.who}
              </small>
              <h3>
                {e.event === 'request'
                  ? names[r.service] + ' · ' + r.model + ' · ' + e.outcome
                  : e.event === 'opened'
                    ? 'Opened request #' + e.original
                    : e.event === 'stop'
                      ? 'AI switched off'
                      : e.event === 'policy'
                        ? 'Permissions saved · ' +
                          (chosen ? names[chosen.service] : 'AI off')
                        : (e.event === 'remove' ? 'Removed ' : 'Registered ') +
                          names[r.service]}
              </h3>
              {r.endpoint && <p>{r.endpoint}/chat/completions</p>}
              {e.event === 'policy' && (
                <p>
                  Drafts {duration(r.draft_hours!)} · Sent text {duration(r.sent_hours!)}
                </p>
              )}
              {e.expires && (
                <p>
                  {e.available
                    ? 'Text expires ' + stamp(e.expires)
                    : 'Text expired or you don’t have access'}
                </p>
              )}
              {opened?.id === e.id ? (
                <>
                  <button className="op-link" onClick={() => show(undefined)}>
                    Close text
                  </button>
                  <RequestBody text={opened.text} />
                </>
              ) : (
                e.available && (
                  <button
                    className="op-link"
                    disabled={busy}
                    onClick={() => open(e)}
                  >
                    Open request text
                  </button>
                )
              )}
            </article>
          )
        })
      )}
      <div className="ai-actions">
        {!!prior.length && (
          <button
            disabled={busy}
            className="op-link"
            onClick={() => load(prior.slice(0, -1))}
          >
            Newer entries
          </button>
        )}
        {data?.length === 40 && (
          <button
            disabled={busy}
            className="op-link"
            onClick={() => load([...prior, data[39].id])}
          >
            Older entries
          </button>
        )}
      </div>
    </section>
  )
}
