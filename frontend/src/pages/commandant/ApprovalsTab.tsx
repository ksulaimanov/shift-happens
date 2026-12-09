import { useEffect, useState } from 'react'
import './approvals.css'
import './commandant.css'
import { api, errorText, notifyDataChanged } from '../../api/client'
import type { Approval, BedInfo, RejectResult } from '../../api/types'
import { Alert, Badge, Button, EmptyState, Loading, SectionTitle } from '../../components'
import { tr, useT } from '../../i18n'
import { reasonText } from '../../i18n/reasonText'
import { fmtDate } from './format'
import { reasonLabel, typeLabel } from './labels'
import { useLoad } from './useLoad'

const where = (a: { corpus: string; room_number: string; bed_code: string }) => tr('commandant.appr.where', { corpus: a.corpus, room: a.room_number, bed: a.bed_code })
const NO_HOME_KEYS = ['new_employee', 'female_floor_full']

function Bed({ bed, note }: { bed: BedInfo; note: string | null }) {
  const { t } = useT()
  return (
    <>
      <b>{bed.bed_code}</b>
      <div className="ui-muted">{t('commandant.appr.whereRoom', { corpus: bed.corpus, room: bed.room_number })}</div>
      {bed.room_status !== 'работает' && <Badge tone="avariya">{t('commandant.appr.repairRoom')}</Badge>}
      {note && <div className="ui-muted">{note}</div>}
    </>
  )
}

export default function ApprovalsTab({ notice, bump }: { notice?: string | null; bump?: number }) {
  const { t } = useT()
  const { data, error, loading, reload } = useLoad<Approval[]>('/api/approvals')
  const [busyId, setBusyId] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [notes, setNotes] = useState<string[]>([])

  // Живое событие (решение по размещению, ремонт комнаты) или запасной опрос: список свежий без ручного «Обновить»
  useEffect(() => { if (bump) void reload() }, [bump, reload])

  async function act(a: Approval, kind: 'approve' | 'reject') {
    setBusyId(a.stay_id)
    setActionError(null)
    try {
      if (kind === 'approve') {
        await api(`/api/approvals/${a.stay_id}/approve`, { method: 'POST' })
        setNotes((n) => [t('commandant.appr.approved', { fio: a.fio, where: where(a) }), ...n])
      } else {
        const r = await api<RejectResult>(`/api/approvals/${a.stay_id}/reject`, { method: 'POST' })
        const text = 'unplaced' in r
          ? t('commandant.appr.rejectedUnplaced', { fio: a.fio, reason: reasonText(r.unplaced) })
          : t('commandant.appr.rejectedNew', { fio: a.fio, where: where(r) })
        setNotes((n) => [text, ...n])
      }
      notifyDataChanged()
      await reload()
    } catch (e) {
      setActionError(errorText(e))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="ui-stack">
      <SectionTitle>{t('commandant.appr.title')}</SectionTitle>
      <div className="toolbar">
        <Button variant="outline" size="small" onClick={reload} disabled={loading || busyId !== null}>{t('commandant.refresh')}</Button>
      </div>
      {error && <Alert>{error}</Alert>}
      {actionError && <Alert>{actionError}</Alert>}
      {notice && <Alert info>{notice}</Alert>}
      {notes.slice(0, 5).map((n, i) => <Alert key={`${i}-${n}`} info>{n}</Alert>)}
      {loading && !data && <Loading>{t('commandant.appr.loading')}</Loading>}
      {data && data.length === 0 && <EmptyState title={t('commandant.appr.empty')}>{t('commandant.appr.emptyHint')}</EmptyState>}
      {data && data.length > 0 && (
        <div className="ui-table-wrap">
          <table className="ui-table">
            <thead>
              <tr><th>{t('commandant.col.employee')}</th><th>{t('commandant.appr.from')}</th><th aria-hidden="true" /><th>{t('commandant.appr.to')}</th><th>{t('commandant.appr.decision')}</th></tr>
            </thead>
            {data.map((a) => {
              const from = a.from_bed ?? a.home_bed
              const fromNote = a.from_bed ? t('commandant.appr.prevBed') : a.home_bed ? t('commandant.appr.homeBed') : null
              return (
                <tbody key={a.stay_id} className="approval">
                  <tr>
                    <td>{a.fio}<div className="ui-muted">{t('commandant.chess.tabnoShort', { n: a.tabno })}</div><div className="ui-muted">{fmtDate(a.check_in)} — {fmtDate(a.check_out)}</div></td>
                    <td>{from ? <Bed bed={from} note={fromNote} /> : <span className="ui-muted">{t('commandant.appr.noBed')}<div>{NO_HOME_KEYS.includes(a.temp_reason ?? '') ? t(`commandant.appr.noHome.${a.temp_reason}`) : t('commandant.appr.noHome.default')}</div></span>}</td>
                    <td className="approval__arrow" aria-label={t('commandant.appr.arrow')}>→</td>
                    <td><Bed bed={{ bed_code: a.bed_code, room_number: a.room_number, corpus: a.corpus, room_status: 'работает' }} note={t('commandant.appr.proposed')} /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 'var(--sp-2)' }}>
                        <Button size="small" disabled={busyId !== null} onClick={() => void act(a, 'approve')}>{busyId === a.stay_id ? t('commandant.appr.busy') : t('commandant.appr.confirm')}</Button>
                        <Button size="small" variant="outline" disabled={busyId !== null} onClick={() => void act(a, 'reject')}>{t('commandant.appr.reject')}</Button>
                      </div>
                    </td>
                  </tr>
                  <tr className="approval__reason">
                    <td colSpan={5}>
                      <b>{typeLabel(a.assignment_type)}{a.temp_reason ? `: ${reasonLabel(a.temp_reason)}` : ''}.</b>{' '}
                      <span className="ui-muted">{t('commandant.appr.reason', { reason: reasonText(a) || t('commandant.appr.noReason') })}</span>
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
