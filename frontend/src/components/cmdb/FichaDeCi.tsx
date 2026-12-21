/**
 * La ficha de un elemento de la CMDB (PENDIENTE 88), abierta por `/cmdb?id=`: datos, atributos de su clase, relaciones,
 * activos, tickets y zona. Las acciones las pone la pantalla (`acciones`) según la capacidad de quien mira.
 */
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { cmdbApi } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDateTime } from '../../utils/helpers'
import { EmptyState } from '../ui'
import { DatosDeFicha, FichaLateral, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { ListaDeTickets } from '../servicedesk/EnlacesDeTicket'
import { type CI, ENV_COLOR, STATUS_COLOR, chip, useCamposDeClase, useEtiqueta, useEtiquetaDeCampo } from '../../pages/CMDBComun'
import { CILinkedAssets, RelLinea, useRelaciones } from '../../pages/CMDBRelaciones'

/** Red, versión y atributos de la clase que tienen valor. */
export function AtributosDeCi({ ci }: { ci: CI }) {
  const t = useAppT()
  const { data: deClase } = useCamposDeClase()
  const etiquetaDeCampo = useEtiquetaDeCampo()
  const filas = ([
    ['hostname', ci.hostname], ['ip_address', ci.ip_address], ['version', ci.version],
    ...Object.entries(ci.attributes || {}).filter(([, v]) => typeof v !== 'object'),
  ] as [string, unknown][]).filter(([, v]) => v !== null && v !== undefined && v !== '')
  if (filas.length === 0) return <EmptyState compacto title={t('cmdb88.sin_atributos')} />
  return (
    <div className="cmdb-attrs">
      {filas.map(([k, valor]) => {
        const campo = deClase?.clases[ci.ci_type ?? '']?.find(c => c.key === k) ?? { key: k, field_type: 'text' }
        return (
          <div key={k} className="cmdb-attr">
            <span className="cmdb-attr__key">{etiquetaDeCampo(campo)}</span>
            <span className="cmdb-attr__val" title={String(valor)}>{String(valor)}</span>
          </div>
        )
      })}
    </div>
  )
}

function EtiquetasDeCi({ ci }: { ci: CI }) {
  const t = useAppT()
  const etiqueta = useEtiqueta()
  return (
    <div className="u-wrap-8">
      {ci.status && <span className="cmdb-chip" style={chip(STATUS_COLOR[ci.status] || 'var(--text-2)')}>{etiqueta('st_', ci.status)}</span>}
      {ci.environment && <span className="cmdb-chip" style={chip(ENV_COLOR[ci.environment] || 'var(--text-2)')}>{etiqueta('env_', ci.environment)}</span>}
      {ci.is_discovered && <span className="cmdb-chip" style={chip('var(--accent)')}>{t('cmdb.discovered', { provider: ci.discovery_provider ?? '' })}</span>}
      {ci.drift_detected_at && <span className="cmdb-chip" style={chip('var(--warning)')}>{t('cmdb.drift')}</span>}
    </div>
  )
}

export default function FichaDeCi({ id, onClose, acciones }: { id: string; onClose: () => void; acciones: (ci: CI) => ReactNode }) {
  const t = useAppT()
  const etiqueta = useEtiqueta()
  const consulta = useQuery({ queryKey: ['cmdb-items', 'ficha', id], queryFn: () => cmdbApi.sdDetail(id).then(r => r.data) })
  const { data: relaciones = [] } = useRelaciones(id)
  return (
    <FichaLateral titulo={t('cmdb88.ficha')} cerrar={t('common.close')} tituloDeError={t('cmdb88.ficha_error')} onClose={onClose} consulta={consulta}>
      {d => {
        const ci = d as unknown as CI
        return <>
          <h3 className="ds-ficha__resumen">{d.name}</h3>
          <EtiquetasDeCi ci={ci} />
          <div className="u-wrap-8">{acciones(ci)}</div>
          <DatosDeFicha datos={[
            { clave: 'codigo', etiqueta: t('cmdb88.codigo'), valor: d.code },
            { clave: 'tipo', etiqueta: t('cmdb.ci_type'), valor: etiqueta('type_', d.ci_type) },
            { clave: 'criticidad', etiqueta: t('cmdb.criticality'), valor: etiqueta('crit_', d.criticality ?? undefined) },
            { clave: 'responsable', etiqueta: t('cmdb.owner'), valor: <EnlaceAFicha tipo="persona" id={d.owner_user_id} nombre={d.owner_name} /> },
            { clave: 'proyecto', etiqueta: t('cmdb88.proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={d.project_id} nombre={d.project_name} /> },
            { clave: 'ubicacion', etiqueta: t('cmdb88.ubicacion'), valor: d.location || '—' },
            { clave: 'fabricante', etiqueta: t('cmdb88.fabricante'), valor: d.vendor || '—' },
            { clave: 'zona', etiqueta: t('cmdb88.zona'), valor: d.zone ? `${d.zone.code} · ${d.zone.name}` : '—' },
            ...(d.last_discovered_at ? [{ clave: 'visto', etiqueta: t('cmdb88.ultimo_descubrimiento'), valor: fmtDateTime(d.last_discovered_at) }] : []),
          ]} />
          {d.description && <SeccionDeFicha titulo={t('cmdb88.descripcion')}><p className="cmdb-drill__desc">{d.description}</p></SeccionDeFicha>}
          <SeccionDeFicha titulo={t('cmdb.attributes')}><AtributosDeCi ci={ci} /></SeccionDeFicha>
          <SeccionDeFicha titulo={t('cmdb.relationships')}>
            {relaciones.length === 0 ? <EmptyState compacto title={t('cmdb.sin_relaciones_definidas')} />
              : relaciones.map(r => <div key={r.id} className="cmdb-drill__rel"><RelLinea r={r} ciId={id} /></div>)}
          </SeccionDeFicha>
          <CILinkedAssets ciId={id} />
          <SeccionDeFicha titulo={t('cmdb88.tickets', { n: d.tickets.length })}>
            {d.tickets.length ? <ListaDeTickets tickets={d.tickets} /> : <EmptyState compacto title={t('cmdb88.sin_tickets')} />}
          </SeccionDeFicha>
        </>
      }}
    </FichaLateral>
  )
}
