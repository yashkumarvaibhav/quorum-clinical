import { useState } from 'react'
import { CornerDownRight, ShieldCheck } from 'lucide-react'
import { decisions, explanation } from './sample'
import { Badge, NoMatches, SearchBox } from './common'

function stamp(value: string) {
  return (
    <time dateTime={value + 'Z'}>
      {new Date(value + 'Z').toLocaleString('en-GB', {
        timeZone: 'UTC',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })}
    </time>
  )
}

export function Officer() {
  const [query, search] = useState('')
  const [filter, choose] = useState('All')
  const [who, select] = useState('')
  function clear() {
    search('')
    choose('All')
    select('')
  }
  const matches = decisions.filter(
    (item) =>
      (!who || who === item.who) &&
      (filter === 'All' || filter === item.outcome) &&
      [item.question, item.who, explanation(item)].some((text) =>
        text.toLowerCase().includes(query.toLowerCase().trim()),
      ),
  )
  return (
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
          {['All', 'Answered', 'Refused'].map((label) => (
            <button
              key={label}
              aria-pressed={filter === label}
              onClick={() => choose(label)}
            >
              {label}
            </button>
          ))}
        </div>
        <SearchBox
          label="Search questions or reasons"
          value={query}
          change={search}
        />
        <select
          aria-label="Requester"
          value={who}
          onChange={(e) => select(e.target.value)}
        >
          <option value="">All requesters</option>
          {[...new Set(decisions.map((item) => item.who))].map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </div>
      <div className="op-log op-box">
        {!matches.length && <NoMatches clear={clear} />}
        {matches.map((item) => (
          <article key={item.time}>
            <div className="op-byline">
              <strong>{item.who}</strong>
              {stamp(item.time)}
            </div>
            <div className="op-request">
              <h2>{item.question}</h2>
              <p>{explanation(item)}</p>
              {item.reason === 'close' && (
                <div className="op-earlier">
                  <CornerDownRight size={18} />
                  <div>
                    <small>
                      Earlier answer · {item.earlier.who} ·{' '}
                      {stamp(item.earlier.time)}
                    </small>
                    <p>{item.earlier.question}</p>
                  </div>
                </div>
              )}
            </div>
            <Badge>{item.outcome}</Badge>
          </article>
        ))}
      </div>
    </>
  )
}
