import { Alert, Button } from '../../components'
import type { Occupancy } from '../../api/types'
import { OccupancyTable } from './OccupancyTable'
import { useLoad } from './useLoad'

export default function OccupancyTab() {
  const { data, error, loading, reload } = useLoad<Occupancy>('/api/occupancy')
  return (
    <div className="ui-stack">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 className="ui-page-title">Заселённость корпусов</h2>
        <Button variant="outline" size="small" onClick={reload} disabled={loading}>Обновить</Button>
      </div>
      {error && <Alert>{error}</Alert>}
      {loading && !data && <p className="ui-muted">Загрузка данных</p>}
      {data && <OccupancyTable buildings={data.buildings} />}
      <p className="ui-muted">Места в комнатах на ремонте не входят в «Всего мест». Ожидающие подтверждения койки зарезервированы, но не считаются занятыми.</p>
    </div>
  )
}
