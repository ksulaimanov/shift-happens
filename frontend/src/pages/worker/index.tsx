import { useCallback, useState } from 'react'
import { AppShell, useTab } from '../../components'
import { useT } from '../../i18n'
import Bell from './Bell'
import Home from './Home'
import { Icon } from './icons'
import Requests from './Requests'
import Sport from './Sport'
import './worker.css'

export default function Worker() {
  const { t } = useT()
  const nav = [
    { key: 'home', label: t('worker.nav.home'), icon: <Icon name="home" /> },
    { key: 'sport', label: t('worker.nav.sport'), icon: <Icon name="sport" /> },
    { key: 'requests', label: t('worker.nav.requests'), icon: <Icon name="requests" /> },
  ]
  const [tab, setTab] = useTab(nav)
  const [polls, setPolls] = useState(0) // каждый опрос уведомлений обновляет и список заявок
  const onPoll = useCallback(() => setPolls((n) => n + 1), [])
  return (
    <AppShell nav={nav} active={tab} onChange={setTab} mobile headerExtra={<Bell onOpenRequest={() => setTab('requests')} onPoll={onPoll} />}>
      {tab === 'sport' ? <Sport /> : tab === 'requests' ? <Requests refreshKey={polls} /> : <Home />}
    </AppShell>
  )
}
