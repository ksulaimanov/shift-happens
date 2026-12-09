import { useEffect, useState } from 'react'
import { listRequests } from '../../api/requests'
import { AppShell, useTab } from '../../components'
import { useT } from '../../i18n'
import ApprovalsTab from './ApprovalsTab'
import ChessTab from './ChessTab'
import OccupancyTab from './OccupancyTab'
import RequestsTab from './RequestsTab'
import UploadTab from './UploadTab'

export default function Commandant() {
  const { t } = useT()
  const [newCount, setNewCount] = useState(0)
  const [epoch, setEpoch] = useState(0) // после сброса демо вкладки создаются заново
  const [notice, setNotice] = useState<string | null>(null)

  const NAV = [
    { key: 'upload', label: t('commandant.tab.upload') },
    { key: 'approvals', label: t('commandant.tab.approvals') },
    { key: 'chess', label: t('commandant.tab.chess') },
    { key: 'occupancy', label: t('commandant.tab.occupancy') },
    { key: 'requests', label: t('commandant.tab.requests') + (newCount > 0 ? ` (${newCount})` : '') },
  ]
  const [tab, setTab] = useTab(NAV)

  // Счётчик новых заявок на вкладке: опрос раз в 30 секунд, на вкладке заявок его ведёт сама вкладка
  useEffect(() => {
    if (tab === 'requests') return
    const load = () => listRequests().then((l) => setNewCount(l.filter((r) => r.status === 'new').length), () => undefined)
    void load()
    const id = setInterval(() => void load(), 30000)
    return () => clearInterval(id)
  }, [tab, epoch])
  useEffect(() => { if (tab !== 'upload') setNotice(null) }, [tab])

  return (
    <AppShell nav={NAV} active={tab} onChange={setTab}>
      {tab === 'upload' && <UploadTab key={epoch} notice={notice} onReset={() => { setEpoch((e) => e + 1); setNewCount(0); setNotice(t('commandant.reset.done')) }} />}
      {tab === 'approvals' && <ApprovalsTab key={epoch} />}
      {tab === 'chess' && <ChessTab key={epoch} />}
      {tab === 'occupancy' && <OccupancyTab key={epoch} />}
      {tab === 'requests' && <RequestsTab key={epoch} onCount={setNewCount} />}
    </AppShell>
  )
}
