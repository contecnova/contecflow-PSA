/**
 * Portal de servicio, lado del equipo (PENDIENTE 76, bloques 5-7; docs/portal/PORTAL_SERVICIO.md): piezas comunes de
 * `/portal-alertas`, `/formacion-portal` y `/portal-autoservicio`.
 *
 * - Los valores de catálogo (tipo, gravedad, estado, nivel, evento…) se pintan con su texto
 *   `portalServicio.<catalogo>_<valor>` en es/en/zh, nunca con la clave técnica.
 * - Clientes «código · nombre», personas «nombre · correo»: las claves internas solo viajan como valor.
 * - `ListaDeEleccion`: elegir varios de una lista larga (clientes, productos, personas) con buscador y chips.
 */
import { useCallback, useMemo, useState } from 'react'
import { Buscador, Checkbox, Chip, EmptyState, StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import type { RefCliente, RefPersona } from '../../services/api/portalServicio'
import './portalServicio.css'

/** Texto de un valor de catálogo: `portalServicio.<catalogo>_<valor>`. */
export function useEtiquetaPS() {
  const t = useAppT()
  return useCallback((catalogo: string, valor: string | null | undefined) => (valor ? t(`portalServicio.${catalogo}_${valor}`) : '—'), [t])
}

/** Opciones de un `Select` con el texto de cada valor del catálogo. */
export function useOpcionesPS() {
  const e = useEtiquetaPS()
  return useCallback((catalogo: string, valores: readonly string[]) => valores.map(v => ({ value: v, label: e(catalogo, v) })), [e])
}

/** Aviso de error de una mutación con el texto del servidor (SoD, estado no válido…). */
export function useAvisoDeErrorPS() {
  const toast = useToast()
  const t = useAppT()
  return useCallback((e: unknown) => { toast.error(extractErr(e, t('portalServicio.error'))) }, [toast, t])
}

const TONO: Record<string, StatusBadgeKind> = {
  // alerta
  borrador: 'neutral', revision: 'warning', aprobada: 'accent', publicada: 'success', caducada: 'neutral', retirada: 'orange',
  info: 'info', aviso: 'warning', critica: 'danger',
  // curso
  aprobado: 'accent', publicado: 'success', retirado: 'orange',
  // petición
  pendiente_cliente: 'neutral', pendiente: 'warning', en_curso: 'accent', hecha: 'success', rechazada: 'danger', cancelada: 'neutral',
  // reserva
  solicitada: 'warning', confirmada: 'success',
}

/** Pastilla de un valor de catálogo con su tono y su texto. */
export function EstadoPS({ catalogo, valor }: { catalogo: string; valor: string | null | undefined }) {
  const e = useEtiquetaPS()
  if (!valor) return <span className="u-text3">—</span>
  return <StatusBadge kind={TONO[valor] ?? 'neutral'} caps={false}>{e(catalogo, valor)}</StatusBadge>
}

/** «CLI-01 · Cliente S.A.» (sin código, solo el nombre). */
export function textoCliente(c: RefCliente | null | undefined): string {
  if (!c) return '—'
  return c.codigo ? `${c.codigo} · ${c.nombre}` : c.nombre
}

/** «Ana Pérez · ana@cliente.com». */
export function textoPersona(p: RefPersona | null | undefined): string {
  if (!p) return '—'
  return [p.nombre, p.correo].filter(Boolean).join(' · ') || '—'
}

/** «45 % (9/20)» o «—». */
export function textoPct(pct: number | null | undefined, n?: number, total?: number): string {
  if (pct == null) return '—'
  return total != null ? `${pct} % (${n ?? 0}/${total})` : `${pct} %`
}

export interface OpcionDeLista { valor: string; etiqueta: string }

const MAXIMO_A_LA_VISTA = 50

/**
 * Elegir varios de una lista larga: buscador, hasta 50 coincidencias como casillas y lo elegido en chips (con X).
 * Las etiquetas ya vienen en «código · nombre»; el valor (clave interna) no se pinta.
 */
export function ListaDeEleccion({ etiqueta, opciones, elegidos, onChange }: {
  etiqueta: string; opciones: OpcionDeLista[]; elegidos: string[]; onChange: (valores: string[]) => void
}) {
  const t = useAppT()
  const [q, setQ] = useState('')
  const porValor = useMemo(() => new Map(opciones.map(o => [o.valor, o.etiqueta])), [opciones])
  const filtradas = useMemo(() => {
    const busca = q.trim().toLowerCase()
    return (busca ? opciones.filter(o => o.etiqueta.toLowerCase().includes(busca)) : opciones).slice(0, MAXIMO_A_LA_VISTA)
  }, [opciones, q])
  const alternar = (valor: string, marcado: boolean) =>
    onChange(marcado ? [...elegidos.filter(v => v !== valor), valor] : elegidos.filter(v => v !== valor))
  return (
    <fieldset className="ds-grupo-opciones ps-eleccion">
      <legend className="ps-eleccion__titulo">{etiqueta}</legend>
      {elegidos.length > 0 && (
        <div className="u-wrap-6">
          {elegidos.map(v => (
            <Chip key={v} onQuitar={() => alternar(v, false)} etiquetaQuitar={t('portalServicio.quitar')}>{porValor.get(v) ?? t('portalServicio.sin_nombre')}</Chip>
          ))}
        </div>
      )}
      <Buscador aria-label={t('portalServicio.buscar_en', { que: etiqueta })} placeholder={t('portalServicio.buscar')} value={q} onChange={setQ} />
      {opciones.length === 0
        ? <EmptyState compacto title={t('portalServicio.sin_opciones')} />
        : (
          <div className="ds-card ds-card--inset ps-eleccion__lista">
            {filtradas.map(o => (
              <Checkbox key={o.valor} label={o.etiqueta} checked={elegidos.includes(o.valor)} onChange={m => alternar(o.valor, m)} />
            ))}
          </div>
        )}
      {/* Lista cortada: es una nota de ayuda bajo la lista, no un vacío (PENDIENTE 94). */}
      {opciones.length > 0 && filtradas.length === MAXIMO_A_LA_VISTA && <p className="u-hint">{t('portalServicio.afina_busqueda')}</p>}
    </fieldset>
  )
}
