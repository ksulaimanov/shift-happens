import { useEffect, useState, type ReactNode } from 'react'
import logo from '../assets/logo.svg'
import { useAuth } from '../auth'
import { Button } from './ui'

export type NavItem = { key: string; label: string; icon?: ReactNode }

/** Вкладка роли хранится в location.hash, чтобы переживать обновление страницы. */
export function useTab(items: NavItem[]): [string, (key: string) => void] {
  const read = () => {
    const h = window.location.hash.slice(1)
    return items.some((i) => i.key === h) ? h : items[0].key
  }
  const [tab, setTab] = useState(read)
  useEffect(() => {
    const on = () => setTab(read())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  })
  return [tab, (key) => { window.location.hash = key }]
}

/** Каркас страницы роли: шапка с вкладками на десктопе, нижняя навигация на телефоне. */
export function AppShell({ nav, active, onChange, mobile, headerExtra, children }: {
  nav: NavItem[]
  active: string
  onChange: (key: string) => void
  mobile?: boolean
  headerExtra?: ReactNode // слот в шапке перед именем: колокольчик уведомлений и т. п.
  children: ReactNode
}) {
  const { user, logout } = useAuth()
  return (
    <div className={`shell${mobile ? ' shell--mobile' : ''}`}>
      <header className="shell__header">
        <img className="shell__logo" src={logo} alt="Альянс Алтын" />
        <nav className="shell__nav" aria-label="Разделы">
          {nav.map((n) => (
            <button key={n.key} className="shell__tab" aria-current={n.key === active ? 'page' : undefined} onClick={() => onChange(n.key)}>
              {n.label}
            </button>
          ))}
        </nav>
        <div className="shell__user">
          {headerExtra}
          <span className="shell__who">{user?.fio}<small>{user?.camp ?? 'Оба лагеря'}</small></span>
          <Button variant="outline" size="small" onClick={logout}>Выйти</Button>
        </div>
      </header>
      <main className="shell__main">{children}</main>
      <nav className="bottom-nav" aria-label="Разделы">
        {nav.map((n) => (
          <button key={n.key} aria-current={n.key === active ? 'page' : undefined} onClick={() => onChange(n.key)}>{n.icon}<span>{n.label}</span></button>
        ))}
      </nav>
    </div>
  )
}
