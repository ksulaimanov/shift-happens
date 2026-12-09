// Собирает docs/ky-review.md: таблица «ключ | русский | кыргызский» для ручной проверки перевода.
// Запуск: node scripts/ky_review.mjs  (нужен Node 22.15+ или 24: .ts запускается без сборки)
import { registerHooks } from 'node:module'
import { writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// Импорты внутри frontend/src/i18n без расширений: при неудаче пробуем добавить .ts
registerHooks({
  resolve(spec, ctx, next) {
    try { return next(spec, ctx) } catch (e) {
      if (/^\.\.?\//.test(spec) && !/\.\w+$/.test(spec)) return next(`${spec}.ts`, ctx)
      throw e
    }
  },
})

const root = new URL('../frontend/src/i18n/', import.meta.url)
const { ru } = await import(new URL('ru.ts', root).href)
const { ky } = await import(new URL('ky.ts', root).href)

const esc = (s) => String(s).replace(/\|/g, '\\|').replace(/\r?\n/g, ' ')
const keys = Object.keys(ru).sort()
const missing = keys.filter((k) => !ky[k])
const orphans = Object.keys(ky).filter((k) => !(k in ru)).sort()

const out = [
  '# Проверка кыргызского перевода',
  '',
  'Файл создаёт `node scripts/ky_review.mjs`, руками не правится. Источники строк: `frontend/src/i18n/common.ts` и `frontend/src/pages/<роль>/strings.ts`. Это черновой перевод, его нужно проверить носителю языка.',
  '',
  `Всего ключей: ${keys.length}. Переведено: ${keys.length - missing.length}. Без кыргызского перевода: ${missing.length}.`,
  '',
  '## Ключи без кыргызского перевода',
  '',
  ...(missing.length ? missing.map((k) => `- \`${k}\`: ${esc(ru[k])}`) : ['Таких ключей нет.']),
  ...(orphans.length ? ['', '## Ключи есть только в кыргызском словаре', '', ...orphans.map((k) => `- \`${k}\``)] : []),
  '',
  '## Все строки',
  '',
  '| Ключ | Русский | Кыргызский |',
  '|---|---|---|',
  ...keys.map((k) => `| \`${k}\` | ${esc(ru[k])} | ${ky[k] ? esc(ky[k]) : ''} |`),
  '',
]
writeFileSync(fileURLToPath(new URL('../docs/ky-review.md', import.meta.url)), out.join('\n'))
console.log(`ключей: ${keys.length}, без перевода: ${missing.length}, только в ky: ${orphans.length}`)
