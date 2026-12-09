import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { InstructorSession, RosterItem, ScheduleItem } from '../../api/types'
import { Alert, Badge, Button, Card, EmptyState, ErrorState, Loading, SectionTitle, StatCard } from '../../components'
import { tdata, useT } from '../../i18n'
import { fmtDate } from '../../i18n/date'

// Запасная дата, если расписание недоступно: DEMO_TODAY бэкенда. Обычно «сегодня» = первый день /api/sport/schedule.
const DEMO_TODAY = '2026-12-10'

export default function Today({ bump }: { bump?: number }) {
  const { t } = useT()
  const [today, setToday] = useState<string | null>(null)
  const [sessions, setSessions] = useState<InstructorSession[] | null>(null)
  const [sel, setSel] = useState<InstructorSession | null>(null)
  const [roster, setRoster] = useState<RosterItem[] | null>(null)
  const [loadError, setLoadError] = useState('')
  const [rosterError, setRosterError] = useState('')
  const [markError, setMarkError] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const head = useRef<HTMLDivElement>(null)


  // На телефоне список записавшихся ниже списка занятий: прокручиваем к нему при выборе.
  useEffect(() => { if (sel) head.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }, [sel])

  const load = useCallback(async () => {
    setLoadError('')
    try {
      const d = await api<{ schedule: ScheduleItem[] }>('/api/sport/schedule').then((r) => r.schedule[0]?.date ?? DEMO_TODAY).catch(() => DEMO_TODAY)
      setToday(d)
      setSessions(await api<InstructorSession[]>(`/api/sport/sessions?date=${d}`))
    } catch (e) { setLoadError(errorText(e)) }
  }, [])
  useEffect(() => { void load() }, [load])

  const loadRoster = useCallback(async (s: InstructorSession, date: string) => {
    setRosterError('')
    try {
      setRoster(await api<RosterItem[]>(`/api/sport/sessions/${s.session_id}/roster?date=${date}`))
    } catch (e) { setRosterError(errorText(e)) }
  }, [])

  // Живое событие (запись/отметка посещения) или запасной опрос: обновляем список занятий и открытый ростер
  useEffect(() => { if (bump) void load() }, [bump, load])
  useEffect(() => { if (bump && sel && today) void loadRoster(sel, today) }, [bump, sel, today, loadRoster])

  const pick = (s: InstructorSession) => {
    setSel(s); setRoster(null); setMarkError('')
    if (today) void loadRoster(s, today)
  }

  const mark = async (s: InstructorSession, tabno: string, attended: boolean) => {
    setBusy(tabno); setMarkError('')
    try {
      await api(`/api/sport/sessions/${s.session_id}/attendance`, { json: { date: today, tabno, attended } })
      if (today) await loadRoster(s, today)
    } catch (e) { setMarkError(errorText(e)) }
    setBusy(null)
  }

  if (loadError) return <ErrorState title={t('instructor.loadError')} onRetry={load}>{loadError}</ErrorState>
  if (!sessions) return <Loading />

  const came = roster?.filter((r) => r.attended === true).length ?? 0
  const absent = roster?.filter((r) => r.attended === false).length ?? 0

  return (
    <div className="ui-stack">
      <div className="i-head">
        <SectionTitle>{t('instructor.today')}</SectionTitle>
        {today && <p className="i-date">{fmtDate(today)}</p>}
      </div>
      {sessions.length === 0 && <EmptyState title={t('instructor.noSessions.title')}>{t('instructor.noSessions.text')}</EmptyState>}
      <div className="i-list">
        {sessions.map((s) => (
          <button key={s.session_id} className="i-session" aria-pressed={sel?.session_id === s.session_id} onClick={() => pick(s)}>
            <span className="i-session__head">
              <span className="i-session__name">{s.facility_name}</span>
              <span className="i-session__time">{s.start_time}–{s.end_time}</span>
            </span>
            <span className="i-meta">
              <Badge tone={s.session_type === 'Секция' ? 'pending' : 'neutral'}>{tdata('instructor.type', s.session_type)}</Badge>
              <span className="ui-muted">{t('instructor.booked', { booked: s.booked, capacity: s.capacity })}</span>
            </span>
          </button>
        ))}
      </div>

      {sel && (
        <>
          <div ref={head} className="i-head i-anchor">
            <SectionTitle>{t('instructor.roster')}</SectionTitle>
            <p className="i-date">{t('instructor.rosterFor', { name: sel.facility_name, time: sel.start_time })}</p>
          </div>
          {markError && <Alert>{markError}</Alert>}
          {rosterError ? <ErrorState title={t('instructor.rosterError')} onRetry={() => today && loadRoster(sel, today)}>{rosterError}</ErrorState>
            : !roster ? <Loading /> : (
            <>
              <StatCard tone="yellow" label={t('instructor.attendance')} value={t('instructor.attendanceValue', { came, total: roster.length })}
                caption={t('instructor.attendanceCaption', { came, absent, unmarked: roster.length - came - absent })} />
              {roster.length === 0 && <EmptyState title={t('instructor.rosterEmpty.title')}>{t('instructor.rosterEmpty.text')}</EmptyState>}
              <div className="i-list">
                {roster.map((r) => (
                  <Card key={r.booking_id}>
                    <div className="i-person">
                      <div className="i-person__row">
                        <div>
                          <div className="i-person__fio">{r.fio}</div>
                          <div className="ui-muted">{t('instructor.tabno', { tabno: r.tabno })}</div>
                        </div>
                        {r.attended === true ? <Badge tone="norma">{t('instructor.came')}</Badge>
                          : r.attended === false ? <Badge tone="avariya">{t('instructor.absent')}</Badge>
                          : <Badge>{t('instructor.unmarked')}</Badge>}
                      </div>
                      <div className="i-actions">
                        <Button variant={r.attended === true ? 'primary' : 'outline'} disabled={busy !== null} onClick={() => mark(sel, r.tabno, true)}>{t('instructor.came')}</Button>
                        <Button variant={r.attended === false ? 'danger' : 'outline'} disabled={busy !== null} onClick={() => mark(sel, r.tabno, false)}>{t('instructor.absent')}</Button>
                      </div>
                    </div>
                  </Card>
                ))}
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}
