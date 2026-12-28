import { useState } from 'react'
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  History,
  LockKeyhole,
  Move,
  Plus,
  ShieldCheck,
} from 'lucide-react'
import { roleKeys, roles, type Role } from './operations/sample'
import { invented } from './source'
import { Cloud } from './Cloud'
import { Brand, Decision, Definition, DemoLink } from './shared'
import { examples, standard, refusal } from './demo'
import { published, snapshot } from './sample'
import { Threshold } from './Threshold'
import { Additions, Story, Finale } from './Story'
import { PlanFields } from './PlanFields'

function Population() {
  const [cycle, setCycle] = useState(0)
  const index = ((cycle % 3) + 3) % 3
  const answer = published[index]
  return (
    <div className="population">
      <Cloud interactive answer={answer} cycle={cycle} />
      <div className="drag">
        <Move size={16} /> Drag to rotate
      </div>
      <div key={cycle} className="pin" aria-live="polite">
        {answer.kind === 'released' ? (
          <span>
            <i />
            {answer.count} patients
          </span>
        ) : (
          <span>
            <LockKeyhole size={17} />
            {refusal}
          </span>
        )}
      </div>
      <div className="switcher">
        <div>
          <small>{snapshot && !invented ? 'Loaded files' : 'Invented patients'} · Illustration</small>
          <div aria-live="polite">{examples[index]}</div>
        </div>
        <button
          aria-label="Previous sample question"
          onClick={() => setCycle(cycle - 1)}
        >
          <ArrowLeft />
        </button>
        <button
          aria-label="Next sample question"
          onClick={() => setCycle(cycle + 1)}
        >
          <ArrowRight />
        </button>
      </div>
    </div>
  )
}
const steps = ['Ask', 'Review', 'Count']
function Showcase() {
  const [step, setStep] = useState(1)
  return (
    <section id="how" className="showcase">
      <div className="wrap">
        <div className="story">
          <h2>
            See what
            <br /> gets counted.
          </h2>
          <p>
            Check who will be counted. Change any filter, then run the count.
          </p>
          <div className="steps">
            {steps.map((s, i) => (
              <button
                key={s}
                aria-pressed={step === i}
                onClick={() => setStep(i)}
              >
                {s}
              </button>
            ))}
          </div>
        </div>
        <div className="window">
          <div className="window-nav">
            <Brand />
            <History size={18} /> Earlier questions
          </div>
          <div className={'preview screen-' + step}>
            <h3>
              {['Ask a question', 'Review your plan', 'Your count'][step]}
            </h3>
            {step !== 2 && <p>{examples[0]}</p>}
            {step === 1 ? (
              <PlanFields plan={standard} />
            ) : step === 2 ? (
              <>
                <Decision answer={published[0]} />
                <Definition plan={standard} />
              </>
            ) : (
              <small>
                Use made-up questions only. Leave out names and personal
                details.
              </small>
            )}
            <div className="end">
              <small>{snapshot && !invented ? 'Loaded files' : 'Invented patients'}</small>
              {step < 2 ? (
                <button className="button" onClick={() => setStep(step + 1)}>
                  {step ? 'Run count' : 'Review plan'}
                  <ArrowRight />
                </button>
              ) : (
                <a className="button" href="#signin">
                  Try your own <ArrowUpRight />
                </a>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
const faq = [
  [
    'What questions can I ask?',
    'Ask how many people have a diagnosis, were prescribed a medicine or had a test result above a limit. You can also use the form.',
  ],
  [
    'What does “after” mean?',
    'In the example, the test must be on a later day than the first prescription. Change the plan to include the same day. Each person counts once.',
  ],
  [
    'Can I see individual records?',
    'No. Researchers see counts for groups. We hide counts below 10, including zero. We also check for small changes between groups. Some combinations of answers can still reveal private details.',
  ],
  [
    'Where does the data come from?',
    snapshot && !invented
      ? 'The examples and the workspace use the same loaded files. Each count goes through the hospital’s privacy checks.'
      : 'The demo uses invented patients. Use the local import command to load the supplied files to see their results.',
  ],
]
export default function Landing({
  demo = true,
  signedIn = false,
  enter,
  opening,
  generated = invented,
  shell = false,
}: {
  demo?: boolean
  signedIn?: boolean
  enter?: (role: Role) => void
  opening?: Role
  generated?: boolean
  shell?: boolean
}) {
  const label = signedIn ? 'Open workspace' : demo ? 'Try the demo' : 'Sign in'
  const [ready, finish] = useState(false)
  const fixture = new URLSearchParams(typeof location === 'undefined' ? '' : location.search).get('simulate')
  const phase = ['loading', 'empty', 'error'].find(
    (mode) => fixture === 'landing-' + mode,
  )
  if (phase && !ready)
    return (
      <div className="ops">
        <main className="op-width">
          <div
            className="op-empty"
            role={phase === 'error' ? 'alert' : 'status'}
          >
            <h1>
              {phase === 'loading'
                ? 'Loading Quorum…'
                : phase === 'empty'
                  ? 'No sample questions yet'
                  : 'Couldn’t open the demo'}
            </h1>
            <p>
              {phase === 'loading'
                ? 'Preparing the sample questions.'
                : 'Load the sample again to explore Quorum.'}
            </p>
            <button className="button" onClick={() => finish(true)}>
              {phase === 'error' ? 'Try again' : 'Continue demo'}
            </button>
          </div>
        </main>
      </div>
    )
  return (
    <>
      <div className="sky">
        <header className="wrap marketing">
          <Brand />
          <nav>
            <a href="#how">How it works</a>
            <a href="#privacy">Privacy</a>
            <a href="#faq">FAQ</a>
          </nav>
          <div>
            {demo && !signedIn && <a href="#signin">Sign in</a>}
            <DemoLink label={label} />
          </div>
        </header>
        <main className="hero wrap">
          <div className="pitch">
            <h1>
              A count,
              <br />
              <em>never a name.</em>
            </h1>
            <p>
              Ask about patient data in plain English. Quorum counts matches
              without revealing individual records.
            </p>
            <div className="actions">
              <a href="#signin" className="button">
                Ask a question <ArrowUpRight />
              </a>
              <a className="text" href="#how">
                How it works <ArrowDown size={18} />
              </a>
            </div>
            {enter && (
              <div className="quick-roles">
                <strong>{generated
                  ? (snapshot?.population?.toLocaleString('en-US') ?? 'DEMO_SIZE') + ' invented patients'
                  : 'Using your loaded folder' + (snapshot?.population ? ' · ' + snapshot.population.toLocaleString('en-US') + ' patients' : '')}</strong>
                <small>{generated
                  ? 'To use the supplied files on a laptop, run uv run quorum --data /path/to/folder and restart the demo.'
                  : 'These counts and the four roles use the same files. MITRE · CC BY 4.0'}</small>
                <div aria-label="Open a demo role">
                  {roleKeys.map(role => (
                    <button key={role} data-role={role} disabled={!!opening}
                      onClick={() => enter(role)}>
                      {opening === role ? 'Opening…' : roles[role][0]} <ArrowUpRight size={15} />
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
          {shell ? <div className="population" aria-busy="true" /> : <Population />}
        </main>
      </div>
      {!shell && <>
      <Additions />
      <Showcase />
      <Threshold />
      <Story />
      <section className="wrap faq" id="faq">
        <h2>
          Questions
          <br /> about Quorum.
        </h2>
        <div>
          {faq.map(([q, a]) => (
            <details key={q}>
              <summary>
                {q}
                <Plus size={22} />
              </summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
      </section>
      <Finale label={label} />
      <footer className="wrap">
        <Brand />
        <a href="#privacy">
          <ShieldCheck size={18} />
          Privacy
        </a>
        <DemoLink label={label} />
      </footer>
      <p className="wrap">Supplied data · MITRE · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>
      </>}
    </>
  )
}
