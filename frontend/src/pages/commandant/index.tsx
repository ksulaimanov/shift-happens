import { useEffect, useState } from 'react'
import { listRequests } from '../../api/requests'
import { AppShell, Icon, useTab } from '../../components'
import { useT } from '../../i18n'
import ApprovalsTab from './ApprovalsTab'
import ChessTab from './ChessTab'
import OccupancyTab from './OccupancyTab'
import RequestsTab from './RequestsTab'
import UploadTab from './UploadTab'
import { setOccDate } from './occDate'

export default function Commandant() {
  const { t } = useT()
  const [newCount, setNewCount] = useState(0)
  const [epoch, setEpoch] = useState(0) // после сброса демо вкладки создаются заново
  const [notice, setNotice] = useState<string | null>(null)
  const [apprNotice, setApprNotice] = useState<string | null>(null) // итог постановки комнаты на ремонт, виден на «Подтверждениях»

  const nav = (key: string, icon: Parameters<typeof Icon>[0]['name'], suffix = '') =>
    ({ key, label: t(`commandant.tab.${key}`) + suffix, short: t(`commandant.tab.${key}.short`) + suffix, icon: <Icon name={icon} size={22} /> })
  const NAV = [
    nav('upload', 'upload'),
    nav('approvals', 'check'),
    nav('chess', 'bed'),
    nav('occupancy', 'building'),
    nav('requests', 'tool', newCount > 0 ? ` (${newCount})` : ''),
  ]
  const [tab, setTab, arg] = useTab(NAV)

  // Счётчик новых заявок на вкладке: опрос раз в 30 секунд, на вкладке заявок его ведёт сама вкладка
  useEffect(() => {
    if (tab === 'requests') return
    const load = () => listRequests().then((l) => setNewCount(l.filter((r) => r.status === 'new').length), () => undefined)
    void load()
    const id = setInterval(() => void load(), 30000)
    return () => clearInterval(id)
  }, [tab, epoch])
  useEffect(() => { if (tab !== 'upload') setNotice(null); if (tab !== 'approvals') setApprNotice(null) }, [tab])

  return (
    <AppShell nav={NAV} active={tab} onChange={setTab}>
      {tab === 'upload' && <UploadTab key={epoch} notice={notice} onReset={() => { setOccDate(''); setEpoch((e) => e + 1); setNewCount(0); setNotice(t('commandant.reset.done')) }} />}
      {tab === 'approvals' && <ApprovalsTab key={epoch} notice={apprNotice} />}
      {tab === 'chess' && <ChessTab key={epoch} onOpenRequest={(id) => setTab(`requests/${id}`)} />}
      {tab === 'occupancy' && <OccupancyTab key={epoch} />}
      {tab === 'requests' && (
        <RequestsTab
          key={epoch} onCount={setNewCount} focusId={arg ? Number(arg) || null : null}
          onRepaired={(r) => { setApprNotice(t('commandant.req.repair.done', { room: r.room_number, id: r.request.id, moved: r.moved.length, unplaced: r.unplaced.length })); setTab('approvals') }}
        />
      )}
    </AppShell>
  )
}
