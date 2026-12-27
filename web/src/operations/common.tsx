import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { Search, X } from 'lucide-react'

export const number = (n: number) => n.toLocaleString('en-US')

export function Dialog({
  title,
  close,
  children,
}: {
  title: string
  close: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog ref={ref} aria-labelledby="dialog-title" onCancel={close}>
      <div className="op-line">
        <h2 id="dialog-title">{title}</h2>
        <button className="op-icon" onClick={close} aria-label="Close">
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  )
}

export function SearchBox({
  label,
  value,
  change,
}: {
  label: string
  value: string
  change: (value: string) => void
}) {
  return (
    <label className="op-search">
      <Search size={18} />
      <input
        type="search"
        aria-label={label}
        placeholder={label}
        value={value}
        onChange={(e) => change(e.target.value)}
      />
    </label>
  )
}

export function Badge({ children }: { children: string }) {
  return (
    <span className="op-badge" data-status={children}>
      {children}
    </span>
  )
}

export function NoMatches({ clear }: { clear: () => void }) {
  return (
    <div className="op-empty">
      <h2>No matches</h2>
      <p>Try another search or clear the filters.</p>
      <button className="op-link" onClick={clear}>
        Clear filters
      </button>
    </div>
  )
}
