const TOKEN_KEY = 'sh_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const STATUS_TEXT: Record<number, string> = {
  401: 'Сессия истекла или данные входа неверны',
  403: 'Недостаточно прав для этого действия',
  404: 'Запись не найдена',
  422: 'Некорректные данные запроса',
  500: 'Внутренняя ошибка сервера',
}

/** Бэкенд отдаёт {detail: "..."} либо {errors: [...]}, а для 422 — массив detail. */
function messageFrom(status: number, data: unknown): string {
  const d = data as { detail?: unknown; errors?: unknown } | null
  if (d && Array.isArray(d.errors) && d.errors.length) return d.errors.join('. ')
  if (d && typeof d.detail === 'string') return d.detail
  return STATUS_TEXT[status] ?? `Ошибка запроса (${status})`
}

type Options = { method?: string; json?: unknown; form?: FormData }

/** Единая точка запросов: Bearer-токен, русские сообщения об ошибках. */
export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.json)
  }

  let res: Response
  try {
    res = await fetch(path, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body })
  } catch {
    throw new ApiError(0, 'Нет связи с сервером. Проверьте подключение к сети лагеря')
  }

  const data = await res.json().catch(() => null)
  if (!res.ok) {
    // Просроченный токен: выходим на экран входа (но не на самом логине, там 401 = неверный PIN)
    if (res.status === 401 && token) window.dispatchEvent(new Event('sh:unauthorized'))
    throw new ApiError(res.status, messageFrom(res.status, data))
  }
  return data as T
}

export const errorText = (e: unknown) => (e instanceof Error ? e.message : 'Неизвестная ошибка')
