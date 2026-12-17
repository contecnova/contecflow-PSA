/** Ficha de un riesgo (PENDIENTE 88): todo lo que se sabe de él y, a quien dirige proyectos, editarlo y borrarlo. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Trash2 } from 'lucide-react'
import { risksApi } from '../../services/api'
import { Button, StatusBadge } from '../ui'
import { DatosDeFicha, FichaLateral, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr, fmtDate } from '../../utils/helpers'
import FormularioDeRiesgo from './FormularioDeRiesgo'
import { nivel } from './comun'

const TONO = { critical: 'danger', high: 'danger', medium: 'warning', low: 'success' } as const

export default function FichaDeRiesgo({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const dinero = useFormatoMoneda()
  const dirige = useAuth().puede('proyectos.dirigir')
  const [editando, setEditando] = useState(false)
  const consulta = useQuery({ queryKey: ['risks', 'ficha', id], queryFn: () => risksApi.porId(id).then(r => r.data), retry: false })
  const borrar = useMutation({
    mutationFn: (proyecto: string) => risksApi.delete(proyecto, id),
    onSuccess: () => { onClose(); qc.invalidateQueries({ queryKey: ['risks'], refetchType: 'active', predicate: q => q.queryKey[1] !== 'ficha' }) },
    onError: e => toast.error(extractErr(e, t('risks_page.error_generico'))),
  })
  if (editando && consulta.data) return <FormularioDeRiesgo risk={consulta.data} projectId={consulta.data.project_id} onClose={() => setEditando(false)} />
  const importe = (n: number | null | undefined) => (n ? dinero(Number(n), { decimales: 0 }) : null)
  return (
    <FichaLateral titulo={t('risks_page.ficha')} cerrar={t('common.close')} tituloDeError={t('risks_page.error_ficha')} onClose={onClose} consulta={consulta}>
      {r => (
        <>
          <div>
            <h3 className="ds-ficha__resumen">{r.code} — {r.title}</h3>
            <StatusBadge kind={TONO[nivel(r.risk_level)]} caps={false}>{t(`risks.options.level_${nivel(r.risk_level)}`)}</StatusBadge>
          </div>
          {dirige && (
            <div className="u-wrap-center-8">
              <Button variant="secondary" icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>
              <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending}
                onClick={() => openConfirmGlobal({ message: t('risks.delete_confirm'), onConfirm: () => borrar.mutate(r.project_id), danger: true })}>{t('common.delete')}</Button>
            </div>
          )}
          <DatosDeFicha datos={[
            { clave: 'proyecto', etiqueta: t('uikit.etiqueta_proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={r.project_id} codigo={r.project_code} nombre={r.project_name} /> },
            { clave: 'estado', etiqueta: t('risks.form.status'), valor: t(`risks.options.status_${r.status}`) },
            { clave: 'prob', etiqueta: t('risks.form.prob'), valor: t(`risks.options.prob_${r.probability}`) },
            { clave: 'impacto', etiqueta: t('risks.form.impact'), valor: t(`risks.options.impact_${r.impact}`) },
            { clave: 'categoria', etiqueta: t('risks.form.category'), valor: r.category && t(`risks.options.cat_${r.category}`) },
            { clave: 'respuesta', etiqueta: t('risks.form.response_type'), valor: r.response_type && t(`risks.options.resp_${r.response_type}`) },
            { clave: 'responsable', etiqueta: t('risks.form.owner'), valor: r.owner_name && <EnlaceAFicha tipo="persona" id={r.owner_id} nombre={r.owner_name} /> },
            { clave: 'coste', etiqueta: t('risks_page.impacto_economico'), valor: [importe(r.cost_impact_min), importe(r.cost_impact_max)].filter(Boolean).join(' – ') },
            { clave: 'dias', etiqueta: t('risks.form.days_impact'), valor: r.schedule_impact_days },
            { clave: 'identificado', etiqueta: t('risks_page.identificado'), valor: r.identified_date && fmtDate(r.identified_date) },
            { clave: 'revision', etiqueta: t('risks.form.review_date'), valor: r.review_date && fmtDate(r.review_date) },
            { clave: 'cierre', etiqueta: t('risks_page.cerrado'), valor: r.closed_date && fmtDate(r.closed_date) },
          ].filter(d => d.valor)} />
          {[
            { titulo: t('risks.form.description'), texto: r.description },
            { titulo: t('risks.form.mitigation_plan'), texto: r.mitigation_plan },
            { titulo: t('risks.form.contingency_plan'), texto: r.contingency_plan },
            { titulo: t('risks_page.notas'), texto: r.notes },
          ].filter(x => x.texto).map(x => <SeccionDeFicha key={x.titulo} titulo={x.titulo}><p className="ds-ficha__texto">{x.texto}</p></SeccionDeFicha>)}
        </>
      )}
    </FichaLateral>
  )
}
