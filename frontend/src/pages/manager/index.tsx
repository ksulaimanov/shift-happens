import { AppShell, useTab } from '../../components'

// Заглушка: экраны роли делает отдельный исполнитель в этой папке.
const NAV = [{ key: 'home', label: 'Руководитель' }]

export default function Manager() {
  const [tab, setTab] = useTab(NAV)
  return <AppShell nav={NAV} active={tab} onChange={setTab}><h2 className="ui-page-title">Руководитель</h2></AppShell>
}
