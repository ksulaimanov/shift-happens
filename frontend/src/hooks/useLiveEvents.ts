import { useEffect, useRef, useState } from 'react'
import { tokenStore } from '../api/client'

// Типы живых событий по контракту docs/api-new.md («Мастер (foreman) и живые события»).
// "poll" — служебный тип, его шлёт запасной опрос раз в 30 с, независимо от SSE.
export type LiveEventType =
  | 'wave_uploaded' | 'approval_decided' | 'repair_started' | 'repair_returned'
  | 'request_changed' | 'booking_changed' | 'attendance_marked' | 'arrival_marked'
  | 'demo_reset' | 'poll'

const EVENT_TYPES: LiveEventType[] = [
  'wave_uploaded', 'approval_decided', 'repair_started', 'repair_returned',
  'request_changed', 'booking_changed', 'attendance_marked', 'arrival_marked', 'demo_reset',
]

export type LiveStatus = 'connecting' | 'online' | 'offline'
export type LiveState = { status: LiveStatus; updatedAt: Date | null }

const POLL_MS = 30_000

/**
 * SSE-подписка на /api/events + запасной опрос раз в 30 секунд, который работает независимо от SSE
 * (нужен, если бэкенд ещё не отдаёт поток или соединение недоступно). Коллбэк вызывается с типом
 * события и его данными; экран сам решает, что перезапросить. "poll" прилетает от запасного опроса.
 */
export function useLiveEvents(onEvent: (type: LiveEventType, data: unknown) => void): LiveState {
  const [status, setStatus] = useState<LiveStatus>('connecting')
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    const token = tokenStore.get()
    let es: EventSource | null = null

    if (token && 'EventSource' in window) {
      try {
        // Напрямую на бэкенд (не через /api прокси vite): прокси dev/preview-сервера
        // (http-proxy-3) буферизует потоковые chunked-ответы и не пропускает SSE —
        // ни заголовки, ни события не доходят до браузера (воспроизведено curl'ом
        // напрямую в 8000 против через 5173/любой vite-прокси). Бэкенд слушает тот
        // же хост на порту 8000 (см. run.sh), CORS уже открыт (allow_origins=["*"]),
        // токен в query — withCredentials не нужен, кросс-origin EventSource работает.
        const backendOrigin = `${location.protocol}//${location.hostname}:8000`
        es = new EventSource(`${backendOrigin}/api/events?token=${encodeURIComponent(token)}`)
      } catch {
        es = null
      }
    }

    if (es) {
      const live = es
      live.onopen = () => { setStatus('online'); setUpdatedAt(new Date()) }
      live.onerror = () => {
        // Бэкенд ответил не 2xx/не event-stream (например, эндпоинт ещё не реализован) — браузер
        // закрывает соединение и не переподключается сам; в остальных случаях EventSource повторяет
        // попытку самостоятельно (readyState временно CONNECTING), это не авария.
        setStatus(live.readyState === EventSource.CLOSED ? 'offline' : 'connecting')
      }
      for (const type of EVENT_TYPES) {
        live.addEventListener(type, (ev: MessageEvent) => {
          let data: unknown = null
          try { data = JSON.parse(ev.data) } catch { /* данных нет или не JSON */ }
          setStatus('online')
          setUpdatedAt(new Date())
          onEventRef.current(type, data)
        })
      }
    } else {
      setStatus('offline')
    }

    const pollId = setInterval(() => {
      setUpdatedAt(new Date())
      onEventRef.current('poll', undefined)
    }, POLL_MS)

    return () => {
      es?.close()
      clearInterval(pollId)
    }
  }, [])

  return { status, updatedAt }
}
