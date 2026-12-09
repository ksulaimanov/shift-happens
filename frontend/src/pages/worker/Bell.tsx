import { useCallback, useEffect, useRef, useState } from 'react'
import { errorText } from '../../api/client'
import { listNotifications, markRead } from '../../api/requests'
import type { AppNotification } from '../../api/types'
import { useT } from '../../i18n'
import { Alert, Button, EmptyState } from '../../components'
import { fmtDateTime } from './format'
import { Icon } from './icons'

const POLL_MS = 30_000
const REQUEST_CODES = ['request_in_progress', 'request_done', 'request_rejected']

/** Колокольчик с панелью уведомлений. Опрос раз в 30 с, только пока вкладка браузера видима. */
export default function Bell({ onOpenRequest, onPoll }: { onOpenRequest: () => void; onPoll: () => void }) {
  const { t } = useT()
  const [items, setItems] = useState<AppNotification[]>([])
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const btnRef = useRef<HTMLButtonElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)

  const load = useCallback(() => {
    listNotifications().then((l) => { setItems(l); setError(''); onPoll() }).catch((e) => setError(errorText(e)))
  }, [onPoll])

  useEffect(() => {
    load()
    const tick = () => { if (document.visibilityState === 'visible') load() }
    const id = setInterval(tick, POLL_MS)
    document.addEventListener('visibilitychange', tick)
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', tick) }
  }, [load])

  const close = useCallback(() => { setOpen(false); btnRef.current?.focus() }, [])
  useEffect(() => {
    if (!open) return
    panelRef.current?.focus()
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    const onDown = (e: PointerEvent) => {
      const n = e.target as Node
      if (!panelRef.current?.contains(n) && !btnRef.current?.contains(n)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    return () => { document.removeEventListener('keydown', onKey); document.removeEventListener('pointerdown', onDown) }
  }, [open, close])

  const unread = items.filter((n) => !n.read).length
  const text = (n: AppNotification) => (REQUEST_CODES.includes(n.code) ? t(`notification.${n.code}`, { id: n.text }) : n.text)

  const read = (id: number | 'all') => {
    setItems((l) => l.map((n) => (id === 'all' || n.id === id ? { ...n, read: true } : n)))
    markRead(id).then(load).catch((e) => { setError(errorText(e)); load() })
  }
  const openItem = (n: AppNotification) => {
    if (!n.read) read(n.id)
    if (n.request_id !== null) { setOpen(false); onOpenRequest() }
  }

  return (
    <div className="w-bell">
      <button ref={btnRef} type="button" className="w-bell__btn" aria-expanded={open} aria-haspopup="dialog" aria-label={`${t('worker.bell.title')}. ${t('worker.bell.unread', { n: unread })}`} onClick={() => setOpen((o) => !o)}>
        <Icon name="bell" />
        {unread > 0 && <span className="w-bell__count" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>}
      </button>
      <span className="w-sr" role="status" aria-live="polite">{t('worker.bell.unread', { n: unread })}</span>
      {open && (
        <div ref={panelRef} className="w-panel" role="dialog" aria-label={t('worker.bell.title')} tabIndex={-1}>
          <div className="w-panel__head">
            <h2>{t('worker.bell.title')}</h2>
            <Button size="small" variant="outline" disabled={unread === 0} onClick={() => read('all')}>{t('worker.bell.readAll')}</Button>
          </div>
          {error && <Alert>{error}</Alert>}
          {items.length === 0 ? <EmptyState title={t('worker.bell.none')}>{t('worker.bell.noneText')}</EmptyState> : (
            <ul className="w-panel__list">
              {items.map((n) => (
                <li key={n.id} className={`w-note${n.read ? '' : ' is-new'}`}>
                  <button type="button" className="w-note__main" onClick={() => openItem(n)}>
                    <span className="w-note__text">{!n.read && <span className="w-note__dot" aria-hidden="true" />}{text(n)}</span>
                    <span className="ui-muted">{!n.read && `${t('worker.bell.new')} · `}{fmtDateTime(n.created_at)}</span>
                  </button>
                  {!n.read && <button type="button" className="w-note__read" onClick={() => read(n.id)}>{t('worker.bell.read')}</button>}
                </li>
              ))}
            </ul>
          )}
          <Button variant="outline" block onClick={close}>{t('worker.bell.close')}</Button>
        </div>
      )}
    </div>
  )
}
