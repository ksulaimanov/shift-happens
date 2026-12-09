import { useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { Me } from '../../api/types'
import { Alert, Card } from '../../components'

export const fmtDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })

function Row({ label, value }: { label: string; value: string | null | undefined }) {
  return <div className="w-row"><dt>{label}</dt><dd>{value || 'Не указано'}</dd></div>
}

export default function Home() {
  const [me, setMe] = useState<Me | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api<Me>('/api/me').then(setMe).catch((e) => setError(errorText(e)))
  }, [])

  if (error) return <Alert>{error}</Alert>
  if (!me) return <p className="ui-muted">Загрузка…</p>
  const s = me.stay
  return (
    <div className="ui-stack">
      <h2 className="ui-page-title">Моя вахта</h2>
      <Card title={me.fio}>
        <dl className="w-dl">
          <Row label="Должность" value={me.position} />
          <Row label="Смена" value={me.shift} />
          <Row label="Лагерь" value={s?.camp ?? me.camp} />
        </dl>
      </Card>
      {s ? (
        <Card title="Проживание">
          <dl className="w-dl">
            <Row label="Заезд" value={fmtDate(s.check_in)} />
            <Row label="Выезд" value={fmtDate(s.check_out)} />
            <Row label="Корпус" value={s.corpus} />
            <Row label="Комната" value={s.room_number} />
            <Row label="Койка" value={s.bed_code} />
          </dl>
        </Card>
      ) : (
        <Alert info>Размещение ещё не назначено. Место в лагере появится здесь после подтверждения комендантом.</Alert>
      )}
    </div>
  )
}
