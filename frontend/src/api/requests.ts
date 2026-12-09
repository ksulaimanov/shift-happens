// Заявки, уведомления и сброс демо по контракту docs/api-new.md. Бэкенд отдаёт свои формы
// (room, urgency, commandant_comment, kind...), здесь они приводятся к типам интерфейса.
import { api } from './client'
import type { AppNotification, MaintenanceRequest, RequestCategory, RequestStatus, RoomRepairResult } from './types'

type ApiRequest = {
  id: number; camp: string; room: string; author_tabno: string; author_fio: string
  category: string; description: string; urgency: 'normal' | 'urgent'; status: RequestStatus
  assignee: string | null; commandant_comment: string | null; created_at: string; updated_at: string
  history: { status: RequestStatus; comment: string | null; changed_by: string; changed_by_fio?: string | null; created_at: string }[]
}
// В интерфейсе категория двери называется door_lock, на бэкенде door
const catIn = (c: string) => (c === 'door' ? 'door_lock' : c) as RequestCategory
const catOut = (c: RequestCategory) => (c === 'door_lock' ? 'door' : c)

const toUi = (r: ApiRequest): MaintenanceRequest => ({
  id: r.id, camp: r.camp, room_number: r.room, corpus: r.room.split('-')[0],
  author: { tabno: r.author_tabno, fio: r.author_fio },
  category: catIn(r.category), description: r.description, urgent: r.urgency === 'urgent',
  status: r.status, assignee: r.assignee, comment: r.commandant_comment, created_at: r.created_at,
  history: r.history.map((h) => ({ at: h.created_at, status: h.status, by: h.changed_by, byFio: h.changed_by_fio ?? null, comment: h.comment })),
})

type ApiNotification = {
  id: number; kind: string; text: string; payload: string | null; is_read: boolean; created_at: string
  reason_code: string | null; reason_params: Record<string, string | number | boolean | null>
}
const notifToUi = (n: ApiNotification): AppNotification => {
  let request_id: number | null = null
  try { request_id = (JSON.parse(n.payload ?? 'null') as { request_id?: number } | null)?.request_id ?? null } catch { /* payload не JSON */ }
  return { id: n.id, code: n.kind, text: n.text, read: n.is_read, created_at: n.created_at, request_id, reason_code: n.reason_code, reason_params: n.reason_params }
}

export const listRequests = async (q: { status?: RequestStatus; urgent?: boolean } = {}) => {
  const qs = new URLSearchParams()
  if (q.status) qs.set('status', q.status)
  return (await api<ApiRequest[]>(`/api/requests?${qs}`)).map(toUi).filter((r) => q.urgent === undefined || r.urgent === q.urgent)
}

export const listMyRequests = async () => (await api<ApiRequest[]>('/api/me/requests')).map(toUi)

// Заявки по комнатам бригады мастера (не только поданные самими её членами) — docs/api-new.md
export const listBrigadeRequests = async () => (await api<ApiRequest[]>('/api/foreman/requests')).map(toUi)

// for_tabno: только для роли foreman — заявка подаётся за сотрудника бригады, у worker игнорируется
export const createRequest = async (body: { category: RequestCategory; description: string; urgent: boolean; for_tabno?: string }) =>
  toUi(await api<ApiRequest>('/api/requests', {
    json: {
      category: catOut(body.category), description: body.description, urgency: body.urgent ? 'urgent' : 'normal',
      ...(body.for_tabno ? { for_tabno: body.for_tabno } : {}),
    },
  }))

type Action = 'take' | 'done' | 'reject'
const NEXT: Record<Action, RequestStatus> = { take: 'in_progress', done: 'done', reject: 'rejected' }

/** take: {assignee}; done: {}; reject: {comment}. */
export const actOnRequest = async (id: number, action: Action, body: { assignee?: string; comment?: string }) =>
  toUi(await api<ApiRequest>(`/api/requests/${id}`, {
    method: 'PATCH',
    json: { status: NEXT[action], ...(body.assignee ? { assignee: body.assignee } : {}), ...(body.comment ? { commandant_comment: body.comment } : {}) },
  }))

export const listNotifications = async () => (await api<ApiNotification[]>('/api/me/notifications')).map(notifToUi)

// read-all на бэкенде нет: отмечаем непрочитанные по одному
export const markRead = async (id: number | 'all') => {
  const ids = id === 'all' ? (await api<ApiNotification[]>('/api/me/notifications')).filter((n) => !n.is_read).map((n) => n.id) : [id]
  for (const i of ids) await api<unknown>(`/api/me/notifications/${i}/read`, { method: 'POST' })
}

export const resetDemo = () => api<unknown>('/api/admin/reset', { method: 'POST' })

/** Ставит комнату заявки на ремонт, жильцам создаёт временные места в П4 (ждут подтверждения коменданта). */
export const repairRoom = async (id: number): Promise<RoomRepairResult> => {
  const r = await api<Omit<RoomRepairResult, 'request'> & { request: ApiRequest }>(`/api/requests/${id}/room-repair`, { method: 'POST' })
  return { ...r, request: toUi(r.request) }
}
