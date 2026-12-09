import { useEffect, useState } from 'react'
import { errorText } from '../../api/client'
import { getBrigade } from '../../api/foreman'
import { listBrigadeRequests } from '../../api/requests'
import type { BrigadeOnSite, MaintenanceRequest, RequestStatus } from '../../api/types'
import { Alert, Badge, Button, Card, EmptyState, Loading, SectionTitle } from '../../components'
import { useT } from '../../i18n'
import { fmtDateTime } from '../commandant/format'
import { Icon } from '../worker/icons'
import FileForEmployee from './FileForEmployee'

const TONE = { new: 'pending', in_progress: 'neutral', done: 'norma', rejected: 'neutral' } as const

function StatusBadge({ status }: { status: RequestStatus }) {
  const { t } = useT()
  const label = t(`worker.status.${status}`)
  if (status === 'in_progress') return <span className="ui-badge w-badge--work">{label}</span>
  return <Badge tone={TONE[status]}>{label}</Badge>
}

function RequestCard({ r }: { r: MaintenanceRequest }) {
  const { t } = useT()
  return (
    <Card>
      <article className="w-item">
        <div className="w-item__head">
          <span className="w-req__cat"><Icon name={r.category} /><span className="w-item__name">{t(`worker.cat.${r.category}`)}</span></span>
          <span className="ui-muted">{t('foreman.req.room', { room: r.room_number })}</span>
        </div>
        <div className="w-item__meta">
          <StatusBadge status={r.status} />
          {r.urgent && <Badge tone="avariya">{t('worker.req.urgent')}</Badge>}
        </div>
        <p className="w-req__text">{r.description}</p>
        <div className="ui-muted">{t('worker.req.number', { id: r.id })} · {r.author.fio} · {fmtDateTime(r.created_at)}</div>
        {r.assignee && <div className="ui-muted">{t('worker.req.assignee', { name: r.assignee })}</div>}
        {r.status === 'rejected' && r.comment && <div className="w-req__reject">{t('worker.req.rejectReason', { text: r.comment })}</div>}
        <details className="w-hist">
          <summary><span>{t('worker.req.history')}</span><Icon name="chevron" /></summary>
          {r.history.length === 0 && <p className="ui-muted">{t('request.noHistory')}</p>}
          <ol>
            {r.history.map((h, i) => (
              <li key={i}>
                <div className="w-hist__row"><StatusBadge status={h.status} /><span className="ui-muted">{fmtDateTime(h.at)}</span></div>
                <div className="ui-muted">{h.byFio ?? t('request.by', { tabno: h.by })}{h.comment ? `: ${h.comment}` : ''}</div>
              </li>
            ))}
          </ol>
        </details>
      </article>
    </Card>
  )
}

/** Вкладка «Заявки»: заявки по комнатам бригады (только просмотр) + подача заявки за сотрудника. */
export default function RequestsTab({ bump }: { bump?: number }) {
  const { t } = useT()
  const [list, setList] = useState<MaintenanceRequest[] | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [form, setForm] = useState(false)
  const [onSite, setOnSite] = useState<BrigadeOnSite[] | null>(null)
  const [sent, setSent] = useState<number | null>(null)

  const load = () => {
    setLoading(true)
    listBrigadeRequests().then((l) => { setList(l); setError('') }, (e) => setError(errorText(e))).finally(() => setLoading(false))
  }
  useEffect(load, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (bump) load() }, [bump]) // eslint-disable-line react-hooks/exhaustive-deps

  const openForm = () => {
    setForm(true)
    setSent(null)
    if (!onSite) getBrigade().then((b) => setOnSite(b.on_site)).catch(() => setOnSite([]))
  }

  return (
    <div className="ui-stack">
      <SectionTitle>{t('foreman.req.title')}</SectionTitle>
      <div className="row row--between">
        <p className="sub">{t('foreman.req.note')}</p>
        <Button variant="outline" size="small" onClick={load} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>

      {!form ? (
        <div><Button onClick={openForm}>{t('foreman.req.fileFor')}</Button></div>
      ) : (
        <Card title={t('foreman.req.fileFor')}>
          {!onSite ? <Loading>{t('commandant.loading')}</Loading> : (
            <FileForEmployee
              onSite={onSite}
              onCancel={() => setForm(false)}
              onDone={(r) => { setSent(r.id); setForm(false); load() }}
            />
          )}
        </Card>
      )}
      {sent !== null && <div className="w-ok" role="status"><Icon name="check" />{t('worker.req.sent', { id: sent })}</div>}

      {error && <Alert>{error}</Alert>}
      {loading && !list && <Loading>{t('commandant.loading')}</Loading>}
      {list && list.length === 0 && <EmptyState title={t('foreman.req.empty')}>{t('foreman.req.emptyHint')}</EmptyState>}
      {list && list.map((r) => <RequestCard key={r.id} r={r} />)}
    </div>
  )
}
