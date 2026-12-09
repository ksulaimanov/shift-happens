import { useAuth } from '../../auth'
import { AppShell, Card, EmptyState, SectionTitle } from '../../components'
import { hasKey, useT } from '../../i18n'
import './foreman.css'

/** Экран для ролей без собственных страниц (мастер смены): данные входа и пояснение. */
export default function Foreman() {
  const { user } = useAuth()
  const { t } = useT()
  const roleKey = `role.${user?.role}`
  const rows: [string, string][] = [
    [t('foreman.fio'), user?.fio ?? ''],
    [t('foreman.role'), hasKey(roleKey) ? t(roleKey) : (user?.role ?? '')],
    [t('foreman.camp'), user?.camp ?? t('shell.bothCamps')],
    [t('foreman.tabno'), user?.tabno ?? ''],
  ]
  return (
    <AppShell nav={[{ key: 'home', label: t('foreman.title') }]} active="home" onChange={() => {}} mobile>
      <div className="ui-stack">
        <SectionTitle>{t('foreman.title')}</SectionTitle>
        <Card>
          <dl className="f-rows">
            {rows.map(([k, v]) => <div key={k} className="f-row"><dt>{k}</dt><dd>{v}</dd></div>)}
          </dl>
        </Card>
        <EmptyState title={t('foreman.emptyTitle')}>{t('foreman.emptyText')}</EmptyState>
      </div>
    </AppShell>
  )
}
