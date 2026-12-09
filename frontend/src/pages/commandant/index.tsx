import { AppShell, useTab } from '../../components'
import ApprovalsTab from './ApprovalsTab'
import OccupancyTab from './OccupancyTab'
import UploadTab from './UploadTab'

const NAV = [
  { key: 'upload', label: 'Загрузка списка' },
  { key: 'approvals', label: 'Подтверждения' },
  { key: 'occupancy', label: 'Заселённость' },
]

export default function Commandant() {
  const [tab, setTab] = useTab(NAV)
  return (
    <AppShell nav={NAV} active={tab} onChange={setTab}>
      {tab === 'upload' && <UploadTab />}
      {tab === 'approvals' && <ApprovalsTab />}
      {tab === 'occupancy' && <OccupancyTab />}
    </AppShell>
  )
}
