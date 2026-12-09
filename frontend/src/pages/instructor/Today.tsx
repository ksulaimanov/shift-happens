import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { InstructorSession, RosterItem, ScheduleItem } from '../../api/types'
import { Alert, Badge, Button, Card, StatCard } from '../../components'

// Запасная дата, если расписание недоступно: DEMO_TODAY бэкенда. Обычно «сегодня» = первый день /api/sport/schedule.
const DEMO_TODAY = '2026-12-10'

const fmtDate = (iso: string) => {
  const t = new Date(`${iso}T00:00:00`).toLocaleDateString('ru-RU', { weekday: 'long', day: 'numeric', month: 'long' })
  return t[0].toUpperCase() + t.slice(1)
}

export default function Today() {
  const [today, setToday] = useState<string | null>(null)
  const [sessions, setSessions] = useState<InstructorSession[] | null>(null)
  const [sel, setSel] = useState<InstructorSession | null>(null)
  const [roster, setRoster] = useState<RosterItem[] | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const head = useRef<HTMLHeadingElement>(null)

  // На телефоне список записавшихся ниже списка занятий: прокручиваем к нему при выборе.
  useEffect(() => { if (sel) head.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }, [sel])

  useEffect(() => {
    (async () => {
      const d = await api<{ schedule: ScheduleItem[] }>('/api/sport/schedule').then((r) => r.schedule[0]?.date ?? DEMO_TODAY).catch(() => DEMO_TODAY)
      setToday(d)
      setSessions(await api<InstructorSession[]>(`/api/sport/sessions?date=${d}`))
    })().catch((e) => setError(errorText(e)))
  }, [])

  const loadRoster = useCallback(async (s: InstructorSession) => {
    setRoster(await api<RosterItem[]>(`/api/sport/sessions/${s.session_id}/roster?date=${today}`))
  }, [today])

  const pick = (s: InstructorSession) => {
    setSel(s); setRoster(null); setError('')
    loadRoster(s).catch((e) => setError(errorText(e)))
  }

  const mark = async (s: InstructorSession, tabno: string, attended: boolean) => {
    setBusy(tabno); setError('')
    try {
      await api(`/api/sport/sessions/${s.session_id}/attendance`, { json: { date: today, tabno, attended } })
      await loadRoster(s)
    } catch (e) { setError(errorText(e)) }
    setBusy(null)
  }

  if (!sessions) return error ? <Alert>{error}</Alert> : <p className="ui-muted">Загрузка…</p>

  const came = roster?.filter((r) => r.attended === true).length ?? 0
  const absent = roster?.filter((r) => r.attended === false).length ?? 0

  return (
    <div className="ui-stack">
      <div>
        <h2 className="ui-page-title">Занятия на сегодня</h2>
        {today && <p className="ui-muted" style={{ margin: 0 }}>{fmtDate(today)}</p>}
      </div>
      {error && <Alert>{error}</Alert>}
      {sessions.length === 0 && <Alert info>На сегодня занятий в вашем лагере нет.</Alert>}
      {sessions.map((s) => (
        <button key={s.session_id} className="i-session" aria-pressed={sel?.session_id === s.session_id} onClick={() => pick(s)}>
          <span className="i-session__head">
            <span className="i-session__name">{s.facility_name}</span>
            <span className="i-session__time">{s.start_time}–{s.end_time}</span>
          </span>
          <span className="i-meta">
            <Badge tone={s.session_type === 'Секция' ? 'pending' : 'neutral'}>{s.session_type}</Badge>
            <span className="ui-muted">Записано {s.booked} из {s.capacity}</span>
          </span>
        </button>
      ))}

      {sel && (
        <>
          <h3 ref={head} className="ui-card__title" style={{ margin: 0, scrollMarginTop: 80 }}>Записавшиеся: {sel.facility_name}, {sel.start_time}</h3>
          {!roster ? (error ? null : <p className="ui-muted">Загрузка…</p>) : (
            <>
              <StatCard tone="yellow" label="Посещаемость" value={`${came} из ${roster.length}`}
                caption={`Пришло ${came}, не пришло ${absent}, не отмечено ${roster.length - came - absent}`} />
              {roster.length === 0 && <Alert info>На это занятие никто не записан.</Alert>}
              {roster.map((r) => (
                <Card key={r.booking_id}>
                  <div className="i-person">
                    <div className="i-person__row">
                      <div>
                        <div className="i-person__fio">{r.fio}</div>
                        <div className="ui-muted">Таб. № {r.tabno}</div>
                      </div>
                      {r.attended === true ? <Badge tone="norma">Пришёл</Badge>
                        : r.attended === false ? <Badge tone="avariya">Не пришёл</Badge>
                        : <Badge>Не отмечен</Badge>}
                    </div>
                    <div className="i-actions">
                      <Button variant={r.attended === true ? 'primary' : 'outline'} disabled={busy !== null} onClick={() => mark(sel, r.tabno, true)}>Пришёл</Button>
                      <Button variant={r.attended === false ? 'danger' : 'outline'} disabled={busy !== null} onClick={() => mark(sel, r.tabno, false)}>Не пришёл</Button>
                    </div>
                  </div>
                </Card>
              ))}
            </>
          )}
        </>
      )}
    </div>
  )
}
