import { useState } from 'react'
import {
  Check,
  Copy,
  Equal,
  EqualNot,
  LockKeyhole,
  RotateCcw,
  Terminal,
} from 'lucide-react'
import { published, requestCount } from './sample'
import { DemoLink } from './shared'
import { People } from './RoleScreen'
import './story.css'
import { protein } from './operations/sample'

function DoubleCheck() {
  const [state, setState] = useState<
    'agree' | 'checking' | 'stopped' | 'error'
  >('agree')
  const answer = published[0]
  const agree = state === 'agree' && answer.kind === 'released'
  async function change() {
    if (state === 'stopped') return setState('agree')
    setState('checking')
    try {
      const changed = await requestCount('change-recount')
      setState(changed.kind === 'mismatch' ? 'stopped' : 'error')
    } catch {
      setState('error')
    }
  }
  return (
    <section className="verify">
      <div className="wrap">
        <h2>
          Count once. <em>Then count again.</em>
        </h2>
        <p>
          One calculation reads the database. Another goes back to the original
          sample histories. Both have to agree.
        </p>
        <div className="equation" role="status">
          <div>
            <small>Database query</small>
            <strong>{agree ? answer.count : '—'}</strong>
          </div>
          {state === 'stopped' ? <EqualNot /> : <Equal />}
          <div>
            <small>Independent count</small>
            <strong>{agree ? answer.recount : '—'}</strong>
          </div>
          <div className="verdict">
            {agree ? (
              <>
                <Check /> Count verified
              </>
            ) : state === 'stopped' ? (
              <>
                <LockKeyhole /> Counts disagree. Answer withheld.
              </>
            ) : state === 'checking' ? (
              'Checking…'
            ) : (
              'Check unavailable.'
            )}
          </div>
        </div>
        <button
          className="text"
          disabled={state === 'checking'}
          onClick={change}
        >
          <RotateCcw size={17} />
          {state === 'stopped'
            ? 'Restore the sample'
            : state === 'error'
              ? 'Try again'
              : 'Change the second count'}
        </button>
        <small>Sample data · Simulated error</small>
      </div>
    </section>
  )
}

const stages = [
  [
    'File',
    'Mira Example',
    '7 Sample Lane',
    'demo-07',
    'Remove the name and address.',
  ],
  [
    'Remove details',
    'Removed',
    'Removed',
    'demo-07',
    'Keep the source ID only long enough to link the files.',
  ],
  [
    'Link files',
    'Removed',
    'Removed',
    'Q · 8M2K',
    'The same made-up ID links this person’s visits at one hospital.',
  ],
  [
    'Clean row',
    '',
    '',
    'Q · 8M2K',
    'Only the made-up ID remains in this view. Researchers see group counts.',
  ],
]
function Strip() {
  const [stage, setStage] = useState(0)
  const [title, name, address, id, note] = stages[stage]
  return (
    <section className="strip wrap">
      <div className="intro">
        <h2>Follow one row.</h2>
        <p>
          Drag from file to clean row. Every detail in this example is invented.
        </p>
      </div>
      <div className="paper" aria-live="polite">
        <small>Sample row · {title}</small>
        <dl>
          {name && (
            <>
              <div>
                <dt>Name</dt>
                <dd>{name}</dd>
              </div>
              <div>
                <dt>Address</dt>
                <dd>{address}</dd>
              </div>
            </>
          )}
          <div>
            <dt>{stage < 2 ? 'File ID' : 'Made-up ID'}</dt>
            <dd>{id}</dd>
          </div>
        </dl>
        <p>{note}</p>
      </div>
      <div className="track">
        <input
          aria-label="Follow one sample row"
          aria-valuetext={title}
          type="range"
          min={0}
          max={3}
          value={stage}
          onChange={(e) => setStage(+e.target.value)}
        />
        <div>
          {stages.map(([caption], i) => (
            <button
              key={caption}
              aria-pressed={stage === i}
              onClick={() => setStage(i)}
            >
              {caption}
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
function Finding() {
  return (
    <section className="finding">
      <div className="wrap">
        <div>
          <small>Supplied synthetic data · MITRE · CC BY 4.0</small>
          <h2>
            <strong>{(protein.panels * 2).toLocaleString('en-US')}</strong> lab
            results set aside.
          </h2>
          <p>
            Total protein should roughly equal albumin plus globulin. In{' '}
            {protein.panels.toLocaleString('en-US')} panels the numbers were far
            apart. The units on two tests looked swapped.
          </p>
        </div>
        <figure>
          <figcaption>Median absolute gap · g/dL</figcaption>
          <div>
            As labelled <strong>{protein.originalGap}</strong>
          </div>
          <i />
          <div>
            With a possible swap <strong>{protein.proposedGap}</strong>
          </div>
          <i />
          <p>
            The smaller gap supports a swap. A data manager must approve the
            change before eligible results enter comparisons.
          </p>
        </figure>
      </div>
    </section>
  )
}
const command = 'uv run quorum --data /path/to/folder'
function Run() {
  const [status, setStatus] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(command)
      setStatus('Copied')
    } catch {
      setStatus('Select the command to copy it manually.')
    }
  }
  return (
    <section className="run wrap">
      <div>
        <h2>Run it locally.</h2>
        <p>
          From the repository root on Linux, use uv and Python 3.11. Replace the
          path with the folder containing the four CSV files.
        </p>
      </div>
      <div>
        <div className="command">
          <Terminal aria-hidden="true" />
          <code>{command}</code>
          <button aria-label="Copy command" onClick={copy}>
            {status === 'Copied' ? <Check /> : <Copy />}
          </button>
        </div>
        <small role="status">
          {status ||
            'Runs the data pipeline. This page uses a separate sample.'}
        </small>
      </div>
    </section>
  )
}
export function Story() {
  return (
    <>
      <DoubleCheck />
      <Strip />
      <Finding />
      <People />
      <section className="run wrap" aria-labelledby="bonuses">
        <h2 id="bonuses">Two <em>bonuses.</em></h2>
        <div>
          <h3>Date shifting</h3>
          <p>We calculate age first. Then we move each patient’s dates by the same amount across all four files. The research answer stays the same.</p>
          <h3>Hospital control of AI</h3>
          <p>While testing, we found that names typed in lowercase could have reached the AI provider. Now the hospital decides whether to use AI, where questions go and what can be sent.</p>
        </div>
      </section>
      <Run />
    </>
  )
}

export function Finale({ label }: { label?: string }) {
  return (
    <section className="finale">
      <svg
        className="waves"
        viewBox="0 0 1440 460"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        {Array.from({ length: 34 }, (_, i) => (
          <path
            key={i}
            d={`M-50 ${40 + i * 11} C 245 ${80 + i * 17} 278 ${560 - i * 7} 710 ${409 - i} S 1190 ${300 + i * 10} 1490 ${15 + i * 10}`}
            stroke={i % 9 === 2 ? '#ffc45a' : '#ffffff65'}
            strokeWidth={i % 9 === 2 ? 6 : 3}
            strokeDasharray="0.1 14"
            strokeLinecap="round"
            fill="none"
          />
        ))}
      </svg>
      <h2>
        What would you
        <br /> like to <span>know?</span>
      </h2>
      <DemoLink label={label} />
    </section>
  )
}
