import type { AllocationRun } from '../../api/types'
import { Alert, Loading, Table } from '../../components'
import { useT } from '../../i18n'
import { reasonText } from '../../i18n/reasonText'
import { useLoad } from './useLoad'

/** Не хватило мест по последней загрузке списка, оба лагеря: уведомление руководителю. */
export function LatestUnplaced() {
  const { t } = useT()
  const { data, error, loading } = useLoad<AllocationRun | null>('/api/allocation/latest')
  return (
    <div className="ui-stack">
      <h3 className="block-title">{t('commandant.unplaced.title')}</h3>
      {error && <Alert info>{error}</Alert>}
      {loading && !data && <Loading>{t('commandant.loading')}</Loading>}
      {!loading && !error && !data && <p className="sub">{t('commandant.unplaced.noRun')}</p>}
      {data && (
        <>
          <p className="sub">{t('commandant.unplaced.last', { file: data.wave_file ?? '' })}</p>
          <Table
            columns={[
              { key: 'fio', header: t('commandant.col.fio') },
              { key: 'tabno', header: t('commandant.col.tabno') },
              { key: 'reason', header: t('commandant.col.reason'), render: (u) => reasonText(u) },
            ]}
            rows={data.unplaced}
            rowKey={(u) => `${u.tabno}/${u.code}`}
            empty={t('commandant.unplaced.none')}
          />
        </>
      )}
    </div>
  )
}
