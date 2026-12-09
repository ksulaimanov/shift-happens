import { AppShell, useTab } from '../../components'
import Today from './Today'
import './instructor.css'

const NAV = [{ key: 'today', label: 'Занятия' }]

export default function Instructor() {
  const [tab, setTab] = useTab(NAV)
  return <AppShell nav={NAV} active={tab} onChange={setTab} mobile><Today /></AppShell>
}
