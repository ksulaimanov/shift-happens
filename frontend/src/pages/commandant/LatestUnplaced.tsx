import type { AllocationRun } from '../../api/types'
import { Alert, Table } from '../../components'
import { useLoad } from './useLoad'

/** Не хватило мест по последней загрузке списка, оба лагеря: уведомление руководителю. */
export function LatestUnplaced() {
  const { data, error, loading } = useLoad<AllocationRun>('/api/allocation/latest')
  return (
    <div className="ui-stack">
      <h3 className="ui-card__title" style={{ margin: 0 }}>Не хватило мест</h3>
      {error && <Alert info>{error}</Alert>}
      {loading && !data && <p className="ui-muted">Загрузка данных</p>}
      {data && (
        <>
          <p className="ui-muted" style={{ margin: 0 }}>Последняя загрузка: файл {data.wave_file}. Список обновляется после каждой загрузки.</p>
          <Table
            columns={[
              { key: 'fio', header: 'ФИО' },
              { key: 'tabno', header: 'Таб. №' },
              { key: 'reason', header: 'Причина' },
            ]}
            rows={data.unplaced}
            rowKey={(u) => `${u.tabno}/${u.code}`}
            empty="Все сотрудники из списка размещены"
          />
        </>
      )}
    </div>
  )
}
