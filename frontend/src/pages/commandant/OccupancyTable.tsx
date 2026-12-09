import { Badge, Table } from '../../components'
import type { Column } from '../../components'
import type { BuildingOccupancy } from '../../api/types'

const COLUMNS: Column<BuildingOccupancy>[] = [
  { key: 'camp', header: 'Лагерь' },
  { key: 'corpus', header: 'Корпус' },
  { key: 'total_beds', header: 'Всего мест', num: true },
  { key: 'occupied', header: 'Занято', num: true },
  { key: 'pending', header: 'Ожидает', num: true, render: (b) => (b.pending > 0 ? <Badge tone="pending">{b.pending}</Badge> : 0) },
  { key: 'free', header: 'Свободно', num: true },
  { key: 'under_repair_beds', header: 'На ремонте (коек)', num: true },
]

/** Таблица по корпусам; колонка лагеря нужна только руководителю (оба лагеря). */
export function OccupancyTable({ buildings, showCamp }: { buildings: BuildingOccupancy[]; showCamp?: boolean }) {
  return (
    <Table
      columns={showCamp ? COLUMNS : COLUMNS.slice(1)}
      rows={buildings}
      rowKey={(b) => `${b.camp}/${b.corpus}`}
      empty="Корпуса не найдены"
    />
  )
}
