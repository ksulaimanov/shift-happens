import type { ReactNode } from 'react'

export type SegOption<T extends string> = { value: T; label: ReactNode; ariaLabel?: string }

/** Группа переключателей-таблеток: один выбранный вариант (aria-pressed). */
export function Segmented<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: SegOption<T>[]; onChange: (v: T) => void }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" className="seg__btn" aria-pressed={o.value === value} aria-label={o.ariaLabel} onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  )
}
