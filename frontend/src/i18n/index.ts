import { useSyncExternalStore } from 'react'
import { ky } from './ky'
import { ru } from './ru'

export type Lang = 'ru' | 'ky'
export type Dict = Record<string, string>

const KEY = 'sh_lang'
const DICT: Record<Lang, Dict> = { ru, ky }
let lang: Lang = localStorage.getItem(KEY) === 'ky' ? 'ky' : 'ru'
const subs = new Set<() => void>()
document.documentElement.lang = lang

export const getLang = () => lang

export function setLang(l: Lang) {
  lang = l
  localStorage.setItem(KEY, l)
  document.documentElement.lang = l
  subs.forEach((f) => f())
}

/** Перевод по ключу с подстановкой {name}. Нет кыргызской строки: показываем русскую; нет и её: сам ключ. */
export function tr(key: string, params?: Record<string, string | number>): string {
  const s = DICT[lang][key] ?? ru[key] ?? key
  return params ? s.replace(/\{(\w+)\}/g, (_, k: string) => String(params[k] ?? '')) : s
}

export const hasKey = (key: string) => key in ru

/** Перевод значения из данных бэкенда (название лагеря и т. п.): ключ prefix.значение, иначе само значение. */
export const tdata = (prefix: string, value: string) => (hasKey(`${prefix}.${value}`) ? tr(`${prefix}.${value}`) : value)

/** Хук подписывает компонент на смену языка; t можно звать и вне компонентов через tr. */
export function useT() {
  useSyncExternalStore((cb) => { subs.add(cb); return () => { subs.delete(cb) } }, getLang)
  return { t: tr, lang, setLang }
}
