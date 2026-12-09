import { getLang } from '../../i18n'

const loc = () => (getLang() === 'ky' ? 'ky-KG' : 'ru-RU')

export const fmtDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString(loc(), { day: 'numeric', month: 'long', year: 'numeric' })
export const weekday = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString(loc(), { weekday: 'long' })
export const fmtDateTime = (iso: string) => new Date(iso).toLocaleString(loc(), { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
