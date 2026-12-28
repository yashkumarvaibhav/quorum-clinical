export const demoMode = typeof document !== 'undefined' && document.documentElement.hasAttribute('data-demo')
export const invented = typeof document !== 'undefined' && document.documentElement.hasAttribute('data-invented')
export const source = invented
  ? '4,000 invented patients · The supplied files give their own count'
  : 'Loaded synthetic records'
