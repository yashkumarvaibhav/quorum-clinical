export const demoMode = typeof document !== 'undefined' && document.documentElement.hasAttribute('data-demo')
export const invented = typeof document !== 'undefined' && document.documentElement.hasAttribute('data-invented')
export const source = invented
  ? 'Demo with 4,000 invented patients, modelled on the supplied files. The example count differs from the one in those files.'
  : 'Using the sample records in your files'
