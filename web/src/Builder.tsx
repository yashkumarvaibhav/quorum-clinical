import { useState, useEffect } from 'react'
import { Plus, ArrowRight, X } from 'lucide-react'
import {
  api,
  label,
  names,
  units,
  type Query,
  type Concept,
  type Rule,
} from './client'

function Search({
  add,
  full,
}: {
  add: (c: Concept, group: string) => void
  full: boolean
}) {
  const [term, search] = useState('')
  const [group, choose] = useState('all')
  const [items, set] = useState<Concept[]>([])
  const [busy, wait] = useState(false)
  const [error, fail] = useState(false)
  useEffect(() => {
    if (!term.trim()) return
    let ignore = false
    const timer = setTimeout(() => {
      api<Concept[]>('/search?q=' + encodeURIComponent(term.trim()))
        .then((rows) => {
          if (!ignore) set(rows)
        })
        .catch(() => {
          if (!ignore) fail(true)
        })
        .finally(() => {
          if (!ignore) wait(false)
        })
    }, 220)
    return () => {
      ignore = true
      clearTimeout(timer)
    }
  }, [term])
  return (
    <div className="finder">
      <div className="controls">
        <input
          type="search"
          aria-label="Find by name or code"
          placeholder="Find a diagnosis, medicine or lab"
          maxLength={80}
          value={term}
          onChange={(e) => {
            search(e.target.value)
            wait(true)
            fail(false)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') e.preventDefault()
          }}
        />
        <select
          aria-label="Add as"
          value={group}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="all">Require all</option>
          <option value="any">Match any</option>
          <option value="anchor">Set anchor</option>
        </select>
      </div>
      {term.trim() && (
        <div className="matches" aria-live="polite">
          {busy
            ? 'Searching…'
            : error
              ? 'Search unavailable. Edit the term to retry.'
              : !items.length
                ? 'No reviewed names found. Try a different name or code.'
                : full && group !== 'anchor'
                  ? 'Eight filters selected. Remove one to add another.'
                  : items.map((c) => (
                      <button
                        type="button"
                        key={c.kind + c.term}
                        onClick={() => {
                          add(c, group)
                          search('')
                        }}
                      >
                        <span>
                          {c.name}
                          <small>
                            {c.kind} · {c.term} {c.unit}{' '}
                            {c.ingredients &&
                              c.ingredients.length > 1 &&
                              '· ' + c.ingredients.join(', ')}
                          </small>
                        </span>
                        <Plus size={18} />
                      </button>
                    ))}
        </div>
      )}
    </div>
  )
}

function Filter({
  rule: r,
  update,
  remove,
  anchor,
  relative,
}: {
  rule: Rule
  update: (r: Rule) => void
  remove: () => void
  anchor?: boolean
  relative?: boolean
}) {
  const unit = r.unit || units.get(r.lab || '')
  return (
    <section className="filter">
      <div className="end">
        <strong>{label(r)}</strong>
        <button
          type="button"
          aria-label={'Remove ' + label(r)}
          onClick={remove}
        >
          <X size={18} />
        </button>
      </div>
      <div className="controls">
        {!anchor && (
          <select
            aria-label="Include or exclude"
            value={r.exclude ? 'never' : 'has'}
            onChange={(e) =>
              update({
                ...r,
                exclude: e.target.value === 'never',
                min_count: undefined,
              })
            }
          >
            <option value="has">Has</option>
            <option value="never">Never recorded</option>
          </select>
        )}
        {r.lab && unit && !(anchor && r.latest) && (
          <>
            <select
              aria-label="Comparison"
              value={r.op || ''}
              onChange={(e) =>
                update({
                  ...r,
                  op: e.target.value || undefined,
                  value: e.target.value ? r.value || '' : undefined,
                  unit: e.target.value ? unit : undefined,
                })
              }
            >
              <option value="">Any result</option>
              {['>', '>=', '=', '<=', '<'].map((op) => (
                <option key={op}>{op}</option>
              ))}
            </select>
            {r.op && (
              <label>
                <input
                  aria-label={label(r) + ' threshold'}
                  type="number"
                  step="any"
                  required
                  value={r.value}
                  onChange={(e) => update({ ...r, value: e.target.value })}
                />{' '}
                {unit}
              </label>
            )}
          </>
        )}
        {r.lab && (
          <label>
            <input
              type="checkbox"
              checked={!!r.latest}
              onChange={(e) =>
                update({
                  ...r,
                  latest: e.target.checked,
                  min_count: undefined,
                  ...(anchor
                    ? { op: undefined, unit: undefined, value: undefined }
                    : {}),
                })
              }
            />{' '}
            Latest
          </label>
        )}
        {!anchor && !r.exclude && !r.latest && (
          <label>
            At least{' '}
            <input
              type="number"
              min="1"
              max="100000"
              placeholder="1"
              value={r.min_count ?? ''}
              onChange={(e) =>
                update({
                  ...r,
                  min_count: e.target.value
                    ? Number(e.target.value)
                    : undefined,
                })
              }
            />{' '}
            records
          </label>
        )}
        {relative && (
          <>
            <select
              aria-label="Timing"
              value={r.when || 'any'}
              onChange={(e) =>
                update({ ...r, when: e.target.value, within_days: undefined })
              }
            >
              <option value="any">Any time</option>
              <option value="after">Later day</option>
              <option value="on_or_after">On or after</option>
              <option value="same">Same day</option>
              <option value="before">Earlier day</option>
              <option value="on_or_before">On or before</option>
            </select>
            {r.when && !['any', 'same'].includes(r.when) && (
              <label>
                Within{' '}
                <input
                  type="number"
                  min="1"
                  max="36525"
                  placeholder="Any"
                  value={r.within_days ?? ''}
                  onChange={(e) =>
                    update({
                      ...r,
                      within_days: e.target.value
                        ? Number(e.target.value)
                        : undefined,
                    })
                  }
                />{' '}
                days
              </label>
            )}
          </>
        )}
      </div>
    </section>
  )
}

export function Builder({
  plan: p,
  change,
  run,
  busy,
  error,
}: {
  plan: Query
  change: (p: Query) => void
  run: () => void
  busy: boolean
  error: string
}) {
  function add(c: Concept, group: string) {
    names.set(c.term, c.name)
    if (c.unit) units.set(c.term, c.unit)
    const rule: Rule = { [c.kind]: c.term }
    if (group === 'anchor') change({ ...p, anchor: rule })
    else if (group === 'any') change({ ...p, any: [...(p.any || []), rule] })
    else change({ ...p, all: [...(p.all || []), rule] })
  }
  const total = (p.all?.length || 0) + (p.any?.length || 0)
  function removeAnchor() {
    const reset = (r: Rule) => ({
      ...r,
      when: undefined,
      within_days: undefined,
    })
    change({ sex: p.sex, all: p.all?.map(reset), any: p.any?.map(reset) })
  }
  return (
    <>
      <h1>Review your plan</h1>
      <p>Count each patient once. Timing and age refer to the anchor day.</p>
      <form
        className="panel builder"
        onSubmit={(e) => {
          e.preventDefault()
          run()
        }}
      >
        <fieldset disabled={busy}>
          <Search add={add} full={total >= 8} />
          <div className="controls">
            <select
              aria-label="Sex"
              value={p.sex || ''}
              onChange={(e) =>
                change({ ...p, sex: e.target.value || undefined })
              }
            >
              <option value="">All sexes</option>
              <option value="F">Female</option>
              <option value="M">Male</option>
              <option value="O">Other</option>
              <option value="U">Unknown</option>
            </select>
            {p.anchor &&
              (['min_age', 'max_age'] as const).map((k) => (
                <label key={k}>
                  {k === 'min_age' ? 'Minimum' : 'Maximum'} age{' '}
                  <input
                    type="number"
                    min={0}
                    max={150}
                    placeholder="Any"
                    value={p[k] ?? ''}
                    onChange={(e) =>
                      change({
                        ...p,
                        [k]: e.target.value
                          ? Number(e.target.value)
                          : undefined,
                      })
                    }
                  />
                </label>
              ))}
          </div>
          {p.anchor && (
            <>
              <h2>
                Anchor · {p.anchor.latest ? 'latest' : 'first'} dated match
              </h2>
              <Filter
                rule={p.anchor}
                anchor
                update={(anchor) => change({ ...p, anchor })}
                remove={removeAnchor}
              />
            </>
          )}
          {(['all', 'any'] as const).map((k) => {
            const rules = p[k]
            if (!rules?.length) return null
            return (
              <div key={k}>
                <h2>{k === 'all' ? 'Require all' : 'Require at least one'}</h2>
                {rules.map((r, i) => (
                  <Filter
                    rule={r}
                    key={i}
                    relative={!!p.anchor}
                    update={(rule) =>
                      change({
                        ...p,
                        [k]: rules.map((old, j) => (i === j ? rule : old)),
                      })
                    }
                    remove={() =>
                      change({
                        ...p,
                        [k]:
                          rules.length === 1
                            ? undefined
                            : rules.filter((_, j) => i !== j),
                      })
                    }
                  />
                ))}
              </div>
            )
          })}
          {!p.anchor && !p.sex && !total && (
            <p>Search for a name above or choose a sex to start.</p>
          )}
          {error && (
            <p className="issue" role="alert">
              {error}
            </p>
          )}
          <div className="end">
            <a href="#ask" className="text">
              New question
            </a>
            <button className="button" disabled={!p.anchor && !p.sex && !total}>
              {busy ? 'Counting…' : 'Run count'} <ArrowRight />
            </button>
          </div>
        </fieldset>
      </form>
    </>
  )
}
