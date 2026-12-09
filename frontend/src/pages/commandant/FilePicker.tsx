import { useRef } from 'react'
import { Button } from '../../components'

/** Выбор файла своей кнопкой дизайн-системы: нативное поле скрыто, рядом имя выбранного файла. */
export function FilePicker({ file, onChange, accept }: { file: File | null; onChange: (f: File | null) => void; accept: string }) {
  const input = useRef<HTMLInputElement>(null)
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--sp-4)', flexWrap: 'wrap' }}>
      <input ref={input} type="file" accept={accept} hidden onChange={(e) => onChange(e.target.files?.[0] ?? null)} />
      <Button variant="outline" onClick={() => input.current?.click()}>Выбрать файл Excel</Button>
      <span className={file ? undefined : 'ui-muted'} style={{ overflowWrap: 'anywhere' }}>{file ? file.name : 'Файл не выбран'}</span>
    </div>
  )
}
