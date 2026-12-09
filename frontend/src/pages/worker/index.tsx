import { AppShell, useTab } from '../../components'
import Home from './Home'
import Sport from './Sport'
import './worker.css'

const NAV = [{ key: 'home', label: 'Моя вахта' }, { key: 'sport', label: 'Спорт' }]

export default function Worker() {
  const [tab, setTab] = useTab(NAV)
  return (
    <AppShell nav={NAV} active={tab} onChange={setTab} mobile>
      {tab === 'sport' ? <Sport /> : <Home />}
    </AppShell>
  )
}
