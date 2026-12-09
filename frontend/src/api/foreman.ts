// Мастер смены (foreman): бригада, пересменка, явка (docs/api-new.md, «Мастер (foreman) и живые события»).
import { api } from './client'
import type { ArrivalStatus, Brigade } from './types'

export const getBrigade = (date?: string) => api<Brigade>(`/api/foreman/brigade${date ? `?date=${encodeURIComponent(date)}` : ''}`)

export const markArrival = (stayId: number, status: Exclude<ArrivalStatus, null>, comment?: string) =>
  api<{ stay_id: number; arrival_status: ArrivalStatus }>(`/api/foreman/arrivals/${stayId}`, {
    method: 'POST',
    json: { status, ...(comment?.trim() ? { comment: comment.trim() } : {}) },
  })
