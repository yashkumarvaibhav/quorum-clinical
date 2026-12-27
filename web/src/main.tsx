import './style.css'
import Workspace from './Workspace'
import { createRoot } from 'react-dom/client'
import { useState, useEffect } from 'react'
import Landing from './Landing'
function App() {
  const [page, setPage] = useState(location.hash)
  useEffect(() => {
    function change() {
      setPage(location.hash)
    }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  useEffect(() => {
    const anchor = document.getElementById(page.slice(1))
    if (['', '#how', '#privacy', '#faq'].includes(page))
      document.title = 'Quorum — Private patient counts'
    if (anchor) anchor.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [page])
  return ['', '#', '#how', '#privacy', '#faq'].includes(page) ? (
    <Landing />
  ) : (
    <Workspace route={page.slice(1)} />
  )
}
createRoot(document.getElementById('root')!).render(<App />)
