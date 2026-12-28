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
  | (Omit<SampleRule, 'first' | 'name'> & { id: number | null; rule: string })
type FileReport = Omit<SampleFile, 'rules'> & { rules: Rule[] }
type Load = { id: number; time: string; report: number }
type Review = {
  time: string
  who: string
  approved: boolean
  revision: number
  policy: string
}
type DateCheck = {
  enabled: boolean
  patients: number
  files: number
  agesChecked: number
  agesChanged: number
  original: number | null
  shifted: number | null
}
type Receipt = {
  dateCheck: DateCheck | null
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
// Translate stored report wording here so earlier imports read the same way.
const reasons: Record<string, string> = {
  'linked patient': 'We matched the patient to their records.',
  'missing patient key': 'The patient ID was missing.',
  'conflicting parent fields withheld': 'Two records for the same patient disagreed. We set them aside.',
  'birth unavailable, age-dependent queries excluded': 'We couldn’t work out the age. This person won’t count when you set an age limit.',
  'invalid death date omitted': 'We ignored a death date that wasn’t valid.',
  'exact repeated row': 'This row appeared before. We kept the first copy.',
  'wrong field count': 'This row had too many or too few columns.',
  'unknown patient': 'We couldn’t find this patient in the patient file.',
  'text or unsupported observation': 'We couldn’t use this result as a number.',
  'missing or invalid measurement': 'The test result was missing or wasn’t a valid number.',
  'possible scale mismatch pending review': 'The units may be wrong. Check them before comparing values.',
  'missing filtration surface index': 'We couldn’t tell if this kidney test was adjusted for body size.',
  'missing or incompatible unit': 'The unit was missing or didn’t fit the test.',
  'measurement scale and unit': 'The number fell outside the range we accept for this unit.',
  'fractional discrete count': 'This count should be a whole number.',
  'activity alias to U/L': 'We used the standard label for units per litre.',
  'converted to canonical unit': 'We converted the result to the unit used for this test.',
  'validated numeric unit': 'We checked the number and its unit.',
  'conflicting product or non-prescription wording': 'The name didn’t match the product or may not describe a prescription.',
  'sourced product mapping': 'We matched the brand to its active ingredient.',
  'metformin ingredient evidence': 'The medicine name showed it contains metformin.',
  'insulin ingredient evidence': 'The medicine name showed it contains insulin.',
  'mapped product to ingredients': 'We matched the medicine to its active ingredients.',
  'ingredient unresolved, review product': 'We couldn’t identify the active ingredient. Check the medicine.',
  'missing test day': 'The test date was missing or invalid.',
  'test date outside lifespan': 'The test date fell before birth or after death.',
  'start outside lifespan': 'The start date fell before birth or after death.',
  'diagnosis code retained': 'We kept the diagnosis code.',
  'invalid diagnosis code': 'The diagnosis code was missing or invalid.',
  'start unknown, undated use only': 'The start date is unknown. We can use this record only when the date doesn’t matter.',
  'invalid end omitted': 'We ignored the invalid end date.',
  'The reader rejected the file before publication.': 'A column was missing, so we refused the whole file.',
  'Privacy rules prevent release.': 'We hide counts below 10, including zero.',
}

function explain(reason: string) {
  return reasons[reason] ?? reason
}

function ruleName(item: Rule) {
  if ('first' in item) return item.name
  const names: Record<string, string> = {
    protein: 'Protein units',
    protein_chronology: 'Protein test outside the patient’s lifetime',
    parent: 'Unknown patient',
    unit: 'Unexpected unit',
    numeric: 'Usable measurement',
    duplicate: 'Exact duplicate',
    date: 'Missing or invalid date',
    start: 'Undated event',
    stop: 'Invalid end date',
    index: 'Missing body size adjustment',
    count: 'Count is not a whole number',
    drug: 'Unknown active ingredient',
    number: 'Invalid measurement',
    range: 'Value outside the range we can use',
    vocabulary: 'Test we can’t compare',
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
      <p>{explain(rule.reason)}</p>
      <small>
        {'first' in rule ? 'Sample row' : 'Row'} numbers start at 1 below the column headings. Patient details stay hidden.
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

function DateSummary({ check }: { check: DateCheck | null }) {
  if (!check?.enabled || !check.files)
    return (
      <p className="op-dates">
        {!check ? 'No date check recorded for this load.' : !check.enabled
          ? 'Date shifting was off for this load.' : 'No dates to shift in this load.'}
      </p>
    )
  return (
    <section className="op-dates" aria-labelledby="date-check">
      <div>
        <h2 id="date-check"><ShieldCheck aria-hidden="true" /> Date shifting checked</h2>
        <p>
          <strong>{number(check.patients)} {check.patients === 1 ? 'patient' : 'patients'} shifted</strong>
          {' · '}One shift per patient across {check.files === 4 ? 'all four files' : check.files + (check.files === 1 ? ' file' : ' files')}.
          {' '}{!check.agesChecked ? 'No event ages to check.' : check.agesChanged === 0
            ? 'No ages changed.' : number(check.agesChanged) + ' ages changed.'}
        </p>
      </div>
      <div>
        <small>Research question</small>
        {check.original === null || check.shifted === null
          ? <strong>Count withheld</strong>
          : <div className="date-pair">
              Original <strong>{number(check.original)}</strong>
              <ArrowRight size={17} aria-hidden="true" />
              Shifted <strong>{number(check.shifted)}</strong>
            </div>}
      </div>
    </section>
  )
}

function History({
  loads = samples.map(x => ({...x, time: localTime(x.time)})),
  files,
  dateCheck,
  index,
  select,
  file,
  open,
  approved,
}: {
  loads?: { id: string | number; time: string }[]
  files?: FileReport[]
  dateCheck?: DateCheck | null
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
          <p>Choose a file to see what we kept, what we left out and why.</p>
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
      {dateCheck !== undefined && <DateSummary check={dateCheck} />}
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
            <p className="op-empty">This file had headings but no records.</p>
          )}
          {current.rules.map((item) => (
            <div className="op-rule" key={'id' in item ? item.id ?? item.rule + item.reason : item.name}>
              <Badge>{item.outcome}</Badge>
              <div>
                <strong>{ruleName(item)}</strong>
                <p>{explain(item.reason)}</p>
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
              {'id' in item && item.id === null ? (
                <strong>{number(item.count)} {item.count === 1 ? 'row' : 'rows'}</strong>
              ) : <button
                className="op-link"
                onClick={() => show(item)}
                aria-label={
                  ruleName(item) + ' · ' + number(item.count) + ' rows'
                }
              >
                <ListOrdered size={17} />
                {number(item.count)} {item.count === 1 ? 'row' : 'rows'}
              </button>}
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
  const panelCount = (n: number) => number(n) + (n === 1 ? ' set of tests' : ' sets of tests')
  const improved = evidence.proposedGap < evidence.originalGap
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  if (!evidence.panels)
    return (
      <div className="op-empty">
        <h1>Protein units</h1>
        <p>No matching sets of protein tests to compare in {batch.id}.</p>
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
          <h2>Were the units swapped?</h2>
          <p>
            Two proteins, albumin and globulin, should add up to about the total protein level. We matched{' '}
            {panelCount(matched)} by patient, visit and time.
            {receipt && (
              <>
                {' '}
                We could compare {panelCount(receipt.panels)}.
                {receipt.outsideLifespan > 0 && (
                  <>
                    {' '}
                    {number(receipt.outsideLifespan)}{' '}
                    {receipt.outsideLifespan === 1
                      ? 'set falls'
                      : 'sets fall'}{' '}
                    before birth or after death and{' '}
                    {receipt.outsideLifespan === 1 ? 'stays' : 'stay'} on hold.
                  </>
                )}
              </>
            )}
          </p>
          <figure>
            <figcaption>Typical gap (median) in grams per decilitre</figcaption>
            {[
              ['Original units', evidence.originalGap],
              ['After swapping units', evidence.proposedGap],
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
              ? 'Swapping the units brings the numbers closer. It doesn’t prove that every result is correct.'
              : 'Swapping the units didn’t improve the typical gap. Keep these results out of comparisons.'}
          </p>
          <small>
            {receipt
              ? 'Calculated from this import. Credit for the supplied files'
              : 'Measured on the supplied synthetic data'}{' '}
            · MITRE ·{' '}
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>
          </small>
        </section>
        <section className="op-box op-action">
          <h2>{approved ? 'Approved correction' : 'Proposed correction'}</h2>
          <p>
            Only {number(evidence.panels * 2)} results in {batch.id} qualify. We keep the originals. Albumin stays unchanged.
          </p>
          <div>
            <strong>Total protein · 2885-2</strong>
            <p>Treat the label as grams per litre. Divide the number by 10 to get grams per decilitre.</p>
          </div>
          <div>
            <strong>Globulin · 10834-0</strong>
            <p>Read the number as grams per decilitre. The number stays the same.</p>
          </div>
          {receipt ? (
            <>
              <small>
                Earlier answers stay the same. New counts use{' '}
                {approved
                  ? 'the corrected values'
                  : 'only results that are cleared for use'}{' '}
                and still go through privacy checks.
              </small>
              {!receipt.current ? (
                <p>This is an older import. You can only change the latest one.</p>
              ) : demo ? (
                <p>
                  This demo is read only. A data manager can change units outside the demo.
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
                We leave both values out until review. Approval here is only practice.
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
                  ? 'These results will be left out of comparisons again.'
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
                          : 'Check whether the change was saved before trying again.',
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
              ? 'For load ' + batch + ', we tested Quorum with deliberately broken records. None entered the hospital data. Here’s what happened.'
              : 'These practice examples show when we skip a row or stop the whole import.'}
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
              <h2>{item.input === 'Who had an HbA1c of exactly 6% in a one-person fixture?'
                ? 'A blood sugar test question about just one person'
                : item.input}</h2>
            </div>
            <Badge>{item.outcome}</Badge>
            <div>
              <strong>{({ date: 'Test date', start: 'Start date', unit: 'Test unit', duplicate: 'Duplicate', parent: 'Patient match', Header: 'Column headings' } as Record<string, string>)[item.rule] ?? item.rule}</strong>
              <p>{explain(item.reason)}</p>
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
        <p>Import the four files to see how each one was checked.</p>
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
      dateCheck={data.dateCheck}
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
