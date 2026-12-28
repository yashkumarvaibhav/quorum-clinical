import { useEffect, useRef, useState } from 'react'
import { ArrowRight, RotateCcw } from 'lucide-react'
import { standard, why, type Answer } from './demo'
import { published, requestCount, snapshot } from './sample'
import { invented } from './source'
import { Decision } from './shared'

// A fixed stencil replaces the entire plot on refusal. It never encodes a size.
const lock = [
  '00000000',
  '00111100',
  '01000010',
  '01000010',
  '11111111',
  '11122111',
  '11122111',
  '11122111',
  '11111111',
  '00000000',
]
function pattern(i: number) {
  const cell = lock[Math.floor(i / 20)][(i % 20) - 6]
  return cell === '1' ? 'outline' : cell === '2' ? 'keyhole' : ''
}

export function Threshold() {
  const [value, setValue] = useState(57)
  const [asked, setAsked] = useState(57)
  const [result, show] = useState<Answer | 'loading' | 'error'>(published[0])
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])
  const draft = value !== asked
  const answer = !draft && typeof result === 'object' ? result : null
  const withheld = answer?.kind === 'withheld'
  function ask(next: number) {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    setAsked(next)
    setValue(next)
    show('loading')
    requestCount({ ...standard, threshold: next / 10 }, controller.signal)
      .then((a) => {
        if (!controller.signal.aborted) show(a)
      })
      .catch(() => {
        if (!controller.signal.aborted) show('error')
      })
  }
  const percent = (value / 10).toFixed(1) + '%'
  return (
    <section id="privacy" className="wrap privacy">
      <div>
        <h2>
          Where the <br />
          count stops.
        </h2>
        <p>
          Each gold dot represents one patient. Move the limit from 5.7% to 5.8%
          and let go to ask again.
        </p>
        <div className="range">
          <label htmlFor="limit">
            HbA1c above <strong>{percent}</strong>
          </label>
          <input
            style={{
              backgroundImage: `linear-gradient(to right,var(--blue) ${(value - 50) * 2.5}%, #d9e2f6 ${(value - 50) * 2.5}%)`,
            }}
            id="limit"
            type="range"
            min={50}
            max={90}
            value={value}
            aria-valuetext={value / 10 + ' percent'}
            onChange={(e) => setValue(+e.target.value)}
            onPointerDown={(e) =>
              e.currentTarget.setPointerCapture(e.pointerId)
            }
            onPointerUp={(e) => ask(+e.currentTarget.value)}
            onPointerCancel={() => setValue(asked)}
            onKeyUp={(e) => {
              if (/^(Arrow|Home|End|Page|Enter)/.test(e.key))
                ask(+e.currentTarget.value)
            }}
            onBlur={(e) => {
              if (draft) ask(+e.currentTarget.value)
            }}
          />
          <div className="ends">
            <span>5.0%</span>
            <span>9.0%</span>
          </div>
          <div className="end">
            <button className="text" onClick={() => ask(57)}>
              <RotateCcw size={16} />
              Reset
            </button>
            <button
              className="text"
              onClick={() => ask(value === 58 ? 57 : 58)}
            >
              Try {value === 58 ? '5.7' : '5.8'}% <ArrowRight size={16} />
            </button>
          </div>
        </div>
      </div>
      <div className={'limit' + (withheld ? ' locked' : '')}>
        <div className="dotgrid" aria-hidden="true">
          {Array.from({ length: Math.max(200, answer?.kind === 'released' ? answer.count : 0) }, (_, i) => (
            <i
              key={i}
              className={
                withheld
                  ? pattern(i)
                  : answer?.kind === 'released' && i < answer.count
                    ? 'gold'
                    : ''
              }
            />
          ))}
        </div>
        <div role="status" aria-atomic="true">
          {draft ? (
            'Let go to ask about ' + percent
          ) : result === 'loading' ? (
            'Checking both counts…'
          ) : result === 'error' ? (
            <button className="text" onClick={() => ask(value)}>
              Count unavailable. Try again <RotateCcw size={16} />
            </button>
          ) : (
            <>
              <Decision answer={result} />
              {answer?.kind === 'withheld' && <span>{answer.comparison
                ? 'Comparing this with earlier answers could expose a small group. This is privacy protection at work.'
                : snapshot ? 'Quorum hid this count to protect a small group.' : why}</span>}
            </>
          )}
        </div>
        <small>
          {snapshot && !invented ? 'Loaded files' : 'Invented patients'} · Adults with type 2 diabetes tested after starting
          metformin
        </small>
      </div>
    </section>
  )
}
