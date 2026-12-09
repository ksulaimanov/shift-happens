import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { Booking, ScheduleItem } from '../../api/types'
import { useT } from '../../i18n'
import { Alert, Badge, Button, Card, EmptyState, Loading, SectionTitle } from '../../components'
import { fmtDate, weekday } from './format'

const CANCELLED = 'отменён'
const key = (sessionId: number, date: string) => `${sessionId}|${date}`

export default function Sport({ refreshKey = 0 }: { refreshKey?: number }) {
  const { t } = useT()
  const [schedule, setSchedule] = useState<ScheduleItem[] | null>(null)
  const [bookings, setBookings] = useState<Booking[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<string | null>(null)

  const load = useCallback(async () => {
    const [s, b] = await Promise.all([
      api<{ schedule: ScheduleItem[] }>('/api/sport/schedule'),
      api<Booking[]>('/api/me/bookings'),
    ])
    setSchedule(s.schedule)
    setBookings(b.filter((x) => x.status !== CANCELLED))
  }, [])

  const reload = useCallback(() => { load().then(() => setError('')).catch((e) => setError(errorText(e))) }, [load])
  useEffect(reload, [reload])
  // Живое событие (запись/отмена, отметка посещения) или опрос: расписание и мои записи без ручного обновления
  useEffect(() => { if (refreshKey) void reload() }, [refreshKey, reload])

  // Действие + обновление расписания и записей; ошибки API (нет мест, дубль) приходят с сервера.
  const act = async (k: string, run: () => Promise<unknown>) => {
    setBusy(k); setError('')
    try { await run() } catch (e) { setError(errorText(e)) }
    try { await load() } catch (e) { setError(errorText(e)) }
    setBusy(null)
  }
  const book = (it: ScheduleItem) => act(key(it.session_id, it.date), () => api('/api/sport/bookings', { json: { session_id: it.session_id, date: it.date } }))
  const cancel = (b: Booking) => act(key(b.session_id, b.date), () => api(`/api/sport/bookings/${b.id}`, { method: 'DELETE' }))

  // Значения справочника приходят по-русски; для известных есть перевод, остальные показываем как есть.
  const dict = (prefix: string, v: string) => (t(`${prefix}.${v}`) === `${prefix}.${v}` ? v : t(`${prefix}.${v}`))

  if (!schedule) {
    return error
      ? <div className="ui-stack"><Alert>{error}</Alert><Button variant="outline" block onClick={reload}>{t('worker.retry')}</Button></div>
      : <Loading>{t('worker.loading')}</Loading>
  }

  const mine = new Map(bookings.map((b) => [key(b.session_id, b.date), b]))
  const days = [...new Set(schedule.map((i) => i.date))]

  return (
    <div className="ui-stack">
      <SectionTitle>{t('worker.sport.mine')}</SectionTitle>
      {error && <Alert>{error}</Alert>}
      {bookings.length === 0 ? <EmptyState title={t('worker.sport.noBookings')} /> : bookings.map((b) => (
        <Card key={b.id}>
          <div className="w-item">
            <div className="w-item__head">
              <div>
                <div className="w-item__name">{b.facility_name}</div>
                <div className="ui-muted">{fmtDate(b.date)}, {weekday(b.date)}</div>
              </div>
              <span className="w-item__time">{b.start_time}</span>
            </div>
            <div className="w-item__meta"><Badge tone="norma">{dict('worker.sport.status', b.status)}</Badge></div>
            <Button variant="outline" block disabled={busy !== null} onClick={() => cancel(b)}>{busy === key(b.session_id, b.date) ? t('worker.sport.cancelling') : t('worker.sport.cancel')}</Button>
          </div>
        </Card>
      ))}

      <SectionTitle>{t('worker.sport.schedule')}</SectionTitle>
      {days.length === 0 && <EmptyState title={t('worker.sport.noSchedule')} />}
      {days.map((d) => (
        <section key={d} className="ui-stack">
          <h4 className="w-day">{weekday(d)}<small>{fmtDate(d)}</small></h4>
          {schedule.filter((i) => i.date === d).map((it) => {
            const k = key(it.session_id, it.date)
            const my = mine.get(k)
            return (
              <Card key={k}>
                <div className="w-item">
                  <div className="w-item__head">
                    <span className="w-item__name">{it.facility_name}</span>
                    <span className="w-item__time">{it.start_time}–{it.end_time}</span>
                  </div>
                  <div className="w-item__meta">
                    <Badge tone={it.session_type === 'Секция' ? 'pending' : 'neutral'}>{dict('worker.sport.type', it.session_type)}</Badge>
                    <Badge tone={it.free > 0 ? 'norma' : 'avariya'}>{t('worker.sport.free', { free: Math.max(it.free, 0), cap: it.capacity })}</Badge>
                  </div>
                  {my
                    ? <Button variant="outline" block disabled={busy !== null} onClick={() => cancel(my)}>{busy === k ? t('worker.sport.cancelling') : t('worker.sport.cancel')}</Button>
                    : <Button block disabled={it.free <= 0 || busy !== null} onClick={() => book(it)}>{busy === k ? t('worker.sport.booking') : it.free <= 0 ? t('worker.sport.full') : t('worker.sport.book')}</Button>}
                </div>
              </Card>
            )
          })}
        </section>
      ))}
    </div>
  )
}
