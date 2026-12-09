import { useCallback, useState } from 'react'
import { AppShell, Icon, useTab } from '../../components'
import { useLiveEvents, type LiveEventType } from '../../hooks/useLiveEvents'
import { useT } from '../../i18n'
import Bell from '../worker/Bell'
import '../worker/worker.css'
import BrigadeTab from './BrigadeTab'
import HandoverTab from './HandoverTab'
import RequestsTab from './RequestsTab'
import './foreman.css'

// Какие живые события перегружают данные активной вкладки (plus demo_reset/poll — всегда)
const RELEVANT: Record<string, LiveEventType[]> = {
  brigade: ['wave_uploaded', 'approval_decided', 'repair_started', 'repair_returned', 'arrival_marked'],
  handover: ['wave_uploaded', 'approval_decided', 'repair_started', 'repair_returned', 'arrival_marked'],
  requests: ['request_changed', 'repair_started', 'repair_returned'],
}

/** Кабинет мастера смены: бригада, пересменка, заявки по комнатам бригады. */
export default function Foreman() {
  const { t } = useT()
  const [epoch, setEpoch] = useState(0) // после сброса демо вкладки создаются заново
  const [bump, setBump] = useState(0) // перезапрос данных активной вкладки по живому событию или запасному опросу

  const nav = [
    { key: 'brigade', label: t('foreman.tab.brigade'), icon: <Icon name="users" size={22} /> },
    { key: 'handover', label: t('foreman.tab.handover'), icon: <Icon name="calendar" size={22} /> },
    { key: 'requests', label: t('foreman.tab.requests'), icon: <Icon name="tool" size={22} /> },
  ]
  const [tab, setTab] = useTab(nav)

  const onLiveEvent = useCallback((type: LiveEventType) => {
    if (type === 'demo_reset') { setEpoch((e) => e + 1); return }
    if (type === 'poll' || RELEVANT[tab]?.includes(type)) setBump((n) => n + 1)
  }, [tab])
  const live = useLiveEvents(onLiveEvent)
  const onBellPoll = useCallback(() => undefined, []) // список заявок уже обновляется по своему bump (poll/SSE)

  return (
    <AppShell nav={nav} active={tab} onChange={setTab} mobile live={live} headerExtra={<Bell onOpenRequest={() => setTab('requests')} onPoll={onBellPoll} />}>
      {tab === 'brigade' && <BrigadeTab key={epoch} bump={bump} />}
      {tab === 'handover' && <HandoverTab key={epoch} bump={bump} />}
      {tab === 'requests' && <RequestsTab key={epoch} bump={bump} />}
    </AppShell>
  )
}
