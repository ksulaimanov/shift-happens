import { useEffect } from 'react'
import { useT, tdata } from '../../i18n'
import { Alert, Button, Card, Loading, SectionTitle } from '../../components'
import { fmtDate } from './format'
import { useMe } from './useMe'

function Row({ label, value }: { label: string; value: string | null | undefined }) {
  const { t } = useT()
  return <div className="w-row"><dt>{label}</dt><dd>{value || t('worker.notSet')}</dd></div>
}

export default function Home({ refreshKey = 0 }: { refreshKey?: number }) {
  const { t } = useT()
  const { me, error, reload } = useMe()
  // Живое событие (решение по размещению, отметка о прибытии) или опрос: карточки без перезагрузки страницы
  useEffect(() => { if (refreshKey) void reload() }, [refreshKey, reload])
  if (error) return <div className="ui-stack"><Alert>{error}</Alert><Button variant="outline" block onClick={reload}>{t('worker.retry')}</Button></div>
  if (!me) return <Loading>{t('worker.loading')}</Loading>
  const s = me.stay
  return (
    <div className="ui-stack">
      <SectionTitle>{t('worker.home.title')}</SectionTitle>
      <Card title={me.fio}>
        <dl className="w-dl">
          <Row label={t('worker.home.position')} value={me.position} />
          <Row label={t('worker.home.shift')} value={me.shift ? tdata('shift', me.shift) : ''} />
          <Row label={t('worker.home.camp')} value={tdata('camp', s?.camp ?? me.camp ?? '')} />
        </dl>
      </Card>
      {s ? (
        <Card title={t('worker.home.stay')}>
          <dl className="w-dl">
            <Row label={t('worker.home.checkIn')} value={fmtDate(s.check_in)} />
            <Row label={t('worker.home.checkOut')} value={fmtDate(s.check_out)} />
            <Row label={t('worker.home.corpus')} value={s.corpus} />
            <Row label={t('worker.home.room')} value={s.room_number} />
            <Row label={t('worker.home.bed')} value={s.bed_code} />
          </dl>
        </Card>
      ) : (
        <Alert info>{t('worker.home.noStay')}</Alert>
      )}
    </div>
  )
}
