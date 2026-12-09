import { useEffect, useState } from 'react'

// Дата, на которую показаны заселённость и шахматка. Пусто: «сегодня» демо-системы.
// Хранится на вкладке и общая для экранов коменданта и руководителя.
const KEY = 'sh_occ_date'
const EVT = 'sh:occ-date'

const read = () => sessionStorage.getItem(KEY) ?? ''

export function setOccDate(day: string) {
  if (day) sessionStorage.setItem(KEY, day)
  else sessionStorage.removeItem(KEY)
  window.dispatchEvent(new Event(EVT))
}

export function useOccDate(): string {
  const [day, setDay] = useState(read)
  useEffect(() => {
    const on = () => setDay(read())
    window.addEventListener(EVT, on)
    return () => window.removeEventListener(EVT, on)
  }, [])
  return day
}

export function occPath(day: string, camp?: string) {
  const p = new URLSearchParams()
  if (camp) p.set('camp', camp)
  if (day) p.set('date', day)
  const q = p.toString()
  return `/api/occupancy${q ? `?${q}` : ''}`
}
