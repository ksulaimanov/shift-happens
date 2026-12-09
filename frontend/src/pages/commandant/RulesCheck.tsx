import { useCallback, useEffect, useRef, useState } from 'react'
import './commandant.css'
import './rules.css'
import { api, errorText } from '../../api/client'
import type { RulesCheckResult, Violation } from '../../api/types'
import { Alert, Badge, Button, Card, ErrorState, Loading, SectionTitle } from '../../components'
import { hasKey, tdata, useT } from '../../i18n'
import { fmtDate, fmtDateTime } from './format'
import { Segmented } from './Segmented'

/** Проверка правил по всем проживаниям. Руководитель передаёт camps и может сузить проверку до одного лагеря. */
export function RulesCheck({ camps }: { camps?: string[] }) {
  const { t } = useT()
  const [camp, setCamp] = useState('')
  const [data, setData] = useState<RulesCheckResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const seq = useRef(0) // ответ устаревшего запроса не затирает свежий

  const load = useCallback(async () => {
    const n = ++seq.current
    setLoading(true)
    try {
      const r = await api<RulesCheckResult>(camp ? `/api/checks?camp=${encodeURIComponent(camp)}` : '/api/checks')
      if (n === seq.current) { setData(r); setError(null) }
    } catch (e) {
      if (n === seq.current) setError(errorText(e))
    } finally {
      if (n === seq.current) setLoading(false)
    }
  }, [camp])

  useEffect(() => {
    void load()
    const on = () => void load()
    window.addEventListener('sh:data-changed', on)
    return () => window.removeEventListener('sh:data-changed', on)
  }, [load])

  const bad = data ? data.violations.length : 0
  return (
    <div className="ui-stack">
      <SectionTitle>{t('commandant.check.title')}</SectionTitle>
      {camps && (
        <div className="toolbar">
          <Segmented
            label={t('commandant.check.campFilter')} value={camp} onChange={setCamp}
            options={[{ value: '', label: t('commandant.check.allCamps') }, ...camps.map((c) => ({ value: c, label: tdata('camp', c) }))]}
          />
        </div>
      )}
      {loading && !data && <Loading>{t('commandant.check.loading')}</Loading>}
      {error && !data && <ErrorState title={t('commandant.check.errorTitle')} onRetry={() => void load()}>{error}</ErrorState>}
      {data && (
        <Card>
          <div className="check__head">
            <Badge tone={bad === 0 ? 'norma' : 'avariya'}>{bad === 0 ? t('commandant.check.ok') : t('commandant.check.bad', { n: bad })}</Badge>
            <p className="check__sum">{t('commandant.check.summary', { n: data.stays_checked, v: bad })}</p>
            <span className="sub check__time">{t('commandant.check.time', { time: fmtDateTime(data.checked_at) })}</span>
            <Button variant="outline" size="small" onClick={() => void load()} disabled={loading}>{loading ? t('commandant.check.busy') : t('commandant.check.again')}</Button>
          </div>
          {error && <Alert>{error}</Alert>}
          {bad === 0 ? <p className="sub">{t('commandant.check.okHint')}</p> : (
            <ul className="check__list">
              {data.violations.map((v, i) => <ViolationItem key={`${v.code}/${v.bed_code ?? v.room_number}/${i}`} v={v} />)}
            </ul>
          )}
        </Card>
      )}
    </div>
  )
}

function ViolationItem({ v }: { v: Violation }) {
  const { t } = useT()
  const place = [v.bed_code && t('commandant.check.bed', { bed: v.bed_code }), t('commandant.check.room', { room: v.room_number }), `${t('commandant.corpus', { name: v.corpus })}, ${tdata('camp', v.camp)}`].filter(Boolean).join(' · ')
  return (
    <li className="check__item">
      <div className="check__rule">{hasKey(`commandant.check.${v.code}`) ? t(`commandant.check.${v.code}`) : v.code}</div>
      <div className="sub">{place}</div>
      <ul className="check__people">
        {v.people.map((p) => (
          <li key={`${p.tabno}/${p.check_in}`}>{t('commandant.check.person', { fio: p.fio, tabno: p.tabno, shift: p.shift ? tdata('shift', p.shift) : '', from: fmtDate(p.check_in), to: fmtDate(p.check_out) })}</li>
        ))}
      </ul>
    </li>
  )
}
