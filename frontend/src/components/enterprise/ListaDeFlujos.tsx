/**
 * Lista de todos los flujos de automatización de la empresa (PENDIENTE 90, 18-12-2026), en Enterprise → Webhooks.
 * Antes solo se veía el flujo enlazado a un webhook entrante; uno suelto no aparecía en ninguna parte.
 *
 * Lectura y escritura con `facturacion.gestionar` (lo que pide el servidor): sin la capacidad no se pinta ni se pide nada.
 * Cada fila: nombre, estado, nº de pasos, webhooks que lo disparan y última ejecución; acciones editar (`EditarFlujo`),
 * ejecutar ahora, historial de ejecuciones y eliminar (las dos de escritura, auditadas en el servidor).
 * No hay «Nuevo flujo»: aquí no se editan los pasos y un flujo sin pasos no sirve.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { History, Pencil, Play, Trash2, Workflow } from 'lucide-react'
import { IconButton, Modal, Section, StatusBadge, Tabla } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { autoWorkflowsApi } from '../../services/api'
import type { EjecucionDeFlujo, FlujoDeAutomatizacion } from '../../services/api/tipos'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { usePermiso } from '../../permisos/usePermiso'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import EditarFlujo from './EditarFlujo'

const TONO: Record<string, StatusBadgeKind> = { active: 'success', paused: 'warning', draft: 'neutral', archived: 'neutral' }
const TONO_EJECUCION: Record<string, StatusBadgeKind> = { completed: 'success', failed: 'danger', error: 'danger', running: 'info' }

function HistorialDeFlujo({ flujo, onClose }: { flujo: FlujoDeAutomatizacion; onClose: () => void }) {
  const t = useAppT()
  const { data: filas = [], isLoading } = useQuery({
    queryKey: ['workflows-ent', 'ejecuciones', flujo.id],
    queryFn: () => autoWorkflowsApi.executions(flujo.id).then(r => r.data),
  })
  return (
    <Modal open title={t('pagina_ent.flujos_historial_titulo', { nombre: flujo.name })} onClose={onClose} size="md">
      <Tabla<EjecucionDeFlujo> etiqueta={t('pagina_ent.flujos_historial_titulo', { nombre: flujo.name })} filas={filas}
        cargando={isLoading} densidad="compacta" vacio={{ icono: <History />, titulo: t('pagina_ent.flujos_historial_vacio') }}
        columnas={[
          { key: 'started_at', label: t('pagina_ent.flujos_col_inicio'), sinSalto: true, render: (_v, e) => fmtDateTime(e.started_at) },
          { key: 'status', label: t('pagina_ent.flujos_col_estado'), render: (_v, e) => (
            <StatusBadge kind={TONO_EJECUCION[e.status] ?? 'neutral'} caps={false}>{etiquetaCodigo(t, 'estado', e.status)}</StatusBadge>) },
          { key: 'completed_at', label: t('pagina_ent.flujos_col_fin'), sinSalto: true, render: (_v, e) => fmtDateTime(e.completed_at) },
          { key: 'error', label: t('pagina_ent.flujos_col_error'), render: (_v, e) => e.error || '—' },
        ]} />
    </Modal>
  )
}

export default function ListaDeFlujos() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const puede = usePermiso('facturacion.gestionar')
  const [editando, setEditando] = useState<FlujoDeAutomatizacion | null>(null)
  const [historial, setHistorial] = useState<FlujoDeAutomatizacion | null>(null)

  const { data: flujos = [], isLoading } = useQuery({
    queryKey: ['workflows-ent'], queryFn: () => autoWorkflowsApi.list().then(r => r.data), enabled: puede,
  })
  const { mutate: ejecutar } = useMutation({
    mutationFn: (id: string) => autoWorkflowsApi.run(id),
    onSuccess: r => {
      qc.invalidateQueries({ queryKey: ['workflows-ent'] })
      toast.success(t('pagina_ent.flujos_ejecutado', { procesados: r.data.processed, errores: r.data.errors }))
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: borrar } = useMutation({
    mutationFn: (id: string) => autoWorkflowsApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['workflows-ent'] })
      qc.invalidateQueries({ queryKey: ['wh-triggers'] })
      toast.success(t('pagina_ent.flujos_borrado'))
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  if (!puede) return null

  return (
    <Section title={t('pagina_ent.flujos_titulo')} subtitle={t('pagina_ent.flujos_subtitulo')}>
      <Tabla<FlujoDeAutomatizacion> etiqueta={t('pagina_ent.flujos_etiqueta_tabla')} filas={flujos} cargando={isLoading} ordenable
        vacio={{ icono: <Workflow />, titulo: t('pagina_ent.flujos_vacio_titulo'), descripcion: t('pagina_ent.flujos_vacio_desc') }}
        columnas={[
          { key: 'name', label: t('pagina_ent.flujos_col_nombre'), cabeceraDeFila: true },
          { key: 'status', label: t('pagina_ent.flujos_col_estado'), valorOrden: f => f.status, render: (_v, f) => (
            <StatusBadge kind={TONO[f.status] ?? 'neutral'} caps={false}>{etiquetaCodigo(t, 'estado', f.status)}</StatusBadge>) },
          { key: 'pasos', label: t('pagina_ent.flujos_col_pasos'), alinear: 'derecha', valorOrden: f => f.steps?.length ?? 0,
            render: (_v, f) => f.steps?.length ?? 0 },
          { key: 'webhooks', label: t('pagina_ent.flujos_col_webhook'), valorOrden: f => f.webhooks?.join(', ') ?? '',
            render: (_v, f) => (f.webhooks?.length ? f.webhooks.join(', ') : t('pagina_ent.flujos_sin_webhook')) },
          { key: 'last_run_at', label: t('pagina_ent.flujos_col_ultima'), sinSalto: true,
            render: (_v, f) => (f.last_run_at ? fmtDateTime(f.last_run_at) : t('pagina_ent.flujos_nunca')) },
          { key: 'acciones', label: t('pagina_ent.flujos_col_acciones'), sortable: false, alinear: 'derecha', render: (_v, f) => (
            <div className="u-row-6">
              <IconButton variante="caja" onClick={() => setEditando(f)} ariaLabel={t('pagina_ent.editar_flujo', { nombre: f.name })}><Pencil aria-hidden /></IconButton>
              <IconButton variante="caja" ariaLabel={t('pagina_ent.flujos_ejecutar_aria', { nombre: f.name })}
                onClick={() => openConfirmGlobal({ message: t('pagina_ent.flujos_ejecutar_confirmar', { nombre: f.name }),
                  confirmLabel: t('pagina_ent.flujos_ejecutar_boton'), onConfirm: () => ejecutar(f.id) })}><Play aria-hidden /></IconButton>
              <IconButton variante="caja" onClick={() => setHistorial(f)} ariaLabel={t('pagina_ent.flujos_historial_aria', { nombre: f.name })}><History aria-hidden /></IconButton>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('pagina_ent.flujos_borrar_aria', { nombre: f.name })}
                onClick={() => openConfirmGlobal({ message: t('pagina_ent.flujos_borrar_confirmar', { nombre: f.name }),
                  confirmLabel: t('pagina_ent.flujos_borrar_boton'), onConfirm: () => borrar(f.id), danger: true })}><Trash2 aria-hidden /></IconButton>
            </div>) },
        ]} />
      {editando && <EditarFlujo flujo={editando} onClose={() => setEditando(null)} />}
      {historial && <HistorialDeFlujo flujo={historial} onClose={() => setHistorial(null)} />}
    </Section>
  )
}
