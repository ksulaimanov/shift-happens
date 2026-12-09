import { tr } from '../../i18n'

const KNOWN_TYPE = ['permanent', 'temporary', 'needs_approval']
const KNOWN_REASON = ['repair', 'new_employee', 'overflow', 'female_floor_full']

export const typeLabel = (type: string) => (KNOWN_TYPE.includes(type) ? tr(`commandant.type.${type}`) : type)
export const reasonLabel = (reason: string) => (KNOWN_REASON.includes(reason) ? tr(`commandant.reason.${reason}`) : reason)

export const typeText = (type: string, reason: string | null) =>
  [typeLabel(type), reason ? reasonLabel(reason) : null].filter(Boolean).join(': ')
