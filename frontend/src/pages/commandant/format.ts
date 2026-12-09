// 2026-12-23 -> 23.12.2026
export const fmtDate = (iso: string) => iso.slice(0, 10).split('-').reverse().join('.')

// 2026-12-10T09:30:00Z -> 10.12.2026 14:30 (по времени устройства)
export function fmtDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`
}
