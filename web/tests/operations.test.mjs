import test from 'node:test'
import assert from 'node:assert/strict'
import { asksAboutPerson, examples, ambiguous } from '../src/demo.ts'
import {
  loads,
  outcomes,
  positions,
  protein,
  decisions,
  explanation,
  roleKeys,
  permissions,
} from '../src/operations/sample.ts'

test('every file reconciles and each rule locates only its own positions', () => {
  assert.ok(loads.length > 1)
  for (const load of loads) {
    assert.equal(load.files.length, 4)
    for (const file of load.files) {
      let total = 0
      for (const rule of file.rules) {
        assert.equal(rule.first, total + 1)
        assert.ok(rule.reason)
        total += rule.count
        assert.deepEqual(positions(rule, rule.count - 1, 10), [total])
        assert.deepEqual(positions(rule, rule.count, 10), [])
      }
      assert.equal(total, file.total)
      for (const outcome of outcomes) {
        assert.equal(
          file.counts[outcome],
          file.rules
            .filter((rule) => rule.outcome === outcome)
            .reduce((sum, rule) => sum + rule.count, 0),
        )
      }
    }
  }
  const flags = loads.flatMap((load) =>
    load.files.flatMap((file) =>
      file.rules.filter((rule) => rule.name === protein.version),
    ),
  )
  assert.equal(flags.length, 1)
  assert.equal(flags[0].count, protein.panels * 2)
  assert.equal(flags[0].outcome, 'Set aside')
})

test('audit records carry a reason and no result fields, even in comparison context', () => {
  const fields = ['time', 'question', 'who']
  for (const item of decisions) {
    const close = item.reason === 'close'
    assert.deepEqual(
      Object.keys(item).sort(),
      [
        ...fields,
        'reason',
        'outcome',
        ...(close ? ['difference', 'earlier'] : []),
      ].sort(),
    )
    assert.ok(explanation(item))
    if (close) {
      assert.deepEqual(Object.keys(item.earlier).sort(), fields.slice().sort())
      assert.ok(item.difference > 0 && item.difference < 10)
      assert.ok(item.earlier.time < item.time)
      assert.ok(
        decisions.some(
          (prev) =>
            prev.time === item.earlier.time && prev.outcome === 'Answered',
        ),
      )
    }
  }
})

test('each role describes its allowed work', () => {
  for (const key of roleKeys) assert.ok(permissions[key].length)
})

test('individual lookups are distinguished from group and unsupported questions', () => {
  for (const q of [
    'Does Mira Example have diabetes?',
    'did jane doe take insulin?',
    'What is Anya’s HbA1c?',
    'How many patients named Sam started insulin?',
    'Show results for Mira Example',
  ]) {
    assert.equal(asksAboutPerson(q), true, q)
  }
  for (const q of [
    ...examples,
    ambiguous,
    'How many people took aspirin?',
    'How many adults started insulin?',
  ]) {
    assert.equal(asksAboutPerson(q), false, q)
  }
})
