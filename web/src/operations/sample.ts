// Fictional workflows. Only the aggregate protein evidence comes from the
// supplied synthetic data (MITRE, CC BY 4.0, see docs/exploration.md).
import { examples } from '../demo.ts'

export const protein = {
  panels: 12773,
  originalGap: 65.28,
  proposedGap: 0.67,
  version: 'Protein units v1',
}
export const outcomes = ['Kept', 'Removed', 'Set aside'] as const
type Outcome = (typeof outcomes)[number]
export type Rule = {
  name: string
  outcome: Outcome
  reason: string
  count: number
  first: number
}
export type Report = {
  file: string
  total: number
  counts: Record<Outcome, number>
  rules: Rule[]
}

// Consecutive, invented logical positions make every rule inspectable without
// shipping the original rows or a million-element array to the browser.
function report(
  file: string,
  groups: (readonly [Outcome, number, string, string])[],
): Report {
  const counts = { Kept: 0, Removed: 0, 'Set aside': 0 }
  let total = 0
  const rules = groups.map(([outcome, count, name, reason]) => {
    const first = total + 1
    counts[outcome] += count
    total += count
    return { outcome, count, name, reason, first }
  })
  return { file, total, counts, rules }
}

export function positions(rule: Rule, start: number, limit: number) {
  return Array.from(
    { length: Math.min(limit, rule.count - start) },
    (_, i) => rule.first + start + i,
  )
}

const duplicate =
  'Every source field matched a previous row. Kept the first copy.'
const missing =
  'No matching patient in this load. Left the row out of the published data.'
const wrongUnit =
  'The unit is unsupported for this test. Excluded the value from comparisons.'
const impossible =
  'The start day is not a calendar date. Excluded the event from the timeline.'

function batch(id: string, time: string, size: number, review = false) {
  const files = [
    report('patients.csv', [
      [
        'Kept',
        size,
        'Unique patient',
        'One valid source key. Removed identifying fields and linked records privately.',
      ],
    ]),
    report('conditions.csv', [
      [
        'Kept',
        size * 8,
        'Valid diagnosis',
        'Recognized diagnosis code and a matching patient.',
      ],
      ['Set aside', 3, 'Unknown patient', missing],
    ]),
    report('medications.csv', [
      [
        'Kept',
        size * 12,
        'Matched prescription',
        'Matched the product to a generic ingredient and checked the dates.',
      ],
      ['Set aside', 2, 'Impossible date', impossible],
    ]),
    report('observations.csv', [
      [
        'Kept',
        size * 45,
        'Usable measurement',
        'Known test and compatible unit. Converted to the standard scale.',
      ],
      ['Removed', 18, 'Exact duplicate', duplicate],
      ['Set aside', 7, 'Unexpected unit', wrongUnit],
      ...(review
        ? [
            [
              'Set aside',
              protein.panels * 2,
              protein.version,
              'Paired total protein and globulin labels appear reversed. Both values need review.',
            ] as const,
          ]
        : []),
    ]),
  ]
  return { id, time, files, review }
}

export const loads = [
  batch('L-103', '2026-12-27T14:20:00Z', 3200, true),
  batch('L-102', '2026-12-26T09:10:00Z', 2800),
  batch('L-101', '2026-12-25T16:45:00Z', 2400),
]
export const badInputs = [
  {
    file: 'observations.csv',
    rule: 'Unexpected unit',
    input: 'HbA1c reported in kg',
    reason: wrongUnit,
    outcome: 'Set aside',
  },
  {
    file: 'medications.csv',
    rule: 'Impossible date',
    input: 'A start date of 30 February',
    reason: impossible,
    outcome: 'Set aside',
  },
  {
    file: 'conditions.csv',
    rule: 'Unknown patient',
    input: 'A diagnosis with no patient match',
    reason: missing,
    outcome: 'Set aside',
  },
  {
    file: 'observations.csv',
    rule: 'Exact duplicate',
    input: 'The same lab row sent twice',
    reason: duplicate,
    outcome: 'Removed',
  },
  {
    file: 'patients.csv',
    rule: 'Missing header',
    input: 'A required column is missing',
    reason:
      'Stopped the entire load before publication. The last good snapshot stayed live.',
    outcome: 'Load stopped',
  },
]

export const roles = {
  researcher: ['Researcher', 'Ask questions and count patients.'],
  manager: ['Data manager', 'Check imports and data quality.'],
  officer: ['Privacy officer', 'Review decisions and control AI access.'],
  admin: ['Admin', 'Manage roles and access.'],
}
export type Role = keyof typeof roles
export const roleKeys = Object.keys(roles) as Role[]
export const permissions: Record<Role, string[]> = {
  researcher: [
    'Build and run count plans',
    'View answers and personal question history',
  ],
  manager: [
    'Inspect file reports and row positions',
    'Review bad inputs and approve unit corrections',
  ],
  officer: [
    'Read the decision log and exact reasons',
    'Compare requests with earlier answers',
    'Approve AI connections, set text retention and inspect activity',
  ],
  admin: [
    'Invite, block and restore members',
    'Assign roles and review permissions',
    'Register AI connections for officer approval',
  ],
}
export type Member = {
  name: string
  email: string
  role: Role
  status: 'Active' | 'Invited' | 'Blocked'
  self?: boolean
}
export const members: Member[] = [
  {
    name: 'Riya Shah',
    email: 'riya@example.org',
    role: 'researcher',
    status: 'Active',
  },
  {
    name: 'Alex Chen',
    email: 'alex@example.org',
    role: 'manager',
    status: 'Active',
  },
  {
    name: 'Sam Ellis',
    email: 'sam@example.org',
    role: 'officer',
    status: 'Active',
  },
  {
    name: 'Noor Ali',
    email: 'noor@example.org',
    role: 'researcher',
    status: 'Active',
  },
  {
    name: 'Jamie Lee',
    email: 'jamie@example.org',
    role: 'admin',
    status: 'Active',
    self: true,
  },
  {
    name: 'Dev Rao',
    email: 'dev@example.org',
    role: 'manager',
    status: 'Invited',
  },
  {
    name: 'Emi Park',
    email: 'emi@example.org',
    role: 'researcher',
    status: 'Blocked',
  },
]

// An officer gets a decision and safe question text, never a candidate total.
// This fixed audit scenario is independent of the researcher's live sample.
type RequestInfo = { who: string; time: string; question: string }
export type Decision = RequestInfo &
  (
    | { outcome: 'Answered'; reason: 'verified' | 'repeat' }
    | { outcome: 'Refused'; reason: 'minimum' | 'named' }
    | {
        outcome: 'Refused'
        reason: 'close'
        difference: number
        earlier: RequestInfo
      }
  )
const first = {
  who: 'Riya Shah',
  time: '2026-12-27T09:12',
  question: examples[0],
}
export const decisions: Decision[] = [
  {
    who: 'Noor Ali',
    time: '2026-12-27T11:42',
    question: examples[0].replace('5.7', '5.8'),
    outcome: 'Refused',
    reason: 'close',
    difference: 1,
    earlier: first,
  },
  {
    who: 'Riya Shah',
    time: '2026-12-27T10:25',
    question: examples[1],
    outcome: 'Answered',
    reason: 'repeat',
  },
  {
    who: 'Noor Ali',
    time: '2026-12-27T09:38',
    question: 'Individual lab result · name removed',
    outcome: 'Refused',
    reason: 'named',
  },
  { ...first, outcome: 'Answered', reason: 'verified' },
  {
    who: 'Noor Ali',
    time: '2026-12-26T15:26',
    question: examples[2],
    outcome: 'Refused',
    reason: 'minimum',
  },
  {
    who: 'Riya Shah',
    time: '2026-12-26T13:02',
    question: examples[1],
    outcome: 'Answered',
    reason: 'verified',
  },
  {
    who: 'Noor Ali',
    time: '2026-12-26T10:15',
    question: examples[3],
    outcome: 'Answered',
    reason: 'verified',
  },
]
export function explanation(entry: Decision) {
  switch (entry.reason) {
    case 'close':
      return (
        entry.difference +
        (entry.difference === 1 ? ' patient' : ' patients') +
        ' different from an earlier answer'
      )
    case 'minimum':
      return 'Group below the minimum of 10 patients'
    case 'named':
      return 'Request about a named person'
    case 'repeat':
      return 'Same group as an earlier answer. Both checks agree.'
    case 'verified':
      return 'Both checks agree. Minimum size and membership checks passed.'
  }
}
