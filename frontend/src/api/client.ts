import { hasKey, tr } from '../i18n'

const TOKEN_KEY = 'sh_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number
  code?: string
  constructor(status: number, message: string, code?: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

/** Бэкенд отдаёт {detail: "..."}, {detail: {code, message}}, {code, message}, {errors: [...]}, а для 422 массив detail. */
function parse(status: number, data: unknown): { message: string; code?: string } {
  const d = data as { detail?: unknown; errors?: unknown; code?: unknown; message?: unknown } | null
  const nested = d && typeof d.detail === 'object' && d.detail !== null && !Array.isArray(d.detail) ? (d.detail as { code?: unknown; message?: unknown }) : null
  const code = typeof d?.code === 'string' ? d.code : typeof nested?.code === 'string' ? nested.code : undefined
  if (d && Array.isArray(d.errors) && d.errors.length) return { message: d.errors.join('. '), code }
  const message = [d?.message, nested?.message, d?.detail].find((m): m is string => typeof m === 'string')
  const fallback = tr(`error.http.${status}`) !== `error.http.${status}` ? tr(`error.http.${status}`) : tr('error.http.other', { status })
  return { message: message ?? fallback, code }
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
    throw new ApiError(0, tr('error.network'))
  }

  const data = await res.json().catch(() => null)
  if (!res.ok) {
    // Просроченный токен: выходим на экран входа (но не на самом логине, там 401 = неверный PIN)
    if (res.status === 401 && token) window.dispatchEvent(new Event('sh:unauthorized'))
    const { message, code } = parse(res.status, data)
    throw new ApiError(res.status, message, code)
  }
  return data as T
}

/** Текст ошибки для экрана: перевод по code, иначе message от сервера. */
export function errorText(e: unknown): string {
  if (e instanceof ApiError && e.code && hasKey(`error.${e.code}`)) return tr(`error.${e.code}`)
  return e instanceof Error ? e.message : tr('error.unknown')
}

/** Данные расселения изменились (загрузка списка, решение коменданта, ремонт, сброс демо): карточки, зависящие от них, обновляются. */
export const notifyDataChanged = () => window.dispatchEvent(new Event('sh:data-changed'))
