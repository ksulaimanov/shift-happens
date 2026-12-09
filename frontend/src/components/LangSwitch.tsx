import { useEffect, useRef, useState } from 'react'
import { useT, type Lang } from '../i18n'

const LANGS: { code: Lang; short: string; label: string }[] = [
  { code: 'ru', short: 'RU', label: 'Русский' },
  { code: 'ky', short: 'KG', label: 'Кыргызча' },
]

/** Тёмный квадрат с кодом языка и выпадающий список (образец: LangSwitch дизайн-системы). */
export function LangSwitch({ className }: { className?: string }) {
  const { t, lang, setLang } = useT()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const out = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', out)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', out); document.removeEventListener('keydown', esc) }
  }, [open])

  return (
    <div className={`lang${className ? ` ${className}` : ''}`} ref={box}>
      <button type="button" className="lang__btn" aria-haspopup="listbox" aria-expanded={open} aria-label={t('lang.label')} onClick={() => setOpen(!open)}>
        {LANGS.find((l) => l.code === lang)?.short}
      </button>
      {open && (
        <div className="lang__menu" role="listbox" aria-label={t('lang.label')}>
          {LANGS.map((l) => (
            <button key={l.code} type="button" role="option" className="lang__item" aria-selected={l.code === lang} onClick={() => { setLang(l.code); setOpen(false) }}>
              {l.label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
