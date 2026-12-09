import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, tokenStore } from './api/client'
import type { LoginResponse } from './api/types'

type User = Omit<LoginResponse, 'access_token'>
type AuthCtx = { user: User | null; login: (tabno: string, pin: string) => Promise<void>; logout: () => void }

const Ctx = createContext<AuthCtx | null>(null)
const USER_KEY = 'sh_user'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => {
    try { return tokenStore.get() ? JSON.parse(localStorage.getItem(USER_KEY) ?? 'null') : null } catch { return null }
  })

  const logout = useCallback(() => {
    tokenStore.clear()
    localStorage.removeItem(USER_KEY)
    window.location.hash = ''
    setUser(null)
  }, [])

  useEffect(() => {
    window.addEventListener('sh:unauthorized', logout)
    return () => window.removeEventListener('sh:unauthorized', logout)
  }, [logout])

  const login = useCallback(async (tabno: string, pin: string) => {
    const { access_token, ...u } = await api<LoginResponse>('/auth/login', { json: { tabno: tabno.trim(), pin } })
    tokenStore.set(access_token)
    localStorage.setItem(USER_KEY, JSON.stringify(u))
    setUser(u)
  }, [])

  return <Ctx.Provider value={{ user, login, logout }}>{children}</Ctx.Provider>
}

export function useAuth() {
  const c = useContext(Ctx)
  if (!c) throw new Error('useAuth вне AuthProvider')
  return c
}
