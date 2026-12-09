// Единый набор линейных иконок: сетка 24, толщина 1.5, цвет от currentColor.
const PATHS = {
  home: 'M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z',
  sport: 'M6.5 6.5v11M17.5 6.5v11M3.5 9v6M20.5 9v6M6.5 12h11',
  requests: 'M9 3.5h6V7H9zM9 5.25H6a1 1 0 0 0-1 1V20a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V6.25a1 1 0 0 0-1-1h-3M9 14l2 2 4-4',
  bell: 'M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15zM10 21h4',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  chevron: 'M6 9l6 6 6-6',
  plumbing: 'M12 3.5s6 6.2 6 10.5a6 6 0 0 1-12 0c0-4.3 6-10.5 6-10.5z',
  electricity: 'M13 3L5 13.5h6L10 21l8-10.5h-6z',
  heating: 'M4 7h16v10H4zM8 7v10M12 7v10M16 7v10M6 17v3M18 17v3',
  door_lock: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 14.5v2',
  furniture: 'M8 4h8a1 1 0 0 1 1 1v7H7V5a1 1 0 0 1 1-1zM5 12h14v3H5zM7 15v5M17 15v5',
  other: 'M12 5v14M5 12h14',
} as const

export type IconName = keyof typeof PATHS

export function Icon({ name, size = 24 }: { name: IconName; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} />
    </svg>
  )
}
