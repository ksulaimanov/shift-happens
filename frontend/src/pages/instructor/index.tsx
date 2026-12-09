import { useCallback, useState } from 'react'
import { AppShell, useTab } from '../../components'
import { useLiveEvents, type LiveEventType } from '../../hooks/useLiveEvents'
import { useT } from '../../i18n'
import Today from './Today'
import './instructor.css'

const RELEVANT: LiveEventType[] = ['booking_changed', 'attendance_marked', 'demo_reset', 'poll']

export default function Instructor() {
  const { t } = useT()
  const nav = [{ key: 'today', label: t('instructor.nav') }]
  const [tab, setTab] = useTab(nav)
  const [bump, setBump] = useState(0)
  const onLiveEvent = useCallback((type: LiveEventType) => { if (RELEVANT.includes(type)) setBump((n) => n + 1) }, [])
  const live = useLiveEvents(onLiveEvent)
  return <AppShell nav={nav} active={tab} onChange={setTab} mobile live={live}><Today bump={bump} /></AppShell>
}
