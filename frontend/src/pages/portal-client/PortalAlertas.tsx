/**
 * Alertas del portal (PENDIENTE 76, bloque 6; docs/portal/PORTAL_SERVICIO.md): las alertas que el equipo publica
 * para el usuario (amenazas, vulnerabilidades, phishing, mantenimientos…), ya en su idioma, con los pasos a seguir,
 * sus enlaces y el acuse «leída» o «medida aplicada» (con nota). El banner del shell avisa de las críticas vigentes
 * sin leer y lleva aquí (BannerDeAlertas.tsx); marcarla como leída la quita del banner.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { BellRing, CheckCheck, GraduationCap, ShieldAlert, ShieldCheck } from 'lucide-react'
import { AccionesDeFila, Button, Spinner, StatusBadge, Textarea } from '../../components/ui'
import MarkdownText from '../../components/ui/MarkdownText'
import type { StatusBadgeKind } from '../../components/ui'
import { fmtDate, fmtDateTime } from '../../utils/helpers'
import { useLang } from './portalClientContext'
import { useAcuse } from './BannerDeAlertas'
import { PortalCard, PortalEmpty, PortalPageHeader, PortalSection, PortalTabs } from './PortalUI'
import { CLAVES_PSA, portalServicioAlertasApi } from './portalServicioAlertasApi'
import type { Alerta, Gravedad } from './portalServicioAlertasApi'

export const TONO_DE_GRAVEDAD: Record<Gravedad, StatusBadgeKind> = { info: 'info', aviso: 'warning', critica: 'danger' }

function Acuse({ a }: { a: Alerta }) {
  const t = useLang()
  const acuse = useAcuse()
  const [nota, setNota] = useState('')
  const pendienteMedida = a.pide_medida && !a.aplicada && a.estado === 'publicada'
  if (a.leida && !pendienteMedida) {
    return (
      <div className="u-wrap-8 u-text3-xs">
        <StatusBadge kind="success" caps={false}>{t('ps.al.leida_el', { fecha: fmtDateTime(a.leida) })}</StatusBadge>
        {a.aplicada && <StatusBadge kind="success" caps={false}>{t('ps.al.aplicada_el', { fecha: fmtDateTime(a.aplicada) })}</StatusBadge>}
      </div>
    )
  }
  return (
    <div className="u-stack-10">
      {pendienteMedida && (
        <div className="ui-rejilla-campos">
          <Textarea label={t('ps.al.nota_medida')} hint={t('ps.al.nota_medida_ayuda')} maxLength={1000} rows={2}
            value={nota} onChange={e => setNota(e.target.value)} />
        </div>
      )}
      <AccionesDeFila>
        {!a.leida && (
          <Button variant="secondary" size="sm" icon={<CheckCheck />} loading={acuse.isPending && acuse.variables?.accion === 'leida'}
            onClick={() => acuse.mutate({ codigo: a.codigo, accion: 'leida' })}>{t('ps.al.marcar_leida')}</Button>
        )}
        {pendienteMedida && (
          <Button variant="primary" size="sm" icon={<ShieldCheck />} loading={acuse.isPending && acuse.variables?.accion === 'aplicada'}
            onClick={() => acuse.mutate({ codigo: a.codigo, accion: 'aplicada', nota: nota.trim() || null })}>{t('ps.al.medida_aplicada')}</Button>
        )}
      </AccionesDeFila>
    </div>
  )
}

function TarjetaDeAlerta({ a, onNavigate }: { a: Alerta; onNavigate: (s: string) => void }) {
  const t = useLang()
  return (
    <PortalCard accent={a.gravedad === 'critica' && !a.leida}>
      <div className="u-stack-10">
        <div className="u-row-between">
          <strong>{a.codigo} · {a.titulo}</strong>
          <span className="u-wrap-8">
            <StatusBadge kind={TONO_DE_GRAVEDAD[a.gravedad] ?? 'neutral'} caps={false} dot>{t(`ps.al.gravedad_${a.gravedad}`)}</StatusBadge>
            <StatusBadge kind="neutral" caps={false}>{t(`ps.al.tipo_${a.tipo}`)}</StatusBadge>
            {!a.leida && <StatusBadge kind="accent" caps={false}>{t('ps.al.sin_leer')}</StatusBadge>}
          </span>
        </div>
        <div className="u-wrap-10 u-text3-xs">
          <span>{t('ps.al.publicada_el', { fecha: fmtDateTime(a.publicada) })}</span>
          {a.vigente_hasta && <span>{t('ps.al.vigente_hasta', { fecha: fmtDate(a.vigente_hasta) })}</span>}
          {a.fuente_ref && (a.fuente_url
            ? <a href={a.fuente_url} target="_blank" rel="noopener noreferrer">{a.fuente_ref}</a>
            : <span>{a.fuente_ref}</span>)}
        </div>
        {a.cuerpo && <MarkdownText text={a.cuerpo} />}
        {a.pasos && (
          <PortalSection title={t('ps.al.que_hacer')}>
            <MarkdownText text={a.pasos} />
          </PortalSection>
        )}
        {a.enlaces.length > 0 && (
          <ul className="u-stack-6">
            {a.enlaces.map(e => <li key={e.url}><a href={e.url} target="_blank" rel="noopener noreferrer">{e.texto}</a></li>)}
          </ul>
        )}
        {a.curso && (
          <AccionesDeFila>
            <Button variant="ghost" size="sm" icon={<GraduationCap />} onClick={() => onNavigate('formacion')}>
              {t('ps.al.formacion_relacionada', { curso: `${a.curso.codigo} · ${a.curso.titulo}` })}
            </Button>
          </AccionesDeFila>
        )}
        <Acuse a={a} />
      </div>
    </PortalCard>
  )
}

export function PortalAlertas({ onNavigate }: { onNavigate: (s: string) => void }) {
  const t = useLang()
  const [pestana, setPestana] = useState('vigentes')
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PSA.alertas, queryFn: portalServicioAlertasApi.alertas })
  const lista = pestana === 'vigentes' ? data?.vigentes ?? [] : data?.historial ?? []
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('ps.al.titulo')} subtitle={t('ps.al.subtitulo')} icon={ShieldAlert} />
      <PortalTabs ariaLabel={t('ps.al.titulo')} value={pestana} onChange={setPestana}
        tabs={[{ id: 'vigentes', label: t('ps.al.pestana_vigentes'), badge: data?.sin_leer ?? null },
          { id: 'historial', label: t('ps.al.pestana_historial') }]} />
      {isLoading || !data ? <Spinner /> : lista.length === 0
        ? <PortalEmpty icon={BellRing} title={t(pestana === 'vigentes' ? 'ps.al.sin_vigentes' : 'ps.al.sin_historial')}
          description={t('ps.al.sin_alertas_ayuda')} />
        : <div className="u-stack-12">{lista.map(a => <TarjetaDeAlerta key={a.codigo} a={a} onNavigate={onNavigate} />)}</div>}
    </div>
  )
}
