import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { Me } from '../../api/types'

/** Профиль вахтовика из /api/me: данные, текст ошибки и повторная загрузка. */
export function useMe() {
  const [me, setMe] = useState<Me | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(() => {
    api<Me>('/api/me').then((m) => { setMe(m); setError('') }).catch((e) => setError(errorText(e)))
  }, [])
  useEffect(load, [load])
  return { me, error, reload: load }
}
