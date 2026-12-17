/** Ficha de un entregable (PENDIENTE 88): se abre desde el proyecto, desde la vista global y desde cualquier enlace. */
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { deliverablesApi } from '../../services/api'
import type { EntregableDeLaCartera } from '../../services/api/tipos-proyectos'
import { DatosDeFicha, FichaLateral, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'

export default function FichaDeEntregable({ id, onClose, acciones }: { id: string; onClose: () => void; acciones: (d: EntregableDeLaCartera) => ReactNode }) {
  const t = useAppT()
  const consulta = useQuery({ queryKey: ['deliverables', 'ficha', id], queryFn: () => deliverablesApi.porId(id).then(r => r.data), retry: false })
  return (
    <FichaLateral titulo={t('deliverables.ficha')} cerrar={t('common.close')} tituloDeError={t('deliverables.error_ficha')} onClose={onClose} consulta={consulta}>
      {d => (
        <>
          <h3 className="ds-ficha__resumen">{d.code} — {d.name}</h3>
          <div className="u-wrap-center-8">{acciones(d)}</div>
          <DatosDeFicha datos={[
            { clave: 'proyecto', etiqueta: t('deliverables.col_proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={d.project_id} codigo={d.project_code} nombre={d.project_name} /> },
            { clave: 'estado', etiqueta: t('deliverables.col_estado'), valor: t(`deliverables.estado_${d.status}`) },
            { clave: 'responsable', etiqueta: t('deliverables.responsable'), valor: d.owner_name && <EnlaceAFicha tipo="persona" id={d.owner_id} nombre={d.owner_name} /> },
            { clave: 'contacto', etiqueta: t('deliverables.contacto_cliente'), valor: d.client_contact },
            { clave: 'formato', etiqueta: t('deliverables.formato'), valor: d.format },
            { clave: 'planificado', etiqueta: t('deliverables.col_planificado'), valor: d.planned_date && fmtDate(d.planned_date) },
            { clave: 'entregado', etiqueta: t('deliverables.col_entregado'), valor: d.delivered_date && fmtDate(d.delivered_date) },
            { clave: 'aceptado', etiqueta: t('deliverables.kpi_aceptados'), valor: d.accepted_date && fmtDate(d.accepted_date) },
            { clave: 'documento', etiqueta: t('deliverables.documento'), valor: d.document_url && <a className="ficha-enlace" href={d.document_url} target="_blank" rel="noopener noreferrer">{t('deliverables.abrir_documento')}</a> },
          ].filter(x => x.valor)} />
          {[
            { titulo: t('deliverables.descripcion'), texto: d.description },
            { titulo: t('deliverables.criterios_de_aceptacion'), texto: d.acceptance_criteria },
            { titulo: t('deliverables.rechazar_motivo'), texto: d.rejection_reason },
          ].filter(x => x.texto).map(x => <SeccionDeFicha key={x.titulo} titulo={x.titulo}><p className="ds-ficha__texto">{x.texto}</p></SeccionDeFicha>)}
        </>
      )}
    </FichaLateral>
  )
}
