import { useEffect, useMemo, useState } from 'react'
import { errorText } from '../../api/client'
import { getBrigade, markArrival } from '../../api/foreman'
import type { ArrivalStatus, Brigade } from '../../api/types'
import { Alert, Badge, Button, EmptyState, Loading, SectionTitle } from '../../components'
import { useT } from '../../i18n'
import { fmtDate, weekday } from '../worker/format'

const addDays = (iso: string, n: number) => {
  const d = new Date(`${iso}T00:00:00`)
  d.setDate(d.getDate() + n)
  return d.toISOString().slice(0, 10)
}

type Arriving = Brigade['arriving'][number]

function StatusBadge({ a }: { a: Arriving }) {
  const { t } = useT()
  if (a.status === 'placed') return <Badge tone="norma">{t('foreman.handover.placed')}</Badge>
  if (a.status === 'pending') return <Badge tone="pending">{t('foreman.handover.pending')}</Badge>
  return <Badge tone="avariya">{t('foreman.handover.unplaced')}</Badge>
}

/** Большие кнопки «Прибыл»/«Не прибыл» — только в день заезда, пока у Stay нет stay_id (unplaced), кнопок нет. */
function ArrivalButtons({ a, onMarked }: { a: Arriving; onMarked: (stayId: number, status: Exclude<ArrivalStatus, null>) => void }) {
  const { t } = useT()
  const [busy, setBusy] = useState<Exclude<ArrivalStatus, null> | null>(null)
  const [error, setError] = useState('')
  if (a.stay_id === null) return null

  const mark = async (status: Exclude<ArrivalStatus, null>) => {
    setBusy(status); setError('')
    try {
      await markArrival(a.stay_id!, status)
      onMarked(a.stay_id!, status)
    } catch (e) { setError(errorText(e)) }
    setBusy(null)
  }

  return (
    <div className="f-arrival">
      {error && <Alert>{error}</Alert>}
      <div className="f-arrival__row">
        <Button size="large" block variant={a.arrival_status === 'arrived' ? 'primary' : 'outline'} disabled={busy !== null} onClick={() => mark('arrived')}>
          {busy === 'arrived' ? t('foreman.handover.marking') : t('foreman.handover.arrived')}
        </Button>
        <Button size="large" block variant={a.arrival_status === 'not_arrived' ? 'danger' : 'outline'} disabled={busy !== null} onClick={() => mark('not_arrived')}>
          {busy === 'not_arrived' ? t('foreman.handover.marking') : t('foreman.handover.notArrived')}
        </Button>
      </div>
    </div>
  )
}

export default function HandoverTab({ bump }: { bump?: number }) {
  const { t } = useT()
  const [data, setData] = useState<Brigade | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    getBrigade().then((d) => { setData(d); setError(null) }, (e) => setError(errorText(e))).finally(() => setLoading(false))
  }
  useEffect(load, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (bump) load() }, [bump]) // eslint-disable-line react-hooks/exhaustive-deps

  // Сотрудник с check_in == сегодня одновременно в arriving и on_site (контракт бэкенда): обновляем обе записи по tabno
  const markLocal = (stayId: number, status: Exclude<ArrivalStatus, null>) => {
    setData((d) => {
      if (!d) return d
      const tabno = d.arriving.find((a) => a.stay_id === stayId)?.tabno
      return {
        ...d,
        arriving: d.arriving.map((a) => (a.stay_id === stayId ? { ...a, arrival_status: status } : a)),
        on_site: tabno ? d.on_site.map((p) => (p.tabno === tabno ? { ...p, arrival_status: status } : p)) : d.on_site,
      }
    })
  }

  const buckets = useMemo(() => {
    if (!data) return []
    const dates = Array.from({ length: 7 }, (_, i) => addDays(data.date, i))
    return dates.map((date) => ({
      date,
      arriving: data.arriving.filter((a) => a.check_in === date),
      departing: data.departing.filter((d) => d.check_out === date),
    })).filter((b) => b.arriving.length > 0 || b.departing.length > 0)
  }, [data])

  const undated = useMemo(() => {
    if (!data) return []
    const dates = new Set(Array.from({ length: 7 }, (_, i) => addDays(data.date, i)))
    return data.arriving.filter((a) => !a.check_in || !dates.has(a.check_in))
  }, [data])

  return (
    <div className="ui-stack">
      <SectionTitle>{t('foreman.handover.title')}</SectionTitle>
      <div className="row row--between">
        <p className="sub">{t('foreman.handover.note')}</p>
        <Button variant="outline" size="small" onClick={load} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>

      {error && <Alert>{error}</Alert>}
      {loading && !data && <Loading>{t('commandant.loading')}</Loading>}

      {data && buckets.length === 0 && undated.length === 0 && (
        <EmptyState title={t('foreman.handover.empty')}>{t('foreman.handover.emptyHint')}</EmptyState>
      )}

      {undated.length > 0 && (
        <section className="ui-stack">
          <h4 className="block-title">{t('foreman.handover.undated')}</h4>
          <ul className="f-handover__list">
            {undated.map((a) => (
              <li key={a.tabno} className="f-handover__item">
                <div className="f-handover__who">
                  <span className="f-brigade__fio">{a.fio}</span>
                  <span className="ui-muted">{t('commandant.chess.tabnoShort', { n: a.tabno })}</span>
                </div>
                <StatusBadge a={a} />
                {a.reason && <p className="ui-muted">{a.reason}</p>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {buckets.map((b) => (
        <section key={b.date} className="ui-stack">
          <h4 className="w-day">{weekday(b.date)}<small>{fmtDate(b.date)}</small></h4>
          {b.arriving.length > 0 && (
            <ul className="f-handover__list">
              {b.arriving.map((a) => (
                <li key={`arr-${a.tabno}`} className="f-handover__item">
                  <div className="f-handover__head">
                    <div className="f-handover__who">
                      <span className="f-brigade__fio">{a.fio}</span>
                      <span className="ui-muted">{t('commandant.chess.tabnoShort', { n: a.tabno })}</span>
                    </div>
                    <StatusBadge a={a} />
                  </div>
                  {a.room_number && <p className="ui-muted">{t('foreman.brigade.room', { corpus: a.corpus ?? '', room: a.room_number, bed: a.bed_code ?? '' })}</p>}
                  {a.status === 'unplaced' && a.reason && <p className="ui-muted">{a.reason}</p>}
                  {b.date === data?.date && <ArrivalButtons a={a} onMarked={markLocal} />}
                </li>
              ))}
            </ul>
          )}
          {b.departing.length > 0 && (
            <ul className="f-handover__list">
              {b.departing.map((d) => (
                <li key={`dep-${d.tabno}`} className="f-handover__item f-handover__item--departing">
                  <div className="f-handover__who">
                    <span className="f-brigade__fio">{d.fio}</span>
                    <span className="ui-muted">{t('commandant.chess.tabnoShort', { n: d.tabno })}</span>
                  </div>
                  <span className="ui-muted">{t('foreman.handover.leaving', { corpus: d.corpus, room: d.room_number, bed: d.bed_code })}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </div>
  )
}
