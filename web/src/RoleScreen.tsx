import { useState } from 'react'
import { ArrowRight, Check, LockKeyhole } from 'lucide-react'
import { published, snapshot } from './sample'

import { roles, type Role } from './operations/sample'

export function RoleScreen({ role }: { role: Role }) {
  const sample = published[0]
  return (
    <div className="role-screen">
      <small>Example · {roles[role][0]}</small>
      {role === 'researcher' && (
        <>
          <h3>Your count</h3>
          <p>
            Adults with type 2 diabetes and HbA1c above 5.7% after starting
            metformin
          </p>
          {sample.kind === 'released' && (
            <>
              <div className="total">
                <strong>{sample.count}</strong> patients
              </div>
              <span>
                <Check /> Both calculations agree
              </span>
            </>
          )}
        </>
      )}
      {role === 'manager' && (
        <>
          <h3>Import checks</h3>
          <p>Review lab results before they enter a count.</p>
          <dl>
            <div>
              <dt>HbA1c in %</dt>
              <dd>Expected unit</dd>
            </div>
            <div>
              <dt>Unknown units</dt>
              <dd>{sample.kind === 'released' && sample.held ? sample.held+' held' : 'Held for review'}</dd>
            </div>
          </dl>
          <details>
            <summary>Review the rule</summary>
            <p>
              If a unit is missing or unknown, check it before comparing results.
            </p>
          </details>
        </>
      )}
      {role === 'officer' && (
        <>
          <h3>Decision log</h3>
          <p>
            Two questions about adults who started metformin. Only the test limit changed.
          </p>
          <dl>
            <div>
              <dt>Above 5.7%</dt>
              <dd>{sample.kind === 'released' ? 'Answered' : 'Withheld'}</dd>
            </div>
            <div>
              <dt>Above 5.8%</dt>
              <dd>
                {snapshot?.slider[58].kind === 'released' ? 'Answered' : <><LockKeyhole size={16} /> Withheld</>}
              </dd>
            </div>
          </dl>
          <details>
            <summary>Review the rule</summary>
            <p>
              When two groups differ by one person, subtracting the counts could reveal that person’s result.
            </p>
          </details>
        </>
      )}
      {role === 'admin' && (
        <>
          <h3>Access by role</h3>
          <p>Each role has a different view of the same hospital.</p>
          <dl>
            {(Object.keys(roles) as Role[]).map((key, i) => (
              <div key={key}>
                <dt>{roles[key][0]}</dt>
                <dd>{['Counts', 'Imports', 'Decisions', 'Access'][i]}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </div>
  )
}

export function People() {
  const [role, choose] = useState<Role>('researcher')
  return (
    <section className="people wrap">
      <h2>Four views of Quorum.</h2>
      <div className="views">
        <div>
          {(Object.keys(roles) as Role[]).map((key) => (
            <button
              key={key}
              aria-pressed={role === key}
              onClick={() => choose(key)}
            >
              <span>
                {roles[key][0]}
                <small>{roles[key][1]}</small>
              </span>
              <ArrowRight />
            </button>
          ))}
        </div>
        <div className="desk" aria-live="polite">
          <RoleScreen role={role} />
        </div>
      </div>
    </section>
  )
}
