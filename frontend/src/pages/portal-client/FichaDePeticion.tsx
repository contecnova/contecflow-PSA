/**
 * Ficha de una petición del portal (14-12-2026): la misma en «Votación de peticiones» y en «Solicitudes y cambios».
 * Explicación entera, justificación de negocio, área, prioridad, estado, fecha, votos y respuesta del equipo con la
 * estimación (horas y coste solo llegan si la petición es de quien mira). Solo lectura: las acciones van en `pie`.
 */
import type { ReactNode } from 'react'
import { CalendarDays, Clock, Wallet } from 'lucide-react'
import { Button } from '../../components/ui'
import MarkdownText from '../../components/ui/MarkdownText'
import { fmtDate } from '../../utils/helpers'
import { useLang } from './portalClientContext'
import { PortalModal, formatMoney } from './PortalUI'

export interface DatosDePeticion {
  codigo: string
  titulo: string
  proyecto?: string | null
  descripcion?: string | null
  justificacion?: string | null
  area?: string | null
  prioridad?: string | null
  creada?: string | null
  votos?: number | null
  respuesta?: string | null
  semanas_estimadas?: number | null
  horas_estimadas?: number | null
  coste_estimado?: number | null
}

/** Prioridad con los mismos textos que el alta en «Solicitudes y cambios». */
const PRIORIDAD: Record<string, string> = { low: 'lec.sev_baja', medium: 'lec.sev_media', high: 'lec.sev_alta', critical: 'portaladvanced.critica' }

function Dato({ etiqueta, children }: { etiqueta: string; children: ReactNode }) {
  return <div className="u-stack-6"><span className="u-text3-xs">{etiqueta}</span><span>{children}</span></div>
}

export function FichaDePeticion({ codigo, datos, estado, pie, onClose }: {
  codigo: string
  datos?: DatosDePeticion
  estado?: ReactNode
  pie?: ReactNode
  onClose: () => void
}) {
  const t = useLang()
  const d = datos
  const sinDosPuntos = (s: string) => s.replace(/:\s*$/, '')
  const hayRespuesta = !!d && (!!d.respuesta || d.semanas_estimadas != null || d.horas_estimadas != null || d.coste_estimado != null)
  return (
    <PortalModal open onClose={onClose} size="lg" avisarSinGuardar={false}
      title={d ? `${d.codigo} · ${d.titulo}` : codigo} subtitle={d?.proyecto || undefined}
      footer={<><Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>{pie}</>}>
      {d && (
        <div className="u-stack-16">
          <div className="ui-rejilla-campos">
            {estado && <Dato etiqueta={t('pv.estado')}>{estado}</Dato>}
            {d.prioridad && PRIORIDAD[d.prioridad] && <Dato etiqueta={t('common.priority')}>{t(PRIORIDAD[d.prioridad])}</Dato>}
            {d.area && <Dato etiqueta={sinDosPuntos(t('portaladvanced.area'))}>{d.area}</Dato>}
            {d.creada && <Dato etiqueta={t('pv.creada')}>{fmtDate(d.creada)}</Dato>}
            {d.votos != null && <Dato etiqueta={t('pv.votos')}>{d.votos}</Dato>}
          </div>
          {d.descripcion && <Dato etiqueta={t('portaladvanced.descripcion')}><MarkdownText text={d.descripcion} /></Dato>}
          {d.justificacion && <Dato etiqueta={t('portaladvanced.justificacion_de_negocio')}><MarkdownText text={d.justificacion} /></Dato>}
          {hayRespuesta && (
            <Dato etiqueta={t('portaladvanced.respuesta_del_pm')}>
              <span className="u-stack-6">
                {d.respuesta && <MarkdownText text={d.respuesta} />}
                <span className="u-wrap-10">
                  {d.semanas_estimadas != null && <span className="u-row-center-6"><CalendarDays size={14} aria-hidden="true" />~{d.semanas_estimadas} {t('bi.weeks')}</span>}
                  {d.horas_estimadas != null && <span className="u-row-center-6"><Clock size={14} aria-hidden="true" />{d.horas_estimadas} h</span>}
                  {d.coste_estimado != null && <span className="u-row-center-6"><Wallet size={14} aria-hidden="true" />{formatMoney(d.coste_estimado)}</span>}
                </span>
              </span>
            </Dato>
          )}
        </div>
      )}
    </PortalModal>
  )
}
