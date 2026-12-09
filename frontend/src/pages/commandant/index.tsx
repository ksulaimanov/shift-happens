import { AppShell, useTab } from '../../components'

// Заглушка: экраны роли делает отдельный исполнитель в этой папке.
const NAV = [{ key: 'home', label: 'Комендант' }]

export default function Commandant() {
  const [tab, setTab] = useTab(NAV)
  return <AppShell nav={NAV} active={tab} onChange={setTab}><h2 className="ui-page-title">Комендант</h2></AppShell>
}
