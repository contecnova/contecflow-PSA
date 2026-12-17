/**
 * Auditorías F2 (docs/AUDITORIAS.md §11): piezas comunes de la bandeja, la lista, la ficha y el ejecutor.
 * Solo kit (`StatusBadge`, …); el CSS propio es de rejilla con tokens (`Auditorias.css`).
 */
import { useQuery } from '@tanstack/react-query'
import { StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useListaDeUsuarios } from '../../hooks/useListas'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import '../formularios/Formularios.css'
import './Auditorias.css'

export { textoEn } from '../formularios/comun'

const TONO_ESTADO: Record<string, StatusBadgeKind> = {
  planificada: 'neutral', asignada: 'info', en_curso: 'accent', enviada: 'purple', en_revision: 'orange',
  informe: 'orange', cerrada: 'success', anulada: 'neutral', vencida: 'danger',
  abierto: 'warning', en_correccion: 'info', corregido: 'purple', cerrado: 'success',
  abierta: 'warning', hecha: 'purple', verificada: 'success', no_eficaz: 'danger',
}
const TONO_SEMAFORO: Record<string, StatusBadgeKind> = { verde: 'success', ambar: 'warning', rojo: 'danger' }
const TONO_CLASIF: Record<string, StatusBadgeKind> = {
  nc_mayor: 'danger', nc_menor: 'warning', observacion: 'info', oportunidad: 'accent', buena_practica: 'success',
  corregido_en_sitio: 'purple',
}

/** Estado de una auditoría, un hallazgo o una acción (`aud.estado_*`). */
export function EstadoAud({ valor }: { valor: string | null | undefined }) {
  const t = useAppT()
  if (!valor) return <>—</>
  return <StatusBadge kind={TONO_ESTADO[valor] ?? 'neutral'} caps={false}>{t(`aud.estado_${valor}`)}</StatusBadge>
}

/** Semáforo de la nota (verde / ámbar / rojo). */
export function SemaforoAud({ valor, nota }: { valor: string | null | undefined; nota?: number | null }) {
  const t = useAppT()
  if (!valor) return <>{nota ?? '—'}</>
  return (
    <StatusBadge kind={TONO_SEMAFORO[valor] ?? 'neutral'} dot caps={false}>
      {nota !== undefined && nota !== null ? `${nota} · ` : ''}{t(`frm.semaforo_${valor}`)}
    </StatusBadge>
  )
}

/** Clasificación de un hallazgo (`frm.clasif_*`, la misma del constructor). */
export function ClasificacionAud({ valor }: { valor: string }) {
  const t = useAppT()
  return <StatusBadge kind={TONO_CLASIF[valor] ?? 'neutral'} caps={false}>{t(`frm.clasif_${valor}`)}</StatusBadge>
}

/** Origen de una fila (módulo o Certificaciones): las dos comparten tablas (D2). */
export function OrigenAud({ valor }: { valor: string }) {
  const t = useAppT()
  return <StatusBadge kind={valor === 'certificacion' ? 'purple' : 'neutral'} outline caps={false}>{t(`aud.origen_${valor}`)}</StatusBadge>
}

export function useCatalogoAud() {
  return useQuery({ queryKey: CLAVES_AUD.catalogo, queryFn: audApi.catalogo, staleTime: 5 * 60_000 })
}

/** Dónde se abre una auditoría: en su ficha o, si es de Certificaciones, en su pestaña con la ficha abierta. */
export function rutaDeAuditoria(a: { id: string; origen: string }): string {
  return a.origen === 'certificacion' ? `/certificaciones?tab=auditorias&id=${a.id}` : `/auditorias/${a.id}`
}

/** Personas de la empresa como opciones de `SelectRico`. */
export function useOpcionesDePersonas(vacio: string) {
  const { data: usuarios = [] } = useListaDeUsuarios()
  return [{ valor: '', etiqueta: vacio }, ...usuarios.map(u => ({ valor: u.id, etiqueta: u.full_name }))]
}
