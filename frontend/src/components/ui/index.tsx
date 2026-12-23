import { CHART } from '../../constants/theme'
import { useDialogoEditable } from './useDialogo'
import { SinGuardarContext } from './useCambiosSinGuardar'
import React, { type CSSProperties } from 'react'
import { BarChart3, ClipboardList, FileText, Folder, Inbox, Plus, Search, Users, X } from 'lucide-react'
import { DATA_TABLE_PAGE_SIZE } from '../../constants/pagination'
import './index.css'
import { useTextoUi } from './useTextoUi'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { px } from '../../utils/estilos'
import { CampoFecha } from './SelectorDeFecha'
import { eventoDeCambio } from './DateInput'
import StatusBadge, { type StatusBadgeKind } from './StatusBadge'
import BarraDeProgreso from './BarraDeProgreso'
import { Tabla } from './Tabla'
import { useTamanoDeBoton, ZonaDeBotones } from './tamanoDeBoton'

// 23-11-2026: `Confirm` retirado; la única confirmación es `context/ConfirmContext` (confirmar/openConfirmGlobal).
export { default as EstadoDeError } from './EstadoDeError'
export type { EstadoDeErrorProps } from './EstadoDeError'
export { default as Aviso } from './Aviso'
export type { AvisoProps, TonoDeAviso } from './Aviso'
// PENDIENTE 159: cuándo se calculó un resumen precalculado (cabecera `X-Calculado-En`).
export { default as CalculadoEn } from './CalculadoEn'
export type { CalculadoEnProps } from './CalculadoEn'
export { default as IconButton } from './IconButton'
export { default as MenuDeAcciones } from './MenuDeAcciones'
export type { OpcionDeMenu, MenuDeAccionesProps } from './MenuDeAcciones'
// 24-11-2026 (chat del portal completo): selector de emoji y texto con enlaces seguros.
export { SelectorDeEmoji, REACCIONES_RAPIDAS, EMOJIS_DEL_SELECTOR } from './SelectorDeEmoji'
export type { SelectorDeEmojiProps } from './SelectorDeEmoji'
export { default as TextoConEnlaces, partirEnlaces } from './TextoConEnlaces'
export { default as Tabs, TabPanel } from './Tabs'
export { default as Toolbar } from './Toolbar'
export { default as SelectorDeContexto } from './SelectorDeContexto'
export type { SelectorDeContextoProps } from './SelectorDeContexto'
// 24-11-2026: el único enlace a Configuración desde fuera de ella (con o sin permiso) y el contador estándar.
export { default as AvisoDeConfiguracion, usePuedeConfigurar, rutaDeConfiguracion } from './AvisoDeConfiguracion'
export type { AvisoDeConfiguracionProps, VarianteAvisoDeConfiguracion, TonoAvisoDeConfiguracion } from './AvisoDeConfiguracion'
export { BotonConContador, Contador, textoDeContador } from './BotonConContador'
export type { BotonConContadorProps, ContadorProps, TonoDeContador } from './BotonConContador'
export { default as FormField } from './FormField'
// Design system v2 primitivos
export { default as Page } from './Page'
export { default as Section } from './Section'
export { default as Avanzado } from './Avanzado'
export { default as StatusBadge } from './StatusBadge'
export { default as BarraDeProgreso, tonoDeCarga, tonoDeToken } from './BarraDeProgreso'
export type { BarraDeProgresoProps, SegmentoDeBarra, TonoDeBarra } from './BarraDeProgreso'
// 21-12-2026 (PENDIENTE 99): la pieza de un esqueleto (forma, alto con nombre y ancho), para cargas propias.
export { Esqueleto } from './Skeletons'
export type { EsqueletoProps, AltoDeEsqueleto } from './Skeletons'
// PENDIENTE 54: marca de clasificación de la información (nivel de la empresa y prototipo).
export { default as MarcaDeClasificacion } from './MarcaDeClasificacion'
export type { MarcaDeClasificacionDatos } from './MarcaDeClasificacion'
export type { StatusBadgeKind, StatusBadgeProps } from './StatusBadge'
// 15-12-2026: el circuito de pasos (fichas de Aprobaciones y Procesos).
export { DatosDeFicha, FichaLateral, SeccionDeFicha } from './FichaLateral'
export { default as LineaDeTiempo } from './LineaDeTiempo'
export type { EstadoDePaso, PasoDeLinea } from './LineaDeTiempo'
// Migración al kit, fase 1 (16-11-2026): tabla común, casillas y controles.
export { Tabla, TablaSimple, CeldaEditable, EditorTexto, EditorLista, EditorFecha } from './Tabla'
// 24-11-2026 (paso 4): tamaño de botón por zona (GUIA §8.1).
export { ZonaDeBotones, useTamanoDeBoton } from './tamanoDeBoton'
export { default as EnlaceBoton } from './EnlaceBoton'
export { BotonFichero, SelectorDeFichero, SelectorDeFicheros } from './Ficheros'
export type { EnlaceBotonProps } from './EnlaceBoton'
export type { TamanoDeBoton } from './tamanoDeBoton'
export type { TablaProps, TablaSimpleProps, ColumnaTabla, EdicionDeCelda, OrdenDeTabla, ClaveDeFila, DensidadDeTabla, VacioDeTabla, CerrarEditor } from './Tabla'
export { SelectRico } from './SelectRico'
export type { SelectRicoProps, OpcionRica } from './SelectRico'
export { Checkbox, Radio, Switch, GrupoDeOpciones } from './Opciones'
export type { CheckboxProps, GrupoDeOpcionesProps, OpcionDeGrupo } from './Opciones'
export { BarraDeFiltros, FiltrosDeLista, Chip, Segmentado, Pulsable, FiltroArchivado, ARCHIVO_POR_DEFECTO, valorDeArchivo } from './Controles'
export type { BarraDeFiltrosProps, FiltrosDeListaProps, ChipProps, SegmentadoProps, OpcionSegmentada, PulsableProps, FiltroArchivadoProps, ValorArchivo } from './Controles'
// Etiqueta común (D-26): cuaderno, wiki y documentos
export { Etiqueta, colorDeEtiqueta } from './Etiqueta'
export type { EtiquetaProps } from './Etiqueta'
// Recurso externo («Externo · proveedor») en listas y selectores de persona
export { default as MarcaExterno, esExterno, textoMarcaExterno, etiquetaDePersona } from './MarcaExterno'
export type { PersonaConEmpresa } from './MarcaExterno'

export {
  ClientSelect, UserSelect, ProjectSelect,
  SprintSelect, EpicSelect, ContractSelect,
  MilestoneSelect, TaskSelect,
  AssetSelect, LicenseSelect, VendorSelect,
  TicketSelect, ProblemSelect, SubcontractorSelect, DocumentoSelect,
} from './EntitySelect'

export { useSort, useOrdenDeServidor, SortableTH, CabeceraSinOrden, ariaSort, ViewToggle, FilterSelect, ActiveFilters } from './TableControls'
// PENDIENTE 138/154: listas por páginas (pie «Cargar más») y virtualizadas
export { default as CargarMas } from './CargarMas'
export { default as VirtualList } from './VirtualList'
// Fechas propias del kit y periodo libre de los informes (16-11-2026)
export { CampoFecha, CampoRangoDeFechas } from './SelectorDeFecha'
export type { CampoFechaProps, CampoRangoDeFechasProps, TextosDeFecha } from './SelectorDeFecha'
export { default as DateInput } from './DateInput'
export { default as SelectorDePeriodo } from './SelectorDePeriodo'
// Errores de validación del servidor junto a cada campo (17-11-2026)
export { useErroresDeCampo } from './useErroresDeCampo'
export type { ErroresDeCampo } from './useErroresDeCampo'
// Rejilla única fila × día / semana y su navegador de mes (16-11-2026)
export { default as RejillaPersonaDia, NavegadorDeMes, NavegadorDeSemana, MuestraDeRejilla, columnasDeDias, columnasDeSemanas, rangoDelMes, rangoDeLaSemana, lunesDe, isoLocal } from './RejillaPersonaDia'
export type { RejillaPersonaDiaProps, FilaDeRejilla, ColumnaDeRejilla, CeldaDeRejilla, EntradaDeLeyenda, TonoDeRejilla } from './RejillaPersonaDia'

// ── Badge ─────────────────────────────────────────────────────────────────────


// ─────────────────────────────────────────────────────────────────────────────
// Tipos del kit
//
// Auditoría 2026-09 (modo estricto): este fichero es el kit de componentes que
// usa toda la aplicación y **no declaraba ni una sola prop**. La mitad de los
// componentes llevaban `: any` en la desestructuración y la otra mitad ni eso,
// así que cada sitio que los usa venía pasando lo que quería sin que nadie lo
// comprobara. Tiparlos aquí es lo que más rinde de la pasada: un error de props
// en el kit se multiplica por los sitios que lo llaman.
//
// Dos decisiones conscientes:
//
//  · `Table` y `DataTable` son **genéricas sobre la fila**. Es lo que son: la
//    tabla no sabe qué hay en la fila, la columna sí. Con la fila fijada a
//    `Record<string, unknown>` ninguna `interface` del dominio encajaría —las
//    interfaces de TypeScript no tienen índice implícito— y todas las llamadas
//    romperían por un detalle del sistema de tipos, no por un fallo real.
//  · `render` recibe el valor como `unknown`. Sale de `fila[col.key]`, que es un
//    acceso dinámico de verdad: prometer un tipo ahí sería inventarlo.
// ─────────────────────────────────────────────────────────────────────────────

/** La definición de una columna de `Table` / `DataTable`. */
export interface ColumnaDeTabla<T = unknown> {
  /** La clave con la que se lee el valor en la fila. */
  key: string
  label: React.ReactNode
  /** `false` desactiva la ordenación por esta columna (`DataTable`). */
  sortable?: boolean
  /** Clases de la celda (la base es `ui-celda-datos`). */
  className?: string
  style?: React.CSSProperties
  /** Pinta la celda. Sin él se muestra el valor crudo, o un guion si no hay. */
  render?: (valor: never, fila: T) => React.ReactNode
}

/** Convert snake_case to Title Case as fallback for unknown values. */
function humanize(str?: string | null): string {
  if (!str) return ''
  return String(str).replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}

interface BadgeProps {
  /** El valor crudo (p. ej. `p1_critical`); elige el tono y, si no hay
   *  `display` ni `children`, tambien el texto. */
  label?: string | null
  /** Texto a mostrar cuando el valor crudo no se quiere ensenar tal cual. */
  display?: React.ReactNode
  /** Tono semantico explicito (prevalece sobre el que sale de `label`). */
  tono?: StatusBadgeKind
  children?: React.ReactNode
  /** Sin uso: se conserva porque hay llamadas que lo pasan. */
  _color?: string
}

/** Tono de cada estado conocido (el resto, neutro). */
const TONO_DE_ESTADO: Record<string, StatusBadgeKind> = {
  low: 'success', medium: 'warning', high: 'danger', critical: 'danger',
  p1_critical: 'danger', p2_high: 'orange', p3_medium: 'warning', p4_low: 'neutral',
  active: 'accent', in_progress: 'accent',
  planning: 'neutral', todo: 'neutral', backlog: 'neutral', draft: 'neutral', normal: 'neutral', cancelled: 'neutral',
  paused: 'warning', in_review: 'warning', review: 'warning', submitted: 'warning', pending: 'warning',
  closed: 'success', done: 'success', accepted: 'success', approved: 'success', resolved: 'success',
  blocked: 'danger', rejected: 'danger', materialized: 'danger',
}

/**
 * Etiqueta de estado. Es `StatusBadge` (la unica pastilla del kit) con el
 * tono sacado del valor crudo: `<Badge label="approved" />`. Con `tono` y
 * `children` es una pastilla libre: `<Badge tono="warning">Pendiente</Badge>`.
 */
export function Badge({ label, display, tono, children, _color }: BadgeProps) {
  const t = useTextoUi()
  void _color
  const kind = tono ?? (label ? TONO_DE_ESTADO[label] : undefined) ?? 'neutral'
  const texto = children ?? display ?? etiquetaCodigo(t, 'estado', label, humanize(label))
  return <StatusBadge kind={kind}>{texto}</StatusBadge>
}

// ── LoadBar ───────────────────────────────────────────────────────────────────
interface LoadBarProps {
  value: number
  max?: number
  height?: number
  /** Etiqueta accesible; sin ella se anuncia el porcentaje. */
  label?: string
  /** `carga` (por defecto): verde, ámbar al 85 % y rojo al pasarse. `avance`: más es mejor, siempre en el color de acento. */
  modo?: 'carga' | 'avance'
  /** Color de un dato (gana sobre `modo`). Antes se pasaba y se ignoraba (ProjectDetailPage). */
  color?: string
}

/** Barra de carga o avance de siempre; desde el 21-12-2026 (PENDIENTE 99) la pinta `BarraDeProgreso`
 *  (`height` ≤ 4 → `fino`, ≤ 6 → `normal`, más → `grueso`). */
export function LoadBar({ value, max = 100, height = 5, label, modo = 'carga', color }: LoadBarProps) {
  const alto = height <= 4 ? 'fino' : height <= 6 ? 'normal' : 'grueso'
  return <BarraDeProgreso valor={value} max={max} alto={alto} etiqueta={label} color={color} tono={modo === 'avance' ? 'acento' : 'carga'} />
}

// ── Avatar ────────────────────────────────────────────────────────────────────
interface AvatarProps {
  name?: string
  size?: number
  /** Si hay foto se usa; si no, se pintan las iniciales. */
  url?: string | null
}

export function Avatar({ name = '', size = 34, url }: AvatarProps) {
  const initials = name.split(' ').slice(0, 2).map(w => w[0]).join('').toUpperCase()
  const palettes = [
    // 23-11-2026 (M14): fin del degradado como token (`--avatar-fin-*`, index.css).
    ['var(--accent)', 'var(--avatar-fin-accent)'], ['var(--success)', 'var(--avatar-fin-success)'], ['var(--warning)', 'var(--avatar-fin-warning)'],
    ['var(--danger)', 'var(--avatar-fin-danger)'], ['var(--purple)', 'var(--avatar-fin-purple)'], [CHART.sky, 'var(--surface-5)'],
  ]
  const [from, to] = palettes[name.charCodeAt(0) % palettes.length]
  return url ? (
    <img className="uiinde-imagen-avatar ui-imagen-dinamica" src={url} alt={name} loading="lazy" decoding="async" style={{ '--ui-index-width': px(size), '--ui-index-height': px(size) } as CSSProperties} />
  ) : (
    <div className="uiinde-avatar-iniciales ui-avatar-dinamico"
      role="img"
      aria-label={name || 'Usuario'}
      style={{ '--ui-index-width': px(size), '--ui-index-height': px(size), '--ui-index-font-size': px(Math.round(size * 0.36)), '--ui-index-background': `linear-gradient(145deg, ${from}, ${to})` } as CSSProperties}>
      {initials || '?'}
    </div>
  )
}

// ── Card ──────────────────────────────────────────────────────────────────────
interface CardProps {
  children?: React.ReactNode
  /** Auditoria 2026-09: se pasaba desde fuera y `Card` no lo reenviaba, asi que
   *  la clase no llegaba al DOM y el estilo que dependia de ella no existia. */
  className?: string
  style?: React.CSSProperties
  /** Resalta el borde y la sombra. */
  accent?: boolean
  /** Si se pasa, la tarjeta pasa a ser pulsable **y navegable con teclado**. */
  onClick?: (e: React.MouseEvent | React.KeyboardEvent) => void
  /** Relleno (24-11-2026, paso 2 de estabilidad de diseño): `normal` (`--card-pad`, 20 px), `compacto`
   *  (`--card-pad-compacto`, 12 × 16 px: filas, avisos, cifras pequeñas) o `plano` (sin relleno: lista o tabla
   *  dentro). Nunca un relleno propio en la clase de la pantalla. */
  tamano?: 'normal' | 'compacto' | 'plano'
  /** Dentro de otra tarjeta o panel: fondo `surface-3` y radio de campo. */
  inset?: boolean
}

/** Tarjeta del kit: `.ds-card` (fondo, borde, radio, relleno por tamaño y columna con `--card-gap` entre hijos). */
export function Card({ children, className, style, accent = false, onClick = undefined, tamano = 'normal', inset = false }: CardProps) {
  const cls = `ui-card ds-card${tamano !== 'normal' ? ` ds-card--${tamano}` : ''}${inset ? ' ds-card--inset' : ''}${accent ? ' ds-card--accent ui-card--accent' : ''}${onClick ? ' ds-card--clickable ui-card--click' : ''}${className ? ` ${className}` : ''}`
  if (onClick) {
    const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault()
        onClick(e)
      }
    }
    return (
      <div className={cls} onClick={onClick} onKeyDown={handleKeyDown} role="button" tabIndex={0} style={style}>
        {children}
      </div>
    )
  }
  return <div className={cls} style={style}>{children}</div>
}

// ── Acciones de una fila o tarjeta (30-11-2026, punto 11 de diseño) ──────────
/**
 * Contenedor estándar de las acciones de una fila, tarjeta o elemento de una lista: `.ui-acciones` (fila con
 * separación de 6 px, arriba a la derecha, sin estirarse) y los botones con texto de dentro en `sm` (32 px, el alto
 * de `IconButton variante="caja"`). Sustituye a `<div className="ui-acciones">` y a los `size="sm"` uno a uno.
 * Ver docs/GUIA_DE_DISENO.md §8.1.1.
 */
export function AccionesDeFila({ children, className }: { children?: React.ReactNode; className?: string }) {
  return (
    <div className={`ui-acciones${className ? ` ${className}` : ''}`}>
      <ZonaDeBotones tamano="sm">{children}</ZonaDeBotones>
    </div>
  )
}

// ── KPI Card ──────────────────────────────────────────────────────────────────
interface KpiCardProps {
  icon?: React.ReactNode
  label?: React.ReactNode
  value?: React.ReactNode
  sub?: React.ReactNode
  accent?: boolean
  danger?: boolean
  warning?: boolean
  /** Variacion en porcentaje. `undefined` esconde el indicador; 0 lo muestra
   *  en neutro, que no es lo mismo que no tener dato. */
  trend?: number
  /** La tarjeta abre algo (una pestaña, un filtro): se pinta como botón. */
  onClick?: () => void
  /** Nombre accesible del botón cuando hay `onClick`. */
  ariaLabel?: string
  /** De dónde sale la cifra (catálogo del motor o dato del panel, `OrigenDeLaCifra` de DashKit). */
  origen?: React.ReactNode
}

/**
 * KpiCard — la cifra de cabecera de una pantalla.
 *
 * 16-11-2026 (pasada de diseño): una sola forma para todo el producto, la de
 * /projects: cifra grande (sin monoespaciado), etiqueta en versalitas
 * (`ds-eyebrow`) debajo y, si hay, una línea de detalle. El icono es opcional,
 * pequeño y apagado (lucide); un emoji/texto como icono se ignora. `accent`,
 * `danger` y `warning` sólo colorean la cifra: la tarjeta no lleva borde ni
 * fondo de color (eran las variantes que hacían cada pantalla distinta).
 */
export function KpiCard({ icon, label, value, sub, accent, danger, warning, trend, onClick, ariaLabel, origen }: KpiCardProps) {
  const valueColor = danger ? 'var(--danger)' : warning ? 'var(--warning)' : accent ? 'var(--accent)' : 'var(--text-1)'
  const trendColor = (trend ?? 0) > 0 ? 'var(--success)' : (trend ?? 0) < 0 ? 'var(--danger)' : 'var(--text-3)'
  const icono = icon && typeof icon !== 'string' && typeof icon !== 'number' ? icon : null
  const Raiz = onClick ? 'button' : 'div'
  return (
    <Raiz className={`ds-card ui-kpi${onClick ? ' ui-kpi--boton' : ''}`} {...(onClick ? { type: 'button' as const, onClick, 'aria-label': ariaLabel } : {})}>
      <div className="ui-kpi__fila">
        <div className="ui-kpi__valor ui-tendencia-coloreada" style={{ '--ui-index-color': valueColor } as CSSProperties}>
          {value}
        </div>
        {(icono || trend !== undefined) && (
          <div className="ui-kpi__extra">
            {trend !== undefined && (
              <span className="uiinde-valor-tendencia ui-tendencia-coloreada" style={{ '--ui-index-color': trendColor } as CSSProperties}>
                {trend > 0 ? '↑' : trend < 0 ? '↓' : '—'} {Math.abs(trend)}%
              </span>
            )}
            {icono && <span className="ui-kpi__icono" aria-hidden>{icono}</span>}
          </div>
        )}
      </div>
      <div className="ds-eyebrow">{label}</div>
      {sub && <div className="ui-kpi__sub">{sub}</div>}
      {origen && <div className="ui-kpi__origen">{origen}</div>}
    </Raiz>
  )
}

/** Emojis y sus modificadores (selector de variante, unión de anchura cero). */
const RE_PICTOGRAMA_G = /[\p{Extended_Pictographic}\u{FE0F}\u{200D}]/gu

// ── Button ────────────────────────────────────────────────────────────────────
interface ButtonProps {
  children?: React.ReactNode
  onClick?: (e: React.MouseEvent<HTMLButtonElement>) => void
  /** `link`: boton con aspecto de enlace (texto en acento, sin caja). */
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost' | 'subtle' | 'link'
  /** Tamaño por contexto (24-11-2026, paso 4; GUIA §8.1): sin `size`, el de la zona
   *  (`sm` en cabeceras de sección y filas de tabla; `md` en el resto). Un `size` explícito es una
   *  excepción. `xs` está retirado: se pinta como `sm` (una sola altura compacta, la de IconButton). */
  size?: 'xs' | 'sm' | 'md' | 'lg'
  disabled?: boolean
  /** Deshabilita ademas de mostrar el spinner: un boton cargando no se pulsa. */
  loading?: boolean
  icon?: React.ReactNode
  className?: string
  style?: React.CSSProperties
  type?: 'button' | 'submit' | 'reset'
  title?: string
  'aria-label'?: string
  'aria-expanded'?: boolean
  'aria-pressed'?: boolean
  'aria-controls'?: string
  /** Marcas para tours y pruebas (`data-tour`, `data-testid`…). */
  [atributoData: `data-${string}`]: string | undefined
}

export function Button({ children, onClick, variant = 'primary', size, disabled = false, loading = false, icon = null, className, style, type = 'button', title = undefined, ...resto }: ButtonProps) {
  // 16-11-2026: `subtle` (azul claro) ya no es una variante del estándar; se
  // pinta como `secondary`. Las variantes son primary/secondary/ghost/danger.
  const v = variant === 'subtle' ? 'secondary' : ['primary', 'secondary', 'danger', 'ghost', 'link'].includes(variant) ? variant : 'primary'
  // 24-11-2026 (paso 4): el tamaño lo da la zona (ZonaDeBotones) si no se pasa; `xs` → `sm`.
  const tamanoDeZona = useTamanoDeBoton()
  const pedido = size ?? tamanoDeZona ?? 'md'
  const sz = pedido === 'xs' ? 'sm' : ['sm', 'md', 'lg'].includes(pedido) ? pedido : 'md'
  const isDisabled = disabled || loading
  // 16-11-2026 (pasada de diseño): red de seguridad para textos heredados. Un
  // "+ Nuevo…" pasa a icono Plus + "Nuevo…" y los emojis del texto se quitan
  // (el icono va en `icon` y es lucide). Un `icon` de texto (emoji) se ignora.
  let texto: React.ReactNode = children
  let iconoFinal: React.ReactNode = icon && typeof icon !== 'string' ? icon : null
  if (typeof texto === 'string') {
    texto = texto.replace(RE_PICTOGRAMA_G, '').replace(/\s{2,}/g, ' ').trim()
    const conMas = /^\+\s*/.exec(texto as string)
    if (conMas) {
      texto = (texto as string).slice(conMas[0].length)
      if (!iconoFinal) iconoFinal = <Plus aria-hidden />
    }
  } else if (Array.isArray(texto) && typeof texto[0] === 'string' && /^\s*\+/.test(texto[0])) {
    // `+ {t('…')}` llega como ['+ ', '…']
    const resto = texto[0].replace(/^\s*\+\s*/, '')
    texto = <>{resto}{React.Children.toArray(texto.slice(1))}</>
    if (!iconoFinal) iconoFinal = <Plus aria-hidden />
  }

  return (
    <button
      {...resto}
      type={type}
      title={title}
      onClick={isDisabled ? undefined : onClick}
      aria-disabled={isDisabled || undefined}
      aria-busy={loading || undefined}
      disabled={isDisabled}
      className={`ui-btn ui-btn--${v} ui-btn--${sz}${className ? ` ${className}` : ''}`}
      style={style}
    >
      {loading ? (
        <span className="uiinde-punto-giratorio" />
      ) : iconoFinal ? <span className="uiinde-icono-boton">{iconoFinal}</span> : null}
      {texto}
    </button>
  )
}

// ── Input ─────────────────────────────────────────────────────────────────────
// Auditoria 2026-11 (#10): la <label> no estaba asociada al control (sin
// htmlFor/id), asi que el lector de pantalla anunciaba "campo de edicion" sin
// nombre y pulsar la etiqueta no enfocaba. Ahora cada campo genera su id con
// useId (o usa el que se pase) y enlaza ayuda y error con aria-describedby.
export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'className' | 'style' | 'value' | 'type'> {
  label?: React.ReactNode
  value?: string | number | readonly string[]
  type?: string
  /** Solo pinta el asterisco: la validacion es de quien lo usa. */
  required?: boolean
  /** Clases del contenedor (la maqueta base es `ui-field`). */
  className?: string
  /** Clases extra del propio `<input>` (p. ej. `u-mono`). */
  inputClassName?: string
  style?: React.CSSProperties
  hint?: React.ReactNode
  /** Mensaje de error: se pinta bajo el campo y marca aria-invalid. */
  error?: React.ReactNode
  /** Id del control; si no se pasa se genera uno. */
  id?: string
  /** Nombre accesible cuando no hay `label` visible. */
  'aria-label'?: string
  min?: number | string
  max?: number | string
  step?: number | string
  /** Icono DENTRO del campo, a la izquierda (lucide, p. ej. `<Mail />`). El kit
   *  lo centra, le da el tamaño (`--campo-icono`), el relleno del texto y
   *  `aria-hidden`. Nunca un icono absoluto a mano junto a un Input. */
  icono?: React.ReactNode
  /** Icono o texto corto DENTRO del campo, a la derecha (unidad, estado…). */
  iconoFinal?: React.ReactNode
  /** Pinta una X para vaciar el campo cuando tiene valor (búsquedas). */
  onLimpiar?: () => void
}

/** Ids del control y de sus textos de apoyo (ayuda, error). */
function useIdsDeCampo(id: string | undefined, hint: unknown, error: unknown) {
  const generado = React.useId()
  const base = id || `campo-${generado}`
  const idHint = hint ? `${base}-ayuda` : undefined
  const idError = error ? `${base}-error` : undefined
  const describedBy = [idHint, idError].filter(Boolean).join(' ') || undefined
  return { base, idHint, idError, describedBy }
}


export const Input = React.forwardRef<HTMLInputElement, InputProps>(function Input({ label, value, onChange, placeholder, type = 'text', required, className, inputClassName, style, hint, error, id, 'aria-label': ariaLabel, maxLength, autoFocus, inputMode, disabled, min, max, step, onFocus, onBlur, icono, iconoFinal, onLimpiar, ...resto }, ref) {
  const t = useTextoUi()
  const { base, idHint, idError, describedBy } = useIdsDeCampo(id, hint, error)
  const propio = React.useRef<HTMLInputElement | null>(null)
  const unirRef = React.useCallback((nodo: HTMLInputElement | null) => {
    propio.current = nodo
    if (typeof ref === 'function') ref(nodo)
    else if (ref) ref.current = nodo
  }, [ref])
  // 16-11-2026: fecha, fecha y hora u hora → el selector propio del kit (nunca el nativo).
  // 24-11-2026: `type="month"` (AAAA-MM, con `min`/`max`) es el campo de mes del kit: el control nativo con el
  // aspecto, la etiqueta y el alto del kit (presupuestos, cargos internos). Nunca un <input type="month"> suelto.
  const modoFecha = type === 'date' ? 'fecha' : type === 'datetime-local' ? 'fechaHora' : type === 'time' ? 'hora' : null
  if (modoFecha) {
    return (
      <div className={className ? `ui-field ${className}` : 'ui-field'} style={style}>
        {label && (
          <label htmlFor={base} id={`${base}-etiqueta`} className="uiinde-estiloetiqueta">
            {label}{required && <span className="u-danger" aria-hidden="true"> *</span>}
          </label>
        )}
        <CampoFecha
          id={base}
          modo={modoFecha}
          value={value == null ? '' : String(value)}
          onChange={v => onChange?.(eventoDeCambio(v, undefined, base))}
          placeholder={placeholder}
          min={min == null ? undefined : String(min)}
          max={max == null ? undefined : String(max)}
          required={required}
          disabled={disabled}
          autoFocus={autoFocus}
          aria-labelledby={label ? `${base}-etiqueta` : undefined}
          aria-label={label ? undefined : ariaLabel}
          aria-describedby={describedBy}
          aria-invalid={error ? true : undefined}
        />
        {hint && <div id={idHint} className="u-text3-xs">{hint}</div>}
        {error && <div id={idError} role="alert" className="u-field-error">{error}</div>}
      </div>
    )
  }
  const adornos = Boolean(icono || iconoFinal || onLimpiar)
  const conValor = value != null && String(value) !== ''
  const clases = ['uiinde-campo-texto ui-redondeado-md ui-campo-borde', error ? 'ui-campo-borde--error' : '', icono ? 'ui-input--icono-ini' : '', (iconoFinal || onLimpiar) ? 'ui-input--icono-fin' : '', inputClassName ?? ''].filter(Boolean).join(' ')
  const campo = (
    <input className={clases}
      ref={unirRef}
      {...resto}
      id={base}
      aria-labelledby={label ? `${base}-etiqueta` : resto['aria-labelledby']}
      aria-label={label ? undefined : ariaLabel}
      type={type} value={value} onChange={onChange} placeholder={placeholder}
      maxLength={maxLength} autoFocus={autoFocus} inputMode={inputMode} disabled={disabled}
      min={min} max={max} step={step}
      required={required || undefined}
      aria-invalid={error ? true : undefined}
      aria-describedby={resto['aria-describedby'] ?? describedBy}
      onFocus={onFocus}
      onBlur={onBlur}
    />
  )
  return (
    <div className={className ? `ui-field ${className}` : 'ui-field'} style={style}>
      {label && (
        <label htmlFor={base} id={`${base}-etiqueta`} className="uiinde-estiloetiqueta">
          {label}{required && <span className="u-danger" aria-hidden="true"> *</span>}
        </label>
      )}
      {adornos ? (
        <span className="ui-input-caja">
          {icono && <span className="ui-input-caja__icono" aria-hidden="true">{icono}</span>}
          {campo}
          {(iconoFinal || (onLimpiar && conValor && !disabled)) && (
            <span className="ui-input-caja__fin">
              {iconoFinal && <span aria-hidden="true">{iconoFinal}</span>}
              {onLimpiar && conValor && !disabled && (
                <button type="button" className="ui-input-caja__limpiar" aria-label={t('uikit.borrar_busqueda')} title={t('uikit.borrar_busqueda')}
                  onClick={() => { onLimpiar(); propio.current?.focus() }}>
                  <X size={14} aria-hidden />
                </button>
              )}
            </span>
          )}
        </span>
      ) : campo}
      {hint && <div id={idHint} className="u-text3-xs">{hint}</div>}
      {error && <div id={idError} role="alert" className="u-field-error">{error}</div>}
    </div>
  )
})

// ── Buscador ──────────────────────────────────────────────────────────────────
// 23-11-2026: EL campo de búsqueda de la plataforma. Lupa dentro del campo
// (siempre en el mismo sitio, sin pisar el texto), X para vaciar y, si se
// pide, espera `retardo` ms antes de avisar (consultas al servidor). Nunca se
// monta a mano un icono absoluto junto a un Input.
export interface BuscadorProps extends Omit<InputProps, 'value' | 'onChange' | 'icono' | 'onLimpiar' | 'type'> {
  /** El texto buscado (vacío si llega null/undefined). */
  value: string | number | null | undefined
  /** Recibe el texto (no el evento). Con `retardo`, cuando se deja de escribir. */
  onChange: (valor: string) => void
  /** Milisegundos de espera antes de llamar a `onChange` (0 = al momento). */
  retardo?: number
}

export const Buscador = React.forwardRef<HTMLInputElement, BuscadorProps>(function Buscador({ value: valorExterno, onChange, retardo = 0, placeholder, 'aria-label': ariaLabel, label, className, ...resto }, ref) {
  const t = useTextoUi()
  const value = valorExterno == null ? '' : String(valorExterno)
  const [texto, setTexto] = React.useState(value)
  const aviso = React.useRef(onChange)
  aviso.current = onChange
  const ultimo = React.useRef(value)
  // Un cambio de fuera (limpiar filtros, URL) manda sobre lo escrito.
  React.useEffect(() => { if (value !== ultimo.current) { ultimo.current = value; setTexto(value) } }, [value])
  React.useEffect(() => {
    if (!retardo || texto === ultimo.current) return undefined
    const id = window.setTimeout(() => { ultimo.current = texto; aviso.current(texto) }, retardo)
    return () => window.clearTimeout(id)
  }, [texto, retardo])
  const cambiar = (v: string) => {
    setTexto(v)
    if (!retardo) { ultimo.current = v; aviso.current(v) }
  }
  const ph = placeholder ?? t('uikit.buscar')
  return (
    <Input ref={ref} {...resto} className={className ? `ui-buscador ${className}` : 'ui-buscador'} label={label} type="search" autoComplete="off"
      value={retardo ? texto : value} onChange={e => cambiar(e.target.value)}
      placeholder={ph} aria-label={label ? undefined : (ariaLabel ?? ph)}
      icono={<Search aria-hidden />}
      onLimpiar={() => { setTexto(''); ultimo.current = ''; aviso.current('') }} />
  )
})

// ── Textarea ──────────────────────────────────────────────────────────────────
// Mismo estilo, etiqueta, ayuda, error y aria que Input (migración al kit,
// 20-11-2026: ningún <textarea> suelto fuera de components/ui).
export interface TextareaProps extends Omit<React.TextareaHTMLAttributes<HTMLTextAreaElement>, 'className' | 'style'> {
  label?: React.ReactNode
  required?: boolean
  /** Clases del contenedor (la maqueta base es `ui-field`). */
  className?: string
  /** Clases extra del propio `<textarea>` (p. ej. `u-mono`). */
  inputClassName?: string
  style?: React.CSSProperties
  hint?: React.ReactNode
  error?: React.ReactNode
  id?: string
  'aria-label'?: string
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea({ label, required, className, inputClassName, style, hint, error, id, 'aria-label': ariaLabel, rows = 3, onFocus, onBlur, ...resto }, ref) {
  const { base, idHint, idError, describedBy } = useIdsDeCampo(id, hint, error)
  return (
    <div className={className ? `ui-field ${className}` : 'ui-field'} style={style}>
      {label && (
        <label htmlFor={base} id={`${base}-etiqueta`} className="uiinde-estiloetiqueta">
          {label}{required && <span className="u-danger" aria-hidden="true"> *</span>}
        </label>
      )}
      <textarea className={`uiinde-campo-texto ui-redondeado-md ui-campo-borde${error ? ' ui-campo-borde--error' : ''} ui-textarea${inputClassName ? ` ${inputClassName}` : ''}`}
        ref={ref}
        rows={rows}
        {...resto}
        id={base}
        aria-labelledby={label ? `${base}-etiqueta` : resto['aria-labelledby']}
        aria-label={label ? undefined : ariaLabel}
        required={required || undefined}
        aria-invalid={error ? true : undefined}
        aria-describedby={resto['aria-describedby'] ?? describedBy}
        onFocus={onFocus}
        onBlur={onBlur}
      />
      {hint && <div id={idHint} className="u-text3-xs">{hint}</div>}
      {error && <div id={idError} role="alert" className="u-field-error">{error}</div>}
    </div>
  )
})

// ── Select ────────────────────────────────────────────────────────────────────
// El unico desplegable de la app (16-11-2026, migracion al kit): `<select>`
// nativo estilizado, 38 px como Input y Button md (32 px con `tamano="sm"`).
// Con `label`/`hint`/`error` va dentro de un campo (`ui-field`); con `suelto`
// es solo el control, para barras de filtros y celdas de tabla.
interface SelectProps {
  label?: React.ReactNode
  value?: string | number
  onChange?: (e: React.ChangeEvent<HTMLSelectElement>) => void
  /** `disabled` deja ver la opción sin poder elegirla (p. ej. una granularidad no admitida). */
  options?: Array<{ value: string | number; label: string; disabled?: boolean }>
  /** Opciones propias (`<option>`, `<optgroup>`) tras las de `options`. */
  children?: React.ReactNode
  /** Clases del contenedor (la maqueta base es `ui-field`); con `suelto`, del `<select>`. */
  className?: string
  style?: React.CSSProperties
  hint?: React.ReactNode
  error?: React.ReactNode
  id?: string
  name?: string
  disabled?: boolean
  required?: boolean
  autoFocus?: boolean
  title?: string
  onBlur?: (e: React.FocusEvent<HTMLSelectElement>) => void
  onKeyDown?: (e: React.KeyboardEvent<HTMLSelectElement>) => void
  /** Nombre accesible cuando no hay `label` visible. */
  'aria-label'?: string
  'aria-describedby'?: string
  /** Marca el campo como erróneo (borde rojo) sin pintar mensaje: el mensaje lo pone quien llama. */
  'aria-invalid'?: boolean
  /** Texto de la opción vacía inicial («Selecciona…» por defecto); `false`
   *  la quita (cuando siempre hay un valor elegido). */
  placeholder?: string | false
  /** Solo el control, sin el campo con etiqueta (barras, tablas). */
  suelto?: boolean
  tamano?: 'sm' | 'md'
  /** Marcas para tours y pruebas. */
  [atributoData: `data-${string}`]: string | undefined
}

export function Select({ label, value, onChange, options = [], children, className, style, hint, error, id, disabled, required, 'aria-label': ariaLabel, 'aria-describedby': ariaDescribedBy, 'aria-invalid': ariaInvalid, placeholder, suelto = false, tamano = 'md', ...resto }: SelectProps) {
  const t = useTextoUi()
  const { base, idHint, idError, describedBy } = useIdsDeCampo(id, hint, error)
  const vacio = value === undefined || value === null || value === ''
  // 13-12-2026: si `options` ya trae su opción vacía («Por defecto», «Sin clasificación», «Todos»…) ESA es el estado
  // vacío: el «Selecciona…» de más quedaba primero y era lo que se veía con el valor vacío (Clasificación).
  const conVaciaPropia = options.some(o => o.value === '') || React.Children.toArray(children).some(c =>
    React.isValidElement<{ value?: unknown }>(c) && c.type === 'option' && c.props.value === '')
  const control = (
    <select className={`uiinde-campo-desplegable ui-redondeado-md ui-campo-borde${error || ariaInvalid ? ' ui-campo-borde--error' : ''} ${vacio ? 'ui-select-vacio' : 'ui-select-con-valor'}${tamano === 'sm' ? ' ui-select--sm' : ''}${suelto ? ' ui-select--suelto' : ''}${suelto && className ? ` ${className}` : ''}`}
      {...resto}
      id={suelto ? id : base}
      value={value} onChange={onChange}
      disabled={disabled} required={required || undefined}
      aria-label={label ? undefined : ariaLabel}
      aria-invalid={error || ariaInvalid ? true : undefined}
      aria-describedby={[describedBy, ariaDescribedBy].filter(Boolean).join(' ') || undefined}
      style={suelto ? style : undefined}
    >
      {placeholder !== false && !conVaciaPropia && <option value="">{placeholder ?? t('invoices.select')}</option>}
      {options.map(o => <option key={o.value} value={o.value} disabled={o.disabled || undefined}>{o.label}</option>)}
      {children}
    </select>
  )
  if (suelto) return control
  return (
    <div className={className ? `ui-field ${className}` : 'ui-field'} style={style}>
      {label && (
        <label htmlFor={base} className="uiinde-estiloetiqueta">
          {label}
        </label>
      )}
      {control}
      {hint && <div id={idHint} className="u-text3-xs">{hint}</div>}
      {error && <div id={idError} role="alert" className="u-field-error">{error}</div>}
    </div>
  )
}

// ── Spinner ───────────────────────────────────────────────────────────────────
interface SpinnerProps {
  size?: number
  color?: string
  label?: string
}

export function Spinner({ size = 22, color = 'var(--accent)', label }: SpinnerProps) {
  const t = useTextoUi()
  return (
    <div className="uiinde-rueda-carga ui-spinner-dinamico" role="status" aria-label={label ?? t('uikit.cargando')} style={{ '--ui-index-width': px(size), '--ui-index-height': px(size), '--ui-index-border-top-color': color } as CSSProperties} />
  )
}

// ── Cargando ──────────────────────────────────────────────────────────────────
interface CargandoProps {
  /** Texto debajo del spinner («Cargando facturas…»); también es su nombre accesible. */
  texto?: string
  /** Dentro de una tarjeta, sección o lista pequeña: menos aire (`--space-4`). */
  compacto?: boolean
}

/** Bloque de carga estándar (29-11-2026, paso 6 de estabilidad de diseño): el `Spinner` de 22 px
 *  centrado, con texto opcional debajo, y el mismo aire que `EmptyState` (`--space-12`; compacto
 *  `--space-4`). Sustituye a los «Cargando…» escritos a mano y a las cajas propias alrededor del
 *  spinner (`*-loading`, `*-cargando`, 60 px de relleno…). Para listas y tablas largas, los
 *  esqueletos (`SkeletonRows`, `SkeletonTable`). */
export function Cargando({ texto, compacto = false }: CargandoProps) {
  return (
    <div className={`ds-cargando${compacto ? ' ds-cargando--compacto' : ''}`}>
      <Spinner label={texto} />
      {texto && <span className="ds-cargando__texto" aria-hidden="true">{texto}</span>}
    </div>
  )
}

// ── Empty state ───────────────────────────────────────────────────────────────
// ── Iconos de los estados vacíos ─────────────────────────────────────────────
// 16-11-2026 (pasada de diseño): los vacíos se pintan SIEMPRE con un icono
// lucide. Antes `icon` aceptaba además un emoji o texto suelto "por
// compatibilidad" y medio producto pasaba un emoji: cada vacío salía
// distinto, con el emoji del sistema operativo y sin seguir el tema. Ahora un
// texto que no sea una de estas claves se ignora y sale el icono neutro.
const EMPTY_ICONS = {
  folder: <Folder size={28} strokeWidth={1.5} aria-hidden />,
  tasks: <ClipboardList size={28} strokeWidth={1.5} aria-hidden />,
  search: <Search size={28} strokeWidth={1.5} aria-hidden />,
  users: <Users size={28} strokeWidth={1.5} aria-hidden />,
  docs: <FileText size={28} strokeWidth={1.5} aria-hidden />,
  chart: <BarChart3 size={28} strokeWidth={1.5} aria-hidden />,
  inbox: <Inbox size={28} strokeWidth={1.5} aria-hidden />,
}

/** Las claves con nombre que acepta `EmptyState`/`DataTable` como `icon`. */
export type ClaveDeIconoVacio = keyof typeof EMPTY_ICONS

/** Un emoji (o cualquier carácter pictográfico) en un texto. */
const RE_PICTOGRAMA = /[\p{Extended_Pictographic}]/u

/** El icono que se pinta: un nodo (lucide) tal cual; una clave conocida, su
 *  icono; cualquier otro texto (emoji, "○", "!") → el icono neutro. */
function iconoDeVacio(icon: React.ReactNode): React.ReactNode {
  if (icon == null || icon === false || icon === '') return EMPTY_ICONS.inbox
  if (typeof icon === 'string') {
    const conocido = EMPTY_ICONS[icon as ClaveDeIconoVacio]
    if (conocido) return conocido
    if (import.meta.env.DEV && RE_PICTOGRAMA.test(icon)) {
      console.warn(`[EmptyState] icono "${icon}" ignorado: usa un icono lucide`)
    }
    return EMPTY_ICONS.inbox
  }
  return icon
}

interface EmptyStateProps {
  /** Un icono lucide sin `size` (`<Folder />`; el kit lo pinta a 28 px) o una clave de `EMPTY_ICONS`.
   *  Los emojis/textos ya no se pintan: salen como el icono neutro. */
  icon?: React.ReactNode
  /** Un SVG explicito, que gana sobre `icon`. */
  svgIcon?: React.ReactNode
  title?: React.ReactNode
  description?: React.ReactNode
  /** Un nodo de accion completo; gana sobre el par `ctaLabel` + `onCta`. */
  action?: React.ReactNode
  ctaLabel?: React.ReactNode
  onCta?: () => void
  /** Vacío de una lista o panel dentro de una tarjeta, sección o pestaña: menos aire
   *  (`--space-5` arriba y abajo en vez de `--space-12`). El icono sigue a 28 px. (29-11-2026, paso 6) */
  compacto?: boolean
}

export function EmptyState({ icon = null, svgIcon = null, title = '', description = '', action = null, ctaLabel = '', onCta = undefined, compacto = false }: EmptyStateProps) {
  const resolvedIcon = svgIcon || iconoDeVacio(icon)

  return (
    <div className={compacto ? 'empty-state empty-state--compacto' : 'empty-state'}>
      <div className="empty-state-icon" aria-hidden>{resolvedIcon}</div>
      <div className="empty-state-title">{title}</div>
      {description && <div className="empty-state-desc">{description}</div>}
      {(action || (ctaLabel && onCta)) && (
        <div className="uiinde-margen-superior">
          {/* El estado vacío siempre con botones md, aunque esté dentro de una fila o sección (paso 4). */}
          <ZonaDeBotones tamano={null}>
            {action || (
              <Button icon={<Plus aria-hidden />} onClick={onCta}>{ctaLabel}</Button>
            )}
          </ZonaDeBotones>
        </div>
      )}
    </div>
  )
}

// ── Modal ─────────────────────────────────────────────────────────────────────
/** Los anchos con nombre. `size` gana sobre el defecto y pierde contra un
 *  `width` explicito, que es el orden que uno espera: lo mas concreto manda. */
const ANCHOS_DE_MODAL: Record<'sm' | 'md' | 'lg' | 'xl', string> = {
  sm: 'var(--ancho-modal-sm)', md: 'var(--ancho-modal-md)', lg: 'var(--ancho-modal-lg)', xl: 'var(--ancho-modal-xl)',
}

/** Pie de un diálogo (24-11-2026, paso 3): los botones siempre en el mismo sitio y
 *  orden, el secundario («Cancelar») a la izquierda del principal y todo a la
 *  derecha. Se pasa como `footer` de Modal/PortalModal o va al final del contenido. */
export function PieDeModal({ children, className, enLinea = false }: {
  children: React.ReactNode
  className?: string
  /** 21-12-2026 (PENDIENTE 99): pie de un formulario incrustado (tarjeta, pestaña, panel, respuesta en línea)
   *  y no de un diálogo: mismos botones, mismo orden y a la derecha, sin la línea de arriba y más cerca del
   *  contenido. Sustituye a las filas propias `*-pie-acciones`, `*-botonera`, `*-foot`. */
  enLinea?: boolean
}) {
  return <div className={`modal-pie${enLinea ? ' modal-pie--en-linea' : ''}${className ? ` ${className}` : ''}`}>{children}</div>
}

interface ModalProps {
  open?: boolean
  onClose: () => void
  title?: React.ReactNode
  children?: React.ReactNode
  /** OBSOLETO (24-11-2026, paso 3): usa `size`. Los anchos sueltos se fueron (17
   *  distintos); el vigilante `modales` impide meter uno nuevo. Gana sobre `size`. */
  width?: number | string
  /** Ancho con nombre. Auditoria 2026-09: ocho llamadas ya lo pasaban y el
   *  componente **no tenia esta prop**, asi que React la descartaba sin avisar
   *  y esos ocho modales salian con el ancho por defecto. Lo destapo tipar las
   *  props del kit; antes no habia nada que pudiera destaparlo. */
  size?: 'sm' | 'md' | 'lg' | 'xl'
  subtitle?: React.ReactNode
  /** Botones del pie (`Cancelar` + principal): los pinta `PieDeModal`, siempre igual. */
  footer?: React.ReactNode
  /** 23-11-2026: false en modales de solo lectura o de confirmacion (no
   *  preguntan por cambios sin guardar al cerrar). Por defecto, true. */
  avisarSinGuardar?: boolean
  /** Controlado por la pantalla: si se pasa, manda sobre la deteccion
   *  automatica de cambios (eventos `input`/`change` del contenido). */
  cambiosSinGuardar?: boolean
}

export function Modal({ open, onClose, title, children, width, size, subtitle, footer, avisarSinGuardar = true, cambiosSinGuardar }: ModalProps) {
  const t = useTextoUi()
  const anchoFinal = width ?? ANCHOS_DE_MODAL[size ?? 'md']
  // Trampa de foco, Esc, devolucion del foco y aviso de cambios sin guardar
  // (fondo, Esc y X preguntan; el cierre programatico tras guardar, no).
  const { ref: dialogRef, pedirCierre, sinGuardar } = useDialogoEditable<HTMLDivElement>(open, onClose, { avisarSinGuardar, cambiosSinGuardar })

  if (!open) return null
  return (
    <div
      onMouseDown={e => { if (e.target === e.currentTarget) e.preventDefault(); pedirCierre() }}
      role="presentation" className="ui-fondo-modal"
    >
      <div className="uiinde-dialogo ui-sombra-dialogo ui-ancho-maximo-dinamico"
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label={typeof title === 'string' ? title : undefined}
        onMouseDown={e => e.stopPropagation()}
        style={{ '--ui-index-max-width': px(anchoFinal) } as CSSProperties}
      >
        <div className="uiinde-cabecera-pagina">
          <div>
            <h2 className="uiinde-titulo-dialogo">{title}</h2>
            {subtitle && <p className="uiinde-subtitulo-cabecera">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={pedirCierre}
            aria-label={t('uikit.cerrar')}
            className="uiinde-boton-paginacion"
          ><X size={14} aria-hidden="true" /></button>
        </div>
        {/* Un diálogo vuelve al tamaño de botón por defecto (md) aunque se abra desde una fila o sección (paso 4). */}
        <ZonaDeBotones tamano={null}>
          <SinGuardarContext.Provider value={sinGuardar}>{children}{footer && <PieDeModal>{footer}</PieDeModal>}</SinGuardarContext.Provider>
        </ZonaDeBotones>
      </div>
    </div>
  )
}

// ── DataTable ─────────────────────────────────────────────────────────────────
// 16-11-2026 (migracion al kit): `DataTable` y `Table` son `Tabla` con su API
// de siempre. DataTable anade el filtro de texto y la paginacion en cliente.
interface DataTableProps<T> {
  columns: Array<ColumnaDeTabla<T>>
  data?: T[]
  loading?: boolean
  emptyIcon?: React.ReactNode
  emptyTitle?: React.ReactNode
  pageSize?: number
}

export function DataTable<T>({ columns, data = [], loading, emptyIcon = 'inbox', emptyTitle, pageSize = DATA_TABLE_PAGE_SIZE }: DataTableProps<T>) {
  const t = useTextoUi()
  const [sort, setSort] = React.useState<{ col: string | null; dir: 'asc' | 'desc' }>({ col: null, dir: 'asc' })
  const [page, setPage] = React.useState(0)
  const [filter, setFilter] = React.useState('')

  const filtered = filter
    ? data.filter(row => Object.values(row as Record<string, unknown>).some(v => String(v || '').toLowerCase().includes(filter.toLowerCase())))
    : data
  const sorted = sort.col
    ? [...filtered].sort((a, b) => {
        const sortCol = sort.col as string
        const cmp = String((a as Record<string, unknown>)[sortCol] || '').localeCompare(String((b as Record<string, unknown>)[sortCol] || ''), undefined, { numeric: true })
        return sort.dir === 'asc' ? cmp : -cmp
      })
    : filtered
  const pages    = Math.max(1, Math.ceil(sorted.length / pageSize))
  const pageData = sorted.slice(page * pageSize, (page + 1) * pageSize)

  return (
    <div>
      {data.length > pageSize && (
        <div className="u-mb-12">
          <input data-sin-guardar="ignorar" aria-label={t('uikit.filtrar')} value={filter} onChange={e => { setFilter(e.target.value); setPage(0) }}
            placeholder={t('uikit.filtrar')} className="uiinde-campo-buscador" />
        </div>
      )}
      <Tabla<T>
        columnas={columns.map(c => ({ ...c, sortable: c.sortable !== false }))}
        filas={pageData}
        orden={sort}
        onOrden={setSort}
        cargando={loading}
        vacio={{ icono: iconoDeVacio(emptyIcon), titulo: emptyTitle ?? t('uikit.sin_datos') }}
      />
      {pages > 1 && (
        <div className="uiinde-acciones-cabecera">
          <span className="u-text3-xs">{t('uikit.n_registros', { n: sorted.length })}</span>
          <button type="button" aria-label={t('pagination.anterior')} className={`uiinde-btnbase ${page === 0 ? 'ui-boton-inactivo' : 'ui-boton-activo'}`} onClick={() => setPage(p => Math.max(0, p-1))} disabled={page === 0}>‹</button>
          <span className="uiinde-indicador-pagina">{page+1} / {pages}</span>
          <button type="button" aria-label={t('pagination.siguiente')} className={`uiinde-btnbase ${page === pages-1 ? 'ui-boton-inactivo' : 'ui-boton-activo'}`} onClick={() => setPage(p => Math.min(pages-1, p+1))} disabled={page === pages-1}>›</button>
        </div>
      )}
    </div>
  )
}

// ── Table simple ──────────────────────────────────────────────────────────────
interface TableProps<T> {
  columns?: Array<ColumnaDeTabla<T>>
  data?: T[]
  /** Si se pasa, cada fila es pulsable **y navegable con teclado**. */
  onRowClick?: (fila: T) => void
}

export function Table<T>({ columns = [], data = [], onRowClick }: TableProps<T>) {
  return <Tabla<T> columnas={columns} filas={data} onFila={onRowClick} claveDeFila={(_f, i) => i} />
}

export { useDialogo, useDialogoEditable } from './useDialogo'
export type { OpcionesDeDialogo, DialogoEditable } from './useDialogo'
export { Drawer } from './Drawer'
// Cambios sin guardar (23-11-2026): ver DESIGN_SYSTEM.md, seccion Modal / Drawer.
export { useCambiosSinGuardar, useSinGuardarDelDialogo, avisarCambio, hayCambiosSinGuardar, cambiosGuardados, confirmarDescarte, EVENTO_CAMBIO } from './useCambiosSinGuardar'
export type { CambiosSinGuardar, OpcionesSinGuardar, SinGuardarDelDialogo } from './useCambiosSinGuardar'
// Puntos de corte (PENDIENTE 143, 22-12-2026): la escala única de anchos (GUIA_DE_DISENO §5.6).
export { PUNTOS_DE_CORTE, ANCHOS_DE_CORTE, hasta, desde, ventanaHasta } from './puntosDeCorte'
export type { PuntoDeCorte } from './puntosDeCorte'
