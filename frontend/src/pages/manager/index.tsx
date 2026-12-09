import { Alert, AppShell, Button, StatCard, useTab } from '../../components'
import type { BuildingOccupancy, Occupancy } from '../../api/types'
import { LatestUnplaced } from '../commandant/LatestUnplaced'
import { OccupancyTable } from '../commandant/OccupancyTable'
import { useLoad } from '../commandant/useLoad'

const NAV = [{ key: 'overview', label: 'Заселённость' }]

type Key = 'total_beds' | 'occupied' | 'pending' | 'free'
const sum = (bs: BuildingOccupancy[], k: Key) => bs.reduce((s, b) => s + b[k], 0)

/** Разбивка по лагерям для подписи карточки: «Пионерский лагерь: 10; Лагерь 2700: 5». */
function split(bs: BuildingOccupancy[], k: Key) {
  const camps = [...new Set(bs.map((b) => b.camp))]
  return camps.map((c) => `${c}: ${sum(bs.filter((b) => b.camp === c), k)}`).join('; ')
}

export default function Manager() {
  const [tab, setTab] = useTab(NAV)
  const { data, error, loading, reload } = useLoad<Occupancy>('/api/occupancy')
  const bs = data?.buildings ?? []
  return (
    <AppShell nav={NAV} active={tab} onChange={setTab}>
      <div className="ui-stack">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 className="ui-page-title">Заселённость лагерей</h2>
          <Button variant="outline" size="small" onClick={reload} disabled={loading}>Обновить</Button>
        </div>
        {error && <Alert>{error}</Alert>}
        {loading && !data && <p className="ui-muted">Загрузка данных</p>}
        {data && (
          <>
            <div className="ui-stat-grid">
              <StatCard label="Мест всего" value={sum(bs, 'total_beds')} caption={split(bs, 'total_beds')} />
              <StatCard label="Занято" value={sum(bs, 'occupied')} tone="yellow" caption={split(bs, 'occupied')} />
              <StatCard label="Ожидает подтверждения" value={sum(bs, 'pending')} caption={split(bs, 'pending')} />
              <StatCard label="Свободно" value={sum(bs, 'free')} tone="dark" caption={split(bs, 'free')} />
            </div>
            <OccupancyTable buildings={bs} showCamp />
            <LatestUnplaced />
          </>
        )}
      </div>
    </AppShell>
  )
}
