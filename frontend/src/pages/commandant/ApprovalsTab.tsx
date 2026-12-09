import { useState } from 'react'
import './approvals.css'
import { api, errorText } from '../../api/client'
import type { Approval, BedInfo, RejectResult } from '../../api/types'
import { Alert, Badge, Button } from '../../components'
import { REASON_LABEL, TYPE_LABEL } from './labels'
import { useLoad } from './useLoad'

const where = (a: { corpus: string; room_number: string; bed_code: string }) => `корпус ${a.corpus}, комната ${a.room_number}, койка ${a.bed_code}`
const NO_HOME_NOTE: Record<string, string> = { new_employee: 'новый сотрудник', female_floor_full: 'женский этаж П3 заполнен' }
// 2026-12-23 -> 23.12.2026
const fmtDate = (iso: string) => iso.split('-').reverse().join('.')

function Bed({ bed, note }: { bed: BedInfo; note: string | null }) {
  return (
    <>
      <b>{bed.bed_code}</b>
      <div className="ui-muted">корпус {bed.corpus}, комната {bed.room_number}</div>
      {bed.room_status !== 'работает' && <Badge tone="avariya">Комната на ремонте</Badge>}
      {note && <div className="ui-muted">{note}</div>}
    </>
  )
}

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
      {data && data.length === 0 && <p className="ui-muted">Нет размещений, ожидающих подтверждения</p>}
      {data && data.length > 0 && (
        <div className="ui-table-wrap">
          <table className="ui-table">
            <thead>
              <tr><th>Сотрудник</th><th>Откуда</th><th aria-hidden="true" /><th>Куда</th><th>Решение</th></tr>
            </thead>
            {data.map((a) => {
              const from = a.from_bed ?? a.home_bed
              const fromNote = a.from_bed ? 'прежняя койка' : a.home_bed ? 'закреплённая койка' : null
              return (
                <tbody key={a.stay_id} className="approval">
                  <tr>
                    <td>{a.fio}<div className="ui-muted">Таб. № {a.tabno}</div><div className="ui-muted">{fmtDate(a.check_in)} — {fmtDate(a.check_out)}</div></td>
                    <td>{from ? <Bed bed={from} note={fromNote} /> : <span className="ui-muted">Койки нет<div>{NO_HOME_NOTE[a.temp_reason ?? ''] ?? 'место не закреплено'}</div></span>}</td>
                    <td className="approval__arrow" aria-label="переезд в">→</td>
                    <td><Bed bed={{ bed_code: a.bed_code, room_number: a.room_number, corpus: a.corpus, room_status: 'работает' }} note="предложено" /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 'var(--sp-2)' }}>
                        <Button size="small" disabled={busyId !== null} onClick={() => void act(a, 'approve')}>Подтвердить</Button>
                        <Button size="small" variant="outline" disabled={busyId !== null} onClick={() => void act(a, 'reject')}>Отклонить</Button>
                      </div>
                    </td>
                  </tr>
                  <tr className="approval__reason">
                    <td colSpan={5}>
                      <b>{TYPE_LABEL[a.assignment_type] ?? a.assignment_type}{a.temp_reason ? `: ${REASON_LABEL[a.temp_reason] ?? a.temp_reason}` : ''}.</b>{' '}
                      <span className="ui-muted">Причина: {a.reason ?? 'не указана'}</span>
                    </td>
                  </tr>
                </tbody>
              )
            })}
          </table>
        </div>
      )}
    </div>
  )
}
