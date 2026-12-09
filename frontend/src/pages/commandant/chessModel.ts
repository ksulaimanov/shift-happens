// Адаптер данных шахматки. Бэкенд пока отдаёт только rooms[].residents[]{tabno, fio, approval_status}.
// Если появятся rooms[].capacity, rooms[].beds[] и residents[].shift / check_in / check_out / bed_code,
// они используются как есть; иначе значения выводятся запасным способом (см. docs/frontend-needs.md).
import type { Occupancy } from '../../api/types'

export type BedState = 'free' | 'day' | 'night' | 'occupied' | 'pending' | 'repair'

export type Resident = {
  tabno: string; fio: string; approval_status: string
  shift?: string | null; check_in?: string | null; check_out?: string | null; bed_code?: string | null
  arrival_status?: 'arrived' | 'not_arrived' | null
}
type RawRoom = Omit<Occupancy['rooms'][number], 'residents'> & {
  residents: Resident[]
  capacity?: number
  beds?: { bed_code: string; resident: Resident | null }[]
}
export type RawOccupancy = { buildings: Occupancy['buildings']; rooms: RawRoom[] }

export type ChessBed = { code: string; label: string; state: BedState; resident: Resident | null }
export type ChessRoom = {
  key: string; number: string; corpus: string; floor: number
  repair: boolean; repairRequestId: number | null; female: boolean; beds: ChessBed[]; residents: Resident[]
}
export type ChessFloor = { floor: number; female: boolean; rooms: ChessRoom[] }
export type ChessCorpus = { corpus: string; floors: ChessFloor[]; rooms: ChessRoom[] }

const NUM = (room: string) => parseInt((room.split('-').pop() ?? '').replace(/\D/g, ''), 10) || 0

/** Этаж из номера комнаты: П2-308 -> 3. */
export const floorOf = (room: string) => Math.floor(NUM(room) / 100) || 1

export function shiftKind(shift: string | null | undefined): 'day' | 'night' | null {
  const s = (shift ?? '').trim().toLowerCase()
  if (/^(дн|day)/.test(s)) return 'day'
  if (/^(ноч|night)/.test(s)) return 'night'
  return null
}

const stateOf = (r: Resident | null, repair: boolean): BedState => {
  if (repair) return 'repair'
  if (!r) return 'free'
  if (r.approval_status === 'pending_commandant') return 'pending'
  return shiftKind(r.shift) ?? 'occupied'
}

/** Раздаёт extra свободных коек: каждый раз в комнату с наименьшей вместимостью. */
function spread(extra: number, caps: number[]) {
  const out = [...caps]
  for (; extra > 0 && out.length > 0; extra--) out[out.indexOf(Math.min(...out))]++
  return out
}

export function normalizeRooms(occ: RawOccupancy): { corpora: ChessCorpus[]; estimated: boolean } {
  let estimated = false
  const corpora: ChessCorpus[] = occ.buildings.map((b) => {
    const raw = occ.rooms.filter((r) => r.corpus === b.corpus)
    const repairOf = (r: RawRoom) => r.status !== 'работает'
    const known = (r: RawRoom) => r.beds !== undefined || r.capacity !== undefined
    const knownCap = (r: RawRoom) => r.beds?.length ?? r.capacity ?? r.residents.length

    // Запасной путь: вместимость не меньше числа жильцов, свободные койки корпуса делятся по комнатам.
    const caps = new Map<string, number>()
    for (const group of [false, true]) {
      const list = raw.filter((r) => repairOf(r) === group && !known(r))
      if (list.length === 0) continue
      estimated = true
      const withKnown = raw.filter((r) => repairOf(r) === group && known(r))
      const budget = group
        ? b.under_repair_beds - [...withKnown, ...list].reduce((s, r) => s + r.residents.length, 0)
        : b.free - withKnown.reduce((s, r) => s + knownCap(r) - r.residents.length, 0)
      const spreadCaps = spread(Math.max(0, budget), list.map((r) => r.residents.length))
      list.forEach((r, i) => caps.set(r.room_number, Math.max(1, spreadCaps[i])))
    }

    const rooms: ChessRoom[] = raw.map((r) => {
      const repair = repairOf(r)
      const cap = Math.max(caps.get(r.room_number) ?? knownCap(r), r.residents.length)
      const residents = r.beds ? r.beds.flatMap((x) => (x.resident ? [x.resident] : [])) : r.residents
      const slots: (Resident | null)[] = Array.from({ length: Math.max(cap, r.beds?.length ?? 0) }, () => null)
      const rest: Resident[] = []
      if (r.beds) r.beds.forEach((x, i) => { slots[i] = x.resident })
      else {
        for (const res of residents) {
          const n = NUM(res.bed_code ?? '')
          const code = res.bed_code ?? ''
          const i = code.startsWith(r.room_number + '-') ? n - 1 : -1
          if (i >= 0 && i < slots.length && !slots[i]) slots[i] = res
          else rest.push(res)
        }
        for (const res of rest) slots[slots.findIndex((s) => !s)] = res
      }
      const beds: ChessBed[] = slots.map((res, i) => {
        const code = r.beds?.[i]?.bed_code ?? `${r.room_number}-${i + 1}`
        return { code, label: code.split('-').pop() ?? String(i + 1), state: stateOf(res, repair), resident: res }
      })
      return { key: r.room_number, number: r.room_number, corpus: r.corpus, floor: floorOf(r.room_number), repair, repairRequestId: r.repair_request_id ?? null, female: r.female_floor, beds, residents }
    })

    const floors = [...new Set(rooms.map((r) => r.floor))].sort((a, c) => a - c).map((f) => {
      const fr = rooms.filter((r) => r.floor === f)
      return { floor: f, female: fr.some((r) => r.female), rooms: fr }
    })
    return { corpus: b.corpus, floors, rooms }
  })
  return { corpora, estimated }
}

export const STATES: BedState[] = ['free', 'day', 'night', 'occupied', 'pending', 'repair']
