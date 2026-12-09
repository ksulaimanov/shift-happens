import { useEffect } from 'react'
import { useT } from '../i18n'

/** Ставит data-more на каждую .ui-table-wrap, у которой справа есть скрытые колонки (CSS рисует подсказку). */
export function useScrollHint() {
  const { t, lang } = useT()
  useEffect(() => {
    const hint = t('ui.scrollHint')
    const update = () => document.querySelectorAll<HTMLElement>('.ui-table-wrap').forEach((el) => {
      el.dataset.hint = hint
      el.toggleAttribute('data-more', el.scrollWidth - el.clientWidth - el.scrollLeft > 4)
    })
    update()
    const mo = new MutationObserver(update)
    mo.observe(document.body, { childList: true, subtree: true })
    window.addEventListener('resize', update)
    document.addEventListener('scroll', update, true)
    return () => { mo.disconnect(); window.removeEventListener('resize', update); document.removeEventListener('scroll', update, true) }
  }, [t, lang])
}
