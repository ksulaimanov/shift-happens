import type { ComponentType } from 'react'
import { AuthProvider, useAuth } from './auth'
import type { Role } from './api/types'
import Login from './Login'
import Commandant from './pages/commandant'
import Manager from './pages/manager'
import Worker from './pages/worker'
import Instructor from './pages/instructor'

// Каждая роль — своя папка pages/<role>/index.tsx со своими вкладками внутри AppShell.
const HOME: Partial<Record<Role, ComponentType>> = {
  commandant: Commandant,
  manager: Manager,
  worker: Worker,
  instructor: Instructor,
}

function Router() {
  const { user } = useAuth()
  if (!user) return <Login />
  const Home = HOME[user.role]
  if (!Home) {
    return <div className="login"><div className="login__card"><h1>Для роли «{user.role}» экранов в этой версии нет</h1></div></div>
  }
  return <Home />
}

export default function App() {
  return (
    <AuthProvider>
      <Router />
    </AuthProvider>
  )
}
