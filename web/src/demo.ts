// Shared vocabulary and plans for the synthetic demo.
export const refusal = 'Count withheld'
export const why = 'Subtracting two counts could reveal someone’s lab result.'
export const ambiguous = 'How many have a high HbA1c?'
export function needsLimit(question: string) {
  return /^how many (?:patients |people )?have (?:a )?high (?:hb)?a1c\??$/i.test(
    question.trim().replace(/\s+/g, ' '),
  )
}
export const population = 6400
export type Plan = {
  diabetes: boolean
  drug: 'metformin' | 'insulin' | 'either'
  age: number
  lab: boolean
  threshold: number
  inclusive: boolean
  timing: 'later' | 'same' | 'any'
}
export const standard: Plan = {
  diabetes: true,
  drug: 'metformin',
  age: 18,
  lab: true,
  threshold: 5.7,
  inclusive: false,
  timing: 'later',
}
export const examples = [
  'How many adults with type 2 diabetes had HbA1c above 5.7% after starting metformin?',
  'How many adults started insulin?',
  'How many adults had HbA1c above 9% after starting metformin?',
  'How many patients have type 2 diabetes?',
]
export function interpret(question: string): Plan | null {
  const text = question
    .trim()
    .toLowerCase()
    .replace(/[?,.]+$/, '')
    .replaceAll('≥', '>=')
  // Offline examples support only a first prescription as the anchor.
  // Never discard an ordering word to manufacture an occurrence query.
  if (/\bfirst\b(?! (?:metformin|insulin)\b)/.test(text)) return null
  const diabetes = /\b(?:type (?:2|ii) )?diabetes\b/.test(text)
  const drug = /\bmetformin\b/.test(text)
    ? 'metformin'
    : /\binsulin\b/.test(text)
      ? 'insulin'
      : 'either'
  const lab = text.match(
    /\b(?:hb)?a1c (?:test |result )?(above|over|greater than|at least|>=|>) ?(\d{1,2}(?:\.\d)?) ?%?/,
  )
  const age = text
    .replace(lab?.[0] ?? '', '')
    .match(
      /(?:aged? |ages |at least |over )(\d{1,3})(?: years?(?: old)?)?(?: or (?:older|over)|\+)?(?![\d.%])/,
    )
  // Refuse to reinterpret unknown terms, units or exclusions as broader filters.
  const rest = text
    .replace(lab?.[0] ?? '', '')
    .replace(age?.[0] ?? '', '')
    .replace(
      /\b(?:how|many|count|number|of|people|patients?|who|have|has|had|with|were|when|they|started|starting|at least one|their|first|date|day|on or after|after|later|adults?|and|type (?:ii|2)|diabetes|metformin|insulin|taking|took|prescribed|are|there|was|a|the|an)\b|[,\s]/g,
      '',
    )
  if (
    rest ||
    (!diabetes && !lab && drug === 'either') ||
    (/insulin/.test(text) && drug === 'metformin') ||
    (/after|later/.test(text) && (!lab || drug === 'either')) ||
    (/after/.test(text) &&
      !/after (?:their |the |first |starting |taking )*(metformin|insulin)\b/.test(
        text,
      ))
  )
    return null
  const min = age
    ? Number(age[1]) + Number(age[0].startsWith('over '))
    : /\badults?\b/.test(text)
      ? 18
      : 0
  if (
    min > 110 ||
    (min > 0 && drug === 'either') ||
    (lab && (+lab[2] > 15 || +lab[2] < 1))
  )
    return null
  return {
    diabetes,
    drug,
    age: min,
    lab: !!lab,
    threshold: lab ? +lab[2] : standard.threshold,
    inclusive: !!lab && ['at least', '>='].includes(lab[1]),
    timing: text.includes('on or after')
      ? 'same'
      : /after|later/.test(text)
        ? 'later'
        : 'any',
  }
}

export type Answer =
  | {
      kind: 'released'
      count: number
      recount: number
      held: number
      query: string
    }
  | { kind: 'withheld'; comparison?: boolean }
  | { kind: 'mismatch' }

export function definition(p: Plan) {
  const items = []
  if (p.diabetes) items.push('Type 2 diabetes recorded at any time')
  if (p.drug !== 'either')
    items.push(
      `First ${p.drug} prescription · ${p.age ? 'age ' + p.age + ' or older' : 'any age'}`,
    )
  if (p.lab)
    items.push(
      `At least one HbA1c ${p.inclusive ? 'at or above' : 'above'} ${p.threshold}% ${p.timing === 'any' ? 'at any time' : p.timing === 'same' ? 'on or after the first prescription day' : 'on a later calendar day'}`,
    )
  return items
}

// Describe edited filters in history so two variants never share a misleading prompt.
export function describe(plan: Plan): string {
  const { age, diabetes, drug, lab, inclusive, threshold, timing } = plan
  const people =
    age === 18
      ? 'adults'
      : age
        ? 'patients aged ' + age + ' or older'
        : 'patients'
  const diagnosis = diabetes ? ' with type 2 diabetes' : ''
  const test = lab
    ? 'had HbA1c ' + (inclusive ? 'at least ' : 'above ') + threshold + '%'
    : ''
  const treatment =
    drug === 'either'
      ? ''
      : (lab && timing !== 'any'
          ? timing === 'later'
            ? 'after starting '
            : 'on or after starting '
          : 'started ') + drug
  const action = [test, treatment]
    .filter(Boolean)
    .join(timing === 'any' ? ' and ' : ' ')
  if (!action) return examples[3]
  return 'How many ' + people + diagnosis + ' ' + action + '?'
}

// Give a specific refusal for common individual lookups. Unsupported text
// still fails closed in interpret(), and question text never goes to the API.
export function asksAboutPerson(question: string) {
  const text = question.trim().replace(/\s+/g, ' ')
  if (
    /\b(?:named|patient name|full name|name of|mr\.? |mrs\.? |ms\.? |dr\.? )/i.test(
      text,
    )
  )
    return true
  if (/\p{L}['’]s\b/iu.test(text)) return true
  const subject = text.match(
    /^(?:does|did|has|is|was|can) ([\p{L}'’-]+) (?:[\p{L}'’-]+ )?(?:have|had|take|start|use|on|diagnosed|prescribed|taking|diabetic)\b/iu,
  )
  if (
    subject &&
    !/^(anyone|any|each|a|an|the|someone|everyone|who|every|one|this|that|metformin|insulin)$/i.test(
      subject[1],
    )
  )
    return true
  if (
    /\b(?:for|about|patient|of|called) (?!HbA1c|Type |Diabetes|Insulin|Metformin)\p{Lu}[\p{Ll}'’-]+(?: \p{Lu}[\p{Ll}'’-]+)?[?.!]*$/u.test(
      text,
    )
  )
    return true
  return /(?:^|\b(?:for|about|patient|of|called|does|did|has|is|was) )\p{Lu}[\p{Ll}'’-]+ \p{Lu}[\p{Ll}'’-]+\b/u.test(
    text.replace(/^(How Many|Count Patients|Type II)\b/, ''),
  )
}
