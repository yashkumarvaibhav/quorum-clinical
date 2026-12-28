import { useEffect, useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import {
  api,
  summary,
  remember,
  type Concept,
  type Decision,
  type Query,
} from './client'
import { Badge, SearchBox } from './operations/common'

const reasons: Record<string, string> = {
  released: 'Both counts agree. The group passed the privacy checks.',
  below_minimum: 'The group falls below the minimum of ten.',
  small_combination:
    'Combining this group with two earlier answers or known groups could expose a small group.',
  small_difference:
    'Too close to a known group. Comparing the two could reveal information about a few patients.',
  membership_mismatch: 'The two checks found different patients.',
}
type Page = { labels?: Concept[]; items: Decision[]; next: number | null }

export function Logbook({ open }: { open?: (plan: Query) => void }) {
  const [page, set] = useState<Page>({ items: [], next: null })
  const [busy, loading] = useState(true)
  const [error, fail] = useState(false)
  const [term, search] = useState('')
  const [who, choose] = useState('')
  const [filter, select] = useState('All')
  const path = open ? '/history' : '/decisions'
  async function fetchRows(before: number | null = null) {
    loading(true)
    fail(false)
    try {
      const data = await api<Page>(path + (before ? '?before=' + before : ''))
      data.labels?.forEach(remember)
      set((prev) => ({
        items: before ? [...prev.items, ...data.items] : data.items,
        next: data.next,
      }))
    } catch {
      fail(true)
    } finally {
      loading(false)
    }
  }
  useEffect(() => {
    void fetchRows()
  }, [path])
  const visible = page.items.filter(
    (d) =>
      (!who || who === d.who) &&
      (filter === 'All' ||
        (filter === 'Answered') === (d.status === 'released')) &&
      [
        summary(d.plan),
        d.who,
        reasons[d.status],
        d.previous && summary(d.previous.plan),
        d.group,
      ]
        .join(' ')
        .toLowerCase()
        .includes(term.toLowerCase().trim()),
  )
  return (
    <>
      {open ? (
        <>
          <h1>Earlier questions</h1>
          <p>Choose a question to review or run it again.</p>
        </>
      ) : (
        <>
          <div className="op-heading">
            <div>
              <h1>Decision log</h1>
              <p>Newest first · Times in UTC</p>
            </div>
            <small className="op-safe">
              <ShieldCheck size={18} /> Refused counts stay hidden
            </small>
          </div>
          <div className="op-tools">
            <div className="op-filters" role="group" aria-label="Decision">
              {['All', 'Answered', 'Refused'].map((t) => (
                <button
                  key={t}
                  aria-pressed={filter === t}
                  onClick={() => select(t)}
                >
                  {t}
                </button>
              ))}
            </div>
            <SearchBox
              label="Search loaded decisions"
              value={term}
              change={search}
            />
            <select
              aria-label="Requester"
              value={who}
              onChange={(e) => choose(e.target.value)}
            >
              <option value="">All requesters</option>
              {[...new Set(page.items.map((i) => i.who))].map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </div>
        </>
      )}
      <div className={open ? 'entries' : 'op-log op-box'}>
        {visible.map((d, i) => {
          const text = summary(d.plan)
          const time = (
            <time dateTime={d.time}>
              {new Date(d.time).toLocaleString('en-GB', { timeZone: 'UTC' })}{' '}
              UTC
            </time>
          )
          return open ? (
            <button key={i} onClick={() => open(d.plan)}>
              <span>
                {text}
                <small>{time}</small>
              </span>
              {d.status === 'released' ? (
                <strong>{d.count} patients</strong>
              ) : (
                <small>Count withheld</small>
              )}
            </button>
          ) : (
            <article key={i}>
              <div className="op-byline">
                <strong>{d.who}</strong>
                {time}
              </div>
              <div className="op-request">
                <h2>{text}</h2>
                <p>{reasons[d.status]}</p>
                {d.previous && (
                  <div className="comparison">
                    <strong>Earlier question</strong>
                    <time dateTime={d.previous.time}>
                      {new Date(d.previous.time).toLocaleString('en-GB', {
                        timeZone: 'UTC',
                      })}{' '}
                      UTC
                    </time>
                    <p>{summary(d.previous.plan)}</p>
                  </div>
                )}
                {d.group && (
                  <div className="comparison">
                    <strong>Known group</strong>
                    <p>{d.group}</p>
                  </div>
                )}
              </div>
              <Badge>{d.status === 'released' ? 'Answered' : 'Refused'}</Badge>
            </article>
          )
        })}
      </div>
      {busy ? (
        <p role="status">Loading decisions…</p>
      ) : error ? (
        <p role="alert">
          Couldn’t load decisions.{' '}
          <button className="text" onClick={() => fetchRows(page.next)}>
            Try again
          </button>
        </p>
      ) : (
        <>
          {!visible.length && (
            <p>
              {page.items.length
                ? 'No matching decisions on loaded pages.'
                : open
                  ? 'No earlier questions yet.'
                  : 'No decisions yet.'}
            </p>
          )}
          <div className="log-actions">
            <button className="text" onClick={() => fetchRows()}>
              Refresh
            </button>
            {page.next && (
              <button className="text" onClick={() => fetchRows(page.next)}>
                Load older decisions
              </button>
            )}
          </div>
        </>
      )}
    </>
  )
}
