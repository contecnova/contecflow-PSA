/**
 * Certificaciones (migración 212, docs/CERTIFICACIONES.md): piezas comunes de las pestañas.
 */
import { useCallback, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { downloadBlob } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import { subcontractorsApi } from '../../services/api'
import type { EstadoMatriz, Marco } from '../../services/api/certificaciones'
import './Certificaciones.css'

export const ESTADOS_MATRIZ: EstadoMatriz[] = ['cumple', 'en_curso', 'pendiente', 'no_cumple', 'caducado', 'no_aplica']

const TONO: Record<string, StatusBadgeKind> = {
  cumple: 'success', en_curso: 'accent', pendiente: 'neutral', no_cumple: 'danger', caducado: 'orange',
  no_aplica: 'neutral', valida: 'success', caducada: 'orange', pendiente_aprobacion: 'warning',
  eficaz: 'success', parcial: 'warning', no_eficaz: 'danger', sin_evaluar: 'neutral', implantado: 'success',
  abierto: 'warning', en_correccion: 'accent', corregido: 'info', cerrado: 'success', abierta: 'warning',
  hecha: 'info', verificada: 'success', vigente: 'success', suspendido: 'warning', retirado: 'neutral',
  caducado_cert: 'danger', cumplido: 'success', tarde: 'orange', vencido: 'danger', nc_mayor: 'danger',
  nc_menor: 'orange', observacion: 'warning', oportunidad: 'info', planificada: 'neutral', informe: 'warning',
  cerrada: 'success', borrador: 'neutral',
  // PENDIENTE 39: estados de las muestras pedidas en una auditoría.
  muestra_pedida: 'warning', muestra_entregada: 'info', muestra_revisada: 'success', certificado: 'success', aceptable: 'success',
  con_condiciones: 'warning', no_aceptable: 'danger', pass: 'success', attention: 'danger', info: 'info',
}

/** Pastilla de un estado del módulo con su texto `cert.estado_<valor>`. */
export function Estado({ valor }: { valor: string | null | undefined }) {
  const t = useAppT()
  if (!valor) return <span className="cert-apagado">—</span>
  return <StatusBadge kind={TONO[valor] ?? 'neutral'} caps={false}>{t(`cert.estado_${valor}`)}</StatusBadge>
}

/**
 * Nombre de un nivel de marco (`anexo_a`, `itgc`, `AL3`, `3-3`…) en el idioma de la interfaz
 * (24-11-2026: antes salía la clave cruda). Un nivel sin etiqueta (texto libre de un
 * certificado) se muestra tal cual.
 */
export function etiquetaNivel(t: (clave: string, respaldo?: string) => string, nivel: string | null | undefined): string {
  if (!nivel) return '—'
  return t(`cert.nivel_${nivel}`, nivel)
}

/** Descarga un objeto como JSON (paquete del auditor, copia RGPD). */
export function descargarJson(nombre: string, datos: unknown) {
  const blob = new Blob([JSON.stringify(datos, null, 2)], { type: 'application/json' })
  downloadBlob(blob, nombre)
}

export interface PropsDePestana {
  /** Programa elegido en el selector de contexto (o vacío: todos). */
  programaId: string
}

/**
 * Nombre de un marco por su clave (30-11-2026, Biblioteca editable). Un marco de la plataforma sin
 * editar sale traducido (`cert.marco_<clave>`); uno propio de la empresa o editado, con el nombre
 * que le puso la empresa; uno desconocido, con su clave. Lee la lista de marcos (misma consulta
 * que la Biblioteca, en caché).
 */
export function useNombreDeMarco(): (clave: string | null | undefined) => string {
  const t = useAppT()
  const { data: marcos = [] } = useQuery({ queryKey: CLAVES_CERT.marcos, queryFn: certApi.marcos })
  const porClave = useMemo(() => new Map(marcos.map(m => [m.clave, m])), [marcos])
  return useCallback((clave: string | null | undefined) => {
    if (!clave) return '—'
    const m = porClave.get(clave)
    return m ? nombreDeMarco(t, m) : t(`cert.marco_${clave}`, clave)
  }, [porClave, t])
}

/** Nombre visible de un marco ya cargado (ver `useNombreDeMarco`). */
export function nombreDeMarco(t: (clave: string, respaldo?: string) => string, m: Marco): string {
  return !m.sembrado || m.editado ? m.nombre : t(`cert.marco_${m.clave}`, m.nombre)
}

/** D-19 (01-12-2026): los terceros de la ficha única de Proveedores, para elegir el de una empresa
 *  colaboradora o un proveedor crítico. Sin permiso para listar Proveedores, la lista sale vacía y
 *  se escribe el nombre (el servidor usa el tercero que ya hay con ese nombre o lo da de alta). */
export function useTerceros(): { valor: string; etiqueta: string }[] {
  const { data = [] } = useQuery({
    queryKey: ['subcontractors', 'terceros'],
    queryFn: () => subcontractorsApi.list({ is_active: true }).then(r => r.data),
    retry: false,
  })
  return useMemo(() => [{ valor: '', etiqueta: '—' },
    ...data.map(s => ({ valor: s.id, etiqueta: s.code ? `${s.name} · ${s.code}` : s.name }))], [data])
}
