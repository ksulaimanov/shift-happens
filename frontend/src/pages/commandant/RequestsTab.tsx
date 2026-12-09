import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import './commandant.css'
import './requests.css'
import { errorText } from '../../api/client'
import { actOnRequest, listRequests } from '../../api/requests'
import type { MaintenanceRequest, Occupancy, RequestStatus, RoomRepairResult } from '../../api/types'
import { Alert, Badge, Button, EmptyState, Input, Loading, SectionTitle } from '../../components'
import { useT } from '../../i18n'
import { fmtDateTime } from './format'
import { Chevron } from './icons'
import { RepairRoom } from './RepairRoom'
import { Segmented } from './Segmented'
import { useLoad } from './useLoad'

type StatusFilter = 'all' | RequestStatus
type Form = { id: number; mode: 'take' | 'reject'; text: string }
const STATUSES: RequestStatus[] = ['new', 'in_progress', 'done', 'rejected']
const TONE = { new: 'pending', in_progress: 'neutral', done: 'norma', rejected: 'neutral' } as const
const isOpen = (r: MaintenanceRequest) => r.status === 'new' || r.status === 'in_progress'

export default function RequestsTab({ onCount, onRepaired, focusId, bump }: { onCount: (n: number) => void; onRepaired: (r: RoomRepairResult) => void; focusId?: number | null; bump?: number }) {
  const { t } = useT()
  // Комнаты на ремонте: из шахматных данных, чтобы пометить заявки, комнату которых уже вывели из работы
  const { data: occ } = useLoad<Occupancy>('/api/occupancy')
  const repairRooms = useMemo(() => new Set((occ?.rooms ?? []).filter((x) => x.status !== 'работает').map((x) => x.room_number)), [occ])
  const [list, setList] = useState<MaintenanceRequest[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [status, setStatus] = useState<StatusFilter>('all')
  const [urgentOnly, setUrgentOnly] = useState<'all' | 'urgent'>('all')
  const [expanded, setExpanded] = useState<number | null>(null)
  const [form, setForm] = useState<Form | null>(null)
  const [busy, setBusy] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const reload = useCallback(async () => {
    setLoading(true)
    try {
      const l = await listRequests()
      setList(l)
      setError(null)
      onCount(l.filter((r) => r.status === 'new').length)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setLoading(false)
    }
  }, [onCount])
  // Живое событие (новая/изменённая заявка, ремонт комнаты) или запасной опрос — подключается к bump
  useEffect(() => { void reload() }, [reload, bump])

  // Переход с шахматки по ссылке #requests/<id>: раскрыть заявку и показать её
  const focused = useRef<number | null>(null)
  useEffect(() => {
    if (!focusId || !list || focused.current === focusId) return
    focused.current = focusId
    if (!list.some((r) => r.id === focusId)) return
    setExpanded(focusId)
    requestAnimationFrame(() => document.getElementById(`req-row-${focusId}`)?.scrollIntoView({ block: 'start' }))
  }, [focusId, list])

  const count = (s: StatusFilter) => (list ?? []).filter((r) => s === 'all' || r.status === s).length
  const shown = useMemo(() => (list ?? [])
    .filter((r) => (status === 'all' || r.status === status) && (urgentOnly === 'all' || r.urgent))
    .sort((a, b) => Number(isOpen(b) && b.urgent) - Number(isOpen(a) && a.urgent) || b.created_at.localeCompare(a.created_at)), [list, status, urgentOnly])

  async function act(r: MaintenanceRequest, action: 'take' | 'done' | 'reject', body: { assignee?: string; comment?: string } = {}) {
    setBusy(r.id)
    setActionError(null)
    try {
      const upd = await actOnRequest(r.id, action, body)
      const next = (list ?? []).map((x) => (x.id === upd.id ? upd : x))
      setList(next)
      onCount(next.filter((x) => x.status === 'new').length)
      setForm(null)
      setNotice(t(`commandant.req.done.${action}`, { id: r.id }))
    } catch (e) {
      setActionError(errorText(e))
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="ui-stack">
      <SectionTitle>{t('commandant.req.title')}</SectionTitle>
      <div className="toolbar">
        <Segmented
          label={t('commandant.req.statusFilter')} value={status} onChange={setStatus}
          options={[{ value: 'all', label: `${t('commandant.req.filter.all')} ${count('all')}` }, ...STATUSES.map((s) => ({ value: s, label: `${t(`commandant.req.filter.${s}`)} ${count(s)}` }))]}
        />
        <Segmented
          label={t('commandant.req.urgencyFilter')} value={urgentOnly} onChange={setUrgentOnly}
          options={[{ value: 'all', label: t('commandant.req.urgency.all') }, { value: 'urgent', label: t('commandant.req.urgency.urgent') }]}
        />
        <Button variant="outline" size="small" onClick={() => void reload()} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>

      {error && <Alert>{error}</Alert>}
      {notice && <Alert info>{notice}</Alert>}
      {actionError && <Alert>{actionError}</Alert>}
      {loading && !list && <Loading>{t('commandant.loading')}</Loading>}
      {list && list.length === 0 && <EmptyState title={t('commandant.req.empty')}>{t('commandant.req.emptyHint')}</EmptyState>}
      {list && list.length > 0 && shown.length === 0 && <EmptyState title={t('commandant.req.emptyFilter')}>{t('commandant.req.emptyFilterHint')}</EmptyState>}

      <ul className="reqs">
        {shown.map((r) => {
          const open = expanded === r.id
          const f = form?.id === r.id ? form : null
          const working = busy === r.id
          return (
            <li key={r.id} id={`req-row-${r.id}`} className={`req${r.urgent && isOpen(r) ? ' req--urgent' : ''}`}>
              <button type="button" className="req__head" aria-expanded={open} aria-controls={`req-${r.id}`} onClick={() => { setExpanded(open ? null : r.id); setForm(null); setActionError(null) }}>
                <Chevron open={open} />
                <span className="req__main">
                  <span className="req__room">{r.room_number}</span>
                  <span className="req__cat">{t(`commandant.cat.${r.category}`)}</span>
                  <span className="req__desc">{r.description}</span>
                </span>
                <span className="req__badges">
                  {r.urgent && <Badge tone="avariya">{t('commandant.req.urgentBadge')}</Badge>}
                  {repairRooms.has(r.room_number) && <Badge tone="avariya">{t('commandant.req.repair.on')}</Badge>}
                  <Badge tone={TONE[r.status]}>{t(`commandant.req.status.${r.status}`)}</Badge>
                </span>
                <span className="req__date">{fmtDateTime(r.created_at)}</span>
              </button>

              {open && (
                <div className="req__body" id={`req-${r.id}`}>
                  <dl className="req__facts">
                    <div><dt>{t('commandant.req.number')}</dt><dd>{r.id}</dd></div>
                    <div><dt>{t('commandant.req.room')}</dt><dd>{t('commandant.corpus', { name: r.corpus })}, {r.room_number}</dd></div>
                    <div><dt>{t('commandant.req.author')}</dt><dd>{r.author.fio}, {t('commandant.chess.tabnoShort', { n: r.author.tabno })}</dd></div>
                    <div><dt>{t('commandant.req.category')}</dt><dd>{t(`commandant.cat.${r.category}`)}</dd></div>
                    <div><dt>{t('commandant.req.created')}</dt><dd>{fmtDateTime(r.created_at)}</dd></div>
                    {r.assignee && <div><dt>{t('commandant.req.assignee')}</dt><dd>{r.assignee}</dd></div>}
                    {r.comment && <div><dt>{t('commandant.req.comment')}</dt><dd>{r.comment}</dd></div>}
                  </dl>
                  <p className="req__text">{r.description}</p>

                  <h4 className="req__sub">{t('commandant.req.history')}</h4>
                  {r.history.length === 0 && <p className="ui-muted">{t('request.noHistory')}</p>}
                  <ol className="hist">
                    {r.history.map((h, i) => (
                      <li key={i}>
                        <span className="hist__when">{fmtDateTime(h.at)}</span>
                        <span><b>{t(`commandant.req.status.${h.status}`)}</b>, {h.byFio ?? t('request.by', { tabno: h.by })}{h.comment ? `: ${h.comment}` : ''}</span>
                      </li>
                    ))}
                  </ol>

                  {isOpen(r) && !f && (
                    <div className="row">
                      {r.status === 'new' && <Button size="small" disabled={working} onClick={() => setForm({ id: r.id, mode: 'take', text: '' })}>{t('commandant.req.take')}</Button>}
                      {r.status === 'in_progress' && <Button size="small" disabled={working} onClick={() => void act(r, 'done')}>{working ? t('commandant.req.busy') : t('commandant.req.finish')}</Button>}
                      <Button size="small" variant="outline" disabled={working} onClick={() => setForm({ id: r.id, mode: 'reject', text: '' })}>{t('commandant.req.reject')}</Button>
                      {repairRooms.has(r.room_number)
                        ? <Badge tone="avariya">{t('commandant.req.repair.on')}</Badge>
                        : <RepairRoom id={r.id} room={r.room_number} disabled={working} onDone={(res) => { setList((l) => (l ?? []).map((x) => (x.id === res.request.id ? res.request : x))); onRepaired(res) }} />}
                    </div>
                  )}
                  {f && (
                    <form className="req__form" onSubmit={(e) => { e.preventDefault(); const text = f.text.trim(); if (text) void act(r, f.mode, f.mode === 'take' ? { assignee: text } : { comment: text }) }}>
                      <Input
                        label={t(f.mode === 'take' ? 'commandant.req.assigneeLabel' : 'commandant.req.commentLabel')}
                        helper={t(f.mode === 'take' ? 'commandant.req.assigneeHint' : 'commandant.req.commentHint')}
                        value={f.text} onChange={(e) => setForm({ ...f, text: e.target.value })} autoFocus required maxLength={200}
                      />
                      <div className="row">
                        <Button type="submit" size="small" variant={f.mode === 'reject' ? 'danger' : 'primary'} disabled={!f.text.trim() || working}>
                          {working ? t('commandant.req.busy') : t(f.mode === 'take' ? 'commandant.req.confirmTake' : 'commandant.req.confirmReject')}
                        </Button>
                        <Button size="small" variant="outline" disabled={working} onClick={() => setForm(null)}>{t('commandant.req.cancel')}</Button>
                      </div>
                    </form>
                  )}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
