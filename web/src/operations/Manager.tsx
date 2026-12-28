import { localTime } from '../localTime'
import { useLayoutEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  FlaskConical,
  ListOrdered,
  ShieldCheck,
} from 'lucide-react'
import {
  loads as samples,
  badInputs,
  outcomes,
  positions,
  protein,
  type Rule as SampleRule,
  type Report as SampleFile,
} from './sample'
import { api } from '../client'
import { useResource } from './resource'
import { Badge, Dialog, number } from './common'

type Rule =
  | SampleRule
  | (Omit<SampleRule, 'first' | 'name'> & { id: number; rule: string })
type FileReport = Omit<SampleFile, 'rules'> & { rules: Rule[] }
type Load = { id: number; time: string; report: number }
type Review = {
  time: string
  who: string
  approved: boolean
  revision: number
  policy: string
}
type Receipt = {
  report: number
  current: boolean
  files: FileReport[]
  reviews: Review[]
  matched: number
  outsideLifespan: number
  panels: number
  originalGap: number
  proposedGap: number
  checks: typeof badInputs
}
function ruleName(item: Rule) {
  if ('first' in item) return item.name
  const names: Record<string, string> = {
    protein: 'Protein units',
    protein_chronology: 'Protein outside lifespan',
    parent: 'Unknown patient',
    unit: 'Unexpected unit',
    numeric: 'Usable measurement',
    duplicate: 'Exact duplicate',
    date: 'Missing or invalid date',
    start: 'Undated event',
    stop: 'Invalid end date',
    index: 'Missing surface index',
    count: 'Fractional count',
    drug: 'Unresolved ingredient',
    number: 'Invalid measurement',
    range: 'Outside screening range',
    vocabulary: 'Unsupported observation',
  }
  return (
    names[item.rule] ?? item.rule.charAt(0).toUpperCase() + item.rule.slice(1)
  )
}

function Rows({
  batch,
  file,
  rule,
  close,
}: {
  batch: string | number
  file: string
  rule: Rule
  close: () => void
}) {
  const [page, turn] = useState(1)
  const size = 10
  const last = Math.ceil(rule.count / size)
  const start = (page - 1) * size
  const rows = useResource<number[]>(
    'id' in rule
      ? '/manager/loads/' + batch + '/rules/' + rule.id + '?start=' + start
      : '',
    'row positions',
  )
  const values = 'first' in rule ? positions(rule, start, size) : rows.data
  return (
    <Dialog title={ruleName(rule)} close={close}>
      <div className="op-line">
        <strong>{file}</strong>
        <Badge>{rule.outcome}</Badge>
      </div>
      <p>{rule.reason}</p>
      <small>
        {'first' in rule ? 'Sample row' : 'Row'} positions from the file,
        starting at 1 after the header. No patient details.
      </small>
      <div className="op-positions" aria-live="polite">
        {!values
          ? rows.notice
          : values.map((n) => <span key={n}>Row {number(n)}</span>)}
      </div>
      <div className="op-line">
        <small>
          {number(start + 1)}–{number(Math.min(start + size, rule.count))} of{' '}
          {number(rule.count)}
        </small>
        {last > 1 && (
          <div className="op-pager">
            <button
              className="op-icon"
              aria-label="Previous rows"
              disabled={page === 1}
              onClick={() => turn(page - 1)}
            >
              <ChevronLeft />
            </button>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                turn(Number(new FormData(e.currentTarget).get('page')))
              }}
            >
              <input
                type="number"
                name="page"
                aria-label="Row page"
                key={page}
                required
                min={1}
                max={last}
                defaultValue={page}
              />
              <button className="op-link">Go</button>
            </form>
            <button
              className="op-icon"
              aria-label="Next rows"
              disabled={page === last}
              onClick={() => turn(page + 1)}
            >
              <ChevronRight />
            </button>
          </div>
        )}
      </div>
    </Dialog>
  )
}

function History({
  loads = samples.map(x => ({...x, time: localTime(x.time)})),
  files,
  index,
  select,
  file,
  open,
  approved,
}: {
  loads?: { id: string | number; time: string }[]
  files?: FileReport[]
  index: number
  select: (index: number) => void
  file: string
  open: (file: string) => void
  approved: boolean
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  const load = loads[index]
  const current = (files ?? samples[index].files).find(
    (item) => item.file === file,
  )!
  const [rule, show] = useState<Rule | null>(null)
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Load history</h1>
          <p>Choose a file to inspect its rules and row positions.</p>
        </div>
        <label>
          Load · Your local time
          <select value={index} onChange={(e) => select(+e.target.value)}>
            {loads.map((item, i) => (
              <option key={item.id} value={i}>
                {item.id} · {item.time}
              </option>
            ))}
          </select>
        </label>
      </div>
      <section aria-label="Files in this load" className="op-box op-files">
        <div className="op-grid" aria-hidden="true">
          <span>Source file</span>
          <span>Input rows</span>
          {outcomes.map((o) => (
            <span key={o}>{o}</span>
          ))}
        </div>
        {(files ?? samples[index].files).map((item) => (
          <button
            key={item.file}
            className="op-grid"
            aria-pressed={file === item.file}
            onClick={() => {
              open(item.file)
              if (window.matchMedia('(max-width: 700px)').matches) {
                heading.current?.focus()
                heading.current?.scrollIntoView({ block: 'start' })
              }
            }}
          >
            <strong>
              <FileSpreadsheet size={18} />
              {item.file}
            </strong>
            <span>
              {number(item.total)}
              <small> input</small>
            </span>
            {outcomes.map((o) => (
              <span key={o} data-outcome={o}>
                <small>{o} </small>
                {number(item.counts[o])}
              </span>
            ))}
            <ChevronRight size={17} />
          </button>
        ))}
      </section>
      <section className="op-report" aria-labelledby="file-title">
        <div className="op-line">
          <h2 id="file-title" ref={heading} tabIndex={-1} aria-live="polite">
            {file}
          </h2>
          <button
            className="op-link op-return"
            onClick={() => {
              document
                .querySelector<HTMLButtonElement>(
                  '.op-files button[aria-pressed=true]',
                )
                ?.focus()
              document
                .querySelector('.op-files')
                ?.scrollIntoView({ block: 'start' })
            }}
          >
            Back to files
          </button>
          <small>
            <Check size={16} /> All {number(current.total)} rows accounted for
          </small>
        </div>
        <div className="op-box">
          {!current.rules.length && (
            <p className="op-empty">This file contained no data rows.</p>
          )}
          {current.rules.map((item) => (
            <div className="op-rule" key={'id' in item ? item.id : item.name}>
              <Badge>{item.outcome}</Badge>
              <div>
                <strong>{ruleName(item)}</strong>
                <p>{item.reason}</p>
                {('id' in item
                  ? item.rule === 'protein'
                  : item.name === protein.version) && (
                  <a className="op-link" href="#units">
                    <FlaskConical size={16} />
                    {approved
                      ? 'View approved correction'
                      : 'Review unit evidence'}
                    <ArrowRight size={15} />
                  </a>
                )}
              </div>
              <button
                className="op-link"
                onClick={() => show(item)}
                aria-label={
                  ruleName(item) + ' · ' + number(item.count) + ' rows'
                }
              >
                <ListOrdered size={17} />
                {number(item.count)} {item.count === 1 ? 'row' : 'rows'}
              </button>
            </div>
          ))}
        </div>
      </section>
      {rule && (
        <Rows
          batch={load.id}
          file={file}
          rule={rule}
          close={() => show(null)}
        />
      )}
    </>
  )
}

function Units({
  receipt,
  demo,
  batchId,
  approved,
  approve,
  source,
}: {
  receipt?: Receipt
  demo?: boolean
  batchId?: number
  approved: boolean
  approve: () => void
  source: () => void
}) {
  const [confirming, confirm] = useState(false)
  const approvalNotice = useRef<HTMLDivElement>(null)
  const wasApproved = useRef(approved)
  useLayoutEffect(() => {
    // Move focus in the approval commit, before a subsequent navigation.
    if (approved && !wasApproved.current) approvalNotice.current?.focus()
    wasApproved.current = approved
  }, [approved])
  const batch = receipt
    ? { id: 'Load ' + batchId }
    : samples.find((load) => load.review)!
  const evidence = receipt ?? protein
  const matched = receipt?.matched ?? evidence.panels
  const panelCount = (n: number) => number(n) + (n === 1 ? ' panel' : ' panels')
  const improved = evidence.proposedGap < evidence.originalGap
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  if (!evidence.panels)
    return (
      <div className="op-empty">
        <h1>Protein units</h1>
        <p>No complete, eligible protein panels in {batch.id}.</p>
        <a className="op-link" href="#loads" onClick={source}>
          See observations.csv
        </a>
      </div>
    )
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Protein units</h1>
          <p>
            {protein.version} ·{' '}
            <a className="op-link" href="#loads" onClick={source}>
              {batch.id} / observations.csv <ArrowRight size={15} />
            </a>
          </p>
        </div>
        <Badge>
          {approved
            ? 'Approved'
            : receipt?.reviews.length
              ? 'Reversed'
              : 'Awaiting review'}
        </Badge>
      </div>
      <div className="op-split">
        <section className="op-box op-evidence">
          <h2>Do the units fit the panel?</h2>
          <p>
            Total protein should be close to albumin plus globulin. We matched{' '}
            {panelCount(matched)} by patient, encounter and time.
            {receipt && (
              <>
                {' '}
                The comparison includes {panelCount(receipt.panels)} that passed
                the eligibility checks.
                {receipt.outsideLifespan > 0 && (
                  <>
                    {' '}
                    {number(receipt.outsideLifespan)}{' '}
                    {receipt.outsideLifespan === 1
                      ? 'panel falls'
                      : 'panels fall'}{' '}
                    outside the recorded lifespan and{' '}
                    {receipt.outsideLifespan === 1 ? 'stays' : 'stay'} on hold.
                  </>
                )}
              </>
            )}
          </p>
          <figure>
            <figcaption>Median absolute gap · g/dL</figcaption>
            {[
              ['As labelled', evidence.originalGap],
              ['With labels swapped', evidence.proposedGap],
            ].map(([label, gap]) => (
              <div key={label}>
                <div className="op-line">
                  {label}
                  <strong>{Number(gap).toFixed(2)}</strong>
                </div>
                <div className="op-scale">
                  <span
                    style={{
                      width:
                        (Number(gap) /
                          Math.max(
                            evidence.originalGap,
                            evidence.proposedGap,
                            0.001,
                          )) *
                          100 +
                        '%',
                    }}
                  />
                </div>
              </div>
            ))}
          </figure>
          <p>
            {improved
              ? 'The smaller gap supports a label swap across these panels. It cannot confirm any one result.'
              : 'The proposed change does not reduce the median gap. Leave these units on hold.'}
          </p>
          <small>
            {receipt
              ? 'Measured on this load. Supplied data credit'
              : 'Measured on the supplied synthetic data'}{' '}
            · MITRE ·{' '}
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>
          </small>
        </section>
        <section className="op-box op-action">
          <h2>{approved ? 'Approved correction' : 'Proposed correction'}</h2>
          <p>
            Only the {number(evidence.panels * 2)} flagged results in {batch.id}{' '}
            qualify. Keep the originals and leave albumin unchanged.
          </p>
          <div>
            <strong>Total protein · 2885-2</strong>
            <p>Read g/dL as g/L. Divide by 10 to store in g/dL.</p>
          </div>
          <div>
            <strong>Globulin · 10834-0</strong>
            <p>Read g/L as g/dL. Keep the numeric value.</p>
          </div>
          {receipt ? (
            <>
              <small>
                Originals and earlier answers stay on record. Future questions
                use{' '}
                {approved
                  ? 'the corrected values'
                  : 'only results outside this hold'}{' '}
                and still pass through the privacy checks.
              </small>
              {!receipt.current ? (
                <p>Archived load. Only the current data can change.</p>
              ) : demo ? (
                <p>
                  Sign in with a data manager account outside the demo to change
                  units.
                </p>
              ) : (
                (approved || improved) && (
                  <button
                    className="button"
                    disabled={busy}
                    onClick={() => confirm(true)}
                  >
                    {approved ? 'Reverse correction' : 'Approve correction'}{' '}
                    <ArrowRight />
                  </button>
                )
              )}
              {busy && <p role="status">Updating comparisons…</p>}
              {error && (
                <div role="alert">
                  <p>{error}</p>
                  <button className="op-link" onClick={() => location.reload()}>
                    Reload evidence
                  </button>
                </div>
              )}
              {receipt.reviews.map((r) => (
                <div role="status" key={r.revision}>
                  <strong>
                    <ShieldCheck size={18} />
                    {r.approved ? 'Approved' : 'Reversed'} by {r.who}
                  </strong>
                  <p>
                    {localTime(r.time)} · {r.policy}
                  </p>
                </div>
              ))}
            </>
          ) : approved ? (
            <div role="status" tabIndex={-1} ref={approvalNotice}>
              <strong>
                <ShieldCheck size={18} /> Approved by Data manager
              </strong>
              <p>
                Recorded for this demo session. The original load report and
                sample counts are unchanged.
              </p>
            </div>
          ) : (
            <>
              <button className="button" onClick={() => confirm(true)}>
                Approve correction <ArrowRight />
              </button>
              <small>
                Both values stay out of comparisons pending review. Approval is
                simulated.
              </small>
            </>
          )}
        </section>
      </div>
      {confirming && (
        <Dialog
          title={
            approved
              ? 'Reverse these unit changes?'
              : 'Approve these unit changes?'
          }
          close={() => confirm(false)}
        >
          <p>
            {approved ? 'Reverse' : 'Approve'} {protein.version} for{' '}
            {panelCount(evidence.panels)} in {batch.id} only.{' '}
            {receipt
              ? 'This records your account and the time. ' +
                (approved
                  ? 'The flagged results will be held back again.'
                  : 'The corrected values will be available to future questions.')
              : 'This records a sample decision until sign-out. No source values or research counts will change.'}
          </p>
          <div className="op-buttons">
            <button className="op-link" onClick={() => confirm(false)}>
              Cancel
            </button>
            <button
              className="button"
              onClick={() => {
                confirm(false)
                if (receipt) {
                  wait(true)
                  api('/manager/review', {
                    report: receipt.report,
                    revision: receipt.reviews[0]?.revision ?? 0,
                    approved: !approved,
                  })
                    .then(approve)
                    .catch((e) =>
                      fail(
                        e.name === 'Error'
                          ? e.message
                          : 'Check the current decision before retrying.',
                      ),
                    )
                    .finally(() => wait(false))
                  return
                }
                approve()
              }}
            >
              {approved ? 'Confirm reversal' : 'Confirm approval'}
            </button>
          </div>
        </Dialog>
      )}
    </>
  )
}

function Inputs({
  open,
  checks,
  batch,
}: {
  open: (file: string) => void
  checks?: typeof badInputs
  batch?: number
}) {
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Bad inputs</h1>
          <p>
            {checks
              ? 'Load ' +
                batch +
                ' ran these checks on isolated synthetic fixtures. No test rows entered the hospital data.'
              : 'Simulated checks show what happens to a bad row and when a whole load stops.'}
          </p>
        </div>
      </div>
      <div className="op-box">
        {checks && !checks.length && (
          <p className="op-empty">No checks recorded for this load.</p>
        )}
        {(checks ?? badInputs).map((item) => (
          <article className="op-case" key={item.rule}>
            <div>
              <small>{item.file}</small>
              <h2>{item.input}</h2>
            </div>
            <Badge>{item.outcome}</Badge>
            <div>
              <strong>{item.rule}</strong>
              <p>{item.reason}</p>
              {!checks && item.outcome !== 'Load stopped' && (
                <a
                  href="#loads"
                  className="op-link"
                  onClick={() => open(item.file)}
                >
                  See file report <ArrowRight size={15} />
                </a>
              )}
            </div>
          </article>
        ))}
      </div>
    </>
  )
}

function LiveManager({ page, demo }: { page: string; demo?: boolean }) {
  const loads = useResource<Load[]>('/manager/loads', 'load history')
  const [selected, select] = useState<number>()
  const [file, open] = useState('observations.csv')
  const index = Math.max(
    0,
    loads.data?.findIndex((x) => x.id === selected) ?? 0,
  )
  const batch = loads.data?.[index]
  const report = useResource<Receipt>(
    batch ? '/manager/loads/' + batch.id : '',
    'the file report',
  )
  if (!loads.data) return loads.notice
  if (!batch)
    return (
      <div className="op-empty">
        <h1>No loads yet</h1>
        <p>Load the four files to see reports.</p>
      </div>
    )
  if (!report.data) return report.notice
  const data = report.data
  const approved = data.reviews[0]?.approved ?? false
  if (page === 'units')
    return (
      <Units
        batchId={batch.id}
        receipt={data}
        demo={demo}
        approved={approved}
        approve={report.reload}
        source={() => open('observations.csv')}
      />
    )
  if (page === 'inputs')
    return <Inputs open={open} checks={data.checks} batch={batch.id} />
  return (
    <History
      index={index}
      select={(i) => select(loads.data![i].id)}
      file={file}
      open={open}
      approved={approved}
      loads={loads.data.map((x) => ({ id: x.id, time: localTime(x.time) }))}
      files={data.files}
    />
  )
}

export function Manager({
  page,
  paused,
  connected,
  demo,
}: {
  page: string
  paused: boolean
  connected?: boolean
  demo?: boolean
}) {
  const [index, select] = useState(0)
  const [file, open] = useState('observations.csv')
  const [approved, approve] = useState(false)
  if (paused) return null
  if (connected) return <LiveManager page={page} demo={demo} />
  if (page === 'units')
    return (
      <Units
        approved={approved}
        approve={() => approve(true)}
        source={() => {
          select(samples.findIndex((item) => item.review))
          open('observations.csv')
        }}
      />
    )
  if (page === 'inputs') return <Inputs open={open} />
  return (
    <History
      index={index}
      select={select}
      file={file}
      open={open}
      approved={approved}
    />
  )
}
