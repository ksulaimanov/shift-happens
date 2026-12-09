// Заявки, уведомления и сброс демо по контракту docs/api-new.md. Бэкенд отдаёт свои формы
// (room, urgency, commandant_comment, kind...), здесь они приводятся к типам интерфейса.
// Если эндпоинта нет вовсе (FastAPI 404 без code или 405), работает локальный мок в localStorage.
import { ApiError, api } from './client'
import type { AppNotification, MaintenanceRequest, RequestCategory, RequestStatus } from './types'

const MOCK_KEY = 'sh_mock_v1'
type Mock = { requests: MaintenanceRequest[]; notifications: AppNotification[]; seq: number }

const load = (): Mock => {
  try { return JSON.parse(localStorage.getItem(MOCK_KEY) ?? '') as Mock } catch { return { requests: [], notifications: [], seq: 1 } }
}
const save = (m: Mock) => localStorage.setItem(MOCK_KEY, JSON.stringify(m))
const now = () => new Date().toISOString()
const missing = (e: unknown) => e instanceof ApiError && (e.status === 405 || (e.status === 404 && !e.code))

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

type ApiRequest = {
  id: number; camp: string; room: string; author_tabno: string; author_fio: string
  category: string; description: string; urgency: 'normal' | 'urgent'; status: RequestStatus
  assignee: string | null; commandant_comment: string | null; created_at: string; updated_at: string
}
// В интерфейсе категория двери называется door_lock, на бэкенде door
const catIn = (c: string) => (c === 'door' ? 'door_lock' : c) as RequestCategory
const catOut = (c: RequestCategory) => (c === 'door_lock' ? 'door' : c)

// shortcut: бэкенд пока не отдаёт историю статусов, показываем создание и последнее изменение; убрать, когда появится history
const toUi = (r: ApiRequest): MaintenanceRequest => ({
  id: r.id, camp: r.camp, room_number: r.room, corpus: r.room.split('-')[0],
  author: { tabno: r.author_tabno, fio: r.author_fio },
  category: catIn(r.category), description: r.description, urgent: r.urgency === 'urgent',
  status: r.status, assignee: r.assignee, comment: r.commandant_comment, created_at: r.created_at,
  history: [
    { at: r.created_at, status: 'new', by: r.author_fio, comment: null },
    ...(r.status === 'new' ? [] : [{ at: r.updated_at, status: r.status, by: r.assignee ?? '', comment: r.commandant_comment }]),
  ],
})

type ApiNotification = { id: number; kind: string; text: string; payload: string | null; is_read: boolean; created_at: string }
const notifToUi = (n: ApiNotification): AppNotification => {
  let request_id: number | null = null
  try { request_id = (JSON.parse(n.payload ?? 'null') as { request_id?: number } | null)?.request_id ?? null } catch { /* payload не JSON */ }
  return { id: n.id, code: n.kind, text: n.text, read: n.is_read, created_at: n.created_at, request_id }
}

const mine = (tabno: string) => (r: MaintenanceRequest) => r.author.tabno === tabno

export const listRequests = (q: { status?: RequestStatus; urgent?: boolean } = {}) => {
  const qs = new URLSearchParams()
  if (q.status) qs.set('status', q.status)
  return viaApi(async () => (await api<ApiRequest[]>(`/api/requests?${qs}`)).map(toUi).filter((r) => q.urgent === undefined || r.urgent === q.urgent), (m) =>
    m.requests.filter((r) => (!q.status || r.status === q.status) && (q.urgent === undefined || r.urgent === q.urgent)))
}

export const listMyRequests = (tabno: string) =>
  viaApi(async () => (await api<ApiRequest[]>('/api/me/requests')).map(toUi), (m) => m.requests.filter(mine(tabno)))

export const createRequest = (body: { category: RequestCategory; description: string; urgent: boolean }, who: { tabno: string; fio: string; camp: string; room_number: string; corpus: string }) =>
  viaApi(async () => toUi(await api<ApiRequest>('/api/requests', { json: { category: catOut(body.category), description: body.description, urgency: body.urgent ? 'urgent' : 'normal' } })), (m) => {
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
  viaApi(async () => toUi(await api<ApiRequest>(`/api/requests/${id}`, {
    method: 'PATCH',
    json: { status: NEXT[action], ...(body.assignee ? { assignee: body.assignee } : {}), ...(body.comment ? { commandant_comment: body.comment } : {}) },
  })), (m) => {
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
  viaApi(async () => (await api<ApiNotification[]>('/api/me/notifications')).map(notifToUi), (m) => m.notifications)

// read-all на бэкенде нет: отмечаем непрочитанные по одному
export const markRead = (id: number | 'all') =>
  viaApi(async () => {
    const ids = id === 'all' ? (await api<ApiNotification[]>('/api/me/notifications')).filter((n) => !n.is_read).map((n) => n.id) : [id]
    for (const i of ids) await api<unknown>(`/api/me/notifications/${i}/read`, { method: 'POST' })
  }, (m) => {
    m.notifications.forEach((n) => { if (id === 'all' || n.id === id) n.read = true })
  })

export const resetDemo = () =>
  viaApi(() => api<unknown>('/api/admin/reset', { method: 'POST' }), (m) => { m.requests = []; m.notifications = [] })
