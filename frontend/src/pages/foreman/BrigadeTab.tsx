import { useEffect, useId, useMemo, useState } from 'react'
import { getBrigade } from '../../api/foreman'
import { errorText } from '../../api/client'
import type { Brigade } from '../../api/types'
import { Alert, Badge, Button, EmptyState, Input, Loading, SectionTitle, StatCard } from '../../components'
import { useT } from '../../i18n'
import { fmtDate } from '../commandant/format'

/** Вкладка «Бригада»: счётчики, список сотрудников на вахте с поиском. */
export default function BrigadeTab({ bump }: { bump?: number }) {
  const { t } = useT()
  const [data, setData] = useState<Brigade | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [q, setQ] = useState('')
  const id = useId()

  const load = () => {
    setLoading(true)
    getBrigade().then((d) => { setData(d); setError(null) }, (e) => setError(errorText(e))).finally(() => setLoading(false))
  }
  useEffect(load, []) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (bump) load() }, [bump]) // eslint-disable-line react-hooks/exhaustive-deps

  const query = q.trim().toLowerCase()
  const onSite = useMemo(() => (data?.on_site ?? []).filter((p) =>
    !query || p.fio.toLowerCase().includes(query) || p.tabno.includes(query) || p.room_number.toLowerCase().includes(query)
  ), [data, query])

  return (
    <div className="ui-stack">
      <SectionTitle>{t('foreman.brigade.title')}</SectionTitle>
      <div className="row row--between">
        <p className="sub">{t('foreman.brigade.note')}</p>
        <Button variant="outline" size="small" onClick={load} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>

      {error && <Alert>{error}</Alert>}
      {loading && !data && <Loading>{t('commandant.loading')}</Loading>}

      {data && (
        <>
          <div className="ui-stat-grid">
            <StatCard label={t('foreman.brigade.kpi.onSite')} value={data.counters.on_site} tone="yellow" />
            <StatCard label={t('foreman.brigade.kpi.arriving')} value={data.counters.arriving} />
            <StatCard label={t('foreman.brigade.kpi.pending')} value={data.counters.pending} />
            <StatCard label={t('foreman.brigade.kpi.unplaced')} value={data.counters.unplaced} tone={data.counters.unplaced > 0 ? 'dark' : 'light'} />
          </div>

          <Input
            label={t('foreman.brigade.search')} id={`${id}-q`} type="search" value={q}
            onChange={(e) => setQ(e.target.value)} placeholder={t('foreman.brigade.searchHint')}
          />

          {onSite.length === 0 ? (
            <EmptyState title={query ? t('foreman.brigade.noMatches') : t('foreman.brigade.empty')}>
              {query ? t('foreman.brigade.noMatchesHint') : t('foreman.brigade.emptyHint')}
            </EmptyState>
          ) : (
            <ul className="f-brigade">
              {onSite.map((p) => (
                <li key={p.tabno} className="f-brigade__row">
                  <div className="f-brigade__who">
                    <span className="f-brigade__fio">{p.fio}</span>
                    <span className="ui-muted">{t('commandant.chess.tabnoShort', { n: p.tabno })}{p.position ? ` · ${p.position}` : ''}</span>
                  </div>
                  <div className="f-brigade__place">
                    <span>{t('foreman.brigade.room', { corpus: p.corpus, room: p.room_number, bed: p.bed_code })}</span>
                    <span className="ui-muted">{t('foreman.brigade.checkOut', { date: fmtDate(p.check_out) })}</span>
                  </div>
                  {p.arrival_status === 'not_arrived' && <Badge tone="avariya">{t('foreman.badge.notArrived')}</Badge>}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  )
}
