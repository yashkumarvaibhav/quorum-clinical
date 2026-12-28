import { useRef, useState, useEffect } from 'react'
import type { Review } from './Planning'
import { Plus, ArrowRight, X, Search as Magnifier } from 'lucide-react'
import {
  api,
  label,
  displayUnit,
  title,
  ageTitle,
  remember,
  units,
  comparisons,
  timing,
  sexes,
  type Query,
  type Concept,
  type Rule,
} from './client'

function options(values: Record<string, string>) {
  return Object.entries(values).map(([key, name]) => (
    <option key={key} value={key}>
      {name}
    </option>
  ))
}

function Search({
  add,
  dated,
  full,
}: {
  add: (c: Concept, first: boolean) => void
  dated: boolean
  full: boolean
}) {
  const input = useRef<HTMLInputElement>(null)
  const [term, search] = useState('')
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
    }, 150)
    return () => {
      ignore = true
      clearTimeout(timer)
    }
  }, [term])
  const first = (c: Concept) =>
    !dated && (c.kind === 'drug' || c.kind === 'product')
  function pick(c: Concept) {
    if (full && !first(c)) return
    add(c, first(c))
    search('')
    input.current?.focus()
  }
  return (
    <div className="finder">
      <label htmlFor="find">Add a diagnosis, medicine or test</label>
      <div className="search-line">
        <Magnifier size={19} />
        <input
          id="find"
          ref={input}
          type="search"
          aria-label="Find by name or code"
          placeholder="Find by name or code"
          maxLength={80}
          value={term}
          onChange={(e) => {
            search(e.target.value)
            wait(true)
            fail(false)
            set([])
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              if (
                !e.nativeEvent.isComposing &&
                items.length &&
                term.trim() &&
                !busy
              )
                pick(items[0])
            }
            if (e.key === 'Escape') search('')
            if (e.key === 'ArrowDown' && items.length) {
              e.preventDefault()
              document
                .querySelector<HTMLButtonElement>('.matches button:enabled')
                ?.focus()
            }
          }}
        />
      </div>
      {term.trim() && (
        <div
          className="matches"
          aria-live="polite"
          onKeyDown={(e) => {
            if (e.key === 'Escape') {
              search('')
              input.current?.focus()
            }
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
              e.preventDefault()
              const buttons = Array.from(
                e.currentTarget.querySelectorAll<HTMLButtonElement>(
                  'button:enabled',
                ),
              )
              const next =
                buttons.indexOf(e.target as HTMLButtonElement) +
                (e.key === 'ArrowDown' ? 1 : -1)
              if (next < 0) input.current?.focus()
              else buttons[next]?.focus()
            }
          }}
        >
          {busy ? (
            'Searching…'
          ) : error ? (
            'Search unavailable. Edit the name to try again.'
          ) : !items.length ? (
            'No match. Try another name or code.'
          ) : (
            <>
              {full && (
                <p>Eight conditions selected. Remove one to add another.</p>
              )}
              {items.map((c) => (
                <button
                  type="button"
                  key={c.kind + c.term}
                  disabled={full && !first(c)}
                  onClick={() => pick(c)}
                >
                  <span>
                    {c.name}
                    <small>
                      {c.kind === 'drug'
                        ? 'Medicine · All matching products'
                        : c.kind === 'product'
                          ? 'Single product · ' + c.term
                          : c.kind === 'lab'
                            ? 'Lab test · ' +
                              c.term +
                              (c.unit ? ' · ' + displayUnit(c.unit) : '')
                            : 'Diagnosis · ' + c.term}
                      {first(c) && ' · First prescription'}
                      {c.ingredients &&
                        c.ingredients.length > 1 &&
                        ' · ' + c.ingredients.join(', ')}
                    </small>
                  </span>
                  <Plus size={18} />
                </button>
              ))}
            </>
          )}
        </div>
      )}
    </div>
  )
}

function Filter({
  rule: r,
  origin,
  update,
  remove,
  first = false,
  relative = false,
  alternative = false,
  toggleGroup,
  makeFirst,
  undate,
  children,
}: {
  rule: Rule
  origin?: React.ReactNode
  update: (r: Rule) => void
  remove: () => void
  first?: boolean
  relative?: boolean
  alternative?: boolean
  toggleGroup?: () => void
  makeFirst?: () => void
  undate?: (action: string) => void
  children?: React.ReactNode
}) {
  const unit = r.unit || units.get(r.lab || '')
  const timed = r.when && r.when !== 'any'
  const advanced =
    r.exclude || r.min_count || r.within_days || (!r.lab && timed)
  const dateChoice = relative && (
    <select
      aria-label={label(r) + ' timing'}
      value={r.when || 'any'}
      onChange={(e) =>
        update({
          ...r, when: e.target.value, within_days: undefined,
          distinct_days: e.target.value === 'same' ? undefined : r.distinct_days,
        })
      }
    >
      {options(timing)}
    </select>
  )
  return (
    <section className="filter" aria-label={title(r, first) + ' ' + label(r)}>
      <div className="rule-row">
        <span>{title(r, first)}</span>
        <strong>
          {origin || label(r)}
          {!first && !r.lab && !timed && !r.exclude && (
            <span className="any-time"> · Any time</span>
          )}
        </strong>
        <button
          type="button"
          className="remove"
          aria-label={'Remove ' + label(r)}
          onClick={remove}
        >
          <X size={18} />
        </button>
      </div>
      {r.lab && unit && !(first && r.latest) && (
        <div className="rule-row">
          <span>Test value</span>
          <div className={r.upper_op ? 'controls interval' : 'controls'}>
            <select
              aria-label="Comparison"
              value={r.upper_op ? 'between' : r.op || ''}
              onChange={(e) =>
                update({
                  ...r,
                  op: e.target.value === 'between' ? '>=' : e.target.value || undefined,
                  upper_op: e.target.value === 'between' ? '<=' : undefined,
                  upper_value: e.target.value === 'between' ? r.upper_value || '' : undefined,
                  first: e.target.value ? r.first : undefined,
                  value: e.target.value ? r.value || '' : undefined,
                  unit: e.target.value ? unit : undefined,
                })
              }
            >
              <option value="">Any result</option>
              {options(comparisons)}
              <option value="between">between</option>
            </select>
            {r.upper_op && (
              <select aria-label="Lower comparison" value={r.op}
                onChange={(e) => update({ ...r, op: e.target.value })}>
                <option value=">=">at or above</option>
                <option value=">">above</option>
              </select>
            )}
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
                {displayUnit(unit)}
              </label>
            )}
            {r.upper_op && (
              <>
                <select aria-label="Upper comparison" value={r.upper_op}
                  onChange={(e) => update({ ...r, upper_op: e.target.value })}>
                  <option value="<=">at or below</option>
                  <option value="<">below</option>
                </select>
                <label>
                  <input aria-label={label(r) + ' upper threshold'}
                    type="number" step="any" required value={r.upper_value}
                    onChange={(e) => update({ ...r, upper_value: e.target.value })} />
                  {displayUnit(unit)}
                </label>
                <small>Both limits apply to one reading.</small>
              </>
            )}
          </div>
        </div>
      )}
      {r.lab && relative && (
        <div className="rule-row">
          <span>Test timing</span>
          {dateChoice}
        </div>
      )}
      {r.lab && !first && (
        <div className="rule-row">
          <span>Which result</span>
          <div className="controls">
            <select aria-label={label(r) + ' result selection'}
              value={r.first ? 'first' : r.latest ? 'latest' : 'any'}
              onChange={(e) => update({
                ...r, first: e.target.value === 'first' || undefined,
                latest: e.target.value === 'latest' || undefined,
                min_count: undefined, distinct_days: undefined,
              })}>
              <option value="any">Any matching result</option>
              <option value="first" disabled={!r.op}>
                {r.op ? 'First usable day' : 'First day requires a value'}
              </option>
              <option value="latest">{r.op ? 'Latest usable day' : 'Latest test'}</option>
            </select>
            {(r.first || r.latest) && r.op && (
              <small>Every usable reading on the selected day in this window must pass.</small>
            )}
          </div>
        </div>
      )}
      {children}
      {advanced && (
        <div className="applied">
          {[
            r.exclude ? 'Never recorded' : '',
            r.min_count && r.min_count > 1
              ? 'At least ' + r.min_count + (r.distinct_days ? ' distinct days' : ' records')
              : '',
            !r.lab && timed ? timing[r.when!] : '',
            r.within_days ? 'Within ' + r.within_days + ' days' : '',
          ]
            .filter(Boolean)
            .join(' · ')}
        </div>
      )}
      {(!first || r.lab || undate) && (
        <details className="more" open={!!advanced || undefined}>
          <summary>
            More options for {label(r)} <Plus size={16} />
          </summary>
          <div className="controls">
            {!first && (
              <select
                aria-label="Include or exclude"
                value={r.exclude ? 'never' : 'has'}
                onChange={(e) =>
                  update({
                    ...r,
                    exclude: e.target.value === 'never',
                    distinct_days: undefined,
                    min_count: undefined,
                  })
                }
              >
                <option value="has">Recorded</option>
                <option value="never">Never recorded</option>
              </select>
            )}
            {!r.lab && dateChoice}
            {timed && r.when !== 'same' && (
              <label>
                Within{' '}
                <input
                  type="number"
                  min={1}
                  max={36525}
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
            {r.lab && first && (
              <label>
                <input
                  type="checkbox"
                  checked={!!r.latest}
                  onChange={(e) =>
                    update({
                      ...r,
                      latest: e.target.checked,
                      min_count: undefined,
                      ...(first
                        ? { op: undefined, unit: undefined, value: undefined, upper_op: undefined, upper_value: undefined }
                        : {}),
                    })
                  }
                />{' '}
                Latest test only
              </label>
            )}
            {!first && !r.exclude && !r.latest && !r.first && (
              <label>
                At least{' '}
                <input
                  type="number"
                  min={1}
                  max={100000}
                  placeholder="1"
                  value={r.min_count ?? ''}
                  onChange={(e) =>
                    update({
                      ...r,
                      distinct_days: Number(e.target.value) > 1 ? r.distinct_days : undefined,
                      min_count: e.target.value
                        ? Number(e.target.value)
                        : undefined,
                    })
                  }
                />{' '}
                {r.min_count && r.min_count > 1 && r.when !== 'same' ? (
                  <select aria-label="Count repeat matches by"
                    value={r.distinct_days ? 'days' : 'records'}
                    onChange={(e) => update({ ...r, distinct_days: e.target.value === 'days' || undefined })}>
                    <option value="records">records</option>
                    <option value="days">distinct days</option>
                  </select>
                ) : 'records'}
              </label>
            )}
            {makeFirst &&
              !r.exclude && !r.first &&
              !(r.min_count && r.min_count > 1) &&
              !(r.latest && r.op) && (
                <button type="button" className="text" onClick={makeFirst}>
                  Use {title(r, true).toLowerCase()} for age and timing
                </button>
              )}
            {undate && (
              <>
                <label>
                  How to count this
                  <select
                    aria-label="Include or exclude"
                    value="first"
                    onChange={(e) => undate(e.target.value)}
                  >
                    <option value="first">{title(r, true)}</option>
                    <option value="has">Any date</option>
                    <option value="never">Never recorded</option>
                    <option value="any">One of several alternatives</option>
                  </select>
                </label>
                <span>Changing this removes age and timing limits.</span>
              </>
            )}
            {toggleGroup && (
              <button className="text" type="button" onClick={toggleGroup}>
                {alternative
                  ? 'Make this required'
                  : 'Make this an alternative'}
              </button>
            )}
          </div>
        </details>
      )}
    </section>
  )
}

function Question({
  review,
  selected,
}: {
  review: Review
  selected?: string
}) {
  const spans = selected ? review.sources[selected] : undefined
  const box = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    const node = box.current
    const mark = node?.querySelector('mark')
    if (node) node.scrollTop = mark ? Math.max(0, mark.offsetTop - 16) : 0
  }, [spans])
  let cursor = 0
  const parts: React.ReactNode[] = []
  for (const [start, end] of [...(spans || [])].sort((a, b) => a[0] - b[0])) {
    if (end <= cursor) continue
    const from = Math.max(start, cursor)
    parts.push(review.question.slice(cursor, from))
    parts.push(<mark key={start}>{review.question.slice(from, end)}</mark>)
    cursor = end
  }
  return (
    <>
      <p className="draft-question" id="source-question" ref={box}>
        {parts}
        {review.question.slice(cursor)}
      </p>
      <span className="sr-status" role="status">
        {spans && 'Question wording is ' +
          spans.map(([a, b]) => review.question.slice(a, b)).join(', ')}
      </span>
    </>
  )
}

export function Builder({
  plan: p,
  manual,
  review,
  steps,
  change,
  run,
  busy,
  error,
}: {
  plan: Query
  manual: () => void
  review?: Review
  steps?: React.ReactNode
  change: (p: Query) => void
  run: () => void
  busy: boolean
  error: string
}) {
  const total = (p.all?.length || 0) + (p.any?.length || 0)
  const [notice, announce] = useState('')
  const [selected, select] = useState<string>()
  // Object identity survives removal of a sibling. Editing or moving a rule
  // breaks the link, so the original wording cannot vouch for the new filter.
  const original = review?.original
  function source(path: string, text: string) {
    if (!review?.sources[path]) return null
    return (
      <button
        type="button"
        className="source-link"
        aria-label={'Show wording for ' + text}
        aria-controls="source-question"
        aria-pressed={selected === path}
        onClick={() => select(path)}
      >
        {text}
      </button>
    )
  }
  function origin(rule: Rule, group: 'anchor' | 'all' | 'any') {
    if (!original) return
    if (group === 'anchor')
      return original.anchor === rule && source('anchor', label(rule))
    return source(group + '.' + original[group]?.indexOf(rule), label(rule))
  }
  function add(c: Concept, first: boolean) {
    remember(c)
    const rule: Rule = { [c.kind]: c.term }
    change(
      first ? { ...p, anchor: rule } : { ...p, all: [...(p.all || []), rule] },
    )
    announce('Added ' + title(rule, first).toLowerCase() + ': ' + label(rule))
  }
  function resetDate(action: string) {
    const reset = (r: Rule) => ({
      ...r,
      when: undefined,
      within_days: undefined,
    })
    const all: Rule[] = p.all?.map(reset) || []
    const any: Rule[] = p.any?.map(reset) || []
    if (p.anchor && action !== 'remove') {
      const list = action === 'any' ? any : all
      list.unshift({ ...p.anchor, exclude: action === 'never' })
    }
    change({ sex: p.sex, all, any: any.length ? any : undefined })
    announce('Removed the starting date and any age or timing limits.')
  }
  function age(k: 'min_age' | 'max_age') {
    return (
      <>
        {original && original[k] === p[k] && original.anchor === p.anchor &&
          source(k, k === 'min_age' ? 'Minimum age' : 'Maximum age')}
        <label>
          <input
            type="number"
            min={0}
            max={150}
            aria-label={k === 'min_age' ? 'Minimum age' : 'Maximum age'}
            placeholder="Any"
            value={p[k] ?? ''}
            onChange={(e) =>
              change({
                ...p,
                [k]: e.target.value ? Number(e.target.value) : undefined,
              })
            }
          />{' '}
          {p[k] != null
            ? k === 'min_age'
              ? 'or older'
              : 'or younger'
            : k === 'min_age'
              ? 'Minimum age'
              : 'Maximum age'}
        </label>
      </>
    )
  }
  const edited = review && p !== review.original
  const blocked = review?.partial || edited
  const measured = (p.all || []).filter(r => r.op && !r.exclude)
  const scopes = measured.map(r => [r.lab, r.when || 'any', r.within_days, !!r.first, !!r.latest].join('/'))
  const problem =
    p.min_age != null && p.max_age != null && p.min_age > p.max_age
      ? 'Minimum age must be at or below maximum age.'
      : new Set(scopes).size < scopes.length
        ? 'Use one “between” filter for both limits on the same reading, or choose different timing for each filter.'
        : ''
  const invalid = !!problem
  return (
    <>
      {review && <Question review={review} selected={selected} />}
      <h1>
        {review?.partial ? 'Not possible · Incomplete plan' : edited ? 'Edited plan' : review?.confirmed ? 'Confirmed · Review your plan' : review ? 'Checked · Review your plan' :
          p.anchor || p.sex || total ? 'Review your plan' : 'Build a plan'}
      </h1>
      {review?.partial && (
        <aside className="missing-filters" role="alert">
          <strong>This draft can’t run.</strong>
          {review.missing.length > 0 ?
            <ul>{review.missing.map(item => <li key={item}>{item}</li>)}</ul>
            : <p>Planning stopped before every filter could be verified.</p>}
          <a href="#ask">Revise the question</a>
        </aside>
      )}
      {edited && !review?.partial && (
        <p role="status">These changes are separate from the original interpretation. Review them as a manual plan to continue.</p>
      )}
      <p>
        Each patient counts once.{' '}
        {p.anchor
          ? 'Age and timing refer to the ' +
            title(p.anchor, true).toLowerCase() +
            ' for ' +
            label(p.anchor) +
            '.'
          : review ? '' : 'Choose a medicine to set age and timing at first use.'}
      </p>
      {!review?.partial && !edited && steps}
      {!blocked && !!review?.hints.length && (
        <aside aria-label="Review hints">
          <strong>How your question was interpreted</strong>
          <ul>
            {review.hints.map((hint) => <li key={hint}>{hint}</li>)}
          </ul>
        </aside>
      )}
      {review && Object.keys(review.sources).length > 0 && (
        <small>Select an underlined filter to see the words it came from.</small>
      )}
      <form
        className="panel builder"
        onChange={() => select(undefined)}
        onClick={(event) => {
          if ((event.target as Element).closest('button:not(.source-link)'))
            select(undefined)
        }}
        onKeyDown={(e) => {
          if (
            e.key === 'Enter' &&
            e.target instanceof HTMLInputElement &&
            (steps || (!e.ctrlKey && !e.metaKey))
          ) {
            e.preventDefault()
            return
          }
          if (
            e.key === 'Enter' &&
            !steps &&
            (e.ctrlKey || e.metaKey) &&
            !e.defaultPrevented
          ) {
            e.preventDefault()
            if (p.anchor || p.sex || total) e.currentTarget.requestSubmit()
          }
        }}
        onSubmit={(e) => {
          e.preventDefault()
          if (!busy && !invalid && !blocked) run()
        }}
      >
        <fieldset disabled={busy}>
          <Search add={add} full={total >= 8} dated={!!p.anchor} />
          <span className="sr-status" role="status">
            {notice}
          </span>
          {p.anchor && (
            <Filter
              rule={p.anchor}
              origin={origin(p.anchor, 'anchor')}
              first
              update={(anchor) => change({ ...p, anchor })}
              remove={() => resetDate('remove')}
              undate={total < 8 ? resetDate : undefined}
            >
              <div className="rule-row">
                <span>{ageTitle(p.anchor)}</span>
                <div className="controls">{age('min_age')}</div>
              </div>
            </Filter>
          )}
          {(['all', 'any'] as const).map((k) => {
            const rules = p[k]
            if (!rules?.length) return null
            return (
              <div key={k}>
                {k === 'any' && (
                  <>
                    <h2>At least one of these</h2>
                    <p>
                      A patient must match one or more of the choices below.
                    </p>
                  </>
                )}
                {rules.map((r, i) => {
                  const remaining = rules.filter((_, j) => i !== j)
                  const rest = {
                    ...p,
                    [k]: remaining.length ? remaining : undefined,
                  }
                  const other = k === 'all' ? 'any' : 'all'
                  return (
                    <Filter
                      rule={r}
                      origin={origin(r, k)}
                      key={label(r) + i}
                      relative={!!p.anchor}
                      alternative={k === 'any'}
                      update={(rule) =>
                        change({
                          ...p,
                          [k]: rules.map((old, j) => (i === j ? rule : old)),
                        })
                      }
                      remove={() => {
                        change(rest)
                        announce('Removed ' + label(r))
                        document.getElementById('find')?.focus()
                      }}
                      makeFirst={
                        !p.anchor
                          ? () =>
                              change({
                                ...rest,
                                anchor: {
                                  ...r,
                                  exclude: undefined,
                                  min_count: undefined,
                                },
                              })
                          : undefined
                      }
                      toggleGroup={() =>
                        change({ ...rest, [other]: [...(p[other] || []), r] })
                      }
                    />
                  )
                })}
              </div>
            )
          })}
          <details
            className="more"
            open={!!p.sex || p.max_age != null || undefined}
          >
            <summary>
              {p.sex || p.max_age != null
                ? [
                    p.sex ? sexes[p.sex] : '',
                    p.max_age != null ? 'Age ' + p.max_age + ' or younger' : '',
                  ]
                    .filter(Boolean)
                    .join(' · ')
                : p.anchor
                  ? 'Sex and upper age limit'
                  : 'Filter by sex'}{' '}
              <Plus size={16} />
            </summary>
            <div className="controls">
              {original && original.sex === p.sex && source('sex','Sex')}
              <select
                aria-label="Sex"
                value={p.sex || ''}
                onChange={(e) =>
                  change({ ...p, sex: e.target.value || undefined })
                }
              >
                <option value="">All sexes</option>
                {options(sexes)}
              </select>
              {p.anchor && age('max_age')}
            </div>
          </details>
          {(error || invalid) && (
            <p className="issue" role="alert">
              {problem || error}
            </p>
          )}
          <small>
            Review each filter before running. Releasing an answer can block
            similar questions for everyone at this hospital.
          </small>
          <div className="end">
            <a href="#ask" className="text">
              New question
            </a>
            {blocked ? (
              <button type="button" className="button" onClick={manual}>
                {review?.partial ? 'Use filters in a new manual plan' : 'Review as manual plan'}
              </button>
            ) : <button
              className="button"
              aria-keyshortcuts={steps ? undefined : 'Control+Enter Meta+Enter'}
              title={steps ? undefined : 'Run count (Ctrl + Enter)'}
              disabled={invalid || (!p.anchor && !p.sex && !total)}
            >
              {busy ? 'Counting…' : 'Run count'} <ArrowRight />
            </button>}
          </div>
        </fieldset>
      </form>
    </>
  )
}
