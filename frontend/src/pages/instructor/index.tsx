import { AppShell, useTab } from '../../components'
import { useT } from '../../i18n'
import Today from './Today'
import './instructor.css'

export default function Instructor() {
  const { t } = useT()
  const nav = [{ key: 'today', label: t('instructor.nav') }]
  const [tab, setTab] = useTab(nav)
  return <AppShell nav={nav} active={tab} onChange={setTab} mobile><Today /></AppShell>
}
