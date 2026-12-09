import { useEffect, useMemo, useRef, useState } from 'react'
import './commandant.css'
import './chess.css'
import { useAuth } from '../../auth'
import { Alert, Badge, Button, Loading, SectionTitle } from '../../components'
import { EmptyState } from '../../components'
import { useT, tdata } from '../../i18n'
import { normalizeRooms, shiftKind, STATES, type BedState, type ChessBed, type ChessRoom, type RawOccupancy } from './chessModel'
import { fmtDate } from './format'
import { Close, StateIcon } from './icons'
import { Segmented } from './Segmented'
import { OccupancyDate } from './OccupancyDate'
import { occPath, useOccDate } from './occDate'
import { useLoad } from './useLoad'

type Tr = ReturnType<typeof useT>['t']

/** Шахматка коек: корпус, этаж, комната, койка. Руководитель передаёт camps и переключает лагерь. */
export default function ChessTab({ camps, onOpenRequest, bump }: { camps?: string[]; onOpenRequest?: (id: number) => void; bump?: number }) {
  const { t } = useT()
  const { user } = useAuth()
  const [camp, setCamp] = useState(camps?.[0] ?? '')
  const [corpus, setCorpus] = useState('all')
  const [selected, setSelected] = useState<string | null>(null)
  const [bedCode, setBedCode] = useState<string | null>(null)
  const opener = useRef<HTMLElement | null>(null)
  const panel = useRef<HTMLElement>(null)
  const day = useOccDate()
  const { data, error, loading, reload } = useLoad<RawOccupancy>(occPath(day, camps ? camp : undefined))

  // Живое событие (заезд/решение/ремонт/отметка о прибытии) или запасной опрос: шахматка обновляется без перехода по вкладкам
  useEffect(() => { if (bump) void reload() }, [bump, reload])

  const model = useMemo(() => (data ? normalizeRooms(data) : null), [data])
  const shown = model?.corpora.filter((c) => corpus === 'all' || c.corpus === corpus) ?? []
  const room = model?.corpora.flatMap((c) => c.rooms).find((r) => r.key === selected) ?? null

  const close = () => {
    setSelected(null)
    setBedCode(null)
    const el = opener.current
    opener.current = null
    el?.focus()
  }
  useEffect(() => {
    if (!selected) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })
  useEffect(() => {
    if (selected && window.matchMedia('(max-width: 1100px)').matches) panel.current?.scrollIntoView({ block: 'nearest' })
  }, [selected])

  function open(r: ChessRoom, bed: ChessBed | null, el: HTMLElement) {
    opener.current = el
    setSelected(r.key)
    setBedCode(bed?.code ?? null)
  }
  function changeCamp(c: string) { setCamp(c); setCorpus('all'); close() }

  const counts = STATES.reduce((m, s) => ({ ...m, [s]: shown.reduce((n, c) => n + c.rooms.reduce((k, r) => k + r.beds.filter((b) => b.state === s).length, 0), 0) }), {} as Record<BedState, number>)

  return (
    <div className="ui-stack">
      <SectionTitle>{t('commandant.chess.title')}</SectionTitle>
      <OccupancyDate shown={(data as { date?: string } | null)?.date} />
      <div className="toolbar">
        {camps && <Segmented label={t('commandant.chess.camp')} value={camp} options={camps.map((c) => ({ value: c, label: tdata('camp', c) }))} onChange={changeCamp} />}
        {!camps && user?.camp && <span className="ui-muted">{tdata('camp', user.camp)}</span>}
        {model && model.corpora.length > 1 && (
          <Segmented
            label={t('commandant.chess.corpusFilter')} value={corpus} onChange={(c) => { setCorpus(c); close() }}
            options={[{ value: 'all', label: t('commandant.chess.allCorpora') }, ...model.corpora.map((c) => ({ value: c.corpus, label: c.corpus, ariaLabel: t('commandant.corpus', { name: c.corpus }) }))]}
          />
        )}
        <Button variant="outline" size="small" onClick={reload} disabled={loading}>{t('commandant.refresh')}</Button>
      </div>

      {error && <Alert>{error}</Alert>}
      {loading && <Loading>{t('commandant.loading')}</Loading>}
      {model && model.corpora.length === 0 && !loading && <EmptyState title={t('commandant.chess.empty')}>{t('commandant.chess.emptyHint')}</EmptyState>}

      {model && model.corpora.length > 0 && (
        <>
          <ul className="legend" aria-label={t('commandant.chess.legend')}>
            {STATES.map((s) => (
              <li key={s} className="legend__item">
                <span className={`bed bed--${s} bed--legend`} aria-hidden="true"><StateIcon state={s} /></span>
                <span>{t(`commandant.state.${s}`)}<span className="legend__n"> {counts[s]}</span></span>
              </li>
            ))}
            <li className="legend__item"><span className="mark" aria-hidden="true">{t('commandant.chess.femaleMark')}</span><span>{t('commandant.chess.female')}</span></li>
          </ul>
          {model.estimated && <Alert info>{t('commandant.chess.estimated')}</Alert>}

          <div className={`chess${room ? ' chess--open' : ''}`}>
            <div className="ui-stack">
              {shown.map((c) => (
                <section key={c.corpus} className="ui-card corpus" aria-label={t('commandant.corpus', { name: c.corpus })}>
                  <h3 className="ui-card__title">{t('commandant.corpus', { name: c.corpus })}</h3>
                  {c.floors.map((f) => (
                    <div key={f.floor} className="floor">
                      <div className="floor__label">
                        <span>{t('commandant.chess.floor', { n: f.floor })}</span>
                        {f.female && <span className="mark" title={t('commandant.chess.female')} aria-label={t('commandant.chess.female')}>{t('commandant.chess.femaleMark')}</span>}
                      </div>
                      <div className="floor__rooms">
                        {f.rooms.map((r) => <Room key={r.key} room={r} t={t} active={r.key === selected} bedCode={r.key === selected ? bedCode : null} onOpen={open} />)}
                      </div>
                    </div>
                  ))}
                </section>
              ))}
            </div>
            {room && <RoomPanel room={room} t={t} bedCode={bedCode} onClose={close} panelRef={panel} onOpenRequest={onOpenRequest} />}
          </div>
        </>
      )}
    </div>
  )
}

const stateText = (t: Tr, s: BedState) => t(`commandant.state.${s}`)

function Room({ room, t, active, bedCode, onOpen }: { room: ChessRoom; t: Tr; active: boolean; bedCode: string | null; onOpen: (r: ChessRoom, b: ChessBed | null, el: HTMLElement) => void }) {
  const taken = room.beds.filter((b) => b.state !== 'free' && b.state !== 'repair').length
  const roomAria = `${t('commandant.chess.room', { name: room.number })}: ${room.repair ? t('commandant.state.repair') : t('commandant.chess.taken', { n: taken, total: room.beds.length })}${room.female ? `, ${t('commandant.chess.female')}` : ''}`
  return (
    <div className={`room${active ? ' is-active' : ''}${room.repair ? ' room--repair' : ''}`}>
      <button type="button" className="room__head" aria-label={roomAria} aria-expanded={active} onClick={(e) => onOpen(room, null, e.currentTarget)}>
        <span className="room__no">{room.number}</span>
        {room.female && <span className="mark" aria-hidden="true">{t('commandant.chess.femaleMark')}</span>}
        <span className="room__count">{room.repair ? t('commandant.state.repair') : `${taken}/${room.beds.length}`}</span>
      </button>
      <div className="room__beds">
        {room.beds.map((b) => {
          const who = b.resident ? `, ${b.resident.fio}` : ''
          return (
            <button
              key={b.code} type="button" className={`bed bed--${b.state}${b.code === bedCode ? ' is-selected' : ''}`}
              aria-label={`${t('commandant.chess.bed', { n: b.label })}, ${t('commandant.chess.room', { name: room.number })}: ${stateText(t, b.state)}${who}`}
              title={`${stateText(t, b.state)}${who}`}
              onClick={(e) => onOpen(room, b, e.currentTarget)}
            >
              <span className="bed__n">{b.label}</span>
              <span className="bed__icon"><StateIcon state={b.state} /></span>
            </button>
          )
        })}
        {room.beds.length === 0 && <span className="ui-muted">{t('commandant.chess.noBeds')}</span>}
      </div>
    </div>
  )
}

function RoomPanel({ room, t, bedCode, onClose, panelRef, onOpenRequest }: { room: ChessRoom; t: Tr; bedCode: string | null; onClose: () => void; panelRef: React.RefObject<HTMLElement | null>; onOpenRequest?: (id: number) => void }) {
  const closeBtn = useRef<HTMLButtonElement>(null)
  useEffect(() => { closeBtn.current?.focus() }, [room.key])
  return (
    <aside className="panel ui-card" ref={panelRef} aria-label={t('commandant.chess.room', { name: room.number })}>
      <div className="panel__head">
        <div>
          <div className="panel__caption">{t('commandant.corpus', { name: room.corpus })}, {t('commandant.chess.floor', { n: room.floor })}</div>
          <h3>{room.number}</h3>
        </div>
        <button ref={closeBtn} type="button" className="icon-btn" onClick={onClose} aria-label={t('commandant.chess.close')} title={t('commandant.chess.close')}><Close /></button>
      </div>
      <div className="panel__tags">
        {room.repair ? <Badge tone="avariya">{t('commandant.chess.roomRepair')}</Badge> : <Badge tone="norma">{t('commandant.chess.roomWorks')}</Badge>}
        {room.female && <span className="mark" aria-hidden="true">{t('commandant.chess.femaleMark')}</span>}
        {room.female && <span className="ui-muted">{t('commandant.chess.female')}</span>}
      </div>
      {room.repair && room.repairRequestId !== null && (
        onOpenRequest
          ? <button type="button" className="linklike" aria-label={t('commandant.chess.repairRequestOpen', { id: room.repairRequestId })} onClick={() => onOpenRequest(room.repairRequestId!)}>{t('commandant.chess.repairRequest', { id: room.repairRequestId })}</button>
          : <p className="ui-muted panel__sum">{t('commandant.chess.repairRequest', { id: room.repairRequestId })}</p>
      )}
      <p className="ui-muted panel__sum">{t('commandant.chess.beds', { n: room.beds.length })}, {t('commandant.chess.residents', { n: room.residents.length })}</p>
      <ul className="panel__list">
        {room.beds.map((b) => (
          <li key={b.code} className={`pbed${b.code === bedCode ? ' is-selected' : ''}`}>
            <span className={`bed bed--${b.state} bed--legend`} aria-hidden="true"><StateIcon state={b.state} /></span>
            <div className="pbed__body">
              <div className="pbed__title">{t('commandant.chess.bed', { n: b.label })}<span className="ui-muted"> · {stateText(t, b.state)}</span></div>
              {b.resident ? <Resident bed={b} t={t} /> : <div className="ui-muted">{b.state === 'repair' ? t('commandant.chess.bedRepair') : t('commandant.chess.bedFree')}</div>}
            </div>
          </li>
        ))}
      </ul>
      {room.beds.length === 0 && room.residents.map((r) => <div key={r.tabno}>{r.fio}</div>)}
    </aside>
  )
}

function Resident({ bed, t }: { bed: ChessBed; t: Tr }) {
  const r = bed.resident!
  const k = shiftKind(r.shift)
  return (
    <dl className="pbed__info">
      <dt className="sr-only">{t('commandant.chess.fio')}</dt>
      <dd className="pbed__fio">{r.fio} {r.arrival_status === 'not_arrived' && <Badge tone="avariya">{t('commandant.badge.notArrived')}</Badge>}</dd>
      <div><dt>{t('commandant.chess.tabno')}</dt><dd>{r.tabno}</dd></div>
      <div><dt>{t('commandant.chess.shift')}</dt><dd>{k ? t(`commandant.shift.${k}`) : r.shift ?? t('commandant.chess.shiftUnknown')}</dd></div>
      <div><dt>{t('commandant.chess.dates')}</dt><dd>{r.check_in && r.check_out ? `${fmtDate(r.check_in)} — ${fmtDate(r.check_out)}` : t('commandant.chess.datesUnknown')}</dd></div>
      <div><dt>{t('commandant.chess.approval')}</dt><dd>{r.approval_status === 'pending_commandant' ? <Badge tone="pending">{t('commandant.chess.approvalPending')}</Badge> : <Badge tone="norma">{t('commandant.chess.approvalOk')}</Badge>}</dd></div>
    </dl>
  )
}
