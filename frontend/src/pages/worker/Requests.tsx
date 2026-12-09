import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { errorText } from '../../api/client'
import { createRequest, listMyRequests } from '../../api/requests'
import type { MaintenanceRequest, RequestCategory, RequestStatus } from '../../api/types'
import { useT } from '../../i18n'
import { Alert, Badge, Button, Card, EmptyState, Loading, SectionTitle } from '../../components'
import { fmtDateTime } from './format'
import { Icon } from './icons'
import { useMe } from './useMe'

const CATEGORIES: RequestCategory[] = ['plumbing', 'electricity', 'heating', 'door_lock', 'furniture', 'other']
const MAX = 500

function StatusBadge({ status }: { status: RequestStatus }) {
  const { t } = useT()
  const label = t(`worker.status.${status}`)
  if (status === 'in_progress') return <span className="ui-badge w-badge--work">{label}</span>
  return <Badge tone={status === 'done' ? 'norma' : status === 'new' ? 'pending' : 'neutral'}>{label}</Badge>
}

function RequestCard({ r }: { r: MaintenanceRequest }) {
  const { t } = useT()
  return (
    <Card>
      <article className="w-item">
        <div className="w-item__head">
          <span className="w-req__cat"><Icon name={r.category} /><span className="w-item__name">{t(`worker.cat.${r.category}`)}</span></span>
        </div>
        <div className="w-item__meta">
          <StatusBadge status={r.status} />
          {r.urgent && <Badge tone="avariya">{t('worker.req.urgent')}</Badge>}
        </div>
        <p className="w-req__text">{r.description}</p>
        <div className="ui-muted">{t('worker.req.number', { id: r.id })} · {fmtDateTime(r.created_at)}</div>
        {r.assignee && <div className="ui-muted">{t('worker.req.assignee', { name: r.assignee })}</div>}
        {r.status === 'rejected' && r.comment && <div className="w-req__reject">{t('worker.req.rejectReason', { text: r.comment })}</div>}
        <details className="w-hist">
          <summary><span>{t('worker.req.history')}</span><Icon name="chevron" /></summary>
          <ol>
            {r.history.map((h, i) => (
              <li key={i}>
                <div className="w-hist__row"><StatusBadge status={h.status} /><span className="ui-muted">{fmtDateTime(h.at)}</span></div>
                <div className="ui-muted">{h.by}{h.comment ? `: ${h.comment}` : ''}</div>
              </li>
            ))}
          </ol>
        </details>
      </article>
    </Card>
  )
}

export default function Requests({ refreshKey = 0 }: { refreshKey?: number }) {
  const { t } = useT()
  const { me, error: meError, reload } = useMe()
  const [list, setList] = useState<MaintenanceRequest[] | null>(null)
  const [listError, setListError] = useState('')
  const [category, setCategory] = useState<RequestCategory | null>(null)
  const [description, setDescription] = useState('')
  const [urgent, setUrgent] = useState(false)
  const [tried, setTried] = useState(false)
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')
  const [sent, setSent] = useState<number | null>(null)
  const listRef = useRef<HTMLDivElement>(null)

  const tabno = me?.tabno
  const refresh = useCallback(() => {
    if (!tabno) return
    listMyRequests(tabno).then((l) => { setList(l); setListError('') }).catch((e) => setListError(errorText(e)))
  }, [tabno])
  // Список обновляется при открытии вкладки, возврате на страницу и новых уведомлениях.
  useEffect(refresh, [refresh, refreshKey])
  useEffect(() => {
    const on = () => { if (document.visibilityState === 'visible') refresh() }
    document.addEventListener('visibilitychange', on)
    return () => document.removeEventListener('visibilitychange', on)
  }, [refresh])

  if (meError) return <div className="ui-stack"><Alert>{meError}</Alert><Button variant="outline" block onClick={reload}>{t('worker.retry')}</Button></div>
  if (!me) return <Loading>{t('worker.loading')}</Loading>
  const stay = me.stay

  const descError = tried && !description.trim() ? t('worker.req.descError') : ''
  const catError = tried && !category ? t('worker.req.categoryError') : ''

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setTried(true); setSent(null); setFormError('')
    if (!stay || !category || !description.trim()) return
    setBusy(true)
    try {
      const r = await createRequest(
        { category, description: description.trim(), urgent },
        { tabno: me.tabno, fio: me.fio, camp: stay.camp, room_number: stay.room_number, corpus: stay.corpus },
      )
      setSent(r.id); setCategory(null); setDescription(''); setUrgent(false); setTried(false)
      refresh()
      listRef.current?.scrollIntoView({ block: 'start' })
      listRef.current?.focus({ preventScroll: true })
    } catch (err) { setFormError(errorText(err)) }
    setBusy(false)
  }

  return (
    <div className="ui-stack">
      <SectionTitle>{t('worker.req.new')}</SectionTitle>
      {!stay ? (
        <EmptyState title={t('worker.req.noRoom')}>{t('worker.req.noRoomText')}</EmptyState>
      ) : (
        <Card>
          <form className="ui-stack" onSubmit={submit} noValidate>
            <div className="w-room">
              <span className="w-caps">{t('worker.req.room')}</span>
              <strong>{t('worker.req.roomValue', { room: stay.room_number, corpus: stay.corpus })}</strong>
            </div>

            <fieldset className="w-fieldset" aria-describedby={catError ? 'w-cat-err' : undefined}>
              <legend className="w-caps">{t('worker.req.category')}</legend>
              <div className="w-tiles">
                {CATEGORIES.map((c) => (
                  <label key={c} className="w-tile">
                    <input type="radio" name="category" value={c} checked={category === c} onChange={() => setCategory(c)} className="w-sr" />
                    <Icon name={c} />
                    <span>{t(`worker.cat.${c}`)}</span>
                    <span className="w-tile__check"><Icon name="check" size={16} /></span>
                  </label>
                ))}
              </div>
              {catError && <span id="w-cat-err" className="ui-field__error">{catError}</span>}
            </fieldset>

            <label className={`ui-field${descError ? ' ui-field--error' : ''}`}>
              <span className="ui-field__label">{t('worker.req.description')}</span>
              <textarea
                className="ui-input w-textarea" rows={4} maxLength={MAX} value={description} placeholder={t('worker.req.placeholder')}
                aria-invalid={!!descError} aria-describedby="w-desc-count" onChange={(e) => setDescription(e.target.value)}
              />
              <span className="w-count">
                <span className="ui-field__error">{descError}</span>
                <span id="w-desc-count" className="ui-muted">{description.length} / {MAX}</span>
              </span>
            </label>

            <label className={`w-switch${urgent ? ' is-on' : ''}`}>
              <input type="checkbox" role="switch" className="w-sr" checked={urgent} onChange={(e) => setUrgent(e.target.checked)} />
              <span className="w-switch__text">
                <strong>{t('worker.req.urgent')}</strong>
                <span className="ui-muted">{t('worker.req.urgentHint')}</span>
              </span>
              <span className="w-switch__track" aria-hidden="true"><span className="w-switch__knob" /></span>
            </label>

            {formError && <Alert>{formError}</Alert>}
            <Button type="submit" block disabled={busy}>{busy ? t('worker.req.sending') : t('worker.req.submit')}</Button>
          </form>
        </Card>
      )}

      {sent !== null && <div className="w-ok" role="status"><Icon name="check" />{t('worker.req.sent', { id: sent })}</div>}

      <div ref={listRef} tabIndex={-1} className="w-list-anchor" />
      <SectionTitle>{t('worker.req.mine')}</SectionTitle>
      {listError && <Alert>{listError}</Alert>}
      {!list ? (!listError && <Loading>{t('worker.loading')}</Loading>)
        : list.length === 0 ? <EmptyState title={t('worker.req.empty')}>{t('worker.req.emptyText')}</EmptyState>
        : list.map((r) => <RequestCard key={r.id} r={r} />)}
    </div>
  )
}
