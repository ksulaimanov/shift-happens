import { getLang } from './index'

const KY_DAYS = ['Жекшемби', 'Дүйшөмбү', 'Шейшемби', 'Шаршемби', 'Бейшемби', 'Жума', 'Ишемби']
const KY_MONTHS = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']

/** «Четверг, 10 декабря» / «Бейшемби, 10-декабрь» (ICU браузера кыргызского не знает, поэтому названия свои). */
export function fmtDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00`)
  if (getLang() === 'ky') return `${KY_DAYS[d.getDay()]}, ${d.getDate()}-${KY_MONTHS[d.getMonth()]}`
  const s = d.toLocaleDateString('ru-RU', { weekday: 'long', day: 'numeric', month: 'long' })
  return s[0].toUpperCase() + s.slice(1)
}
