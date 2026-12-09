import { useState, type FormEvent } from 'react'
import logo from './assets/logo.svg'
import { errorText } from './api/client'
import { useAuth } from './auth'
import { Alert, Button, Input } from './components'

export default function Login() {
  const { login } = useAuth()
  const [tabno, setTabno] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!tabno.trim() || !pin) return setError('Введите табельный номер и PIN')
    setBusy(true)
    setError('')
    try {
      await login(tabno, pin)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login">
      <form className="login__card" onSubmit={submit}>
        <img className="login__logo" src={logo} alt="Альянс Алтын" />
        <h1>Вход в систему вахтовых лагерей</h1>
        <Input id="tabno" label="Табельный номер" inputMode="numeric" autoComplete="username" value={tabno} onChange={(e) => setTabno(e.target.value)} />
        <Input id="pin" label="PIN" type="password" inputMode="numeric" autoComplete="current-password" value={pin} onChange={(e) => setPin(e.target.value)} />
        {error && <Alert>{error}</Alert>}
        <Button type="submit" block disabled={busy}>{busy ? 'Проверяем' : 'Войти'}</Button>
      </form>
    </div>
  )
}
