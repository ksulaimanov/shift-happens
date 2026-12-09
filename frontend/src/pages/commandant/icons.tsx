import type { ReactNode } from 'react'
import type { BedState } from './chessModel'

// Свои линейные значки 24x24, толщина линии 1.5. Цвет берут из currentColor.
const Svg = ({ size = 16, children }: { size?: number; children: ReactNode }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{children}</svg>
)

export const Sun = ({ size }: { size?: number }) => (
  <Svg size={size}><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" /></Svg>
)
export const Moon = ({ size }: { size?: number }) => <Svg size={size}><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" /></Svg>
export const Person = ({ size }: { size?: number }) => <Svg size={size}><circle cx="12" cy="8" r="3.5" /><path d="M4.5 20c.8-4 3.7-6 7.5-6s6.7 2 7.5 6" /></Svg>
export const Clock = ({ size }: { size?: number }) => <Svg size={size}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Svg>
export const Wrench = ({ size }: { size?: number }) => <Svg size={size}><path d="M14.5 6.5a4 4 0 0 0 4.9 4.9L21 9.8a6 6 0 0 1-8.2 5.9L6.5 22 2 17.5l6.3-6.3A6 6 0 0 1 14.2 3L12.6 4.6z" /></Svg>
export const Chevron = ({ open }: { open: boolean }) => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ transform: open ? 'rotate(90deg)' : undefined, transition: 'transform 150ms' }}><path d="M9 6l6 6-6 6" /></svg>
)
export const Close = () => <Svg size={20}><path d="M6 6l12 12M18 6L6 18" /></Svg>

export function StateIcon({ state, size }: { state: BedState; size?: number }) {
  switch (state) {
    case 'day': return <Sun size={size} />
    case 'night': return <Moon size={size} />
    case 'occupied': return <Person size={size} />
    case 'pending': return <Clock size={size} />
    case 'repair': return <Wrench size={size} />
    default: return null
  }
}
