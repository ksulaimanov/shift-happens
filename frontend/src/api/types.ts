// Контракт API (backend/app/routers/*). Даты приходят строками ISO (YYYY-MM-DD).

export type Role = 'worker' | 'commandant' | 'instructor' | 'manager' | 'foreman'

export type LoginResponse = { tabno: string; fio: string; role: Role; camp: string | null; access_token: string }

export type Stay = {
  room_number: string; bed_code: string; corpus: string; camp: string; check_in: string; check_out: string
}
export type Me = {
  tabno: string; fio: string; role: Role; camp: string | null
  department: string | null; position: string | null; shift: string | null; wave_group: string | null
  stay: Stay | null
}

// Расселение
export type UploadWarning = { code: string; message: string; params: ReasonParams }
export type UploadResult = { run_id: number; arrivals: number; departures: number; placed: number; unplaced: number; warnings: UploadWarning[] }
export type AllocStay = {
  stay_id: number; tabno: string; fio: string; bed_code: string; room_number: string; corpus: string; camp: string
  assignment_type: string; temp_reason: string | null; approval_status: string; reason: string | null
  reason_code: string | null; reason_params: ReasonParams
}
export type UnplacedItem = { tabno: string; fio: string; code: string; reason: string; reason_code: string | null; reason_params: ReasonParams }
export type AllocationRun = {
  run_id: number; wave_file: string | null; run_date: string
  stays: AllocStay[]; unplaced: UnplacedItem[]
  kpi: { placed: number; pending: number; unplaced: number }
}
export type BedInfo = { bed_code: string; room_number: string; room_status: string; corpus: string }
// from_bed: где человек жил на прошлой вахте; home_bed: закреплённая койка по справочнику (у новых сотрудников нет)
export type Approval = Omit<AllocStay, 'approval_status'> & {
  check_in: string; check_out: string; from_bed: BedInfo | null; home_bed: BedInfo | null
}
// approve: {stay_id, approval_status}; reject: новое предложение либо {unplaced}
export type RejectResult =
  | { stay_id: number; bed_code: string; room_number: string; corpus: string; approval_status: string; reason: string | null; reason_code: string | null; reason_params: ReasonParams }
  | { unplaced: { code: string; reason: string; reason_code: string | null; reason_params: ReasonParams } }
export type BuildingOccupancy = {
  corpus: string; camp: string; total_beds: number; occupied: number; pending: number; free: number
  under_repair_rooms: number; under_repair_beds: number
}
export type Occupancy = {
  date?: string
  buildings: BuildingOccupancy[]
  rooms: {
    room_number: string; corpus: string; status: string; female_floor: boolean; repair_request_id?: number | null
    residents: { tabno: string; fio: string; approval_status: string; arrival_status?: 'arrived' | 'not_arrived' | null }[]
  }[]
}

// Спорт
export type ScheduleItem = {
  date: string; weekday: string; start_time: string; end_time: string; facility_name: string
  session_type: string; capacity: number; booked: number; free: number; session_id: number
}
export type Booking = {
  id: number; session_id: number; facility_name: string; date: string; start_time: string; end_time: string
  status: string; attended: boolean | null
}
export type InstructorSession = {
  session_id: number; facility_name: string; start_time: string; end_time: string
  session_type: string; capacity: number; booked: number
}
export type RosterItem = { booking_id: number; tabno: string; fio: string; attended: boolean | null }

// Заявки на обслуживание и уведомления (контракт: docs/frontend-needs.md)
export type RequestCategory = 'plumbing' | 'electricity' | 'heating' | 'door_lock' | 'furniture' | 'other'
export type RequestStatus = 'new' | 'in_progress' | 'done' | 'rejected'
export type RequestEvent = { at: string; status: RequestStatus; by: string; byFio: string | null; comment: string | null }
export type MaintenanceRequest = {
  id: number; camp: string; room_number: string; corpus: string
  author: { tabno: string; fio: string }
  category: RequestCategory; description: string; urgent: boolean
  status: RequestStatus; assignee: string | null; comment: string | null
  created_at: string; history: RequestEvent[]
}
export type ReasonParams = Record<string, string | number | boolean | null>
export type AppNotification = {
  id: number; code: string; text: string; read: boolean; created_at: string; request_id: number | null
  reason_code: string | null; reason_params: ReasonParams
}

// Проверка правил и ремонт комнаты по заявке (docs/api-new.md, «Финальные дополнения»)
export type ViolationCode = 'BED_OVERLAP' | 'SHIFT_MIX' | 'GENDER_FLOOR' | 'REPAIR_ROOM' | 'FOREIGN_CAMP'
export type Violation = {
  code: string; bed_code: string | null; room_number: string; corpus: string; camp: string
  people: { tabno: string; fio: string; shift: string | null; check_in: string; check_out: string }[]
}
export type RulesCheckResult = { checked_at: string; camp: string | null; stays_checked: number; violations: Violation[] }
export type RoomRepairResult = {
  request: MaintenanceRequest; room_number: string; room_status: string
  moved: { stay_id: number; tabno: string; fio: string; bed_code: string }[]
  unplaced: UnplacedItem[]
}

// Мастер смены (foreman): состав бригады, пересменка, явка (docs/api-new.md, «Мастер (foreman) и живые события»)
export type ArrivalStatus = 'arrived' | 'not_arrived' | null
export type BrigadeOnSite = {
  tabno: string; fio: string; position: string | null; corpus: string; room_number: string; bed_code: string
  check_out: string; arrival_status: ArrivalStatus
}
export type BrigadeArrivingStatus = 'placed' | 'pending' | 'unplaced'
export type BrigadeArriving = {
  tabno: string; fio: string; check_in: string | null; status: BrigadeArrivingStatus; reason: string | null
  corpus: string | null; room_number: string | null; bed_code: string | null; stay_id: number | null; arrival_status: ArrivalStatus
}
export type BrigadeDeparting = { tabno: string; fio: string; check_out: string; corpus: string; room_number: string; bed_code: string }
export type BrigadeCounters = { on_site: number; arriving: number; pending: number; unplaced: number; not_arrived: number }
export type Brigade = {
  date: string; on_site: BrigadeOnSite[]; arriving: BrigadeArriving[]; departing: BrigadeDeparting[]; counters: BrigadeCounters
}
