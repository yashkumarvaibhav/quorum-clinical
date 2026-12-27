import { useRef, useState } from 'react'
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
  loads,
  badInputs,
  outcomes,
  positions,
  protein,
  type Rule,
} from './sample'
import { Badge, Dialog, number } from './common'

function Rows({
  file,
  rule,
  close,
}: {
  file: string
  rule: Rule
  close: () => void
}) {
  const [page, turn] = useState(1)
  const size = 10
  const last = Math.ceil(rule.count / size)
  const start = (page - 1) * size
  return (
    <Dialog title={rule.name} close={close}>
      <div className="op-line">
        <strong>{file}</strong>
        <Badge>{rule.outcome}</Badge>
      </div>
      <p>{rule.reason}</p>
      <small>
        Sample row positions from the file, starting at 1 after the header. No
        patient details.
      </small>
      <div className="op-positions" aria-live="polite">
        {positions(rule, start, size).map((n) => (
          <span key={n}>Row {number(n)}</span>
        ))}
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
  index,
  select,
  file,
  open,
  approved,
}: {
  index: number
  select: (index: number) => void
  file: string
  open: (file: string) => void
  approved: boolean
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  const load = loads[index]
  const current = load.files.find((item) => item.file === file)!
  const [rule, show] = useState<Rule | null>(null)
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Load history</h1>
          <p>Choose a file to inspect its rules and row positions.</p>
        </div>
        <label>
          Load · UTC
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
        {load.files.map((item) => (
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
          {current.rules.map((item) => (
            <div className="op-rule" key={item.name}>
              <Badge>{item.outcome}</Badge>
              <div>
                <strong>{item.name}</strong>
                <p>{item.reason}</p>
                {item.name === protein.version && (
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
                aria-label={item.name + ' · ' + number(item.count) + ' rows'}
              >
                <ListOrdered size={17} />
                {number(item.count)} {item.count === 1 ? 'row' : 'rows'}
              </button>
            </div>
          ))}
        </div>
      </section>
      {rule && <Rows file={file} rule={rule} close={() => show(null)} />}
    </>
  )
}

function Units({
  approved,
  approve,
  source,
}: {
  approved: boolean
  approve: () => void
  source: () => void
}) {
  const [confirming, confirm] = useState(false)
  const batch = loads.find((load) => load.review)!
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
        <Badge>{approved ? 'Approved' : 'Awaiting review'}</Badge>
      </div>
      <div className="op-split">
        <section className="op-box op-evidence">
          <h2>Do the units fit the panel?</h2>
          <p>
            Total protein should be close to albumin plus globulin. The same
            pattern appears in {number(protein.panels)} panels matched by
            patient, encounter and time.
          </p>
          <figure>
            <figcaption>Median absolute gap · g/dL</figcaption>
            {[
              ['As labelled', protein.originalGap],
              ['With labels swapped', protein.proposedGap],
            ].map(([label, gap]) => (
              <div key={label}>
                <div className="op-line">
                  {label}
                  <strong>{gap}</strong>
                </div>
                <div className="op-scale">
                  <span
                    style={{
                      width: (Number(gap) / protein.originalGap) * 100 + '%',
                    }}
                  />
                </div>
              </div>
            ))}
          </figure>
          <p>
            The smaller gap supports a label swap across these panels. It cannot
            confirm any one result.
          </p>
          <small>
            Measured on the supplied synthetic data · MITRE ·{' '}
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>
          </small>
        </section>
        <section className="op-box op-action">
          <h2>{approved ? 'Approved correction' : 'Proposed correction'}</h2>
          <p>
            Only the {number(protein.panels * 2)} flagged results in {batch.id}{' '}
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
          {approved ? (
            <div role="status" tabIndex={-1}>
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
          title="Approve these unit changes?"
          close={() => confirm(false)}
        >
          <p>
            Approve {protein.version} for {number(protein.panels)} matching
            panels in {batch.id} only. This records a sample decision until
            sign-out. No source values or research counts will change.
          </p>
          <div className="op-buttons">
            <button className="op-link" onClick={() => confirm(false)}>
              Cancel
            </button>
            <button
              className="button"
              onClick={() => {
                approve()
                confirm(false)
                requestAnimationFrame(() =>
                  document
                    .querySelector<HTMLElement>('.op-action [role=status]')
                    ?.focus(),
                )
              }}
            >
              Confirm approval
            </button>
          </div>
        </Dialog>
      )}
    </>
  )
}

function Inputs({ open }: { open: (file: string) => void }) {
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Bad inputs</h1>
          <p>
            Simulated checks show what happens to a bad row and when a whole
            load stops.
          </p>
        </div>
      </div>
      <div className="op-box">
        {badInputs.map((item) => (
          <article className="op-case" key={item.rule}>
            <div>
              <small>{item.file}</small>
              <h2>{item.input}</h2>
            </div>
            <Badge>{item.outcome}</Badge>
            <div>
              <strong>{item.rule}</strong>
              <p>{item.reason}</p>
              {item.outcome !== 'Load stopped' && (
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

export function Manager({ page, paused }: { page: string; paused: boolean }) {
  const [index, select] = useState(0)
  const [file, open] = useState('observations.csv')
  const [approved, approve] = useState(false)
  if (paused) return null
  if (page === 'units')
    return (
      <Units
        approved={approved}
        approve={() => approve(true)}
        source={() => {
          select(loads.findIndex((item) => item.review))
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
