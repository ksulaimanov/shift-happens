import { useRef } from 'react'
import { Button } from '../../components'
import { useT } from '../../i18n'

/** Выбор файла своей кнопкой дизайн-системы: нативное поле скрыто, рядом имя выбранного файла. */
export function FilePicker({ file, onChange, accept }: { file: File | null; onChange: (f: File | null) => void; accept: string }) {
  const { t } = useT()
  const input = useRef<HTMLInputElement>(null)
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--sp-4)', flexWrap: 'wrap' }}>
      <input ref={input} type="file" accept={accept} hidden onChange={(e) => onChange(e.target.files?.[0] ?? null)} />
      <Button variant="outline" onClick={() => input.current?.click()}>{t('commandant.upload.pick')}</Button>
      <span className={file ? undefined : 'ui-muted'} style={{ overflowWrap: 'anywhere' }}>{file ? file.name : t('commandant.upload.noFile')}</span>
    </div>
  )
}
