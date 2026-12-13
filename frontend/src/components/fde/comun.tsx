/**
 * Contecflow para FDE (PENDIENTE 75, docs/FDE.md): piezas comunes de las pestañas de `/fde`.
 *
 * Los valores de catálogo (entorno, estado, papel, fase, modalidad…) se pintan siempre con su texto
 * `fde.<catalogo>_<valor>` en es/en/zh, nunca con la clave técnica. La cuenta (cliente) se elige entre las
 * cuentas que la persona puede ver (`GET /fde/cuentas`; con gestión, todas).
 */
import { useCallback } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Select, StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_FDE, fdeApi } from '../../services/api/fde'
import type { ColorSalud, Salud } from '../../services/api/fde'
import './fde.css'

/** Texto de un valor de catálogo: `fde.<catalogo>_<valor>`. */
export function useEtiquetaFde() {
  const t = useAppT()
  return useCallback((catalogo: string, valor: string | null | undefined) => (valor ? t(`fde.${catalogo}_${valor}`) : '—'), [t])
}

/** Opciones de un `Select` con el texto de cada valor del catálogo. */
export function useOpcionesFde() {
  const e = useEtiquetaFde()
  return useCallback((catalogo: string, valores: readonly string[]) => valores.map(v => ({ value: v, label: e(catalogo, v) })), [e])
}

/** Aviso de error de una mutación con el texto del servidor (`err_srv.<codigo>`). */
export function useAvisoDeError() {
  const toast = useToast()
  const t = useAppT()
  return useCallback((e: unknown) => { toast.error(extractErr(e, t('fde.error'))) }, [toast, t])
}

const TONO: Record<string, StatusBadgeKind> = {
  // despliegue
  activo: 'success', degradado: 'warning', caido: 'danger', retirado: 'neutral',
  // resultado de valor
  propuesto: 'neutral', en_curso: 'accent', conseguido: 'success', no_conseguido: 'danger', cancelado: 'neutral',
  // necesidad
  abierta: 'warning', aceptada: 'accent', descartada: 'neutral', entregada: 'success',
  // urgencia y prioridad
  baja: 'neutral', media: 'info', alta: 'warning', critica: 'danger',
  low: 'neutral', medium: 'info', high: 'warning', critical: 'danger',
  // activo reutilizable
  borrador: 'neutral', validado: 'success', obsoleto: 'orange',
  // calidad de los datos
  ok: 'success', con_reservas: 'warning', ko: 'danger',
  // papel y modalidad
  lider: 'accent', fde: 'info', apoyo: 'neutral', in_situ: 'accent', remoto: 'info',
}

/** Pastilla de un valor de catálogo con su tono y su texto `fde.<catalogo>_<valor>`. */
export function EstadoFde({ catalogo, valor }: { catalogo: string; valor: string | null | undefined }) {
  const e = useEtiquetaFde()
  if (!valor) return <span className="u-text3">—</span>
  return <StatusBadge kind={TONO[valor] ?? 'neutral'} caps={false}>{e(catalogo, valor)}</StatusBadge>
}

export const TONO_DE_SALUD: Record<ColorSalud, StatusBadgeKind> = { verde: 'success', ambar: 'warning', rojo: 'danger', sin_datos: 'neutral' }

/** Semáforo de salud de la cuenta: color del kit y la puntuación (o «sin datos»). */
export function SemaforoDeSalud({ salud }: { salud: Pick<Salud, 'puntuacion' | 'color'> }) {
  const t = useAppT()
  const texto = salud.puntuacion == null ? t('fde.color_sin_datos') : `${Math.round(salud.puntuacion)} · ${t(`fde.color_${salud.color}`)}`
  return <StatusBadge kind={TONO_DE_SALUD[salud.color] ?? 'neutral'} caps={false} dot>{texto}</StatusBadge>
}

/** Las cuentas que la persona puede ver (con gestión, todas): una sola consulta en caché para toda la página. */
export function useCuentasVisibles() {
  const gestiona = useAuth().puede('fde.gestionar')
  return useQuery({ queryKey: CLAVES_FDE.cuentas(gestiona), queryFn: () => fdeApi.cuentas(gestiona) })
}

/** Selector de cuenta (cliente) entre las visibles. `todas` añade la opción «Todas las cuentas». */
export function SelectorDeCuenta({ valor, onChange, todas = false, label, suelto = false, required = false }: {
  valor: string; onChange: (clientId: string) => void; todas?: boolean; label?: string; suelto?: boolean; required?: boolean
}) {
  const t = useAppT()
  const { data, isLoading } = useCuentasVisibles()
  const opciones = (data?.cuentas ?? []).map(c => ({ value: c.client_id, label: c.cliente }))
  const texto = label ?? t('fde.cuenta')
  return (
    <Select suelto={suelto} label={suelto ? undefined : texto} aria-label={texto} value={valor} required={required}
      disabled={isLoading} placeholder={todas ? t('fde.todas_las_cuentas') : t('fde.elige_cuenta')}
      onChange={ev => onChange(ev.target.value)} options={opciones} />
  )
}
