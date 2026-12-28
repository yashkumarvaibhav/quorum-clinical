import { localTime } from './localTime'
import type { Plan } from './demo'

export class RateLimit extends Error {}

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(35000),
  })
  if (res.status === 401 && path != '/login') {
    if (path != '/session') window.dispatchEvent(new Event('expired'))
    throw new Error('Sign in again.')
  }
  if (res.status === 409 && path.startsWith('/questions?draft='))
    throw new Error(
      'This plan is no longer available. Check Earlier questions before trying again.',
    )
  if (res.status === 429) {
    const note = await res.json().catch(() => ({}))
    if (note.limit && note.reason && Number.isFinite(Date.parse(note.retry_at))) {
      throw new RateLimit(note.reason + ' Try again after ' + localTime(note.retry_at) + '.')
    }
    if (note.limit && typeof note.detail === 'string') throw new RateLimit(note.detail)
    throw new Error('Sign-in failed. Further attempts are slowed. Check your password and try again.')
  }
  if (!res.ok)
    throw new Error(
      res.status === 409
          ? path.startsWith('/admin/')
            ? 'Account unavailable. Refresh the directory and try again.'
            : 'The report or decision has changed. Reload the evidence before deciding.'
          : res.status === 422 && path.startsWith('/admin/')
            ? 'Check the address and role.'
            : path === '/login'
              ? 'Sign-in failed. Check your email and password.'
              : path === '/accept'
                ? 'Check your invitation and password. Codes expire after 24 hours.'
                : res.status === 422
                  ? 'Check units and timing. For a range use one filter with a lower value below the upper value.'
                  : 'Service unavailable. Please try again.',
    )
  return res.json()
}

export type Kind = 'drug' | 'product' | 'lab' | 'diagnosis'
export type Concept = {
  name: string
  kind: Kind
  term: string
  unit?: string
  ingredients?: string[]
}
export type Rule = Partial<Record<Kind, string>> & {
  op?: string
  value?: string
  unit?: string
  when?: string
  within_days?: number
  latest?: boolean
  first?: boolean
  distinct_days?: boolean
  upper_op?: string
  upper_value?: string
  exclude?: boolean
  min_count?: number
}
export type Query = {
  anchor?: Rule
  all?: Rule[]
  any?: Rule[]
  sex?: string
  min_age?: number
  max_age?: number
}
export type Decision = {
  plan: Query
  who?: string
  previous?: { plan: Query; time: string }
  group?: string
  time: string
  status: string
  count?: number
}
export type Answer =
  | { status: 'refused' }
  | {
      status: 'released'
      count: number
      recount: number
      verified: true
      held_tests: string[]
      limitations: string[]
    }
export const kinds: Kind[] = ['diagnosis', 'drug', 'product', 'lab']
const names = new Map([
  ['diagnosis:44054006', 'Type 2 diabetes'],
  ['lab:4548-4', 'HbA1c'],
])
export const units = new Map([['4548-4', '%']])

export function fromExample(plan: Plan): Query {
  const query: Query = {}
  if (plan.drug !== 'either') {
    query.anchor = { drug: plan.drug }
    if (plan.age) query.min_age = plan.age
  }
  const all: Rule[] = []
  if (plan.diabetes) all.push({ diagnosis: '44054006' })
  if (plan.lab) {
    const lab: Rule = {
      lab: '4548-4',
      op: plan.inclusive ? '>=' : '>',
      value: String(plan.threshold),
      unit: '%',
    }
    if (query.anchor && plan.timing !== 'any')
      lab.when = plan.timing === 'later' ? 'after' : 'on_or_after'
    all.push(lab)
  }
  if (all.length) query.all = all
  return query
}
export const comparisons: Record<string, string> = {
  '>': 'above',
  '>=': 'at or above',
  '=': 'equal to',
  '<=': 'at or below',
  '<': 'below',
}
export const timing: Record<string, string> = {
  any: 'Any time',
  after: 'On a later calendar day',
  on_or_after: 'On the same day or later',
  same: 'On the same day',
  before: 'On an earlier calendar day',
  on_or_before: 'On or before that day',
}
export const sexes: Record<string, string> = {
  F: 'Female',
  M: 'Male',
  O: 'Other',
  U: 'Unknown',
}
const unitLabels: Record<string, string> = {
  'mm[Hg]': 'mmHg',
  Cel: '°C',
  a: 'years',
  '/min': 'per minute',
  'kg/m2': 'kg/m²',
  'mL/min/{1.73_m2}': 'mL/min per 1.73 m²',
  'm[IU]/L': 'mIU/L',
  '10*3/uL': 'thousand/µL',
  '10*6/uL': 'million/µL',
  '{#}': 'count',
  '{count}': 'count',
  '{nominal}': '',
  '{score}': 'score',
  '{T-score}': 'T-score',
}
export function displayUnit(unit = '') {
  return unitLabels[unit] ?? unit
}
export function remember(c: Concept) {
  names.set(
    c.kind + ':' + c.term,
    c.kind === 'lab' && c.term === '4548-4' ? 'HbA1c' : c.name,
  )
  if (c.kind === 'lab' && c.unit) units.set(c.term, c.unit)
}
export function label(rule: Rule) {
  const kind = kinds.find((k) => rule[k])!
  const code = rule[kind]!
  if (code === 'unlisted') return 'Unlisted ' + kind
  const name = names.get(kind + ':' + code) || code
  return kind === 'product' ? name + ' (single product ' + code + ')' : name
}
export function title(r: Rule, first = false) {
  if (r.diagnosis) return first ? 'First diagnosis' : 'Diagnosis'
  if (r.lab)
    return r.latest
      ? r.op ? 'Latest usable day' : 'Latest test'
      : r.first ? 'First usable day'
      : first
        ? r.op
          ? 'First matching test'
          : 'First test'
        : 'Lab result'
  return first ? 'First prescription' : 'Prescription'
}
export function ageTitle(r: Rule) {
  return r.diagnosis
    ? 'Age at diagnosis'
    : r.lab
      ? r.latest
        ? 'Age at latest test'
        : 'Age at first matching test'
      : 'Age at first use'
}
function describe(r: Rule, first = false) {
  const value = r.op
    ? comparisons[r.op] +
      ' ' +
      r.value +
      (r.upper_op ? (r.unit === '%' ? '' : ' ') + displayUnit(r.unit) +
        ' and ' + comparisons[r.upper_op] + ' ' + r.upper_value : '') +
      (r.unit === '%' ? '' : ' ') +
      displayUnit(r.unit) + (r.upper_op ? ' on one reading' : '')
    : ''
  const when = first ? '' : timing[r.when || 'any'].toLowerCase()
  return [
    (r.exclude ? 'No recorded ' + title(r).toLowerCase() : title(r, first)) +
      ': ' +
      label(r) +
      (value ? ' ' + value : ''),
    r.min_count && r.min_count > 1
      ? 'at least ' + r.min_count + (r.distinct_days ? ' distinct days' : ' records')
      : '',
    when,
    r.within_days
      ? 'within ' + r.within_days + (r.within_days === 1 ? ' day' : ' days')
      : '',
  ]
    .filter(Boolean)
    .join(', ')
}
export function criteria(plan: Query): string[] {
  const min = plan.min_age,
    max = plan.max_age
  const age =
    min != null && max != null
      ? min + ' to ' + max
      : min != null
        ? min + ' or older'
        : max != null
          ? max + ' or younger'
          : ''
  return [
    plan.anchor ? describe(plan.anchor, true) : '',
    plan.anchor && age ? ageTitle(plan.anchor) + ': ' + age : '',
    plan.sex ? 'Sex: ' + sexes[plan.sex] : '',
    ...(plan.all || []).map((r) => describe(r)),
    plan.any?.length ? plan.any.map((r) => describe(r)).join(' or ') : '',
  ].filter(Boolean)
}
export function summary(plan: Query) {
  return criteria(plan).join(' · ')
}
