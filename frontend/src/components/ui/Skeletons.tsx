import './Skeletons.css'
import { px } from '../../utils/estilos'
import type { CSSProperties } from 'react'
/**
 * Skeletons — pantallas de carga con esqueletos por tipo de página.
 *
 * 21-12-2026 (PENDIENTE 99): cada pieza es `<Esqueleto>` con su forma y un ALTO CON NOMBRE (variante del kit);
 * antes cada pieza tenía su clase con alto y ancho fijos (`uiskel-linea-titulo-pagina` 160 × 24,
 * `uiskel-tarjeta-kpi` 88, `uiskel-campo-formulario` 32, `uiskel-rectangulo-boton-ancho` 140 × 36…): 22 medidas
 * sueltas. El ancho (que sí cambia de una pieza a otra para que no parezca una rejilla) va en `ancho`.
 */

/** Altos de un esqueleto, de menor a mayor. */
export type AltoDeEsqueleto =
  | 'fina' // 10 px: texto pequeño, cabecera de tabla
  | 'linea' // 12 px: subtítulo, línea de texto
  | 'texto' // 14 px: línea de texto normal (la de `skeleton-line` sin más)
  | 'etiqueta' // 20 px: barra del diagrama, pastilla
  | 'titulo' // 22 px: título de página o sección
  | 'control' // alto de control pequeño (32 px): campo, botón, filtro
  | 'kpi' // 88 px: cifra de cabecera
  | 'bloque' // 180 px: tarjeta de una lista
  | 'tarjeta' // 220 px: tarjeta grande
  | 'panel' // 270 px: gráfico o panel

export interface EsqueletoProps {
  /** `linea` (radio pequeño) o `caja` (radio de tarjeta). */
  forma?: 'linea' | 'caja'
  alto?: AltoDeEsqueleto
  /** Ancho de la pieza: `'60%'`, `160` (px) o `'auto'` (el del hueco). */
  ancho?: number | string
  /** Retraso de la animación en segundos, para que no parpadeen a la vez. */
  retardo?: number
  /** Más apagado (subtítulos). */
  tenue?: boolean
  /** Solo colocación (p. ej. `uiskel-al-final`), nunca medidas. */
  className?: string
}

/** Una pieza de esqueleto del kit. */
export function Esqueleto({ forma = 'linea', alto = forma === 'linea' ? 'texto' : 'control', ancho, retardo, tenue = false, className }: EsqueletoProps) {
  const estilo: Record<string, string> = {}
  if (ancho !== undefined) estilo['--skeletons-width'] = typeof ancho === 'number' ? px(ancho) : ancho
  if (retardo !== undefined) estilo['--skeletons-animation-delay'] = `${retardo}s`
  const clases = [
    forma === 'linea' ? 'skeleton-line' : 'skeleton-rect',
    `ui-esqueleto--${alto}`,
    ancho !== undefined ? 'ui-esqueleto--ancho' : '',
    retardo !== undefined ? 'ui-esqueleto--retardo' : '',
    tenue ? 'ui-esqueleto--tenue' : '',
    className ?? '',
  ].filter(Boolean).join(' ')
  return <div className={clases} aria-hidden="true" style={Object.keys(estilo).length ? (estilo as CSSProperties) : undefined} />
}

export interface SkeletonRowsProps {
  count?: number
  cols?: number
}

/* ── Generic row skeleton ────────────────────────────────────────────────────── */
export function SkeletonRows({ count = 5, cols = 4 }: SkeletonRowsProps) {
  return (
    <div className="uiskel-envoltorio">
      {Array.from({ length: count }).map((_, i) => (
        <div className="uiskel-rejilla-fila-tabla skeletons-rejilla-dinamica" key={i} style={{ '--skeletons-grid-template-columns': `2.5fr ${Array(cols - 1).fill('1fr').join(' ')}` } as CSSProperties}>
          <div className="uiskel-pila-compacta">
            <Esqueleto ancho={`${55 + (i * 13) % 35}%`} />
            <Esqueleto alto="fina" ancho="35%" tenue />
          </div>
          {Array.from({ length: cols - 1 }).map((_, j) => (
            <Esqueleto key={j} ancho={`${40 + (j * 17) % 40}%`} retardo={(i + j) * 0.04} />
          ))}
        </div>
      ))}
    </div>
  )
}

/** Título y subtítulo de la cabecera de una pantalla de carga. */
function CabeceraDeEsqueleto({ titulo, subtitulo }: { titulo: number; subtitulo?: number }) {
  return (
    <div className="uiskel-pila-compacta">
      <Esqueleto alto="titulo" ancho={titulo} />
      {subtitulo !== undefined && <Esqueleto alto="linea" ancho={subtitulo} tenue />}
    </div>
  )
}

/* ── Dashboard skeleton ──────────────────────────────────────────────────────── */
export function SkeletonDashboard() {
  return (
    <div className="uiskel-relleno-grande">
      <div className="uiskel-margen-inferior-grande">
        <CabeceraDeEsqueleto titulo={160} subtitulo={280} />
      </div>
      <div className="uiskel-rejilla-seis-columnas">
        {Array.from({ length: 6 }).map((_, i) => <Esqueleto key={i} forma="caja" alto="kpi" retardo={i * 0.06} />)}
      </div>
      <div className="uiskel-rejilla-tres-columnas">
        {Array.from({ length: 3 }).map((_, i) => <Esqueleto key={i} forma="caja" alto="tarjeta" retardo={0.3 + i * 0.07} />)}
      </div>
      <div className="uiskel-rejilla-principal-lateral">
        <Esqueleto forma="caja" alto="panel" retardo={0.5} />
        <Esqueleto forma="caja" alto="panel" retardo={0.57} />
      </div>
    </div>
  )
}

export interface SkeletonTableProps {
  title?: boolean
  filters?: boolean
  rows?: number
}

/* ── Table page skeleton (Tasks, Resources, etc.) ──────────────────────────── */
export function SkeletonTable({ title = true, filters = true, rows = 8 }: SkeletonTableProps) {
  return (
    <div className="uiskel-relleno-grande-cuadrado">
      {title && (
        <div className="uiskel-margen-inferior-medio">
          <CabeceraDeEsqueleto titulo={200} subtitulo={360} />
        </div>
      )}
      {filters && (
        <div className="uiskel-barra-filtros">
          {[140, 110, 120, 90].map((w, i) => <Esqueleto key={i} forma="caja" alto="control" ancho={w} />)}
          <Esqueleto forma="caja" alto="control" ancho={130} className="uiskel-al-final" />
        </div>
      )}
      <div className="uiskel-contenedor-superficie">
        <div className="uiskel-rejilla-tabla">
          {['60%', '45%', '50%', '70%', '55%', '45%'].map((w, i) => <Esqueleto key={i} alto="fina" ancho={w} />)}
        </div>
        <SkeletonRows count={rows} cols={6} />
      </div>
    </div>
  )
}

/* ── Projects list skeleton ──────────────────────────────────────────────────── */
export function SkeletonProjects() {
  return (
    <div className="uiskel-relleno-grande-cuadrado">
      <div className="uiskel-cabecera-pagina">
        <CabeceraDeEsqueleto titulo={180} subtitulo={300} />
        <Esqueleto forma="caja" alto="control" ancho={140} />
      </div>
      <div className="uiskel-rejilla-tarjetas">
        {Array.from({ length: 9 }).map((_, i) => <Esqueleto key={i} forma="caja" alto="bloque" retardo={i * 0.04} />)}
      </div>
    </div>
  )
}

export interface SkeletonGanttProps {
  rows?: number
}

/* ── Gantt skeleton ────────────────────────────────────────────────────────── */
export function SkeletonGantt({ rows = 10 }: SkeletonGanttProps) {
  return (
    <div className="uiskel-relleno-amplio">
      <div className="uiskel-barra-herramientas">
        <Esqueleto alto="titulo" ancho={180} />
        <div className="uiskel-acciones-derecha">
          {[80, 80, 100].map((w, i) => <Esqueleto key={i} forma="caja" alto="control" ancho={w} />)}
        </div>
      </div>
      <div className="uiskel-rejilla-menu-contenido">
        <div>
          {Array.from({ length: rows }).map((_, i) => (
            <div key={i} className="uiskel-fila-lista">
              <Esqueleto ancho={`${50 + (i * 19) % 40}%`} retardo={i * 0.03} />
            </div>
          ))}
        </div>
        <div className="uiskel-contenedor-fondo-base">
          {Array.from({ length: rows }).map((_, i) => (
            <div key={i} className="uiskel-fila-lista uiskel-fila-lista--barra skeletons-desplazada" style={{ '--skeletons-margin-left': `${(i * 37) % 45}%` } as CSSProperties}>
              <Esqueleto forma="caja" alto="etiqueta" ancho={`${15 + (i * 23) % 35}%`} retardo={i * 0.04} />
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

/* ── Service-desk skeleton ────────────────────────────────────────────────── */
export function SkeletonServiceDesk() {
  return (
    <div className="uiskel-relleno-vertical-medio">
      <div className="uiskel-barra-filtros uiskel-barra-filtros--centrada">
        <Esqueleto alto="titulo" ancho={160} />
        <div className="uiskel-acciones-derecha">
          {[120, 90, 130].map((w, i) => <Esqueleto key={i} forma="caja" alto="control" ancho={w} />)}
        </div>
      </div>
      <div className="uiskel-rejilla-cuatro-columnas">
        {Array.from({ length: 4 }).map((_, i) => <Esqueleto key={i} forma="caja" alto="kpi" retardo={i * 0.06} />)}
      </div>
      <SkeletonTable title={false} filters={false} rows={8} />
    </div>
  )
}

/* ── Finance / analytics skeleton ────────────────────────────────────────── */
export function SkeletonFinance() {
  return (
    <div className="uiskel-relleno-amplio">
      <div className="u-mb-20">
        <CabeceraDeEsqueleto titulo={200} subtitulo={340} />
      </div>
      <div className="uiskel-rejilla-cuatro-columnas">
        {Array.from({ length: 4 }).map((_, i) => <Esqueleto key={i} forma="caja" alto="kpi" retardo={i * 0.06} />)}
      </div>
      <div className="uiskel-rejilla-dos-paneles">
        <Esqueleto forma="caja" alto="panel" />
        <Esqueleto forma="caja" alto="panel" retardo={0.2} />
      </div>
    </div>
  )
}
