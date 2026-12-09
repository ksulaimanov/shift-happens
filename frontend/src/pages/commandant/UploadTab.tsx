import { useEffect, useState, type FormEvent } from 'react'
import './commandant.css'
import { api, errorText, notifyDataChanged } from '../../api/client'
import type { AllocationRun, UploadResult, UploadWarning } from '../../api/types'
import { Alert, Badge, Button, Card, Loading, SectionTitle, StatCard, Table } from '../../components'
import type { Column } from '../../components'
import { hasKey, useT } from '../../i18n'
import { reasonText } from '../../i18n/reasonText'
import { fmtDate } from './format'
import { FilePicker } from './FilePicker'
import { setOccDate } from './occDate'
import { typeText } from './labels'
import { ResetDemo } from './ResetDemo'
import { RulesCheck } from './RulesCheck'

type Stay = AllocationRun['stays'][number]

export default function UploadTab({ notice, onReset, bump }: { notice?: string | null; onReset: () => void; bump?: number }) {
  const { t } = useT()
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<{ upload: UploadResult | null; run: AllocationRun } | null>(null)

  // Последняя загрузка (в том числе сделанная коллегой из другого лагеря): результат виден без повторной загрузки файла.
  // bump: живое событие wave_uploaded с другого устройства или запасной опрос — показываем свежий прогон без перезагрузки страницы.
  useEffect(() => {
    api<AllocationRun | null>('/api/allocation/latest').then((run) => {
      if (!run) return
      // Если прогон тот же (в т. ч. свежая загрузка этой вкладкой), не затираем карточку с итогами arrivals/departures
      setResult((r) => (r && r.run.run_id === run.run_id ? r : { upload: null, run }))
    }, () => undefined)
  }, [bump])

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
      setOccDate(run.run_date) // заселённость и шахматка сразу показывают состояние на дату заезда списка
      notifyDataChanged()
    } catch (err) {
      setResult(null)
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  const columns: Column<Stay>[] = [
    { key: 'fio', header: t('commandant.col.fio') },
    { key: 'tabno', header: t('commandant.col.tabno') },
    { key: 'corpus', header: t('commandant.col.corpus') },
    { key: 'room_number', header: t('commandant.col.room'), render: (s) => <span style={{ whiteSpace: 'nowrap' }}>{s.room_number}</span> },
    { key: 'bed_code', header: t('commandant.col.bed'), render: (s) => <span style={{ whiteSpace: 'nowrap' }}>{s.bed_code}</span> },
    {
      key: 'assignment_type', header: t('commandant.col.type'),
      render: (s) => (
        <>
          {typeText(s.assignment_type, s.temp_reason)}
          {s.approval_status === 'pending_commandant' && <> <Badge tone="pending">{t('commandant.state.pending')}</Badge></>}
        </>
      ),
    },
    { key: 'reason', header: t('commandant.col.reason'), render: (s) => reasonText(s) },
  ]

  const run = result?.run
  // Предупреждения загрузки (не ошибки): текст по коду на языке интерфейса, даты дд.мм.гггг
  const warnText = (w: UploadWarning) => {
    if (!hasKey(`commandant.warn.${w.code}`)) return w.message
    const p = Object.fromEntries(Object.entries(w.params ?? {}).map(([k, v]) => [k, typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) ? fmtDate(v) : String(v ?? '')]))
    return t(`commandant.warn.${w.code}`, p)
  }
  return (
    <div className="ui-stack">
      <SectionTitle>{t('commandant.upload.title')}</SectionTitle>
      <div className="row row--between">
        <p className="sub">{t('commandant.upload.demoNote')}</p>
        <ResetDemo onDone={onReset} />
      </div>
      {notice && <Alert info>{notice}</Alert>}
      <Card>
        <form className="ui-stack" onSubmit={submit}>
          <p className="sub">{t('commandant.upload.hint')}</p>
          <FilePicker file={file} onChange={setFile} accept=".xlsx" />
          <div><Button type="submit" disabled={!file || busy}>{busy ? t('commandant.upload.busy') : t('commandant.upload.submit')}</Button></div>
        </form>
      </Card>

      <RulesCheck />

      {error && <Alert>{error}</Alert>}
      {result?.upload?.warnings?.map((w, i) => <Alert key={`${w.code}-${i}`} info>{warnText(w)}</Alert>)}
      {busy && <Loading>{t('commandant.upload.processing')}</Loading>}

      {run && result && (
        <>
          <p className="sub">
            {result.upload
              ? t('commandant.upload.resultNew', { file: run.wave_file ?? '', arrivals: result.upload.arrivals, departures: result.upload.departures, run: run.run_id })
              : t('commandant.upload.resultLast', { file: run.wave_file ?? '', run: run.run_id })}
          </p>
          <div className="ui-stat-grid">
            <StatCard label={t('commandant.kpi.placed')} value={run.kpi.placed} tone="yellow" caption={t('commandant.kpi.placedHint')} />
            <StatCard label={t('commandant.state.pending')} value={run.kpi.pending} caption={t('commandant.kpi.pendingHint')} />
            <StatCard label={t('commandant.unplaced.title')} value={run.kpi.unplaced} tone={run.kpi.unplaced > 0 ? 'dark' : 'light'} caption={t('commandant.kpi.unplacedHint')} />
          </div>

          <h3 className="block-title">{t('commandant.upload.stays')}</h3>
          <Table columns={columns} rows={run.stays} rowKey={(s) => s.stay_id} empty={t('commandant.upload.noStays')} />

          <h3 className="block-title">{t('commandant.unplaced.title')}</h3>
          {run.unplaced.length === 0 ? (
            <p className="sub">{t('commandant.unplaced.none')}</p>
          ) : (
            <Table
              columns={[
                { key: 'fio', header: t('commandant.col.fio') },
                { key: 'tabno', header: t('commandant.col.tabno') },
                { key: 'reason', header: t('commandant.col.reason'), render: (u) => reasonText(u) },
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
