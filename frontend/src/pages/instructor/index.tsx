import { AppShell, useTab } from '../../components'

// Заглушка: экраны роли делает отдельный исполнитель в этой папке.
const NAV = [{ key: 'home', label: 'Инструктор' }]

export default function Instructor() {
  const [tab, setTab] = useTab(NAV)
  return <AppShell nav={NAV} active={tab} onChange={setTab}><h2 className="ui-page-title">Инструктор</h2></AppShell>
}
