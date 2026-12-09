import { useEffect, useRef, useState } from 'react'
import './commandant.css'
import { errorText, notifyDataChanged } from '../../api/client'
import { repairRoom } from '../../api/requests'
import type { RoomRepairResult } from '../../api/types'
import { Alert, Button } from '../../components'
import { useT } from '../../i18n'

/** «Поставить комнату на ремонт» с подтверждением в нативном dialog (как «Сбросить демо»). */
export function RepairRoom({ id, room, disabled, onDone }: { id: number; room: string; disabled?: boolean; onDone: (r: RoomRepairResult) => void }) {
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
      const r = await repairRoom(id)
      setOpen(false)
      notifyDataChanged()
      onDone(r)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  const titleId = `repair-title-${id}`
  return (
    <>
      <Button size="small" variant="outline" disabled={disabled} onClick={() => { setError(null); setOpen(true) }}>{t('commandant.req.repair.button')}</Button>
      <dialog ref={dlg} className="dlg" aria-labelledby={titleId} onClose={() => { if (!busy) setOpen(false) }} onCancel={(e) => { if (busy) e.preventDefault() }}>
        <h3 id={titleId}>{t('commandant.req.repair.title', { room })}</h3>
        <p>{t('commandant.req.repair.lead')}</p>
        <ul>
          <li>{t('commandant.req.repair.item1', { room })}</li>
          <li>{t('commandant.req.repair.item2')}</li>
          <li>{t('commandant.req.repair.item3')}</li>
        </ul>
        <p>{t('commandant.req.repair.after')}</p>
        {error && <Alert>{error}</Alert>}
        <div className="dlg__actions">
          <Button variant="outline" onClick={() => setOpen(false)} disabled={busy} autoFocus>{t('commandant.req.repair.cancel')}</Button>
          <Button variant="danger" onClick={() => void confirm()} disabled={busy}>{busy ? t('commandant.req.repair.busy') : t('commandant.req.repair.confirm')}</Button>
        </div>
      </dialog>
    </>
  )
}
