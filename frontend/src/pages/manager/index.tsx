import { useCallback, useEffect, useState } from 'react'
import '../commandant/commandant.css'
import { Alert, AppShell, Button, Loading, SectionTitle, StatCard, useTab } from '../../components'
import type { BuildingOccupancy, Occupancy } from '../../api/types'
import { useLiveEvents, type LiveEventType } from '../../hooks/useLiveEvents'
import { useT } from '../../i18n'
import ChessTab from '../commandant/ChessTab'
import { LatestUnplaced } from '../commandant/LatestUnplaced'
import { RulesCheck } from '../commandant/RulesCheck'
import { OccupancyTable } from '../commandant/OccupancyTable'
import { ResetDemo } from '../commandant/ResetDemo'
import { OccupancyDate } from '../commandant/OccupancyDate'
import { occPath, setOccDate, useOccDate } from '../commandant/occDate'
import { useLoad } from '../commandant/useLoad'

const CAMPS = ['Пионерский лагерь', 'Лагерь 2700']

// Руководитель видит оба лагеря — живые события из обоих влияют на обе вкладки
const RELEVANT: LiveEventType[] = ['wave_uploaded', 'approval_decided', 'repair_started', 'repair_returned', 'arrival_marked', 'demo_reset', 'poll']

type Key = 'total_beds' | 'occupied' | 'pending' | 'free'
const sum = (bs: BuildingOccupancy[], k: Key) => bs.reduce((s, b) => s + b[k], 0)

/** Разбивка по лагерям для подписи карточки: «Пионерский лагерь: 10; Лагерь 2700: 5». */
function split(bs: BuildingOccupancy[], k: Key) {
  const camps = [...new Set(bs.map((b) => b.camp))]
  return camps.map((c) => `${c}: ${sum(bs.filter((b) => b.camp === c), k)}`).join('; ')
}

function Overview({ bump }: { bump: number }) {
  const { t } = useT()
  const day = useOccDate()
  const { data, error, loading, reload } = useLoad<Occupancy>(occPath(day))
  const [notice, setNotice] = useState<string | null>(null)
  useEffect(() => { if (bump) void reload() }, [bump, reload])
  const bs = data?.buildings ?? []
  return (
    <div className="ui-stack">
      <SectionTitle>{t('manager.title')}</SectionTitle>
      <div className="toolbar">
        <p className="sub">{t('manager.note')}</p>
        <ResetDemo onDone={() => { setOccDate(''); setNotice(t('commandant.reset.done')); void reload() }} />
        <Button variant="outline" size="small" onClick={reload} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>
      <OccupancyDate shown={data?.date} />
      {notice && <Alert info>{notice}</Alert>}
      {error && <Alert>{error}</Alert>}
      {loading && !data && <Loading>{t('commandant.loading')}</Loading>}
      {data && (
        <>
          <div className="ui-stat-grid">
            <StatCard label={t('manager.kpi.total')} value={sum(bs, 'total_beds')} caption={split(bs, 'total_beds')} />
            <StatCard label={t('manager.kpi.occupied')} value={sum(bs, 'occupied')} tone="yellow" caption={split(bs, 'occupied')} />
            <StatCard label={t('commandant.state.pending')} value={sum(bs, 'pending')} caption={split(bs, 'pending')} />
            <StatCard label={t('manager.kpi.free')} value={sum(bs, 'free')} tone="dark" caption={split(bs, 'free')} />
          </div>
          <RulesCheck camps={CAMPS} />
          <OccupancyTable buildings={bs} rooms={data.rooms} showCamp />
          <LatestUnplaced />
        </>
      )}
    </div>
  )
}

export default function Manager() {
  const { t } = useT()
  const NAV = [
    { key: 'overview', label: t('manager.tab.overview') },
    { key: 'chess', label: t('manager.tab.chess') },
  ]
  const [tab, setTab] = useTab(NAV)
  const [bump, setBump] = useState(0)
  const onLiveEvent = useCallback((type: LiveEventType) => { if (RELEVANT.includes(type)) setBump((n) => n + 1) }, [])
  const live = useLiveEvents(onLiveEvent)
  return (
    <AppShell nav={NAV} active={tab} onChange={setTab} live={live}>
      {tab === 'overview' && <Overview bump={bump} />}
      {tab === 'chess' && <ChessTab camps={CAMPS} bump={bump} />}
    </AppShell>
  )
}
