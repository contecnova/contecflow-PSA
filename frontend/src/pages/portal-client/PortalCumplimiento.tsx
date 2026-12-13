/**
 * Cumplimiento para el auditor del cliente (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.6): el SLA de
 * los últimos 12 meses con el certificado de cada mes (PDF con huella), las evidencias de alertas (CSV) y de formación
 * (PDF o CSV, administrador o responsable de formación), y cuánto tiempo se guarda cada dato con el enlace a «Mis
 * datos» (RGPD, en Mi perfil).
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, FileCheck2, ShieldCheck } from 'lucide-react'
import { AccionesDeFila, Button, Spinner, Tabla } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, fmtNumber, fmtPct } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalBars, PortalCard, PortalEmpty, PortalPageHeader, PortalSection } from './PortalUI'
import { CLAVES_PS, FICHEROS_PS, portalServicioApi } from './portalServicioApi'
import type { MesDeSla } from './portalServicioApi'

/** «2026-11» → «11/2026» (el mes se pinta así, nunca la clave). */
const mesDe = (periodo: string) => { const [a, m] = periodo.split('-'); return m && a ? `${m}/${a}` : periodo }

export function PortalCumplimiento({ onNavigate }: { onNavigate: (s: string) => void }) {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const [bajando, setBajando] = useState<string | null>(null)
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PS.cumplimiento, queryFn: portalServicioApi.cumplimiento })
  const bajar = async (marca: string, pedir: () => Promise<Blob>, nombre: string) => {
    setBajando(marca)
    try { downloadBlob(await pedir(), nombre) } catch (e) { toast.error(error(e, t('ps.srv.error'))) } finally { setBajando(null) }
  }
  if (isLoading || !data) return <Spinner />
  const conDatos = data.sla.filter(m => m.resueltas > 0)
  return (
    <div className="u-stack-20">
      <PortalPageHeader title={t('ps.srv.cumplimiento_titulo')} subtitle={t('ps.srv.cumplimiento_subtitulo')} icon={ShieldCheck} />
      <PortalSection title={t('ps.srv.sla_12_meses')} hint={t('ps.srv.sla_ayuda')}>
        {conDatos.length === 0
          ? <PortalEmpty icon={FileCheck2} title={t('ps.srv.sla_sin_datos')} description={t('ps.srv.sla_sin_datos_ayuda')} />
          : (
            <PortalCard>
              <PortalBars items={[...conDatos].reverse().map(m => ({ label: mesDe(m.periodo), value: m.sla_pct, suffix: '%' }))} />
            </PortalCard>
          )}
        <Tabla<MesDeSla> etiqueta={t('ps.srv.sla_12_meses')} filas={data.sla} claveDeFila={m => m.periodo}
          columnas={[
            { key: 'periodo', label: t('ps.srv.mes'), cabeceraDeFila: true, render: (_v, m) => mesDe(m.periodo) },
            { key: 'resueltas', label: t('ps.srv.resueltas'), alinear: 'derecha', render: (_v, m) => fmtNumber(m.resueltas, 0) },
            { key: 'a_tiempo', label: t('ps.srv.a_tiempo'), alinear: 'derecha', render: (_v, m) => fmtNumber(m.a_tiempo, 0) },
            { key: 'sla_pct', label: t('ps.srv.sla'), alinear: 'derecha', render: (_v, m) => (m.resueltas && m.sla_pct != null ? fmtPct(m.sla_pct) : '—') },
            { key: 'acciones', label: <span className="u-sr-only">{t('ps.srv.acciones')}</span>, alinear: 'derecha', render: (_v, m) => (
              <AccionesDeFila>
                <Button variant="secondary" icon={<Download />} loading={bajando === m.periodo}
                  aria-label={t('ps.srv.certificado_de', { mes: mesDe(m.periodo) })}
                  onClick={() => bajar(m.periodo, () => portalServicioApi.certificadoSla(m.periodo), FICHEROS_PS.sla(m.periodo))}>{t('ps.srv.certificado')}</Button>
              </AccionesDeFila>) },
          ]} />
      </PortalSection>

      <PortalSection title={t('ps.srv.evidencias')} hint={t('ps.srv.evidencias_ayuda')}>
        <div className="u-wrap-8">
          <Button variant="secondary" icon={<Download />} loading={bajando === 'alertas'}
            onClick={() => bajar('alertas', portalServicioApi.evidenciaAlertas, FICHEROS_PS.alertas)}>{t('ps.srv.evidencia_alertas')}</Button>
          {data.evidencia_formacion && <>
            <Button variant="secondary" icon={<Download />} loading={bajando === 'formacion_pdf'}
              onClick={() => bajar('formacion_pdf', () => portalServicioApi.evidenciaFormacion('pdf'), FICHEROS_PS.formacion('pdf'))}>{t('ps.srv.evidencia_formacion_pdf')}</Button>
            <Button variant="secondary" icon={<Download />} loading={bajando === 'formacion_csv'}
              onClick={() => bajar('formacion_csv', () => portalServicioApi.evidenciaFormacion('csv'), FICHEROS_PS.formacion('csv'))}>{t('ps.srv.evidencia_formacion_csv')}</Button>
          </>}
        </div>
      </PortalSection>

      <PortalSection title={t('ps.srv.retencion')} hint={t('ps.srv.retencion_ayuda')}>
        <Tabla etiqueta={t('ps.srv.retencion')} filas={data.retencion} claveDeFila={r => r.dato}
          columnas={[
            { key: 'dato', label: t('ps.srv.dato'), cabeceraDeFila: true, render: (_v, r) => t(`ps.srv.dato_${r.dato}`) },
            { key: 'dias', label: t('ps.srv.plazo'), alinear: 'derecha', render: (_v, r) => (r.dias > 0 ? t('ps.srv.dias', { n: r.dias }) : t('ps.srv.sin_plazo')) },
          ]} />
        <div className="u-row-end">
          <Button variant="ghost" icon={<ShieldCheck />} onClick={() => onNavigate('profile')}>{t('ps.srv.mis_datos')}</Button>
        </div>
      </PortalSection>
    </div>
  )
}
