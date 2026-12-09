import type { ReactNode } from 'react'

/** Плюс в квадрате: фирменная метка геосетки. */
export const Cross = () => <span className="cross" aria-hidden="true" />

/** Заголовок раздела: оранжевая подпись капсом, линия и три плюса. */
export function SectionTitle({ children }: { children: ReactNode }) {
  return (
    <div className="sec">
      <h2 className="sec__title">{children}</h2>
      <div className="sec__decor" aria-hidden="true"><Cross /><Cross /><Cross /></div>
    </div>
  )
}

/** Пустой список: что именно пусто и что делать дальше. */
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <p className="empty__title">{title}</p>
      {children && <p className="empty__text">{children}</p>}
    </div>
  )
}

export const Loading = ({ children }: { children: ReactNode }) => <p className="loading" role="status">{children}</p>
