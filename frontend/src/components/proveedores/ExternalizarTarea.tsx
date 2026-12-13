/**
 * «Externalizar a» en el formulario de tarea (19-11-2026, migración 189).
 *
 * Proveedores de outsourcing activos (`GET /suppliers/assignable?project_id=`)
 * y, opcional, uno de sus paquetes de trabajo del proyecto. Es excluyente con
 * el asignado: quien llama aplica `asignacionExclusiva` (pages/proveedores/logica)
 * al cambiar cualquiera de los dos. Sin proveedores asignables (o sin permiso
 * para verlos: la ruta es de gestores) no pinta nada, salvo que la tarea ya
 * esté externalizada, para no perder el valor.
 */
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Select } from '../ui'
import { proveedoresApi } from '../../services/api/proveedores'
import { useAppT } from '../../i18n/AppLangContext'
import { STALE_REFERENCE_DATA_MS } from '../../constants/timings'

export interface ExternalizarTareaProps {
  projectId: string | null | undefined
  supplierId: string
  paqueteId: string
  /** Nombre del proveedor que ya trae la tarea (`supplier_name`), por si no está en la lista. */
  nombreActual?: string | null
  onChange: (campo: 'supplier_id' | 'supplier_work_package_id', valor: string) => void
  idBase: string
  /** @deprecated Se ignora (13-12-2026): los campos son los del kit. */
  claseEtiqueta?: string
  /** @deprecated Se ignora (13-12-2026). */
  claseControl?: string
  /** Mensaje de error de un campo (`campos.de`), en texto: lo pinta el campo del kit. */
  error?: (campo: string) => ReactNode
}

export default function ExternalizarTarea({ projectId, supplierId, paqueteId, nombreActual, onChange, idBase, error }: ExternalizarTareaProps) {
  const t = useAppT()
  const { data: proveedores = [], isError } = useQuery({
    queryKey: ['suppliers', 'assignable', projectId || ''],
    queryFn: () => proveedoresApi.asignables(projectId).then(r => r.data),
    enabled: !!projectId,
    staleTime: STALE_REFERENCE_DATA_MS,
    retry: false,
  })
  if (!projectId || ((isError || proveedores.length === 0) && !supplierId)) return null
  const elegido = proveedores.find(p => p.id === supplierId)
  const paquetes = (elegido?.work_packages || []).filter(w => w.project_id === projectId)
  // 13-12-2026 (PENDIENTE 73): los dos desplegables son campos del kit, hijos directos de la `ui-rejilla-campos` del
  // formulario (a todo el ancho, ayuda en `hint` y error en `error`): antes iban en `<div className="u-col-full">` con
  // la ayuda y el error escritos a mano y no compartían las filas de etiqueta, control y ayuda con los demás campos.
  // Un proveedor que ya no está en la lista sale por su nombre (nunca por su id).
  return (
    <>
      <Select className="ui-rejilla-campos__ancho" label={t('proveedores.externalizar_a')} placeholder={false} id={`${idBase}-prov`}
        hint={t('proveedores.externalizar_a_d')} error={error?.('supplier_id')} value={supplierId}
        onChange={e => onChange('supplier_id', e.target.value)}>
        <option value="">{t('proveedores.no_externalizada')}</option>
        {proveedores.map(p => <option key={p.id} value={p.id}>{p.code ? `${p.code} — ${p.name}` : p.name}</option>)}
        {supplierId && !elegido && nombreActual && <option value={supplierId}>{nombreActual}</option>}
      </Select>
      {supplierId && (
        <Select className="ui-rejilla-campos__ancho" label={t('proveedores.paquete_de_trabajo')} placeholder={false} id={`${idBase}-paq`}
          error={error?.('supplier_work_package_id')} value={paqueteId} onChange={e => onChange('supplier_work_package_id', e.target.value)}>
          <option value="">{t('proveedores.sin_paquete')}</option>
          {paquetes.map(w => <option key={w.id} value={w.id}>{w.title}</option>)}
        </Select>
      )}
    </>
  )
}
