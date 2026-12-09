// Заявки, уведомления и сброс демо. Пока бэкенд не отдаёт эти эндпоинты (404/405),
// работает локальный мок в localStorage с тем же контрактом: ничего переключать не нужно,
// когда эндпоинты появятся. Контракт: docs/frontend-needs.md
import { ApiError, api } from './client'
import type { AppNotification, MaintenanceRequest, RequestCategory, RequestStatus } from './types'

const MOCK_KEY = 'sh_mock_v1'
type Mock = { requests: MaintenanceRequest[]; notifications: AppNotification[]; seq: number }

const load = (): Mock => {
  try { return JSON.parse(localStorage.getItem(MOCK_KEY) ?? '') as Mock } catch { return { requests: [], notifications: [], seq: 1 } }
}
const save = (m: Mock) => localStorage.setItem(MOCK_KEY, JSON.stringify(m))
const now = () => new Date().toISOString()
const missing = (e: unknown) => e instanceof ApiError && (e.status === 404 || e.status === 405)

/** Реальный вызов; если эндпоинта ещё нет, мок. */
async function viaApi<T>(real: () => Promise<T>, mock: (m: Mock) => T): Promise<T> {
  try { return await real() } catch (e) {
    if (!missing(e)) throw e
    const m = load()
    const out = mock(m)
    save(m)
    return out
  }
}

const mine = (tabno: string) => (r: MaintenanceRequest) => r.author.tabno === tabno

export const listRequests = (q: { status?: RequestStatus; urgent?: boolean } = {}) => {
  const qs = new URLSearchParams()
  if (q.status) qs.set('status', q.status)
  if (q.urgent !== undefined) qs.set('urgent', String(q.urgent))
  return viaApi(() => api<MaintenanceRequest[]>(`/api/requests?${qs}`), (m) =>
    m.requests.filter((r) => (!q.status || r.status === q.status) && (q.urgent === undefined || r.urgent === q.urgent)))
}

export const listMyRequests = (tabno: string) =>
  viaApi(() => api<MaintenanceRequest[]>('/api/me/requests'), (m) => m.requests.filter(mine(tabno)))

export const createRequest = (body: { category: RequestCategory; description: string; urgent: boolean }, who: { tabno: string; fio: string; camp: string; room_number: string; corpus: string }) =>
  viaApi(() => api<MaintenanceRequest>('/api/requests', { json: body }), (m) => {
    const r: MaintenanceRequest = {
      id: m.seq++, camp: who.camp, room_number: who.room_number, corpus: who.corpus,
      author: { tabno: who.tabno, fio: who.fio }, ...body, status: 'new', assignee: null, comment: null,
      created_at: now(), history: [{ at: now(), status: 'new', by: who.fio, comment: null }],
    }
    m.requests.unshift(r)
    return r
  })

type Action = 'take' | 'done' | 'reject'
const NEXT: Record<Action, RequestStatus> = { take: 'in_progress', done: 'done', reject: 'rejected' }
const NOTE: Record<Action, string> = { take: 'request_in_progress', done: 'request_done', reject: 'request_rejected' }

/** take: {assignee}; done: {}; reject: {comment}. */
export const actOnRequest = (id: number, action: Action, body: { assignee?: string; comment?: string }, by: string) =>
  viaApi(() => api<MaintenanceRequest>(`/api/requests/${id}/${action}`, { json: body }), (m) => {
    const r = m.requests.find((x) => x.id === id)
    if (!r) throw new ApiError(404, 'Заявка не найдена', 'request_not_found')
    r.status = NEXT[action]
    if (body.assignee) r.assignee = body.assignee
    if (body.comment) r.comment = body.comment
    r.history.push({ at: now(), status: r.status, by, comment: body.comment ?? body.assignee ?? null })
    m.notifications.unshift({ id: m.seq++, code: NOTE[action], text: String(r.id), read: false, created_at: now(), request_id: r.id })
    return r
  })

export const listNotifications = () =>
  viaApi(() => api<AppNotification[]>('/api/notifications'), (m) => m.notifications)

export const markRead = (id: number | 'all') =>
  viaApi(() => api<unknown>(id === 'all' ? '/api/notifications/read-all' : `/api/notifications/${id}/read`, { method: 'POST' }), (m) => {
    m.notifications.forEach((n) => { if (id === 'all' || n.id === id) n.read = true })
  })

export const resetDemo = () =>
  viaApi(() => api<unknown>('/api/admin/reset', { method: 'POST' }), (m) => { m.requests = []; m.notifications = [] })
