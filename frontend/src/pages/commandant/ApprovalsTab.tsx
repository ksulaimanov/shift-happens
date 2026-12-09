import { useState } from 'react'
import { api, errorText } from '../../api/client'
import type { Approval, RejectResult } from '../../api/types'
import { Alert, Button, Table } from '../../components'
import type { Column } from '../../components'
import { REASON_LABEL, TYPE_LABEL } from './labels'
import { useLoad } from './useLoad'

const where = (a: { corpus: string; room_number: string; bed_code: string }) => `корпус ${a.corpus}, комната ${a.room_number}, койка ${a.bed_code}`
// 2026-12-23 -> 23.12.2026
const fmtDate = (iso: string) => iso.split('-').reverse().join('.')

export default function ApprovalsTab() {
  const { data, error, loading, reload } = useLoad<Approval[]>('/api/approvals')
  const [busyId, setBusyId] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [notes, setNotes] = useState<string[]>([])

  async function act(a: Approval, kind: 'approve' | 'reject') {
    setBusyId(a.stay_id)
    setActionError(null)
    try {
      if (kind === 'approve') {
        await api(`/api/approvals/${a.stay_id}/approve`, { method: 'POST' })
        setNotes((n) => [`${a.fio}: размещение подтверждено, ${where(a)}`, ...n])
      } else {
        const r = await api<RejectResult>(`/api/approvals/${a.stay_id}/reject`, { method: 'POST' })
        const text = 'unplaced' in r
          ? `места не нашлось. ${r.unplaced.reason}`
          : `новое предложение, ${where(r)}, ожидает подтверждения`
        setNotes((n) => [`${a.fio}: отказ принят, ${text}`, ...n])
      }
      await reload()
    } catch (e) {
      setActionError(errorText(e))
    } finally {
      setBusyId(null)
    }
  }

  const columns: Column<Approval>[] = [
    { key: 'fio', header: 'Сотрудник', render: (a) => <>{a.fio}<div className="ui-muted">Таб. № {a.tabno}</div></> },
    { key: 'period', header: 'Период', render: (a) => <span style={{ whiteSpace: 'nowrap' }}>{fmtDate(a.check_in)} — {fmtDate(a.check_out)}</span> },
    {
      key: 'from', header: 'Основание',
      render: (a) => (
        <>
          {TYPE_LABEL[a.assignment_type] ?? a.assignment_type}
          {a.temp_reason && <div className="ui-muted">{REASON_LABEL[a.temp_reason] ?? a.temp_reason}</div>}
        </>
      ),
    },
    { key: 'to', header: 'Куда', render: (a) => where(a) },
    { key: 'reason', header: 'Причина', render: (a) => a.reason ?? '' },
    {
      key: 'actions', header: 'Решение',
      render: (a) => (
        <div style={{ display: 'flex', gap: 'var(--sp-2)' }}>
          <Button size="small" disabled={busyId !== null} onClick={() => void act(a, 'approve')}>Подтвердить</Button>
          <Button size="small" variant="outline" disabled={busyId !== null} onClick={() => void act(a, 'reject')}>Отклонить</Button>
        </div>
      ),
    },
  ]

  return (
    <div className="ui-stack">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 className="ui-page-title">Подтверждения размещений</h2>
        <Button variant="outline" size="small" onClick={reload} disabled={loading || busyId !== null}>Обновить</Button>
      </div>
      {error && <Alert>{error}</Alert>}
      {actionError && <Alert>{actionError}</Alert>}
      {notes.slice(0, 5).map((n, i) => <Alert key={`${i}-${n}`} info>{n}</Alert>)}
      {loading && !data && <p className="ui-muted">Загрузка очереди</p>}
      {data && <Table columns={columns} rows={data} rowKey={(a) => a.stay_id} empty="Нет размещений, ожидающих подтверждения" />}
    </div>
  )
}
