import { useState, type FormEvent } from 'react'
import { api, errorText } from '../../api/client'
import type { AllocationRun, UploadResult } from '../../api/types'
import { Alert, Badge, Button, Card, Input, StatCard, Table } from '../../components'
import type { Column } from '../../components'
import { typeText } from './labels'

type Stay = AllocationRun['stays'][number]

const COLUMNS: Column<Stay>[] = [
  { key: 'fio', header: 'ФИО' },
  { key: 'tabno', header: 'Таб. №' },
  { key: 'corpus', header: 'Корпус' },
  { key: 'room_number', header: 'Комната', render: (s) => <span style={{ whiteSpace: 'nowrap' }}>{s.room_number}</span> },
  { key: 'bed_code', header: 'Койка', render: (s) => <span style={{ whiteSpace: 'nowrap' }}>{s.bed_code}</span> },
  {
    key: 'assignment_type', header: 'Тип размещения',
    render: (s) => (
      <>
        {typeText(s.assignment_type, s.temp_reason)}
        {s.approval_status === 'pending_commandant' && <> <Badge tone="pending">Ожидает подтверждения</Badge></>}
      </>
    ),
  },
  { key: 'reason', header: 'Причина', render: (s) => s.reason ?? '' },
]

export default function UploadTab() {
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<{ upload: UploadResult; run: AllocationRun } | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('file', file)
      const upload = await api<UploadResult>('/api/shifts/upload', { form })
      const run = await api<AllocationRun>(`/api/allocation/${upload.run_id}`)
      setResult({ upload, run })
    } catch (err) {
      setResult(null)
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  const run = result?.run
  return (
    <div className="ui-stack">
      <h2 className="ui-page-title">Загрузка списка на вахту</h2>
      <Card>
        <form className="ui-stack" onSubmit={submit}>
          <Input
            type="file" accept=".xlsx" label="Файл Excel с листами «Заезд» и «Выезд»"
            helper="Расселение выполняется сразу после загрузки"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <div><Button type="submit" disabled={!file || busy}>{busy ? 'Идёт расселение' : 'Загрузить и расселить'}</Button></div>
        </form>
      </Card>

      {error && <Alert>{error}</Alert>}
      {busy && <p className="ui-muted">Файл обрабатывается, подождите</p>}

      {run && result && (
        <>
          <p className="ui-muted">
            Файл {run.wave_file ?? ''}: заезд {result.upload.arrivals}, выезд {result.upload.departures}. Прогон № {run.run_id}.
          </p>
          <div className="ui-stat-grid">
            <StatCard label="Заселено" value={run.kpi.placed} tone="yellow" caption="размещения подтверждены" />
            <StatCard label="Ожидает подтверждения" value={run.kpi.pending} caption="решает комендант" />
            <StatCard label="Не хватило мест" value={run.kpi.unplaced} tone={run.kpi.unplaced > 0 ? 'dark' : 'light'} caption="нужны ручные решения" />
          </div>

          <h3 className="ui-card__title" style={{ margin: 0 }}>Размещения</h3>
          <Table columns={COLUMNS} rows={run.stays} rowKey={(s) => s.stay_id} empty="В этом прогоне нет размещений" />

          <h3 className="ui-card__title" style={{ margin: 0 }}>Не хватило мест</h3>
          {run.unplaced.length === 0 ? (
            <p className="ui-muted">Все сотрудники из списка размещены</p>
          ) : (
            <Table
              columns={[
                { key: 'fio', header: 'ФИО' },
                { key: 'tabno', header: 'Таб. №' },
                { key: 'reason', header: 'Причина' },
              ]}
              rows={run.unplaced}
              rowKey={(u) => `${u.tabno}/${u.code}`}
            />
          )}
        </>
      )}
    </div>
  )
}
