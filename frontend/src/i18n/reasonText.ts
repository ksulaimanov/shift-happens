// Причины расселения и уведомления по коду с бэкенда; словари в reasons.ts
import { hasKey, tr } from './index'

type Item = { reason?: string | null; reason_code?: string | null; reason_params?: Record<string, string | number | boolean | null> }

/** Причина на языке интерфейса; нет кода или перевода для него: исходный reason с бэкенда. */
export function reasonText(item: Item): string {
  const code = item.reason_code
  if (!code || (code !== 'choice' && !hasKey(`reason.${code}`))) return item.reason ?? ''
  const raw = item.reason_params ?? {}
  const p: Record<string, string | number> = {}
  for (const [k, v] of Object.entries(raw)) p[k] = v === null || typeof v === 'boolean' ? '' : v
  if (p.pref === 'подразделения') p.pref = tr('reason.deptWord')
  if (typeof p.shift === 'string') p.shift = tr(`reason.shift.${p.shift}`)
  if (typeof p.camp === 'string') p.camp = tr(`reason.camp.${p.camp}`)
  const parts = code === 'choice' ? [] : [tr(`reason.${code}`, p)]
  if (raw.corpus && raw.department) parts.push(tr('reason.part.corpus', p))
  if (raw.colleagues) parts.push(tr('reason.part.colleagues'))
  if (typeof raw.filled === 'number') parts.push(tr('reason.part.filled', p))
  if (code === 'choice' && parts.length === 0) parts.push(tr('reason.part.free'))
  return parts.filter(Boolean).join('; ')
}

/** Текст уведомления вахтовику по reason_code; нет перевода: text с бэкенда. */
export function notificationText(n: { text: string; reason_code?: string | null; reason_params?: Record<string, string | number | boolean | null> }): string {
  const raw = n.reason_code
  if (!raw || !hasKey(`notification.${raw}`)) return n.text
  // Нет места (bed_code null): отдельный текст notification.<код>_no_bed, если он есть
  const code = n.reason_params?.bed_code === null && hasKey(`notification.${raw}_no_bed`) ? `${raw}_no_bed` : raw
  const p: Record<string, string | number> = {}
  for (const [k, v] of Object.entries(n.reason_params ?? {})) p[k] = v === null || typeof v === 'boolean' ? '' : v
  if (typeof p.status === 'string') p.status = tr(`request.status.${p.status}`)
  return tr(`notification.${code}`, p)
}
