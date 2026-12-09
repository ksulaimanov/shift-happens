import type { ReactNode } from 'react'
import { useT } from '../i18n'
import { Button } from './ui'
import { Icon } from './icons'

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

/** Пустой список: что именно пусто и что делать дальше. action: кнопка или ссылка под текстом. */
export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <Cross />
      <p className="empty__title">{title}</p>
      {children && <p className="empty__text">{children}</p>}
      {action && <div className="empty__action">{action}</div>}
    </div>
  )
}

/** Загрузка: индикатор и подпись; без текста показывает общее «Загрузка». */
export function Loading({ children }: { children?: ReactNode }) {
  const { t } = useT()
  return <p className="loading" role="status">{children ?? t('state.loading')}</p>
}

/** Ошибка загрузки: что произошло и кнопка «Повторить». */
export function ErrorState({ title, children, onRetry }: { title?: string; children?: ReactNode; onRetry?: () => void }) {
  const { t } = useT()
  return (
    <div className="error-state" role="alert">
      <span className="error-state__icon"><Icon name="alert" size={32} /></span>
      <p className="error-state__title">{title ?? t('state.errorTitle')}</p>
      {children && <p className="error-state__text">{children}</p>}
      {onRetry && <Button variant="outline" size="small" onClick={onRetry}>{t('state.retry')}</Button>}
    </div>
  )
}
