export const demoMode = typeof document !== 'undefined' && document.documentElement.hasAttribute('data-demo')
export const invented = typeof document !== 'undefined' && document.documentElement.hasAttribute('data-invented')
export const source = invented
  ? 'Invented patients modelled on the supplied files. Load your folder to see its own count.'
  : 'Sample records loaded by the site operator'
