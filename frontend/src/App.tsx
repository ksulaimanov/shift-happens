import type { ComponentType } from 'react'
import { AuthProvider, useAuth } from './auth'
import type { Role } from './api/types'
import Login from './Login'
import Commandant from './pages/commandant'
import Manager from './pages/manager'
import Worker from './pages/worker'
import Instructor from './pages/instructor'
import Foreman from './pages/foreman'

// Каждая роль — своя папка pages/<role>/index.tsx со своими вкладками внутри AppShell.
const HOME: Partial<Record<Role, ComponentType>> = {
  commandant: Commandant,
  manager: Manager,
  worker: Worker,
  instructor: Instructor,
  foreman: Foreman,
}

function Router() {
  const { user } = useAuth()
  if (!user) return <Login />
  const Home = HOME[user.role]
  return Home ? <Home /> : null
}

export default function App() {
  return (
    <AuthProvider>
      <Router />
    </AuthProvider>
  )
}
