import { useEffect } from 'react'
import { Alert, Button, Loading, SectionTitle } from '../../components'
import type { Occupancy } from '../../api/types'
import { useT } from '../../i18n'
import './commandant.css'
import { OccupancyTable } from './OccupancyTable'
import { OccupancyDate } from './OccupancyDate'
import { occPath, useOccDate } from './occDate'
import { useLoad } from './useLoad'

export default function OccupancyTab({ bump }: { bump?: number }) {
  const { t } = useT()
  const day = useOccDate()
  const { data, error, loading, reload } = useLoad<Occupancy>(occPath(day))

  // Живое событие (заезд/решение/ремонт/отметка о прибытии) или запасной опрос: таблица без ручного «Обновить»
  useEffect(() => { if (bump) void reload() }, [bump, reload])
  return (
    <div className="ui-stack">
      <SectionTitle>{t('commandant.occ.title')}</SectionTitle>
      <div className="toolbar">
        <p className="sub">{t('commandant.occ.note')}</p>
        <Button variant="outline" size="small" onClick={reload} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>
      <OccupancyDate shown={data?.date} />
      {error && <Alert>{error}</Alert>}
      {loading && !data && <Loading>{t('commandant.loading')}</Loading>}
      {data && <OccupancyTable buildings={data.buildings} rooms={data.rooms} />}
    </div>
  )
}
