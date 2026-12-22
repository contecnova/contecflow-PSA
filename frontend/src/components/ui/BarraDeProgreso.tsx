import type { CSSProperties } from 'react'
import './BarraDeProgreso.css'

/**
 * BarraDeProgreso — la barra de avance, consumo o carga del kit (21-12-2026, PENDIENTE 99).
 * Antes cada pantalla pintaba su pista y su relleno (`*-pista-barra`, `*-relleno-barra`, `*-barra-fina`…)
 * con su alto, su radio y su color. Ahora una sola barra, accesible (`role="progressbar"` con valor, mínimo,
 * máximo y nombre) y con el color por token:
 *
 *   <BarraDeProgreso valor={62} etiqueta="Avance 62 %" />
 *   <BarraDeProgreso valor={horas} max={capacidad} tono="carga" />         // verde, ámbar al 85 %, rojo al pasarse
 *   <BarraDeProgreso valor={uso} tono="peligro" alto="fino" marca={80} />  // con marca (techo, objetivo)
 *   <BarraDeProgreso color={estado.color} valor={n} max={total} />         // color de un dato (config de estado)
 *   <BarraDeProgreso max={presupuesto} segmentos={[{ valor: real, tono: 'acento' }, { valor: comprometido, tono: 'aviso' }]} />
 *
 * - Tonos: `acento` (por defecto), `exito`, `aviso`, `peligro`, `info`, `morado`, `neutro` y `carga` (elige solo).
 * - Altos: `fino` 4 px, `normal` 6 px (por defecto) y `grueso` 8 px. Nunca un alto propio en la pantalla.
 * - `segmentos`: barra apilada (cada tramo con su tono o color); `valor` es entonces la suma.
 * - `marca`: posición (en las unidades de `max`) de una línea vertical: techo, objetivo, umbral.
 */
export type TonoDeBarra = 'acento' | 'exito' | 'aviso' | 'peligro' | 'info' | 'morado' | 'neutro'

export interface SegmentoDeBarra {
  valor: number
  tono?: TonoDeBarra
  /** Color libre de un dato (`var(--x)` o el color de una configuración); gana sobre `tono`. */
  color?: string
}

export interface BarraDeProgresoProps {
  valor?: number
  max?: number
  /** `carga`: verde, ámbar desde el 85 % y rojo al pasarse de `max`. */
  tono?: TonoDeBarra | 'carga'
  /** Color libre de un dato; gana sobre `tono`. */
  color?: string
  alto?: 'fino' | 'normal' | 'grueso'
  /** Nombre accesible; sin él se anuncia el porcentaje. */
  etiqueta?: string
  segmentos?: SegmentoDeBarra[]
  /** Posición de una marca vertical, en las unidades de `max`. */
  marca?: number
  className?: string
}

const pct = (v: number, max: number) => (max > 0 ? Math.max(0, Math.min((v / max) * 100, 100)) : 0)

/** Tono de la barra a partir del nombre de un token de estado (`success`, `warning`, `danger`, `accent`, `info`),
 *  el que devuelven `tonoDe(...)` y los semáforos de las pantallas. Lo desconocido, `acento`. */
export function tonoDeToken(token?: string | null): TonoDeBarra {
  switch (token) {
    case 'success': return 'exito'
    case 'warning': return 'aviso'
    case 'danger': return 'peligro'
    case 'info': return 'info'
    case 'purple': return 'morado'
    case 'neutral': case 'text-3': return 'neutro'
    default: return 'acento'
  }
}

/** Tono de una carga: verde, ámbar desde el 85 % y rojo al pasarse. */
export function tonoDeCarga(valor: number, max = 100): TonoDeBarra {
  if (valor > max) return 'peligro'
  return max > 0 && valor / max > 0.85 ? 'aviso' : 'exito'
}

function Relleno({ valor, max, tono, color }: { valor: number; max: number; tono: TonoDeBarra; color?: string }) {
  const estilo = { '--ui-barra-ancho': `${pct(valor, max)}%`, ...(color ? { '--ui-barra-color': color } : {}) } as CSSProperties
  return <span className={`ui-barra__relleno${color ? '' : ` ui-barra__relleno--${tono}`}`} style={estilo} />
}

export default function BarraDeProgreso({ valor, max = 100, tono = 'acento', color, alto = 'normal', etiqueta, segmentos, marca, className }: BarraDeProgresoProps) {
  const total = valor ?? (segmentos ?? []).reduce((s, x) => s + (x.valor || 0), 0)
  const tonoFinal: TonoDeBarra = tono === 'carga' ? tonoDeCarga(total, max) : tono
  return (
    <div
      className={`ui-barra ui-barra--${alto}${className ? ` ${className}` : ''}`}
      role="progressbar"
      aria-valuenow={Math.round(total)}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-label={etiqueta || `${Math.round(pct(total, max))}%`}
    >
      {segmentos
        ? segmentos.map((s, i) => <Relleno key={i} valor={s.valor} max={max} tono={s.tono ?? 'acento'} color={s.color} />)
        : <Relleno valor={total} max={max} tono={tonoFinal} color={color} />}
      {marca !== undefined && <span className="ui-barra__marca" aria-hidden="true" style={{ '--ui-barra-marca': `${pct(marca, max)}%` } as CSSProperties} />}
    </div>
  )
}
