import { getLang } from '../../i18n'

// В браузере может не быть данных локали ky-KG (тогда Intl отдаёт английский), поэтому названия для кыргызского свои.
const KY_MONTHS = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
const KY_DAYS = ['жекшемби', 'дүйшөмбү', 'шейшемби', 'шаршемби', 'бейшемби', 'жума', 'ишемби']
const ky = () => getLang() === 'ky'
const day = (iso: string) => new Date(`${iso}T00:00:00`)
const hm = (d: Date) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`

export const fmtDate = (iso: string) => {
  const d = day(iso)
  return ky() ? `${d.getDate()}-${KY_MONTHS[d.getMonth()]}, ${d.getFullYear()}` : d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })
}
export const weekday = (iso: string) => {
  const d = day(iso)
  return ky() ? KY_DAYS[d.getDay()] : d.toLocaleDateString('ru-RU', { weekday: 'long' })
}
export const fmtDateTime = (iso: string) => {
  const d = new Date(iso)
  return ky() ? `${d.getDate()}-${KY_MONTHS[d.getMonth()]}, ${hm(d)}` : d.toLocaleString('ru-RU', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
}
