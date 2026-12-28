// Remember an early role choice while the application module is downloading.
const shell = document.getElementById('root')
if (location.hash && !['#privacy','#faq','#how'].includes(location.hash)) shell.replaceChildren()
shell.addEventListener('click', event => {
  if (shell.dataset.ready) return
  const button = event.target.closest('button[data-role]')
  if (button && !shell.dataset.role) {
    shell.dataset.role = button.dataset.role
    button.textContent = 'Opening…'
  }
})
