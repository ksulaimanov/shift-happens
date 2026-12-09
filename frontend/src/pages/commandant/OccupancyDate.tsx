import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { AllocationRun } from '../../api/types'
import { Button } from '../../components'
import { useT } from '../../i18n'
import { fmtDate } from './format'
import { setOccDate, useOccDate } from './occDate'

/** Выбор даты для заселённости: сегодня, дата заезда последней загруженной волны или любая дата. */
export function OccupancyDate({ shown }: { shown?: string }) {
  const { t } = useT()
  const day = useOccDate()
  const [runDate, setRunDate] = useState<string | null>(null)
  useEffect(() => {
    const load = () => api<AllocationRun | null>('/api/allocation/latest').then((r) => setRunDate(r?.run_date ?? null), () => undefined)
    load()
    window.addEventListener('sh:data-changed', load)
    return () => window.removeEventListener('sh:data-changed', load)
  }, [])
  return (
    <div className="occdate">
      <label className="occdate__field">
        <span className="ui-field__label">{t('commandant.occdate.label')}</span>
        <input type="date" className="ui-input" value={day || shown || ''} onChange={(e) => setOccDate(e.target.value)} />
      </label>
      <Button size="small" variant={day ? 'outline' : 'primary'} onClick={() => setOccDate('')}>{t('commandant.occdate.today')}</Button>
      {runDate && <Button size="small" variant={day === runDate ? 'primary' : 'outline'} onClick={() => setOccDate(runDate)}>{t('commandant.occdate.run', { date: fmtDate(runDate) })}</Button>}
      {shown && <span className="sub">{t('commandant.occdate.shown', { date: fmtDate(shown) })}</span>}
    </div>
  )
}
