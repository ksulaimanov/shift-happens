import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { Booking, ScheduleItem } from '../../api/types'
import { Alert, Badge, Button, Card } from '../../components'
import { fmtDate } from './Home'

const CANCELLED = 'отменён'
const key = (sessionId: number, date: string) => `${sessionId}|${date}`
const weekday = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('ru-RU', { weekday: 'long' })

export default function Sport() {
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

  useEffect(() => { load().catch((e) => setError(errorText(e))) }, [load])

  // Действие + обновление расписания и записей; ошибки API (нет мест, дубль) приходят по-русски.
  const act = async (k: string, run: () => Promise<unknown>) => {
    setBusy(k); setError('')
    try { await run() } catch (e) { setError(errorText(e)) }
    try { await load() } catch (e) { setError(errorText(e)) }
    setBusy(null)
  }
  const book = (it: ScheduleItem) => act(key(it.session_id, it.date), () => api('/api/sport/bookings', { json: { session_id: it.session_id, date: it.date } }))
  const cancel = (b: Booking) => act(key(b.session_id, b.date), () => api(`/api/sport/bookings/${b.id}`, { method: 'DELETE' }))

  if (!schedule) return error ? <Alert>{error}</Alert> : <p className="ui-muted">Загрузка…</p>

  const mine = new Map(bookings.map((b) => [key(b.session_id, b.date), b]))
  const days = [...new Set(schedule.map((i) => i.date))]

  return (
    <div className="ui-stack">
      <h2 className="ui-page-title">Спорт</h2>
      {error && <Alert>{error}</Alert>}

      <Card title="Мои записи">
        {bookings.length === 0 ? <p className="ui-muted">Активных записей нет. Выберите занятие в расписании ниже.</p> : (
          <div className="ui-stack">
            {bookings.map((b) => (
              <div key={b.id} className="w-item">
                <div className="w-item__head">
                  <div>
                    <div className="w-item__name">{b.facility_name}</div>
                    <div className="ui-muted">{fmtDate(b.date)}, {weekday(b.date)}</div>
                  </div>
                  <span className="w-item__time">{b.start_time}</span>
                </div>
                <div className="w-item__meta"><Badge tone="norma">{b.status}</Badge></div>
                <Button variant="outline" block disabled={busy !== null} onClick={() => cancel(b)}>Отменить</Button>
              </div>
            ))}
          </div>
        )}
      </Card>

      <h3 className="ui-card__title" style={{ margin: 0 }}>Расписание на 7 дней</h3>
      {days.length === 0 && <p className="ui-muted">В расписании на ближайшую неделю занятий нет.</p>}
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
                    <Badge tone={it.session_type === 'Секция' ? 'pending' : 'neutral'}>{it.session_type}</Badge>
                    <Badge tone={it.free > 0 ? 'norma' : 'avariya'}>Свободно {Math.max(it.free, 0)} из {it.capacity}</Badge>
                  </div>
                  {my
                    ? <Button variant="outline" block disabled={busy !== null} onClick={() => cancel(my)}>{busy === k ? 'Отмена…' : 'Отменить'}</Button>
                    : <Button block disabled={it.free <= 0 || busy !== null} onClick={() => book(it)}>{busy === k ? 'Запись…' : it.free <= 0 ? 'Мест нет' : 'Записаться'}</Button>}
                </div>
              </Card>
            )
          })}
        </section>
      ))}
    </div>
  )
}
