import { useId, useState } from 'react'
import './commandant.css'
import { Badge, Input } from '../../components'
import type { BuildingOccupancy, Occupancy } from '../../api/types'
import { useT, tdata } from '../../i18n'
import { Chevron } from './icons'

type Room = Occupancy['rooms'][number]

/** Таблица по корпусам. Строка раскрывается до комнат и жильцов (данные rooms[].residents[] из /api/occupancy). Колонка лагеря нужна руководителю. */
export function OccupancyTable({ buildings, rooms, showCamp }: { buildings: BuildingOccupancy[]; rooms?: Room[]; showCamp?: boolean }) {
  const { t } = useT()
  const [open, setOpen] = useState<Set<string>>(new Set())
  const [q, setQ] = useState('')
  const id = useId()
  const query = q.trim().toLowerCase()
  const cols = (showCamp ? 8 : 7)

  const match = (r: Room) => !query || r.room_number.toLowerCase().includes(query) || r.residents.some((x) => x.fio.toLowerCase().includes(query) || x.tabno.includes(query))
  const roomsOf = (corpus: string) => (rooms ?? []).filter((r) => r.corpus === corpus)
  const toggle = (key: string) => setOpen((s) => { const n = new Set(s); if (!n.delete(key)) n.add(key); return n })

  const visible = buildings.filter((b) => !query || roomsOf(b.corpus).some(match))

  return (
    <div className="ui-stack">
      {rooms && <Input label={t('commandant.occ.search')} id={`${id}-q`} type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('commandant.occ.searchHint')} />}
      <div className="ui-table-wrap">
        <table className="ui-table occ">
          <thead>
            <tr>
              {showCamp && <th>{t('commandant.col.camp')}</th>}
              <th>{t('commandant.col.corpus')}</th>
              <th className="num">{t('commandant.col.total')}</th>
              <th className="num">{t('commandant.col.occupied')}</th>
              <th className="num">{t('commandant.col.pending')}</th>
              <th className="num">{t('commandant.col.free')}</th>
              <th className="num">{t('commandant.col.repair')}</th>
            </tr>
          </thead>
          {visible.length === 0 ? (
            <tbody><tr><td colSpan={cols} className="ui-table__empty">{query ? t('commandant.occ.noMatches') : t('commandant.occ.noCorpora')}</td></tr></tbody>
          ) : visible.map((b) => {
            const key = `${b.camp}/${b.corpus}`
            const isOpen = !!rooms && (open.has(key) || !!query)
            const list = roomsOf(b.corpus).filter(match)
            const withPeople = list.filter((r) => r.residents.length > 0 || r.status !== 'работает')
            return (
              <tbody key={key}>
                <tr className="exp-row">
                  {showCamp && <td>{tdata('camp', b.camp)}</td>}
                  <td>
                    {rooms ? (
                      <button type="button" className="exp-btn" aria-expanded={isOpen} aria-controls={`${id}-${key}`} onClick={() => toggle(key)}>
                        <Chevron open={isOpen} />{b.corpus}
                        <span className="sr-only">{isOpen ? t('commandant.occ.collapse') : t('commandant.occ.expand')}</span>
                      </button>
                    ) : b.corpus}
                  </td>
                  <td className="num">{b.total_beds}</td>
                  <td className="num">{b.occupied}</td>
                  <td className="num">{b.pending > 0 ? <Badge tone="pending">{b.pending}</Badge> : 0}</td>
                  <td className="num">{b.free}</td>
                  <td className="num">{b.under_repair_beds}</td>
                </tr>
                {isOpen && (
                  <tr className="exp-body" id={`${id}-${key}`}>
                    <td colSpan={cols}>
                      {withPeople.length === 0 ? <p className="sub">{t('commandant.occ.noResidents')}</p> : (
                        <ul className="exp-rooms">
                          {withPeople.map((r) => (
                            <li key={r.room_number} className="exp-room">
                              <div className="exp-room__head">
                                {r.room_number}
                                {r.female_floor && <span className="mark" title={t('commandant.chess.female')} aria-label={t('commandant.chess.female')}>{t('commandant.chess.femaleMark')}</span>}
                                {r.status !== 'работает' && <Badge tone="avariya">{t('commandant.chess.roomRepair')}</Badge>}
                              </div>
                              {r.residents.length === 0 ? <span className="sub">{t('commandant.occ.emptyRoom')}</span> : (
                                <ul>
                                  {r.residents.map((x) => (
                                    <li key={x.tabno}>
                                      <span>
                                        {x.fio}{' '}
                                        {x.approval_status === 'pending_commandant' && <Badge tone="pending">{t('commandant.state.pending')}</Badge>}{' '}
                                        {x.arrival_status === 'not_arrived' && <Badge tone="avariya">{t('commandant.badge.notArrived')}</Badge>}
                                      </span>
                                      <span className="ui-muted">{t('commandant.chess.tabnoShort', { n: x.tabno })}</span>
                                    </li>
                                  ))}
                                </ul>
                              )}
                            </li>
                          ))}
                        </ul>
                      )}
                      {list.length > withPeople.length && <p className="sub" style={{ marginTop: 'var(--sp-3)' }}>{t('commandant.occ.emptyRooms', { n: list.length - withPeople.length })}</p>}
                    </td>
                  </tr>
                )}
              </tbody>
            )
          })}
        </table>
      </div>
    </div>
  )
}
