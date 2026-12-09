import { useState, type FormEvent } from 'react'
import logo from './assets/logo.svg'
import { errorText } from './api/client'
import { useAuth } from './auth'
import { Alert, Button, Cross, Input, LangSwitch } from './components'
import { useT } from './i18n'

export default function Login() {
  const { login } = useAuth()
  const { t } = useT()
  const [tabno, setTabno] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!tabno.trim() || !pin) return setError(t('login.required'))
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
      <LangSwitch className="login__lang" />
      <div className="login__cell">
        <div className="login__line login__line--t" /><div className="login__line login__line--b" />
        <div className="login__line login__line--l" /><div className="login__line login__line--r" />
        <Cross /><Cross /><Cross /><Cross />
        <form className="login__card" onSubmit={submit}>
          <img className="login__logo" src={logo} alt={t('app.name')} />
          <h1>{t('login.title')}</h1>
          <Input id="tabno" label={t('login.tabno')} inputMode="numeric" autoComplete="username" value={tabno} onChange={(e) => setTabno(e.target.value)} />
          <Input id="pin" label={t('login.pin')} type="password" inputMode="numeric" autoComplete="current-password" value={pin} onChange={(e) => setPin(e.target.value)} />
          {error && <Alert>{error}</Alert>}
          <Button type="submit" block disabled={busy}>{busy ? t('login.busy') : t('login.submit')}</Button>
        </form>
      </div>
    </div>
  )
}
