import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'
import { useT } from '../i18n'

const cx = (...a: (string | false | undefined)[]) => a.filter(Boolean).join(' ')

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'outline' | 'danger'
  size?: 'small' | 'normal' | 'large'
  block?: boolean
}

export function Button({ variant = 'primary', size = 'normal', block, className, type = 'button', ...rest }: ButtonProps) {
  return (
    <button
      type={type}
      className={cx('ui-btn', `ui-btn--${variant}`, size !== 'normal' && `ui-btn--${size}`, block && 'ui-btn--block', className)}
      {...rest}
    />
  )
}

type InputProps = InputHTMLAttributes<HTMLInputElement> & { label?: string; error?: string; helper?: string }

export function Input({ label, error, helper, className, id, ...rest }: InputProps) {
  const field = (
    <label className={cx('ui-field', error && 'ui-field--error', className)} htmlFor={id}>
      {label && <span className="ui-field__label">{label}</span>}
      <input id={id} className="ui-input" aria-invalid={error ? true : undefined} {...rest} />
      {error ? <span className="ui-field__error">{error}</span> : helper ? <span className="ui-field__helper">{helper}</span> : null}
    </label>
  )
  return field
}

export function Card({ title, soft, children, className }: { title?: string; soft?: boolean; children: ReactNode; className?: string }) {
  return (
    <section className={cx('ui-card', soft && 'ui-card--soft', className)}>
      {title && <h3 className="ui-card__title">{title}</h3>}
      {children}
    </section>
  )
}

/** Карточка KPI: подпись, число шрифтом Lato, пояснение. */
export function StatCard({ label, value, unit, caption, tone = 'light' }: { label: string; value: ReactNode; unit?: string; caption?: string; tone?: 'light' | 'yellow' | 'dark' }) {
  return (
    <div className={cx('ui-stat', tone !== 'light' && `ui-stat--${tone}`)}>
      <div className="ui-stat__label">{label}</div>
      <div className="ui-stat__value">{value}{unit && <span className="ui-stat__unit">{unit}</span>}</div>
      {caption && <div className="ui-stat__caption">{caption}</div>}
    </div>
  )
}

export function Badge({ tone = 'neutral', children }: { tone?: 'norma' | 'avariya' | 'pending' | 'neutral'; children: ReactNode }) {
  return <span className={`ui-badge ui-badge--${tone}`}>{children}</span>
}

export type Column<T> = { key: string; header: string; render?: (row: T) => ReactNode; num?: boolean }

export function Table<T>({ columns, rows, rowKey, empty }: { columns: Column<T>[]; rows: T[]; rowKey: (row: T) => string | number; empty?: string }) {
  const { t } = useT()
  return (
    <div className="ui-table-wrap">
      <table className="ui-table">
        <thead>
          <tr>{columns.map((c) => <th key={c.key} className={c.num ? 'num' : undefined}>{c.header}</th>)}</tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={columns.length} className="ui-table__empty">{empty ?? t('table.empty')}</td></tr>
          ) : (
            rows.map((r) => (
              <tr key={rowKey(r)}>
                {columns.map((c) => (
                  <td key={c.key} className={c.num ? 'num' : undefined}>
                    {c.render ? c.render(r) : String((r as Record<string, unknown>)[c.key] ?? '')}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  )
}

export function Alert({ children, info }: { children: ReactNode; info?: boolean }) {
  return <div role={info ? 'status' : 'alert'} className={cx('ui-alert', info && 'ui-alert--info')}>{children}</div>
}
