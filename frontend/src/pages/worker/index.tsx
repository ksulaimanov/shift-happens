import { useCallback, useState } from 'react'
import { AppShell, useTab } from '../../components'
import { useLiveEvents, type LiveEventType } from '../../hooks/useLiveEvents'
import { useT } from '../../i18n'
import Bell from './Bell'
import Home from './Home'
import { Icon } from './icons'
import Requests from './Requests'
import Sport from './Sport'
import './worker.css'

// Какие живые события перегружают данные активной вкладки
const RELEVANT: Record<string, LiveEventType[]> = {
  home: ['approval_decided', 'arrival_marked'],
  sport: ['booking_changed', 'attendance_marked'],
  requests: ['request_changed'],
}

export default function Worker() {
  const { t } = useT()
  const nav = [
    { key: 'home', label: t('worker.nav.home'), icon: <Icon name="home" /> },
    { key: 'sport', label: t('worker.nav.sport'), icon: <Icon name="sport" /> },
    { key: 'requests', label: t('worker.nav.requests'), icon: <Icon name="requests" /> },
  ]
  const [tab, setTab] = useTab(nav)
  const [polls, setPolls] = useState(0) // каждый опрос уведомлений обновляет и данные активной вкладки
  const onPoll = useCallback(() => setPolls((n) => n + 1), [])
  const onLiveEvent = useCallback((type: LiveEventType) => {
    if (type === 'demo_reset' || type === 'poll' || RELEVANT[tab]?.includes(type)) setPolls((n) => n + 1)
  }, [tab])
  const live = useLiveEvents(onLiveEvent)
  return (
    <AppShell nav={nav} active={tab} onChange={setTab} mobile live={live} headerExtra={<Bell onOpenRequest={() => setTab('requests')} onPoll={onPoll} />}>
      {tab === 'sport' ? <Sport refreshKey={polls} /> : tab === 'requests' ? <Requests refreshKey={polls} /> : <Home refreshKey={polls} />}
    </AppShell>
  )
}
