import { useId, useState, type FormEvent } from 'react'
import { errorText } from '../../api/client'
import { createRequest } from '../../api/requests'
import type { BrigadeOnSite, MaintenanceRequest, RequestCategory } from '../../api/types'
import { Alert, Button } from '../../components'
import { useT } from '../../i18n'
import { Icon } from '../worker/icons'

const CATEGORIES: RequestCategory[] = ['plumbing', 'electricity', 'heating', 'door_lock', 'furniture', 'other']
const MAX = 500

/** Та же форма, что у вахтовика (worker/Requests.tsx), плюс выбор сотрудника бригады: заявка подаётся с полем for_tabno. */
export default function FileForEmployee({ onSite, onDone, onCancel }: {
  onSite: BrigadeOnSite[]
  onDone: (r: MaintenanceRequest) => void
  onCancel: () => void
}) {
  const { t } = useT()
  const id = useId()
  const [tabno, setTabno] = useState('')
  const [category, setCategory] = useState<RequestCategory | null>(null)
  const [description, setDescription] = useState('')
  const [urgent, setUrgent] = useState(false)
  const [tried, setTried] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const empError = tried && !tabno ? t('foreman.req.employeeError') : ''
  const catError = tried && !category ? t('worker.req.categoryError') : ''
  const descError = tried && !description.trim() ? t('worker.req.descError') : ''

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setTried(true)
    if (!tabno || !category || !description.trim()) return
    setBusy(true)
    setError('')
    try {
      const r = await createRequest({ category, description: description.trim(), urgent, for_tabno: tabno })
      onDone(r)
    } catch (err) { setError(errorText(err)) }
    setBusy(false)
  }

  return (
    <form className="ui-stack" onSubmit={submit} noValidate>
      <label className={`ui-field${empError ? ' ui-field--error' : ''}`}>
        <span className="ui-field__label">{t('foreman.req.employee')}</span>
        <select id={`${id}-emp`} className="ui-input" value={tabno} onChange={(e) => setTabno(e.target.value)} aria-invalid={!!empError}>
          <option value="">{t('foreman.req.employeePlaceholder')}</option>
          {onSite.map((p) => <option key={p.tabno} value={p.tabno}>{p.fio} · {p.room_number}</option>)}
        </select>
        {empError && <span className="ui-field__error">{empError}</span>}
      </label>

      <fieldset className="w-fieldset" aria-describedby={catError ? `${id}-cat-err` : undefined}>
        <legend className="w-caps">{t('worker.req.category')}</legend>
        <div className="w-tiles">
          {CATEGORIES.map((c) => (
            <label key={c} className="w-tile">
              <input type="radio" name="f-category" value={c} checked={category === c} onChange={() => setCategory(c)} className="w-sr" />
              <Icon name={c} />
              <span>{t(`worker.cat.${c}`)}</span>
              <span className="w-tile__check"><Icon name="check" size={16} /></span>
            </label>
          ))}
        </div>
        {catError && <span id={`${id}-cat-err`} className="ui-field__error">{catError}</span>}
      </fieldset>

      <label className={`ui-field${descError ? ' ui-field--error' : ''}`}>
        <span className="ui-field__label">{t('worker.req.description')}</span>
        <textarea
          className="ui-input w-textarea" rows={4} maxLength={MAX} value={description} placeholder={t('worker.req.placeholder')}
          aria-invalid={!!descError} onChange={(e) => setDescription(e.target.value)}
        />
        <span className="w-count">
          <span className="ui-field__error">{descError}</span>
          <span className="ui-muted">{description.length} / {MAX}</span>
        </span>
      </label>

      <label className={`w-switch${urgent ? ' is-on' : ''}`}>
        <input type="checkbox" role="switch" className="w-sr" checked={urgent} onChange={(e) => setUrgent(e.target.checked)} />
        <span className="w-switch__text">
          <strong>{t('worker.req.urgent')}</strong>
          <span className="ui-muted">{t('worker.req.urgentHint')}</span>
        </span>
        <span className="w-switch__track" aria-hidden="true"><span className="w-switch__knob" /></span>
      </label>

      {error && <Alert>{error}</Alert>}
      <div className="row">
        <Button type="submit" disabled={busy}>{busy ? t('worker.req.sending') : t('foreman.req.submit')}</Button>
        <Button variant="outline" disabled={busy} onClick={onCancel}>{t('commandant.req.cancel')}</Button>
      </div>
    </form>
  )
}
