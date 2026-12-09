import { useEffect, useRef, useState } from 'react'
import './commandant.css'
import { errorText, notifyDataChanged } from '../../api/client'
import { resetDemo } from '../../api/requests'
import { Alert, Button } from '../../components'
import { useT } from '../../i18n'

/** Кнопка «Сбросить демо» с подтверждением в модальном окне (нативный dialog: фокус-ловушка и Esc от браузера). */
export function ResetDemo({ onDone }: { onDone: () => void }) {
  const { t } = useT()
  const dlg = useRef<HTMLDialogElement>(null)
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const d = dlg.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])

  async function confirm() {
    setBusy(true)
    setError(null)
    try {
      await resetDemo()
      notifyDataChanged()
      setOpen(false)
      onDone()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" size="small" onClick={() => { setError(null); setOpen(true) }}>{t('commandant.reset.button')}</Button>
      <dialog ref={dlg} className="dlg" aria-labelledby="reset-title" onClose={() => { if (!busy) setOpen(false) }} onCancel={(e) => { if (busy) e.preventDefault() }}>
        <h3 id="reset-title">{t('commandant.reset.title')}</h3>
        <p>{t('commandant.reset.lead')}</p>
        <ul>
          <li>{t('commandant.reset.item1')}</li>
          <li>{t('commandant.reset.item2')}</li>
          <li>{t('commandant.reset.item3')}</li>
        </ul>
        <p>{t('commandant.reset.after')}</p>
        {error && <Alert>{error}</Alert>}
        <div className="dlg__actions">
          <Button variant="outline" onClick={() => setOpen(false)} disabled={busy} autoFocus>{t('commandant.reset.cancel')}</Button>
          <Button variant="danger" onClick={() => void confirm()} disabled={busy}>{busy ? t('commandant.reset.busy') : t('commandant.reset.confirm')}</Button>
        </div>
      </dialog>
    </>
  )
}
