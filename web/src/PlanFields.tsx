import type { Plan } from './demo'
import { ChevronDown } from 'lucide-react'

export function PlanFields({
  plan: p,
  change,
}: {
  plan: Plan
  change?: (plan: Plan) => void
}) {
  const update = (delta: Partial<Plan>) => change?.({ ...p, ...delta })
  function select(
    label: string,
    value: string,
    options: Record<string, string>,
    onChange: (v: string) => void,
  ) {
    return (
      <div className="select">
        {change ? (
          <select
            aria-label={label}
            value={value}
            onChange={(e) => onChange(e.target.value)}
          >
            {Object.entries(options).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        ) : (
          <span>{options[value]}</span>
        )}
        {change && <ChevronDown size={15} />}
      </div>
    )
  }
  return (
    <div className="fields">
      <div>
        <span>Diagnosis</span>
        {select(
          'Diagnosis',
          String(p.diabetes),
          {
            true: 'Type 2 diabetes · any time',
            false: 'Any diagnosis or none',
          },
          (v) => update({ diabetes: v === 'true' }),
        )}
      </div>
      <div>
        <span>First prescription</span>
        {select(
          'First prescription',
          p.drug,
          {
            metformin: 'Metformin',
            insulin: 'Insulin',
            either: 'No drug filter',
          },
          (v) =>
            update(
              v === 'either'
                ? { drug: v, age: 0, timing: 'any' }
                : { drug: v as Plan['drug'] },
            ),
        )}
      </div>
      {p.drug !== 'either' && (
        <div>
          <span>Age at first use</span>
          <label>
            {change ? (
              <input
                required
                aria-label="Minimum age"
                type="number"
                min={0}
                max={110}
                value={isNaN(p.age) ? '' : p.age}
                onChange={(e) => update({ age: e.target.valueAsNumber })}
              />
            ) : (
              p.age
            )}{' '}
            years or older
          </label>
        </div>
      )}
      <div>
        <span>Lab result</span>
        <div className="inline">
          {select(
            'Lab result',
            String(p.lab),
            { true: 'HbA1c', false: 'No lab filter' },
            (v) => update({ lab: v === 'true' }),
          )}
          {p.lab && (
            <>
              {select(
                'Comparison',
                String(p.inclusive),
                { false: 'above', true: 'at or above' },
                (v) => update({ inclusive: v === 'true' }),
              )}
              <label>
                {change ? (
                  <input
                    required
                    aria-label="HbA1c threshold"
                    type="number"
                    step={0.1}
                    min={1}
                    max={15}
                    value={isNaN(p.threshold) ? '' : p.threshold}
                    onChange={(e) =>
                      update({ threshold: e.target.valueAsNumber })
                    }
                  />
                ) : (
                  p.threshold
                )}
                %
              </label>
            </>
          )}
        </div>
      </div>
      {p.lab && p.drug !== 'either' && (
        <div>
          <span>Test timing</span>
          {select(
            'Test timing',
            p.timing,
            {
              later: 'On a later calendar day',
              same: 'On or after the first day',
              any: 'Any time',
            },
            (v) => update({ timing: v as Plan['timing'] }),
          )}
        </div>
      )}
    </div>
  )
}
