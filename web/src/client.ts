import type { Plan } from './demo'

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
  if (!res.ok)
    throw new Error(
      res.status === 429
        ? 'Too many attempts. Try again in 15 minutes.'
        : path === '/login'
          ? 'Sign-in failed. Check your email and password.'
          : path === '/accept'
            ? 'Check your invitation and password. Codes expire after 24 hours.'
            : res.status === 422
              ? 'Check the filters, values and timing in your plan.'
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
  time: string
  status: string
  count?: number
}
export type Answer = { status: string; count?: number; limitations?: string[] }
export const kinds: Kind[] = ['diagnosis', 'drug', 'product', 'lab']
export const names = new Map([
  ['44054006', 'Type 2 diabetes'],
  ['4548-4', 'HbA1c'],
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
export function label(rule: Rule) {
  const kind = kinds.find((k) => rule[k])!
  const code = rule[kind]!
  return names.get(code) || (kind === 'drug' ? code : kind + ' ' + code)
}
function describe(rule: Rule) {
  return [
    rule.exclude ? 'No recorded' : '',
    rule.latest ? 'latest' : '',
    label(rule),
    rule.op ? rule.op + ' ' + rule.value + rule.unit : '',
    rule.min_count ? 'at least ' + rule.min_count + ' times' : '',
    rule.when ? rule.when.replaceAll('_', ' ') + ' anchor' : '',
    rule.within_days ? 'within ' + rule.within_days + ' days' : '',
  ]
    .filter(Boolean)
    .join(' ')
}
export function summary(plan: Query) {
  return [
    plan.anchor
      ? (plan.anchor.latest ? 'Anchor on ' : 'Anchor on first ') +
        describe(plan.anchor)
      : '',
    plan.min_age != null ? 'age ≥ ' + plan.min_age : '',
    plan.max_age != null ? 'age ≤ ' + plan.max_age : '',
    plan.sex ? 'sex ' + plan.sex : '',
    plan.all?.map(describe).join(' and '),
    plan.any?.length ? 'Any of ' + plan.any.map(describe).join(' or ') : '',
  ]
    .filter(Boolean)
    .join(' · ')
}
