/**
 * Ficha de un documento (cajón lateral) del gestor documental (F3, docs/DOCUMENTOS.md §25).
 *
 * Cabecera con tipo, carpeta, clasificación efectiva y estado de la versión vigente; acciones (descargar,
 * reservar, resumen con IA —no con lo que pasa del tope de IA externa, D6—, mover, papelera); pestañas:
 * Vista previa (abre la página citada), Versiones (estados y aprobación con SoD), Metadatos (formulario del
 * tipo), Acceso («quién puede ver esto y por qué»), Enlaces, Ciclo de vida (revisión, retención,
 * disposición, índice), Historial (auditoría, con `empresa.administrar`) y Preguntar (con cita).
 *
 * F4 (§26): con clasificación efectiva confidencial o restringida, la vista previa lleva encima una marca de
 * agua (clasificación · persona · fecha; no bloquea la interacción) y la descarga pasa por
 * `/documents/{id}/descarga-marcada` (blob con la sesión; avisa si no es PDF y sale sin marca).
 *
 * F5 (§27): con `requiere_marca` el servidor no da `download_url` (ni en las versiones): la descarga y la vista
 * previa van SIEMPRE por la ruta marcada (blob con la sesión; la ofimática marcada baja como PDF con el nombre
 * de `Content-Disposition`). Vídeo y audio se reproducen con el reproductor del navegador (el fichero, también
 * por la ruta marcada), saltan al segundo citado (`?segundo=`) y llevan debajo su transcripción (segmentos
 * pulsables, estado, transcribir de nuevo y borrar).
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Download, Eye, FileClock, FolderInput, History, Info, Link2, Lock, LockOpen, MessageSquareText, RefreshCcw,
  ScrollText, ShieldCheck, Sparkles, Trash2, X,
} from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, Cargando, Segmentado, Drawer, EmptyState, EnlaceBoton, EstadoDeError, IconButton, Modal, PieDeModal, Section,
  StatusBadge, Tabla, TablaSimple, Tabs, type StatusBadgeKind,
} from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { downloadBlob, extractErr, fmtDate, fmtDateTime } from '../../utils/helpers'
import { sanitizeUrl } from '../../utils/security'
import {
  CLAVES_DOCUMENTOS, codigoDelError, documentosApi, nombreDeLaDescarga,
  type DescargaMarcada, type EstadoDeTranscripcion, type SegmentoDeTranscripcion, type VersionGestor,
} from '../../services/api/documentosGestor'
import {
  claseDeFichero, etiquetaClasificacion, fmtBytes, fmtSegundo, IconoDeFichero, PastillaDeClasificacion, PastillaDeEstado,
  rutasLegibles, useCarpetas, useNombreDeTipo, type Traductor,
} from './comun'
import { ModalMover } from './DialogosDeCarpeta'
import { PestanaAcceso, PestanaCiclo, PestanaEnlaces, PestanaHistorial, PestanaMetadatos } from './PestanasDeFicha'
import PestanaVersiones from './PestanaVersiones'
import { BotonFavorito } from './FavoritosDeDocumentos'
import PreguntarALosDocumentos from './PreguntarALosDocumentos'

/** Sitio citado: página y párrafo (texto) o segundo (vídeo y audio transcritos, F5). */
export type DestinoDeCita = { pagina?: number | null; parrafo?: number | null; segundo?: number | null }

/** Clasificaciones con marca de agua si el servidor no dice `requiere_marca` (§26; F5 lo decide el umbral). */
const CON_MARCA_DE_AGUA = new Set(['confidencial', 'restringido'])

/** Enlace de descarga directa de una versión; null si no lo hay (F5: con `requiere_marca` nunca lo hay). */
export function descargaDirecta(v: Pick<VersionGestor, 'download_url' | 's3_url'> | null | undefined, requiereMarca = false): string | null {
  if (!v || requiereMarca) return null
  return v.download_url || v.s3_url || null
}

/** ¿Lleva marca de agua? Lo dice el servidor (`requiere_marca`); si no lo dice, confidencial o superior. */
export function llevaMarca(doc: { requiere_marca?: boolean; clasificacion_efectiva?: string | null } | null | undefined): boolean {
  if (!doc) return false
  return typeof doc.requiere_marca === 'boolean' ? doc.requiere_marca : CON_MARCA_DE_AGUA.has(doc.clasificacion_efectiva ?? '')
}

export default function FichaDeDocumento({ documentoId, cita, onClose, onAbrirOtro }: {
  documentoId: string
  /** Página y párrafo citados (`/documents?doc=…&pagina=…&parrafo=…`). */
  cita?: DestinoDeCita | null
  onClose: () => void
  /** Una cita del panel «Preguntar» apunta a otro documento. */
  onAbrirOtro?: (id: string, cita: DestinoDeCita) => void
}) {
  const { t } = useAppLang()
  const { user, puede } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const nombreDeTipo = useNombreDeTipo()
  const { data: carpetas = [] } = useCarpetas()
  const rutas = useMemo(() => rutasLegibles(carpetas), [carpetas])
  const [pestana, setPestana] = useState('vista')
  const [destino, setDestino] = useState<DestinoDeCita | null>(cita ?? null)
  const [versionVista, setVersionVista] = useState<string | null>(null)
  const [moviendo, setMoviendo] = useState(false)
  useEffect(() => { setDestino(cita ?? null); if (cita?.pagina || cita?.segundo != null) setPestana('vista') }, [cita])

  const ficha = useQuery({ queryKey: CLAVES_DOCUMENTOS.ficha(documentoId), queryFn: () => documentosApi.ficha(documentoId) })
  const acceso = useQuery({ queryKey: CLAVES_DOCUMENTOS.acceso(documentoId), queryFn: () => documentosApi.acceso(documentoId), retry: false })
  const doc = ficha.data
  const nivel = acceso.data?.acceso.nivel ?? null
  const puedeEditar = nivel === 'editor' || nivel === 'admin'
  const esAdmin = nivel === 'admin'
  const reserva = doc?.checkout
  const reservadoPorOtro = !!reserva && !reserva.mine
  // PENDIENTE 50: lo que pasa del tope no sale fuera, pero sí va a la IA local de la empresa si la hay.
  const iaLocal = !!acceso.data?.ia_local_disponible
  const iaPermitida = (acceso.data?.ia_externa_permitida ?? true) || iaLocal

  const requiereMarca = !!doc?.requiere_marca
  const versiones: VersionGestor[] = useMemo(() => (doc?.versions ?? []).map(v => ({ ...v, download_url: descargaDirecta(v, requiereMarca) })), [doc?.versions, requiereMarca])
  const vigente = versiones.find(v => v.estado === 'vigente') ?? null
  const vista = versiones.find(v => v.id === versionVista) ?? vigente ?? versiones[0] ?? null

  const refrescar = () => {
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.ficha(documentoId) })
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.acceso(documentoId) })
    void qc.invalidateQueries({ queryKey: ['documentos', 'lista'] })
  }
  const reservar = useMutation({
    mutationFn: (accion: 'reservar' | 'liberar' | 'forzar') =>
      accion === 'reservar' ? documentosApi.reservar(documentoId) : documentosApi.liberar(documentoId, accion === 'forzar'),
    onSuccess: (_r, accion) => { refrescar(); toast.success(t(accion === 'reservar' ? 'documentos.reservado' : 'documentos.liberado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const resumen = useMutation({
    mutationFn: () => documentosApi.resumenIa(documentoId),
    onSuccess: () => { refrescar(); setPestana('metadatos'); toast.success(t('documentos.resumen_hecho')) },
    onError: e => toast.error(extractErr(e)),
  })
  const mover = useMutation({
    mutationFn: (destinoId: string) => documentosApi.mover(documentoId, destinoId),
    onSuccess: () => { refrescar(); setMoviendo(false); toast.success(t('documentos.movido')) },
    onError: e => toast.error(extractErr(e)),
  })
  const conMarca = llevaMarca(doc)
  const descargarMarcada = useMutation({
    mutationFn: () => documentosApi.descargaMarcada(documentoId, vista?.id),
    onSuccess: (r: DescargaMarcada) => {
      downloadBlob(r.blob, nombreDeLaDescarga(r, vista?.file_name || doc?.title || 'documento'))
      if (r.marca === 'no-aplicable') toast.warning(t('documentos.descarga_sin_marca'))
      else if (r.marca === 'marcada') toast.success(t('documentos.descarga_marcada'))
      else if (r.marca === 'marcada-pdf') toast.success(t('documentos.descarga_marcada_pdf'))
    },
    onError: e => toast.error(codigoDelError(e).codigo === 'documento_sin_marca' ? t('documentos.documento_sin_marca') : extractErr(e)),
  })
  const marcaDeAgua = conMarca && doc ? t('documentos.marca_de_agua', {
    clasificacion: etiquetaClasificacion(t as Traductor, doc.clasificacion_efectiva).toLocaleUpperCase(),
    persona: [user?.full_name, user?.email ? `<${user.email}>` : null].filter(Boolean).join(' ') || '—',
    fecha: fmtDate(new Date()),
  }) : null
  // Sin enlace directo (F5: `requiere_marca`) o con marca, la descarga va por la ruta marcada.
  const botonDescargar: ReactNode = !vista ? null : conMarca || !vista.download_url ? (
    <Button variant="secondary" icon={<Download />} loading={descargarMarcada.isPending} onClick={() => descargarMarcada.mutate()}
      title={conMarca ? t('documentos.descarga_marcada_ayuda') : undefined}>{t('documentos.descargar')}</Button>
  ) : (
    <EnlaceBoton href={sanitizeUrl(vista.download_url)} externo icon={<Download />}>{t('documentos.descargar')}</EnlaceBoton>
  )
  const tirar = useMutation({
    mutationFn: () => documentosApi.tirar(documentoId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.todo })
      toast.success(t('documentos.a_la_papelera_hecho'))
      onClose()
    },
    onError: e => toast.error(extractErr(e)),
  })

  const pestanas = [
    { id: 'vista', label: t('documentos.pestana_vista'), icon: <Eye /> },
    { id: 'versiones', label: t('documentos.pestana_versiones'), icon: <History />, count: versiones.length || undefined },
    { id: 'metadatos', label: t('documentos.pestana_metadatos'), icon: <Info /> },
    { id: 'acceso', label: t('documentos.pestana_acceso'), icon: <ShieldCheck /> },
    { id: 'enlaces', label: t('documentos.pestana_enlaces'), icon: <Link2 /> },
    { id: 'ciclo', label: t('documentos.pestana_ciclo'), icon: <FileClock /> },
    ...(puede('empresa.administrar') ? [{ id: 'historial', label: t('documentos.pestana_historial'), icon: <History /> }] : []),
    ...(puede('conocimiento.preguntar') ? [{ id: 'preguntar', label: t('documentos.pestana_preguntar'), icon: <MessageSquareText /> }] : []),
  ]

  return (
    <Drawer onClose={onClose} size="lg" variant="borde" ariaLabel={doc?.title || t('documentos.documento')} avisarSinGuardar={false}>
      <div className="doc-ficha">
        <header className="doc-ficha__cabecera">
          <IconoDeFichero mime={vista?.file_mime_type} nombre={vista?.file_name} />
          <div className="doc-ficha__titulos">
            <h2 className="doc-ficha__titulo">{doc?.title ?? t('documentos.documento')}</h2>
            {doc && (
              <p className="doc-ayuda">
                {[doc.tipo_id ? nombreDeTipo(doc.tipo_id) : '', doc.carpeta_id ? rutas.get(doc.carpeta_id) : ''].filter(Boolean).join(' · ')}
              </p>
            )}
            {doc && (
              <div className="u-wrap-6">
                <PastillaDeClasificacion nivel={doc.clasificacion_efectiva} titulo={t('documentos.clasificacion_efectiva')} />
                <PastillaDeEstado estado={vigente ? 'vigente' : versiones[0]?.estado} />
                {doc.version_vigente != null && <span className="doc-ayuda">{t('documentos.version_n', { n: doc.version_vigente })}</span>}
                {reserva && <span className="doc-ayuda"><Lock size={12} aria-hidden="true" /> {t('documentos.reservado_por', { nombre: reserva.user_name || '—' })}</span>}
              </div>
            )}
          </div>
          <IconButton ariaLabel={t('documentos.cerrar')} onClick={onClose} data-cierra-dialogo=""><X /></IconButton>
        </header>

        {ficha.isLoading && <Cargando texto={t('documentos.cargando')} />}
        {ficha.isError && <EstadoDeError error={ficha.error} />}
        {doc && (
          <>
            <div className="doc-ficha__acciones">
              {botonDescargar}
              <BotonFavorito documentoId={doc.id} />
              {!reserva && puedeEditar && (
                <Button variant="secondary" icon={<Lock />} onClick={() => reservar.mutate('reservar')} loading={reservar.isPending}
                  title={t('documentos.reservar_ayuda')}>{t('documentos.reservar')}</Button>
              )}
              {reserva?.mine && (
                <Button variant="secondary" icon={<LockOpen />} onClick={() => reservar.mutate('liberar')} loading={reservar.isPending}>{t('documentos.liberar')}</Button>
              )}
              <Button variant="secondary" icon={<Sparkles />} onClick={() => resumen.mutate()} loading={resumen.isPending}
                disabled={!iaPermitida} title={iaPermitida ? undefined : t('documentos.ia_no_permitida_corto')}>{t('documentos.resumen_ia')}</Button>
              {puedeEditar && (
                <Button variant="secondary" icon={<FolderInput />} onClick={() => setMoviendo(true)} disabled={reservadoPorOtro}>{t('documentos.mover')}</Button>
              )}
              {esAdmin && (
                <Button variant="danger" icon={<Trash2 />} disabled={reservadoPorOtro || tirar.isPending}
                  onClick={async () => { if (await confirmar({ message: t('documentos.a_la_papelera_confirmar', { titulo: doc.title }), danger: true })) tirar.mutate() }}>
                  {t('documentos.a_la_papelera')}
                </Button>
              )}
            </div>

            {iaLocal && (
              <Aviso tono="info" titulo={t('documentos.ia_local_titulo')}>
                {t('documentos.ia_local', { nivel: etiquetaClasificacion(t as Traductor, acceso.data?.clasificacion_efectiva) })}
              </Aviso>
            )}
            {!iaPermitida && (
              <Aviso tono="aviso" titulo={t('documentos.ia_no_permitida_titulo')}>
                {t('documentos.ia_no_permitida', { nivel: etiquetaClasificacion(t as Traductor, acceso.data?.clasificacion_efectiva) })}
              </Aviso>
            )}
            {reservadoPorOtro && (
              <Aviso tono="aviso" accion={esAdmin ? <Button variant="secondary" onClick={() => reservar.mutate('forzar')}>{t('documentos.forzar_liberacion')}</Button> : undefined}>
                {t('documentos.reservado_aviso', { nombre: reserva?.user_name || '—', fecha: reserva?.expires_at ? fmtDateTime(reserva.expires_at) : '—' })}
              </Aviso>
            )}

            <Tabs items={pestanas} active={pestana} onChange={setPestana} ariaLabel={t('documentos.secciones_de_la_ficha')} />
            <div className="doc-ficha__cuerpo">
              {pestana === 'vista' && (
                <VistaPrevia documentoId={doc.id} version={vista} destino={destino} marcaDeAgua={marcaDeAgua} botonDescargar={botonDescargar}
                  puedeEditar={puedeEditar} esAdmin={esAdmin} />
              )}
              {pestana === 'versiones' && (
                <PestanaVersiones doc={doc} versiones={versiones} miId={user?.id ?? null} puedeEditar={puedeEditar} esAdmin={esAdmin}
                  reservadoPorOtro={reservadoPorOtro} onVer={id => { setVersionVista(id); setDestino(null); setPestana('vista') }} onCambio={refrescar} />
              )}
              {pestana === 'metadatos' && <PestanaMetadatos doc={doc} puedeEditar={puedeEditar && !reservadoPorOtro} esAdmin={esAdmin} onCambio={refrescar} />}
              {pestana === 'acceso' && <PestanaAcceso doc={doc} acceso={acceso.data ?? null} esAdmin={esAdmin} carpetas={carpetas} />}
              {pestana === 'enlaces' && <PestanaEnlaces documentoId={doc.id} puedeEditar={puedeEditar} />}
              {pestana === 'ciclo' && <PestanaCiclo doc={doc} acceso={acceso.data ?? null} puedeEditar={puedeEditar} onCambio={refrescar} />}
              {pestana === 'historial' && <PestanaHistorial documentoId={doc.id} />}
              {pestana === 'preguntar' && (
                <PreguntarALosDocumentos compacto ambito={{ documento_ids: [doc.id] }}
                  onAbrirCita={(id, c) => {
                    if (id === doc.id) { setDestino(c); setVersionVista(null); setPestana('vista') }
                    else onAbrirOtro?.(id, c)
                  }} />
              )}
            </div>
          </>
        )}
      </div>
      {moviendo && doc && (
        <ModalMover titulo={t('documentos.mover_documento', { titulo: doc.title })} carpetas={carpetas} actual={doc.carpeta_id}
          onClose={() => setMoviendo(false)} onMover={d => mover.mutate(d)} ocupado={mover.isPending} />
      )}
    </Drawer>
  )
}

/** URL de objeto de un blob mientras se usa (se revoca al cambiar o al desmontar). */
function useUrlDeBlob(blob: Blob | null | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    if (!blob) { setUrl(null); return undefined }
    const u = URL.createObjectURL(blob)
    setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [blob])
  return url
}

/** ¿La vista previa pide el fichero por la ruta marcada? Vídeo y audio siempre; PDF e imagen si no hay
 *  enlace directo (F5: `requiere_marca`). El resto no se previsualiza (se descarga). */
export function vistaPorRutaMarcada(clase: string, enlaceDirecto: string | null): boolean {
  if (clase === 'audio' || clase === 'video') return true
  return !enlaceDirecto && (clase === 'pdf' || clase === 'imagen')
}

/** Lleva el reproductor al segundo pedido (si el medio ya tiene sus datos; si no, al cargarlos). */
export function saltarAlSegundo(medio: Pick<HTMLMediaElement, 'currentTime'> | null | undefined, segundo: number | null | undefined): boolean {
  if (!medio || segundo == null || !Number.isFinite(segundo) || segundo < 0) return false
  try { medio.currentTime = segundo } catch { return false }
  return true
}

/** 15-12-2026 (§27.9): Excel y CSV en tabla, una pestaña por hoja. Sin tabla, el aviso de siempre con descarga. */
function VistaDeTabla({ documentoId, versionId, sinVista }: { documentoId: string; versionId: string; sinVista: ReactNode }) {
  const { t } = useAppLang()
  const [hoja, setHoja] = useState(0)
  const q = useQuery({
    queryKey: [...CLAVES_DOCUMENTOS.ficheroDeVersion(documentoId, versionId), 'tabla'],
    queryFn: () => documentosApi.vistaTabla(documentoId, versionId),
    retry: false, staleTime: Infinity,
  })
  if (q.isLoading) return <Cargando compacto texto={t('documentos.cargando_fichero')} />
  if (q.isError || !q.data?.disponible || !q.data.hojas.length) return <>{sinVista}</>
  const hojas = q.data.hojas
  const actual = hojas[Math.min(hoja, hojas.length - 1)]
  return (
    <div className="u-stack-8">
      {hojas.length > 1 && (
        <Segmentado aria-label={t('documentos.hojas')} valor={String(hoja)} onChange={v => setHoja(Number(v))}
          opciones={hojas.map((h, i) => ({ valor: String(i), etiqueta: h.nombre || String(i + 1) }))} />
      )}
      {!actual.filas.length ? <p className="doc-ayuda">{t('documentos.hoja_vacia')}</p> : (
        <TablaSimple etiqueta={actual.nombre || t('documentos.hojas')} densidad="compacta" cabeceraFija className="doc-tabla-previa">
          <thead><tr>{actual.filas[0].map((c, j) => <th key={j} scope="col">{c ?? ''}</th>)}</tr></thead>
          <tbody>
            {actual.filas.slice(1).map((f, i) => <tr key={i}>{f.map((c, j) => <td key={j}>{c ?? ''}</td>)}</tr>)}
          </tbody>
        </TablaSimple>
      )}
      {actual.recortada && <p className="doc-ayuda">{t('documentos.tabla_recortada', { n: actual.filas.length })}</p>}
    </div>
  )
}

function VistaPrevia({ documentoId, version, destino, marcaDeAgua, botonDescargar, puedeEditar, esAdmin }: {
  documentoId: string
  version: VersionGestor | null
  destino: DestinoDeCita | null
  /** Texto de la marca de agua (confidencial o superior); null sin marca. */
  marcaDeAgua: string | null
  /** El mismo botón de descarga de la cabecera (con marca si toca). */
  botonDescargar: ReactNode
  puedeEditar: boolean
  esAdmin: boolean
}) {
  const { t } = useAppLang()
  const [fallo, setFallo] = useState(false)
  useEffect(() => setFallo(false), [version?.id])
  const clase = version ? claseDeFichero(version.file_mime_type, version.file_name) : 'otro'
  const medio = clase === 'audio' || clase === 'video'
  const directa = version?.download_url ? sanitizeUrl(version.download_url) : null
  const porRutaMarcada = !!version && vistaPorRutaMarcada(clase, directa)
  // El fichero por la ruta marcada, con la sesión (como la descarga de lo confidencial).
  const fichero = useQuery({
    queryKey: CLAVES_DOCUMENTOS.ficheroDeVersion(documentoId, version?.id ?? null),
    queryFn: () => documentosApi.descargaMarcada(documentoId, version?.id),
    enabled: porRutaMarcada,
    retry: false,
    staleTime: Infinity,
    gcTime: 60_000,
  })
  const urlDelBlob = useUrlDeBlob(porRutaMarcada ? fichero.data?.blob : null)
  const url = porRutaMarcada ? urlDelBlob : directa

  // Reproductor: salta al segundo citado al cargar y cada vez que cambia la cita.
  const medioRef = useRef<HTMLMediaElement | null>(null)
  const segundo = destino?.segundo ?? null
  const saltar = useCallback((s: number) => { saltarAlSegundo(medioRef.current, s) }, [])
  useEffect(() => { if (segundo != null) saltarAlSegundo(medioRef.current, segundo) }, [segundo, url])

  if (!version) return <EmptyState compacto icon={<Eye />} title={t('documentos.sin_fichero')} />
  // La ofimática marcada llega convertida a PDF (F5): se ve como PDF.
  const claseVista = porRutaMarcada && fichero.data?.marca === 'marcada-pdf' ? 'pdf' : clase
  // El visor de PDF del navegador abre la página citada con `#page=N`.
  const conPagina = url && claseVista === 'pdf' && destino?.pagina ? `${url}#page=${destino.pagina}` : url
  const errorDelFichero = fichero.isError
    ? (codigoDelError(fichero.error).codigo === 'documento_sin_marca' ? t('documentos.documento_sin_marca') : extractErr(fichero.error))
    : null
  const previsualizable = claseVista === 'pdf' || claseVista === 'imagen' || medio
  return (
    <div className="u-stack-8">
      {destino?.pagina && (
        <Aviso tono="info" icono={<RefreshCcw size={14} aria-hidden="true" />}>
          {destino.parrafo
            ? t('documentos.abierto_en_pagina_parrafo', { pagina: destino.pagina, parrafo: destino.parrafo })
            : t('documentos.abierto_en_pagina', { pagina: destino.pagina })}
        </Aviso>
      )}
      {medio && segundo != null && (
        <Aviso tono="info" icono={<RefreshCcw size={14} aria-hidden="true" />}>{t('documentos.abierto_en_segundo', { t: fmtSegundo(segundo) })}</Aviso>
      )}
      <p className="doc-ayuda">{version.file_name} · {fmtBytes(version.file_size)} · {t('documentos.version_n', { n: version.version_num })}</p>
      {errorDelFichero ? (
        <EmptyState compacto icon={<Download />} title={t('documentos.vista_no_disponible')} description={errorDelFichero} action={botonDescargar} />
      ) : claseVista === 'hoja' && !fallo ? (
        <VistaDeTabla documentoId={documentoId} versionId={version.id} sinVista={
          <EmptyState compacto icon={<Download />} title={t('documentos.vista_no_soportada')} action={botonDescargar} />} />
      ) : fallo || !previsualizable ? (
        <EmptyState compacto icon={<Download />} title={t(fallo ? 'documentos.vista_no_disponible' : 'documentos.vista_no_soportada')}
          action={botonDescargar} />
      ) : !url ? (
        <Cargando compacto texto={t('documentos.cargando_fichero')} />
      ) : (
        <div className="doc-visor-marco">
          {claseVista === 'pdf' ? (
            <iframe key={conPagina ?? undefined} src={conPagina ?? undefined} title={t('documentos.vista_previa_de', { nombre: version.file_name })} className="doc-visor" onError={() => setFallo(true)} />
          ) : clase === 'video' ? (
            <video controls ref={el => { medioRef.current = el }} src={url} preload="metadata" className="doc-visor doc-visor--imagen"
              aria-label={t('documentos.reproductor_de', { nombre: version.file_name })} data-testid="reproductor-de-medio"
              onLoadedMetadata={() => { if (segundo != null) saltar(segundo) }} onError={() => setFallo(true)}>
              <track kind="captions" />
            </video>
          ) : clase === 'audio' ? (
            <audio controls ref={el => { medioRef.current = el }} src={url} preload="metadata" className="doc-visor doc-visor--imagen"
              aria-label={t('documentos.reproductor_de', { nombre: version.file_name })} data-testid="reproductor-de-medio"
              onLoadedMetadata={() => { if (segundo != null) saltar(segundo) }} onError={() => setFallo(true)}>
              <track kind="captions" />
            </audio>
          ) : (
            <img src={url} alt={version.file_name} className="doc-visor doc-visor--imagen" loading="lazy" onError={() => setFallo(true)} />
          )}
          {marcaDeAgua && <MarcaDeAgua texto={marcaDeAgua} />}
        </div>
      )}
      {medio && <TranscripcionDelMedio documentoId={documentoId} puedeEditar={puedeEditar} esAdmin={esAdmin} onSaltar={saltar} />}
    </div>
  )
}

const TONO_TRANSCRIPCION: Record<EstadoDeTranscripcion, StatusBadgeKind> = {
  pendiente: 'neutral', en_curso: 'info', hecha: 'success', sin_proveedor: 'warning', fallida: 'danger',
}

type FilaDeSegmento = SegmentoDeTranscripcion & { id: number }

/** Transcripción de un vídeo o un audio (F5, D11): estado, segmentos pulsables (llevan el reproductor a su
 *  inicio), transcribir de nuevo (editor) y borrar (administrador; con bloqueo legal, 409). Es dato personal
 *  (voz de personas): se avisa. */
function TranscripcionDelMedio({ documentoId, puedeEditar, esAdmin, onSaltar }: {
  documentoId: string
  puedeEditar: boolean
  esAdmin: boolean
  onSaltar: (segundo: number) => void
}) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [borrando, setBorrando] = useState(false)
  const q = useQuery({
    queryKey: CLAVES_DOCUMENTOS.transcripcion(documentoId),
    queryFn: () => documentosApi.transcripcion(documentoId),
    retry: false,
    // Mientras está pendiente o en curso, se vuelve a mirar cada 15 s.
    refetchInterval: consulta => (consulta.state.data?.estado === 'pendiente' || consulta.state.data?.estado === 'en_curso' ? 15_000 : false),
  })
  const refrescar = () => {
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.transcripcion(documentoId) })
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.ficha(documentoId) })
  }
  const transcribir = useMutation({
    mutationFn: () => documentosApi.transcribir(documentoId),
    onSuccess: () => { refrescar(); toast.success(t('documentos.transcripcion_pedida')) },
    onError: e => toast.error(extractErr(e)),
  })
  const borrar = useMutation({
    mutationFn: () => documentosApi.borrarTranscripcion(documentoId),
    onSuccess: () => { refrescar(); setBorrando(false); toast.success(t('documentos.transcripcion_borrada')) },
    onError: e => toast.error(codigoDelError(e).codigo === 'documento_bajo_bloqueo_legal' ? t('documentos.transcripcion_bloqueo_legal') : extractErr(e)),
  })
  const d = q.data
  const filas: FilaDeSegmento[] = (d?.segmentos ?? []).map((s, i) => ({ ...s, id: i }))
  const datos = d ? [
    d.proveedor ? t('documentos.transcripcion_proveedor', { proveedor: d.proveedor }) : null,
    d.proveedor ? t(d.local ? 'documentos.transcripcion_local' : 'documentos.transcripcion_externa') : null,
    d.idioma ? t('documentos.transcripcion_idioma', { idioma: d.idioma }) : null,
    d.duracion_s ? t('documentos.transcripcion_duracion', { t: fmtSegundo(d.duracion_s) }) : null,
    d.actualizado_en ? fmtDateTime(d.actualizado_en) : null,
  ].filter(Boolean).join(' · ') : ''
  return (
    <Section title={t('documentos.transcripcion')} subtitle={t('documentos.transcripcion_ayuda')}
      actions={(
        <AccionesDeFila>
          {puedeEditar && (
            <Button variant="secondary" icon={<RefreshCcw />} loading={transcribir.isPending} onClick={() => transcribir.mutate()}>
              {t('documentos.transcribir_de_nuevo')}
            </Button>
          )}
          {esAdmin && (d?.estado || filas.length > 0) && (
            <Button variant="danger" icon={<Trash2 />} onClick={() => setBorrando(true)}>{t('documentos.borrar_transcripcion')}</Button>
          )}
        </AccionesDeFila>
      )}>
      <div className="u-stack-8">
        <Aviso tono="info">{t('documentos.transcripcion_rgpd')}</Aviso>
        {q.isLoading ? <Cargando compacto /> : q.isError ? <Aviso tono="peligro">{extractErr(q.error)}</Aviso> : !d?.estado ? (
          <EmptyState compacto icon={<ScrollText />} title={t('documentos.transcripcion_sin_dato')} />
        ) : (
          <>
            <div className="u-wrap-6">
              <StatusBadge kind={TONO_TRANSCRIPCION[d.estado] ?? 'neutral'} caps={false}>
                {t(`documentos.transcripcion_estado_${d.estado}`, d.estado)}
              </StatusBadge>
              {d.aproximada && <StatusBadge kind="neutral" outline caps={false}>{t('documentos.transcripcion_aproximada')}</StatusBadge>}
              {datos && <span className="doc-ayuda">{datos}</span>}
            </div>
            {d.estado === 'sin_proveedor' && <p className="doc-ayuda">{t('documentos.transcripcion_sin_proveedor_ayuda')}</p>}
            {d.aproximada && <p className="doc-ayuda">{t('documentos.transcripcion_aproximada_ayuda')}</p>}
            {d.estado === 'fallida' && (
              <Aviso tono="peligro">{t('documentos.transcripcion_fallida', { intentos: d.intentos ?? 0, error: d.error || '—' })}</Aviso>
            )}
            {(d.estado === 'hecha' || filas.length > 0) && (
              <Tabla<FilaDeSegmento>
                etiqueta={t('documentos.transcripcion')}
                filas={filas}
                densidad="compacta"
                onFila={s => onSaltar(s.ini)}
                vacio={{ icono: <ScrollText />, titulo: t('documentos.transcripcion_sin_segmentos') }}
                columnas={[
                  { key: 'ini', label: t('documentos.momento'), render: (_v, s) => `${fmtSegundo(s.ini)}–${fmtSegundo(s.fin)}`, valorOrden: s => s.ini },
                  { key: 'texto', label: t('documentos.texto_del_tramo'), cabeceraDeFila: true, sortable: false },
                ]}
              />
            )}
          </>
        )}
      </div>
      {borrando && (
        <Modal open onClose={() => setBorrando(false)} size="sm" avisarSinGuardar={false} title={t('documentos.borrar_transcripcion')}>
          <div className="u-stack-12">
            <p>{t('documentos.borrar_transcripcion_confirmar')}</p>
            <PieDeModal>
              <Button variant="secondary" onClick={() => setBorrando(false)}>{t('documentos.cancelar')}</Button>
              <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={() => borrar.mutate()}>{t('documentos.borrar_transcripcion')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
    </Section>
  )
}

/** Capa semitransparente con el texto repetido en diagonal; no recibe el ratón (`pointer-events: none`). */
function MarcaDeAgua({ texto }: { texto: string }) {
  return (
    <div className="doc-marca-agua" aria-hidden="true" data-testid="marca-de-agua">
      <div className="doc-marca-agua__rejilla">
        {Array.from({ length: 40 }, (_x, i) => <span key={i} className="doc-marca-agua__texto">{texto}</span>)}
      </div>
    </div>
  )
}
