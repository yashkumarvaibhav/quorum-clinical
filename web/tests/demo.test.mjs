import assert from 'node:assert/strict'
import test from 'node:test'
import {
  needsLimit,
  standard,
  examples,
  interpret,
  definition,
} from '../src/demo.ts'

import {
  createSample,
  tooClose,
  validPlan,
  landingAnswers,
} from '../server/sample.ts'
const { ask: simulate, close } = createSample()
test.after(close)

test('the brief yields strict timing and a strict threshold', () => {
  const question =
    'How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?'
  assert.deepEqual(interpret(question), standard)
  assert.deepEqual(interpret(examples[0]), standard)
  const strict = simulate(standard)
  assert.ok(strict.count >= 10)
  for (const edit of [{ timing: 'same' }, { age: 0 }, { diabetes: false }]) {
    assert.ok(simulate({ ...standard, ...edit }).count > strict.count)
  }
  assert.match(definition(standard).join(' '), /later calendar day/)
})
test('the first published answer is protected across edits, equivalent plans and intervening releases', () => {
  const first = simulate(standard)
  assert.equal(first.count, 128)
  assert.equal(first.recount, first.count)
  assert.equal(first.held, 160)
  assert.match(first.query, /COUNT\(DISTINCT person\)/)
  assert.match(first.query, /day_from_start > 0/)
  assert.deepEqual(simulate(standard, true), { kind: 'mismatch' })
  for (const edit of [
    { threshold: 5.8 },
    { threshold: 5.9, inclusive: true },
    { threshold: 9 },
    { threshold: 15 },
  ])
    assert.deepEqual(simulate({ ...standard, ...edit }), { kind: 'withheld' })
  assert.deepEqual(simulate(interpret(examples[2])), { kind: 'withheld' })
  assert.equal(simulate({ ...standard, threshold: 8.8 }).count, 10)
  assert.deepEqual(simulate(standard), first)
})

test('membership matters, including reverse order and a change outside the published examples', () => {
  const set = (n, offset = 0) =>
    new Set(Array.from({ length: n }, (_, i) => i + offset))
  assert.equal(tooClose(set(15), set(24)), true)
  assert.equal(tooClose(set(24), set(15)), true)
  assert.equal(tooClose(set(15), set(25)), false)
  assert.equal(tooClose(set(15), set(15, 20)), false)
  assert.equal(tooClose(set(15), set(15)), false)
  for (const [a, b] of [
    [7, 7.1],
    [7.1, 7],
  ]) {
    const s = createSample()
    assert.equal(s.ask({ ...standard, threshold: a }).kind, 'released')
    assert.deepEqual(s.ask({ ...standard, threshold: b }), { kind: 'withheld' })
    s.close()
  }
})
test('validate plans before constructing a query', () => {
  for (const edit of [
    { drug: 'insulin OR 1' },
    { timing: 'today' },
    { threshold: '5.7' },
    { threshold: 5.72 },
    { age: -1 },
    { sql: 'SELECT 1' },
  ])
    assert.equal(validPlan({ ...standard, ...edit }), false)
  assert.equal(needsLimit('How many have a high HbA1c?'), true)
  assert.equal(needsLimit('How many have a high HbA1c after insulin?'), false)
})
test('support sample drug, diagnosis and lab questions', () => {
  assert.equal(interpret(examples[1]).drug, 'insulin')
  assert.equal(interpret(examples[3]).drug, 'either')
  assert.equal(interpret('HbA1c at least 6.0%').inclusive, true)
  assert.equal(interpret('Metformin and HbA1c > 7%').timing, 'any')
  assert.equal(
    interpret('How many patients over 45 started metformin?').age,
    46,
  )
})
test('unsupported terms, units, exclusions and ambiguous filters need review', () => {
  for (const q of [
    'Show names',
    'first HbA1c above 6 after first metformin',
    'first HbA1c above 6',
    'HbA1c between 6 and 6.5',
    'non-diabetes',
    'metformin or insulin',
    'insulin without diabetes',
    'HbA1c above 5 mg',
    'HbA1c above 5.7% after insulin and metformin',
    'metformin and asthma',
    '',
    'type 1 diabetes',
    'age 500 metformin',
  ])
    assert.equal(interpret(q), null, q)
})

test('edited plans retain their meaning in history', async () => {
  const { describe } = await import('../src/demo.ts')
  for (const timing of ['later', 'same', 'any']) {
    for (const age of [0, 18, 65]) {
      const plan = { ...standard, age, timing, inclusive: true, threshold: 7 }
      assert.deepEqual(interpret(describe(plan)), plan)
    }
  }
})

test('a lab comparison cannot create an age filter or invert the time anchor', () => {
  assert.equal(interpret('HbA1c over 7 after starting metformin').age, 0)
  assert.equal(
    interpret('How many started metformin after HbA1c above 7%?'),
    null,
  )
})

test('packaged slider uses one checked sample and hides every withheld count', () => {
  const { slider, changed } = landingAnswers()
  assert.equal(Object.keys(slider).length, 41)
  assert.deepEqual(changed, { kind: 'mismatch' })
  assert.deepEqual(slider[58], { kind: 'withheld' })
  assert.equal(slider[57].kind, 'released')
  assert.equal(slider[65].kind, 'released')
  for (const result of Object.values(slider)) {
    if (result.kind === 'released') {
      assert.equal(result.count, result.recount)
      assert.ok(result.count >= 10)
    } else assert.deepEqual(result, { kind: 'withheld' })
  }
})
