import { useEffect, useState, type ReactNode } from 'react'
import logo from '../assets/logo.svg'
import { useAuth } from '../auth'
import type { LiveState } from '../hooks/useLiveEvents'
import { tdata, useT } from '../i18n'
import { LangSwitch } from './LangSwitch'
import { useScrollHint } from './scrollHint'
import { Button } from './ui'

const hm = (d: Date) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`

/** Индикатор живых обновлений: «В сети · обновлено 14:32» («Норма») либо «Нет связи · повторное подключение» («Авария»). На телефоне подпись после «·» скрывается, чтобы не ломать шапку. */
function LiveIndicator({ live }: { live: LiveState }) {
  const { t } = useT()
  if (live.status === 'offline') {
    return <span className="shell__live shell__live--offline">{t('live.offline')}<span className="shell__live__suffix"> · {t('live.offlineSuffix')}</span></span>
  }
  if (live.status === 'connecting' && !live.updatedAt) return <span className="shell__live shell__live--connecting">{t('live.connecting')}</span>
  return (
    <span className="shell__live shell__live--online">
      {t('live.online')}
      <span className="shell__live__suffix"> · {t('live.onlineSuffix', { time: live.updatedAt ? hm(live.updatedAt) : '—' })}</span>
    </span>
  )
}

export type NavItem = { key: string; label: string; short?: string; icon?: ReactNode } // short: короткая подпись для нижней навигации телефона

/** Вкладка роли хранится в location.hash, чтобы переживать обновление страницы. Хеш вида «requests/6»: вкладка и необязательный параметр (третий элемент). */
export function useTab(items: NavItem[]): [string, (key: string) => void, string | null] {
  const [raw, setRaw] = useState(() => window.location.hash.slice(1))
  useEffect(() => {
    const on = () => setRaw(window.location.hash.slice(1))
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const [key, arg] = raw.split('/')
  const tab = items.some((i) => i.key === key) ? key : items[0].key
  return [tab, (k) => { window.location.hash = k }, items.some((i) => i.key === key) ? arg ?? null : null]
}

/** Каркас страницы роли: шапка с вкладками на десктопе, нижняя навигация на телефоне. */
export function AppShell({ nav, active, onChange, mobile, headerExtra, live, children }: {
  nav: NavItem[]
  active: string
  onChange: (key: string) => void
  mobile?: boolean
  headerExtra?: ReactNode // слот в шапке перед именем: колокольчик уведомлений и т. п.
  live?: LiveState // статус живых обновлений (useLiveEvents): показывается перед headerExtra
  children: ReactNode
}) {
  const { user, logout } = useAuth()
  const { t } = useT()
  useScrollHint()
  const single = nav.length < 2 // один раздел: вкладки и нижняя навигация только дублируют заголовок
  return (
    <div className={`shell${mobile ? ' shell--mobile' : ''}${single ? ' shell--single' : ''}`}>
      <header className="shell__header">
        <img className="shell__logo" src={logo} alt={t('app.name')} />
        <nav className="shell__nav" aria-label={t('nav.sections')}>
          {!single && nav.map((n) => (
            <button key={n.key} className="shell__tab" aria-current={n.key === active ? 'page' : undefined} onClick={() => onChange(n.key)}>
              {n.label}
            </button>
          ))}
        </nav>
        <div className="shell__user">
          {live && <LiveIndicator live={live} />}
          {headerExtra}
          <span className="shell__who">{user?.fio}<small>{[tdata('role', user?.role ?? ''), user?.camp ? tdata('camp', user.camp) : t('shell.bothCamps')].join(' · ')}</small></span>
          <LangSwitch />
          <Button variant="outline" size="small" onClick={logout}>{t('shell.logout')}</Button>
        </div>
      </header>
      <main className="shell__main">{children}</main>
      {!single && (
        <nav className="bottom-nav" aria-label={t('nav.sections')}>
          {nav.map((n) => (
            <button key={n.key} aria-current={n.key === active ? 'page' : undefined} onClick={() => onChange(n.key)}>{n.icon}<span>{n.short ?? n.label}</span></button>
          ))}
        </nav>
      )}
    </div>
  )
}
