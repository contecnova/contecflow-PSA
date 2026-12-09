/**
 * Piezas comunes del gestor documental (F3, 30-11-2026; docs/DOCUMENTOS.md §25).
 *
 * Datos compartidos (carpetas, tipos, clasificaciones), etiquetas traducidas de niveles,
 * estados y motivos, pastillas (siempre `StatusBadge`) y el selector de fichero.
 */
import { useMemo, useRef, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { File as FicheroGenerico, FileArchive, FileAudio, FileImage, FileSpreadsheet, FileText, FileVideo, Paperclip, Quote } from 'lucide-react'
import { Button, Pulsable, StatusBadge, type StatusBadgeKind } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { STALE_DEFAULT_MS } from '../../constants/timings'
import {
  CLAVES_DOCUMENTOS, documentosApi,
  type Carpeta, type Cita, type Clasificacion, type EstadoDeVersion, type MotivoDeAcceso, type NivelDeAcceso,
  type Textos3, type TipoDocumental,
} from '../../services/api/documentosGestor'
import './Documentos.css'

export type Traductor = (k: string, p?: Record<string, unknown> | string) => string

// ── Datos compartidos ────────────────────────────────────────────────────────

export function useCarpetas() {
  return useQuery({ queryKey: CLAVES_DOCUMENTOS.carpetas, queryFn: documentosApi.carpetas, staleTime: STALE_DEFAULT_MS })
}

export function useTipos(incluirInactivos = false) {
  return useQuery({ queryKey: CLAVES_DOCUMENTOS.tipos(incluirInactivos), queryFn: () => documentosApi.tipos(incluirInactivos), staleTime: STALE_DEFAULT_MS })
}

export function useClasificaciones() {
  return useQuery({ queryKey: CLAVES_DOCUMENTOS.clasificaciones, queryFn: documentosApi.clasificaciones, staleTime: STALE_DEFAULT_MS })
}

/** El texto en el idioma activo de un objeto {es, en, zh} (cae a es y a la clave). */
export function textoEnIdioma(textos: Partial<Textos3> | null | undefined, lang: string, defecto = ''): string {
  const t = textos || {}
  return (t as Record<string, string | undefined>)[lang] || t.es || t.en || defecto
}

export function useNombreDeTipo() {
  const { lang } = useAppLang()
  const { data: tipos = [] } = useTipos(true)
  return useMemo(() => {
    const porId = new Map(tipos.map(x => [x.id, x]))
    return (id: string | null | undefined) => {
      const tipo = id ? porId.get(id) : undefined
      return tipo ? textoEnIdioma(tipo.nombres, lang, tipo.clave) : '—'
    }
  }, [tipos, lang])
}

export function nombreDeTipo(tipo: TipoDocumental, lang: string) {
  return textoEnIdioma(tipo.nombres, lang, tipo.clave)
}

// ── Árbol de carpetas ────────────────────────────────────────────────────────

export type NodoDeCarpeta = Carpeta & { hijas: NodoDeCarpeta[] }

/** Nodos raíz con sus hijas (las que llegan como camino sin su padre visible quedan arriba). */
export function construirArbol(carpetas: Carpeta[]): NodoDeCarpeta[] {
  const nodos = new Map<string, NodoDeCarpeta>(carpetas.map(c => [c.id, { ...c, hijas: [] }]))
  const raices: NodoDeCarpeta[] = []
  for (const n of nodos.values()) {
    const padre = n.padre_id ? nodos.get(n.padre_id) : undefined
    if (padre) padre.hijas.push(n)
    else raices.push(n)
  }
  const ordenar = (l: NodoDeCarpeta[]) => {
    l.sort((a, b) => a.nombre.localeCompare(b.nombre, undefined, { sensitivity: 'base' }))
    l.forEach(h => ordenar(h.hijas))
  }
  ordenar(raices)
  return raices
}

/** «Documentos / Proyectos / PRJ-1» de cada carpeta visible (para desplegables). */
export function rutasLegibles(carpetas: Carpeta[]): Map<string, string> {
  const porId = new Map(carpetas.map(c => [c.id, c]))
  const salida = new Map<string, string>()
  for (const c of carpetas) {
    const nombres = c.ruta.split('/').filter(Boolean).map(id => porId.get(id)?.nombre).filter(Boolean) as string[]
    salida.set(c.id, (nombres.length ? nombres : [c.nombre]).join(' / '))
  }
  return salida
}

/** Opciones de carpeta ordenadas por su ruta (para `Select`). */
export function opcionesDeCarpeta(carpetas: Carpeta[], excluirRamaDe?: string | null) {
  const rutas = rutasLegibles(carpetas)
  return carpetas
    .filter(c => !excluirRamaDe || !c.ruta.split('/').includes(excluirRamaDe))
    .map(c => ({ value: c.id, label: rutas.get(c.id) || c.nombre }))
    .sort((a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: 'base' }))
}

// ── Etiquetas y pastillas ────────────────────────────────────────────────────

const TONO_CLASIFICACION: Record<Clasificacion, StatusBadgeKind> = {
  publico: 'success', interno: 'info', confidencial: 'warning', restringido: 'danger',
}

const TONO_ESTADO: Record<EstadoDeVersion, StatusBadgeKind> = {
  borrador: 'neutral', en_aprobacion: 'warning', vigente: 'success', obsoleto: 'neutral',
}

export function etiquetaClasificacion(t: Traductor, c: string | null | undefined) {
  return c ? t(`documentos.clasif_${c}`) : t('documentos.clasif_heredada')
}

export function etiquetaEstado(t: Traductor, e: string | null | undefined) {
  return e ? t(`documentos.estado_${e}`) : '—'
}

export function etiquetaNivel(t: Traductor, n: NivelDeAcceso | string | null | undefined) {
  return n ? t(`documentos.nivel_${n}`) : t('documentos.nivel_ninguno')
}

export function etiquetaMotivo(t: Traductor, m: MotivoDeAcceso | string | null | undefined) {
  return m ? t(`documentos.motivo_${m}`) : '—'
}

/** Fuente del índice de conocimiento (`documento`, `kb`, `wiki`, `leccion`, `cuaderno`; F4). */
export function etiquetaFuente(t: Traductor, f: string | null | undefined) {
  return f ? t(`documentos.fuente_${f}`, f) : '—'
}

/** Segundos como `m:ss` (o `h:mm:ss` desde una hora): el momento citado de un vídeo o un audio (F5). */
export function fmtSegundo(s: number | null | undefined): string {
  if (s == null || !Number.isFinite(s) || s < 0) return ''
  const total = Math.floor(s)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const seg = String(total % 60).padStart(2, '0')
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${seg}` : `${String(m).padStart(2, '0')}:${seg}`
}

/** «02:15» o «02:15–02:40» de una cita de medio; vacío si no lo es. */
export function momentoDeCita(c: { segundo?: number | null; segundo_fin?: number | null }): string {
  if (c.segundo == null) return ''
  const fin = c.segundo_fin != null && c.segundo_fin > c.segundo ? `–${fmtSegundo(c.segundo_fin)}` : ''
  return `${fmtSegundo(c.segundo)}${fin}`
}

/** «v3 · pág. 7 · párr. 4» de una cita del índice (versión, página, párrafo, hoja y, en medios, el momento). */
export function sitioDeCita(t: Traductor, c: Pick<Cita, 'version' | 'pagina' | 'parrafo'> & { hoja?: string | null; segundo?: number | null; segundo_fin?: number | null }) {
  const momento = momentoDeCita(c)
  return [
    c.version ? `v${c.version}` : null,
    c.pagina ? t('documentos.cita_pagina', { n: c.pagina }) : null,
    c.parrafo ? t('documentos.cita_parrafo', { n: c.parrafo }) : null,
    c.hoja ? t('documentos.cita_hoja', { hoja: c.hoja }) : null,
    momento ? t('documentos.cita_momento', { t: momento }) : null,
  ].filter(Boolean).join(' · ')
}

/** Tono del estado de un documento en el índice (`documents.estado_indice`; F5: `transcripcion_pendiente`). */
const TONO_INDICE: Record<string, StatusBadgeKind> = {
  indexado: 'success', pendiente: 'neutral', sin_texto: 'neutral', fallido: 'danger', transcripcion_pendiente: 'warning',
}

export function PastillaDeIndice({ estado }: { estado: string | null | undefined }) {
  const { t } = useAppLang()
  return (
    <StatusBadge kind={estado ? TONO_INDICE[estado] ?? 'neutral' : 'neutral'} caps={false}>
      {estado ? t(`documentos.indice_${estado}`, estado) : t('documentos.indice_sin_dato')}
    </StatusBadge>
  )
}

export function PastillaDeClasificacion({ nivel, titulo }: { nivel: string | null | undefined; titulo?: string }) {
  const { t } = useAppLang()
  if (!nivel) return null
  return (
    <StatusBadge kind={TONO_CLASIFICACION[nivel as Clasificacion] ?? 'neutral'} caps={false} title={titulo}>
      {etiquetaClasificacion(t as Traductor, nivel)}
    </StatusBadge>
  )
}

/** Una cita del índice de cualquier fuente: `[n] título · fuente · sitio` y su extracto; si trae `enlace`
 *  (ruta interna), se pulsa y lleva allí (Nexus, F4). */
export function CitaConEnlace({ cita, onIr, id }: {
  cita: Partial<Cita> & { n: number }
  onIr: (enlace: string) => void
  id?: string
}) {
  const { t } = useAppLang()
  const sitio = sitioDeCita(t as Traductor, {
    version: cita.version ?? null, pagina: cita.pagina ?? null, parrafo: cita.parrafo ?? null, hoja: cita.hoja ?? null,
    segundo: cita.segundo ?? null, segundo_fin: cita.segundo_fin ?? null,
  })
  const enlace = cita.enlace && cita.enlace.startsWith('/') ? cita.enlace : null
  const contenido = (
    <>
      <span className="doc-cita__titulo">
        <Quote size={14} aria-hidden="true" /> [{cita.n}] {cita.titulo || '—'}
      </span>
      <span className="doc-ayuda">{[etiquetaFuente(t as Traductor, cita.fuente), sitio].filter(Boolean).join(' · ')}</span>
      {cita.extracto_retenido
        ? <span className="doc-ayuda">{t('documentos.extracto_retenido')}</span>
        : cita.extracto && <span className="doc-cita__extracto">{cita.extracto}</span>}
    </>
  )
  return (
    <div role="listitem" id={id}>
      {enlace
        ? <Pulsable className="doc-cita" title={t('documentos.abrir_cita_fuente')} onClick={() => onIr(enlace)}>{contenido}</Pulsable>
        : <div className="doc-cita">{contenido}</div>}
    </div>
  )
}

export function PastillaDeEstado({ estado }: { estado: string | null | undefined }) {
  const { t } = useAppLang()
  if (!estado) return null
  return (
    <StatusBadge kind={TONO_ESTADO[estado as EstadoDeVersion] ?? 'neutral'} outline={estado === 'obsoleto'} caps={false}>
      {etiquetaEstado(t as Traductor, estado)}
    </StatusBadge>
  )
}

// ── Ficheros ─────────────────────────────────────────────────────────────────

export function fmtBytes(b: number | null | undefined) {
  if (!b) return ''
  if (b < 1024) return `${b} B`
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / 1048576).toFixed(1)} MB`
}

export type ClaseDeFichero = 'pdf' | 'imagen' | 'audio' | 'video' | 'hoja' | 'texto' | 'comprimido' | 'otro'

const EXT_AUDIO = ['mp3', 'wav', 'ogg', 'oga', 'm4a', 'aac', 'flac', 'opus', 'weba']
const EXT_VIDEO = ['mp4', 'm4v', 'webm', 'mov', 'ogv', 'mkv', 'avi']

export function claseDeFichero(mime: string | null | undefined, nombre: string | null | undefined): ClaseDeFichero {
  const ext = (nombre || '').split('.').pop()?.toLowerCase() ?? ''
  if (mime?.startsWith('image/')) return 'imagen'
  // F5 (D11): vídeo y audio se reproducen en la vista previa y se transcriben.
  if (mime?.startsWith('video/') || (!mime && EXT_VIDEO.includes(ext))) return 'video'
  if (mime?.startsWith('audio/') || (!mime && EXT_AUDIO.includes(ext))) return 'audio'
  if (mime === 'application/pdf' || ext === 'pdf') return 'pdf'
  if (mime?.includes('spreadsheet') || mime?.includes('excel') || ['xls', 'xlsx', 'csv'].includes(ext)) return 'hoja'
  if (['zip', 'tar', 'gz', 'rar', '7z'].includes(ext)) return 'comprimido'
  if (mime?.startsWith('text/') || mime?.includes('word') || ['txt', 'md', 'doc', 'docx', 'odt', 'rtf'].includes(ext)) return 'texto'
  return 'otro'
}

const ICONO_DE_FICHERO: Record<ClaseDeFichero, ReactNode> = {
  pdf: <FileText aria-hidden="true" />, imagen: <FileImage aria-hidden="true" />, hoja: <FileSpreadsheet aria-hidden="true" />,
  audio: <FileAudio aria-hidden="true" />, video: <FileVideo aria-hidden="true" />,
  texto: <FileText aria-hidden="true" />, comprimido: <FileArchive aria-hidden="true" />, otro: <FicheroGenerico aria-hidden="true" />,
}

export function IconoDeFichero({ mime, nombre }: { mime?: string | null; nombre?: string | null }) {
  const clase = claseDeFichero(mime, nombre)
  return <span className={`doc-icono doc-icono--${clase}`}>{ICONO_DE_FICHERO[clase]}</span>
}

/** Botón «Elegir fichero» con el nombre elegido al lado (input nativo oculto, con nombre accesible). */
export function SelectorDeFichero({ fichero, onFichero, etiqueta, disabled, accept }: {
  fichero: File | null
  onFichero: (f: File | null) => void
  etiqueta: string
  disabled?: boolean
  /** Tipos que ofrece el diálogo del sistema (el servidor valida igual). */
  accept?: string
}) {
  const { t } = useAppLang()
  const ref = useRef<HTMLInputElement | null>(null)
  return (
    <div className="doc-fichero">
      <input ref={ref} type="file" className="u-sr-only" aria-label={etiqueta} disabled={disabled} accept={accept}
        onChange={e => onFichero(e.target.files?.[0] ?? null)} />
      <Button variant="secondary" icon={<Paperclip />} onClick={() => ref.current?.click()} disabled={disabled}>
        {fichero ? t('documentos.cambiar_fichero') : etiqueta}
      </Button>
      {fichero && <span className="doc-fichero__nombre">{fichero.name} · {fmtBytes(fichero.size)}</span>}
    </div>
  )
}
