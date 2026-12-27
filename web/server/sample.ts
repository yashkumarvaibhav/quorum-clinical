import { DatabaseSync } from 'node:sqlite'
import {
  examples,
  interpret,
  population,
  standard,
  type Answer,
  type Plan,
} from '../src/demo.ts'

// In the demo each prescription starts on day zero. No organizer records.
function generate() {
  let seed = 71
  const draw = () =>
    (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296
  return Array.from({ length: population }, (_, id) => {
    const diabetes = draw() < 0.14
    const metformin = draw() < (diabetes ? 0.32 : 0.018)
    const insulin = draw() < (diabetes ? 0.18 : 0.008)
    const age = Math.floor(draw() * 91)
    const labs = [-1, 0, 1].map((day) => ({
      day,
      value: Math.floor(draw() * 57 + 34) / 10,
      unit: '%',
    }))
    // Extra invented tests exercise quarantine without changing the valid sample.
    if (id % 40 === 0) labs.push({ day: 1, value: 8, unit: '?' })
    return { id, diabetes, metformin, insulin, age, labs }
  })
}

export function validPlan(p: Plan) {
  return (
    p &&
    typeof p === 'object' &&
    Object.keys(p).length === 7 &&
    typeof p.diabetes === 'boolean' &&
    typeof p.lab === 'boolean' &&
    typeof p.inclusive === 'boolean' &&
    ['either', 'metformin', 'insulin'].includes(p.drug) &&
    ['later', 'same', 'any'].includes(p.timing) &&
    Number.isInteger(p.age) &&
    p.age >= 0 &&
    p.age <= 110 &&
    Number.isInteger(p.threshold * 10) &&
    typeof p.threshold === 'number' &&
    p.threshold >= 1 &&
    p.threshold <= 15 &&
    (p.drug !== 'either' || (p.age === 0 && p.timing === 'any')) &&
    (p.drug !== 'either' || p.diabetes || p.lab)
  )
}

// Only validated enums and bounded numbers ever enter this fixed SELECT.
function sql(p: Plan) {
  const filters = []
  if (p.diabetes) filters.push('diabetes = 1')
  if (p.drug !== 'either') filters.push(p.drug + ' = 1')
  if (p.age) filters.push('age_at_start >= ' + p.age)
  if (p.lab) {
    filters.push("unit = '%'")
    filters.push('hba1c ' + (p.inclusive ? '>=' : '>') + ' ' + p.threshold)
    if (p.timing !== 'any')
      filters.push(
        'day_from_start ' + (p.timing === 'later' ? '>' : '>=') + ' 0',
      )
  }
  return (
    'SELECT COUNT(DISTINCT person) AS total\nFROM sample_people' +
    (p.lab ? '\nJOIN sample_labs USING (person)' : '') +
    '\nWHERE ' +
    filters.join('\n  AND ') +
    '\nLIMIT 1'
  )
}

// Count people whose membership changes. For nested groups this is
// exactly the difference of the two counts. Repeating a group is safe.
export function tooClose(a: Set<number>, b: Set<number>) {
  if (Math.abs(a.size - b.size) >= 10) return false
  let difference = 0
  for (const id of a) if (!b.has(id) && ++difference >= 10) return false
  for (const id of b) if (!a.has(id) && ++difference >= 10) return false
  return difference > 0
}

export function createSample() {
  const rows = generate()
  const db = new DatabaseSync(':memory:')
  db.exec(`CREATE TABLE sample_people(person INTEGER PRIMARY KEY, diabetes, metformin, insulin, age_at_start);
    CREATE TABLE sample_labs(person, day_from_start, hba1c, unit);
    BEGIN`)
  const add = db.prepare('INSERT INTO sample_people VALUES (?,?,?,?,?)')
  const lab = db.prepare('INSERT INTO sample_labs VALUES (?,?,?,?)')
  let held = 0
  for (const r of rows) {
    add.run(r.id, +r.diabetes, +r.metformin, +r.insulin, r.age)
    for (const l of r.labs) {
      lab.run(r.id, l.day, l.value, l.unit)
      if (l.unit !== '%') held++
    }
  }
  db.exec('COMMIT; PRAGMA query_only = ON')
  const released: Set<number>[] = []
  function ask(p: Plan, changeRecount = false): Answer {
    if (!validPlan(p)) throw new Error('Invalid sample plan')
    const query = sql(p)
    const count = Number(db.prepare(query).get()!.total)
    // Independent pass over the original histories, outside the database.
    const members = new Set<number>()
    for (const r of rows) {
      if (p.diabetes && !r.diabetes) continue
      if (p.drug !== 'either' && !r[p.drug]) continue
      if (r.age < p.age) continue
      if (
        p.lab &&
        !r.labs.some((l) => {
          if (l.unit !== '%') return false
          if (p.timing === 'later' && l.day <= 0) return false
          if (p.timing === 'same' && l.day < 0) return false
          return p.inclusive ? l.value >= p.threshold : l.value > p.threshold
        })
      )
        continue
      members.add(r.id)
    }
    const recount = members.size + Number(changeRecount)
    if (recount !== count) return { kind: 'mismatch' }
    if (count < 10) return { kind: 'withheld' }
    const answer = { kind: 'released', count, recount, held, query } as const
    for (const prior of released) {
      if (prior.size === count && [...members].every((id) => prior.has(id)))
        return answer
      if (tooClose(prior, members)) return { kind: 'withheld' }
    }
    released.push(members)
    return answer
  }
  // These answers are public even on a direct visit to the researcher view.
  const published = examples.slice(0, 3).map((q) => ask(interpret(q)!))
  return { ask, published, close: () => db.close() }
}

// The packaged home page has a finite set of questions. Check them together
// so opening a new tab or changing the order cannot bypass the comparison.
export function landingAnswers() {
  const sample = createSample()
  try {
    const slider: Record<number, Answer> = {}
    function check(tenths: number) {
      slider[tenths] = sample.ask({ ...standard, threshold: tenths / 10 })
    }
    check(65)
    for (let i = 50; i <= 90; i++) check(i)
    return { slider, changed: sample.ask(standard, true) }
  } finally {
    sample.close()
  }
}
