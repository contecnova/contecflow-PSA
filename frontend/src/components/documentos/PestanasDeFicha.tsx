/**
 * Pestañas de la ficha de un documento (F3): Metadatos, Acceso, Enlaces, Ciclo de vida e Historial.
 *
 * - Metadatos: título y descripción; tipo y su formulario (generado desde la definición del tipo);
 *   clasificación propia (administrador) con la efectiva; etiquetas; resumen con IA.
 * - Acceso: «quién puede ver esto y por qué», en el orden de la regla única (docs/DOCUMENTOS.md §3): autor,
 *   concesiones del documento, carpetas del camino hasta el corte de herencia y accesos implícitos.
 * - Enlaces con fichas (D13). Ciclo de vida: revisión periódica, retención, disposición e índice (F2).
 * - Historial: la auditoría encadenada del documento (`/enterprise/audit-log`, `empresa.administrar`).
 */
import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarCheck, FileClock, History, Link2, Plus, RefreshCcw, ShieldCheck, Sparkles, Trash2 } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Buscador, Button, Card, Cargando, EmptyState, EnlaceBoton, Etiqueta, IconButton, Input,
  Section, Select, SelectRico, StatusBadge, Tabla, Textarea,
} from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDate, fmtDateTime } from '../../utils/helpers'
import {
  CLASIFICACIONES, CLAVES_DOCUMENTOS, conocimientoApi, documentosApi,
  type Carpeta, type Clasificacion, type Concesion, type ConcesionIn, type DocumentoGestor, type EnlaceDeDocumento,
  type EntidadEnlazable, type EntradaDeAuditoria, type MiAcceso,
} from '../../services/api/documentosGestor'
import {
  etiquetaClasificacion, etiquetaMotivo, etiquetaNivel, nombreDeTipo, PastillaDeClasificacion, PastillaDeIndice, useTipos, type Traductor,
} from './comun'
import { ListaDeConcesiones, nombreDeSujeto } from './DialogosDeCarpeta'
import FormularioDeMetadatos, { faltanObligatorios, limpiarMetadatos, type ValoresDeMetadatos } from './FormularioDeMetadatos'

// ── Metadatos ────────────────────────────────────────────────────────────────

export function PestanaMetadatos({ doc, puedeEditar, esAdmin, onCambio }: {
  doc: DocumentoGestor
  puedeEditar: boolean
  esAdmin: boolean
  onCambio: () => void
}) {
  const { t, lang } = useAppLang()
  const toast = useToast()
  const { data: tipos = [] } = useTipos(true)
  const [titulo, setTitulo] = useState(doc.title)
  const [descripcion, setDescripcion] = useState(doc.description ?? '')
  const [tipoId, setTipoId] = useState(doc.tipo_id ?? '')
  const [valores, setValores] = useState<ValoresDeMetadatos>(doc.metadatos ?? {})
  const [clasificacion, setClasificacion] = useState(doc.clasificacion ?? '')
  const [etiqueta, setEtiqueta] = useState('')
  useEffect(() => {
    setTitulo(doc.title); setDescripcion(doc.description ?? ''); setTipoId(doc.tipo_id ?? '')
    setValores(doc.metadatos ?? {}); setClasificacion(doc.clasificacion ?? '')
  }, [doc])
  const tipo = useMemo(() => tipos.find(x => x.id === tipoId) ?? null, [tipos, tipoId])
  const faltan = faltanObligatorios(valores, tipo)

  const guardar = useMutation({
    mutationFn: async () => {
      if (titulo.trim() !== doc.title || descripcion !== (doc.description ?? '')) {
        await documentosApi.cambiar(doc.id, { title: titulo.trim(), description: descripcion || null })
      }
      await documentosApi.metadatos(doc.id, { tipo_id: tipoId || null, metadatos: limpiarMetadatos(valores, tipo) })
    },
    onSuccess: () => { onCambio(); toast.success(t('documentos.metadatos_guardados')) },
    onError: e => toast.error(extractErr(e)),
  })
  const clasificar = useMutation({
    mutationFn: () => documentosApi.clasificar(doc.id, (clasificacion || null) as Clasificacion | null),
    onSuccess: () => { onCambio(); toast.success(t('documentos.clasificacion_guardada')) },
    onError: e => toast.error(extractErr(e)),
  })
  const etiquetas = useMutation({
    mutationFn: ({ quitar, tag }: { quitar?: boolean; tag: string }) => (quitar ? documentosApi.quitarEtiqueta(doc.id, tag) : documentosApi.ponerEtiqueta(doc.id, tag)),
    onSuccess: () => { setEtiqueta(''); onCambio() },
    onError: e => toast.error(extractErr(e)),
  })

  return (
    <div className="u-stack-16">
      <Section title={t('documentos.datos_generales')}>
        <div className="u-stack-12">
          <Input label={t('documentos.titulo')} value={titulo} disabled={!puedeEditar} maxLength={255} onChange={e => setTitulo(e.target.value)} />
          <Textarea label={t('documentos.descripcion')} value={descripcion} disabled={!puedeEditar} rows={2} onChange={e => setDescripcion(e.target.value)} />
          <Select label={t('documentos.tipo')} value={tipoId} disabled={!puedeEditar} placeholder={t('documentos.sin_tipo')}
            onChange={e => { setTipoId(e.target.value); setValores({}) }}
            options={tipos.filter(x => x.activo || x.id === doc.tipo_id).map(x => ({ value: x.id, label: nombreDeTipo(x, lang) }))} />
          {tipo && <FormularioDeMetadatos tipo={tipo} valores={valores} onCambiar={setValores} soloLectura={!puedeEditar} />}
          {puedeEditar && (
            <div>
              <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!titulo.trim() || faltan.length > 0}>{t('documentos.guardar')}</Button>
            </div>
          )}
        </div>
      </Section>

      <Section title={t('documentos.clasificacion')}>
        <div className="u-stack-12">
          <p className="doc-ayuda">{t('documentos.clasificacion_ayuda')}</p>
          <div className="u-row-center-8">
            <span>{t('documentos.clasificacion_efectiva')}:</span>
            <PastillaDeClasificacion nivel={doc.clasificacion_efectiva} />
          </div>
          <Select label={t('documentos.clasificacion_propia')} value={clasificacion} disabled={!esAdmin}
            onChange={e => setClasificacion(e.target.value)} placeholder={t('documentos.clasif_heredada')}
            options={CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))} />
          {esAdmin && clasificacion !== (doc.clasificacion ?? '') && (
            <div><Button onClick={() => clasificar.mutate()} loading={clasificar.isPending}>{t('documentos.guardar_clasificacion')}</Button></div>
          )}
        </div>
      </Section>

      <Section title={t('documentos.etiquetas')}>
        <div className="u-stack-8">
          <div className="u-wrap-6">
            {doc.tags.length === 0 && <span className="doc-ayuda">{t('documentos.sin_etiquetas')}</span>}
            {doc.tags.map(tag => (
              <Etiqueta key={tag} etiquetaQuitar={t('documentos.quitar_etiqueta', { etiqueta: tag })}
                onQuitar={puedeEditar ? () => etiquetas.mutate({ quitar: true, tag }) : undefined}>{tag}</Etiqueta>
            ))}
          </div>
          {puedeEditar && (
            <div className="doc-fila-campo">
              <Input aria-label={t('documentos.nueva_etiqueta')} placeholder={t('documentos.nueva_etiqueta')} value={etiqueta} maxLength={60}
                onChange={e => setEtiqueta(e.target.value)} />
              <Button variant="secondary" icon={<Plus />} disabled={!etiqueta.trim()} loading={etiquetas.isPending}
                onClick={() => etiquetas.mutate({ tag: etiqueta.trim() })}>{t('documentos.anadir')}</Button>
            </div>
          )}
        </div>
      </Section>

      {doc.ai_summary && (
        <Section title={t('documentos.resumen_ia')}>
          <p className="doc-texto"><Sparkles size={14} aria-hidden="true" /> {doc.ai_summary}</p>
        </Section>
      )}

      <p className="doc-ayuda">
        {t('documentos.creado_por', { nombre: doc.created_by_name, fecha: fmtDateTime(doc.created_at) })}
        {doc.updated_at ? ` · ${t('documentos.cambiado_el', { fecha: fmtDateTime(doc.updated_at) })}` : ''}
      </p>
    </div>
  )
}

// ── Acceso: quién puede ver esto y por qué ───────────────────────────────────

export function PestanaAcceso({ doc, acceso, esAdmin, carpetas }: {
  doc: DocumentoGestor
  acceso: MiAcceso | null
  esAdmin: boolean
  carpetas: Carpeta[]
}) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const propias = useQuery({ queryKey: CLAVES_DOCUMENTOS.permisosDoc(doc.id), queryFn: () => documentosApi.permisosDelDocumento(doc.id), retry: false })
  const refrescar = () => {
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.permisosDoc(doc.id) })
    void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.acceso(doc.id) })
  }
  const conceder = useMutation({
    mutationFn: (c: ConcesionIn) => documentosApi.concederEnDocumento(doc.id, c),
    onSuccess: () => { refrescar(); toast.success(t('documentos.concesion_guardada')) },
    onError: e => toast.error(extractErr(e)),
  })
  const quitar = useMutation({
    mutationFn: (c: Concesion) => documentosApi.quitarEnDocumento(doc.id, c.id),
    onSuccess: () => { refrescar(); toast.success(t('documentos.concesion_quitada')) },
    onError: e => toast.error(extractErr(e)),
  })
  // Camino de la carpeta del documento, de la más cercana hacia la raíz, hasta la que corta la herencia.
  const camino = useMemo(() => {
    const porId = new Map(carpetas.map(c => [c.id, c]))
    const propia = doc.carpeta_id ? porId.get(doc.carpeta_id) : undefined
    if (!propia) return []
    const ids = propia.ruta.split('/').filter(Boolean).reverse()
    const salida: Carpeta[] = []
    for (const id of ids) {
      const c = porId.get(id)
      if (!c) continue
      salida.push(c)
      if (!c.hereda_permisos) break
    }
    return salida
  }, [carpetas, doc.carpeta_id])
  const restringido = doc.clasificacion_efectiva === 'restringido'

  return (
    <div className="u-stack-16">
      {acceso && (
        <Card tamano="compacto">
          <div className="u-row-center-8">
            <ShieldCheck size={16} aria-hidden="true" />
            <span>{t('documentos.tu_acceso', { nivel: etiquetaNivel(t as Traductor, acceso.acceso.nivel), motivo: etiquetaMotivo(t as Traductor, acceso.acceso.motivo) })}</span>
          </div>
        </Card>
      )}
      <p className="doc-ayuda">{t('documentos.regla_de_acceso')}</p>

      <Section title={t('documentos.acceso_1_autor')}>
        <p>{t('documentos.autor_es_admin', { nombre: doc.created_by_name })}</p>
      </Section>

      <Section title={t('documentos.acceso_2_documento')}>
        {propias.isError ? <Aviso tono="info">{t('documentos.concesiones_no_visibles')}</Aviso> : (
          <ListaDeConcesiones concesiones={propias.data ?? []} cargando={propias.isLoading} puedeEditar={esAdmin}
            concediendo={conceder.isPending} ayuda={t('documentos.permisos_documento_ayuda')}
            onConceder={c => conceder.mutateAsync(c)}
            onQuitar={async c => {
              if (await confirmar({ message: t('documentos.quitar_concesion_confirmar', { sujeto: nombreDeSujeto(t as Traductor, c) }), danger: true })) quitar.mutate(c)
            }} />
        )}
      </Section>

      <Section title={t('documentos.acceso_3_carpetas')}>
        {camino.length === 0 ? <EmptyState compacto icon={<ShieldCheck />} title={t('documentos.sin_carpeta')} /> : (
          <div className="u-stack-12">
            {camino.map(c => <ConcesionesHeredadas key={c.id} carpeta={c} />)}
          </div>
        )}
      </Section>

      <Section title={t('documentos.acceso_4_implicitos')}>
        {restringido
          ? <Aviso tono="aviso">{t('documentos.restringido_sin_implicitos')}</Aviso>
          : (
            <ul className="doc-lista">
              <li>{t('documentos.implicito_direccion')}</li>
              {doc.project_id && <li>{t('documentos.implicito_proyecto')}</li>}
            </ul>
          )}
      </Section>
    </div>
  )
}

function ConcesionesHeredadas({ carpeta }: { carpeta: Carpeta }) {
  const { t } = useAppLang()
  const q = useQuery({ queryKey: CLAVES_DOCUMENTOS.permisosCarpeta(carpeta.id), queryFn: () => documentosApi.permisosDeCarpeta(carpeta.id), retry: false })
  return (
    <Card tamano="compacto">
      <div className="u-stack-8">
        <div className="u-row-center-8">
          <strong>{carpeta.nombre}</strong>
          {!carpeta.hereda_permisos && <StatusBadge kind="warning" caps={false}>{t('documentos.corta_herencia')}</StatusBadge>}
        </div>
        {q.isLoading ? <Cargando compacto /> : q.isError ? <p className="doc-ayuda">{t('documentos.concesiones_carpeta_no_visibles')}</p>
          : !q.data?.length ? <EmptyState compacto icon={<ShieldCheck />} title={t('documentos.sin_concesiones')} />
            : (
              <ul className="doc-lista">
                {q.data.map(c => (
                  <li key={c.id}>
                    {nombreDeSujeto(t as Traductor, c)}: {c.denegar ? t('documentos.denegado') : etiquetaNivel(t as Traductor, c.access_level)}
                    {c.expires_at ? ` (${t('documentos.caduca_el', { fecha: fmtDate(c.expires_at) })})` : ''}
                  </li>
                ))}
              </ul>
            )}
      </div>
    </Card>
  )
}

// ── Enlaces ──────────────────────────────────────────────────────────────────

/** PENDIENTE 40 (09-12-2026): las clases de ficha salen del servidor (cada modelo declara la suya y solo llegan las
 *  que puedo buscar); se elige la ficha por código o nombre, nunca escribiendo su identificador, y el enlace abre su
 *  pantalla cuando el servidor da su ruta. */
export function PestanaEnlaces({ documentoId, puedeEditar }: { documentoId: string; puedeEditar: boolean }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_DOCUMENTOS.enlaces(documentoId), queryFn: () => documentosApi.enlaces(documentoId) })
  const { data: clases = [] } = useQuery({ queryKey: CLAVES_DOCUMENTOS.fichasEnlazables, queryFn: documentosApi.fichasEnlazables,
    enabled: puedeEditar })
  const [entidad, setEntidad] = useState<EntidadEnlazable>('')
  const [busqueda, setBusqueda] = useState('')
  const [entidadId, setEntidadId] = useState('')
  const clase = entidad || clases[0]?.entidad || ''
  const { data: encontradas = [], isFetching } = useQuery({
    queryKey: CLAVES_DOCUMENTOS.buscarFichas(clase, busqueda),
    queryFn: () => documentosApi.buscarFichas(clase, busqueda),
    enabled: puedeEditar && !!clase,
  })
  const refrescar = () => { void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.enlaces(documentoId) }); void qc.invalidateQueries({ queryKey: ['documentos', 'lista'] }) }
  const enlazar = useMutation({
    mutationFn: () => documentosApi.enlazar(documentoId, clase, entidadId),
    onSuccess: () => { setEntidadId(''); refrescar(); toast.success(t('documentos.enlazado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const quitar = useMutation({
    mutationFn: (e: EnlaceDeDocumento) => documentosApi.desenlazar(documentoId, e.id),
    onSuccess: () => { refrescar(); toast.success(t('documentos.desenlazado')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      <Tabla<EnlaceDeDocumento>
        etiqueta={t('documentos.pestana_enlaces')}
        filas={data}
        cargando={isLoading}
        densidad="compacta"
        vacio={{ icono: <Link2 />, titulo: t('documentos.sin_enlaces') }}
        columnas={[
          { key: 'entidad', label: t('documentos.ficha'), cabeceraDeFila: true, render: (_v, e) => t(`documentos.entidad_${e.entidad}`) },
          { key: 'nombre', label: t('documentos.nombre_de_la_ficha'), render: (_v, e) => {
            const texto = e.nombre || t('legible.elemento_no_disponible')
            return e.ruta ? <EnlaceBoton to={e.ruta} variant="ghost">{texto}</EnlaceBoton> : texto
          } },
          ...(puedeEditar ? [{
            key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false,
            render: (_v: never, e: EnlaceDeDocumento) => (
              <AccionesDeFila>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.quitar_enlace')} onClick={() => quitar.mutate(e)}><Trash2 /></IconButton>
              </AccionesDeFila>
            ),
          }] : []),
        ]}
      />
      {puedeEditar && clases.length > 0 && (
        <Card tamano="compacto">
          <div className="u-stack-8">
            <h3 className="doc-subtitulo">{t('documentos.nuevo_enlace')}</h3>
            <div className="ui-rejilla-campos">
              <SelectRico label={t('documentos.ficha')} valor={clase}
                onChange={v => { setEntidad(v); setBusqueda(''); setEntidadId('') }}
                opciones={clases.map(x => ({ valor: x.entidad, etiqueta: t(`documentos.entidad_${x.entidad}`) }))} />
              <Buscador label={t('documentos.buscar_ficha')} value={busqueda} retardo={300}
                onChange={v => { setBusqueda(v); setEntidadId('') }} />
            </div>
            <SelectRico label={t('documentos.elegir_ficha')} valor={entidadId} onChange={setEntidadId}
              placeholder={isFetching ? t('documentos.buscando') : (encontradas.length ? t('documentos.elegir_ficha') : t('documentos.sin_fichas'))}
              opciones={encontradas.map(f => ({ valor: f.id, etiqueta: f.etiqueta || t('legible.elemento_no_disponible') }))} />
            <div>
              <Button icon={<Link2 />} onClick={() => enlazar.mutate()} disabled={!entidadId} loading={enlazar.isPending}>{t('documentos.enlazar')}</Button>
            </div>
          </div>
        </Card>
      )}
    </div>
  )
}

// ── Ciclo de vida ────────────────────────────────────────────────────────────

export function PestanaCiclo({ doc, acceso, puedeEditar, onCambio }: {
  doc: DocumentoGestor
  acceso: MiAcceso | null
  puedeEditar: boolean
  onCambio: () => void
}) {
  const { t, lang } = useAppLang()
  const { puede } = useAuth()
  const toast = useToast()
  const { data: tipos = [] } = useTipos(true)
  const tipo = tipos.find(x => x.id === doc.tipo_id) ?? null
  const [dias, setDias] = useState('90')
  const revisado = useMutation({
    mutationFn: () => documentosApi.revisado(doc.id),
    onSuccess: () => { onCambio(); toast.success(t('documentos.revisado_hecho')) },
    onError: e => toast.error(extractErr(e)),
  })
  const disponer = useMutation({
    mutationFn: (d: 'eliminar' | 'conservar') => documentosApi.disposicion(doc.id, d, d === 'conservar' ? Math.max(1, Number(dias) || 1) : undefined),
    onSuccess: () => { onCambio(); toast.success(t('documentos.disposicion_hecha')) },
    onError: e => toast.error(extractErr(e)),
  })
  const reindexar = useMutation({
    mutationFn: () => conocimientoApi.reindexar(doc.id),
    onSuccess: () => { onCambio(); toast.success(t('documentos.reindexado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const vencida = !!doc.proxima_revision && doc.proxima_revision <= new Date().toISOString().slice(0, 10)
  return (
    <div className="u-stack-16">
      <Section title={t('documentos.revision_periodica')}>
        <div className="u-stack-8">
          <p>
            {tipo?.revision_meses
              ? t('documentos.revision_cada', { meses: tipo.revision_meses, tipo: nombreDeTipo(tipo, lang) })
              : t('documentos.sin_revision')}
          </p>
          {doc.proxima_revision && (
            <div className="u-row-center-8">
              <CalendarCheck size={16} aria-hidden="true" />
              <span>{t('documentos.proxima_revision', { fecha: fmtDate(doc.proxima_revision) })}</span>
              {vencida && <StatusBadge kind="danger" caps={false}>{t('documentos.revision_vencida')}</StatusBadge>}
            </div>
          )}
          {puedeEditar && doc.proxima_revision && (
            <div><Button variant="secondary" icon={<CalendarCheck />} onClick={() => revisado.mutate()} loading={revisado.isPending}>{t('documentos.marcar_revisado')}</Button></div>
          )}
        </div>
      </Section>

      <Section title={t('documentos.retencion')}>
        <div className="u-stack-8">
          <p>{acceso?.retencion_dias ? t('documentos.retencion_efectiva', { dias: acceso.retencion_dias }) : t('documentos.sin_retencion')}</p>
          {tipo && <p className="doc-ayuda">{t(`documentos.disposicion_${tipo.disposicion}_ayuda`)}</p>}
          {puede('documentos.administrar') && (
            <Card tamano="compacto">
              <div className="u-stack-8">
                <h3 className="doc-subtitulo"><FileClock size={16} aria-hidden="true" /> {t('documentos.disposicion')}</h3>
                <p className="doc-ayuda">{t('documentos.disposicion_ayuda')}</p>
                <div className="doc-fila-campo">
                  <Input label={t('documentos.dias_mas')} type="number" min={1} value={dias} onChange={e => setDias(e.target.value)} />
                  <Button variant="secondary" onClick={() => disponer.mutate('conservar')} loading={disponer.isPending}>{t('documentos.conservar')}</Button>
                  <Button variant="danger" icon={<Trash2 />} disabled={disponer.isPending}
                    onClick={async () => { if (await confirmar({ message: t('documentos.disposicion_eliminar_confirmar'), danger: true })) disponer.mutate('eliminar') }}>
                    {t('documentos.eliminar')}
                  </Button>
                </div>
              </div>
            </Card>
          )}
        </div>
      </Section>

      <Section title={t('documentos.indice')}>
        <div className="u-stack-8">
          <div className="u-wrap-6">
            <span>{t('documentos.estado_en_indice')}</span>
            <PastillaDeIndice estado={doc.estado_indice} />
          </div>
          {doc.estado_indice === 'transcripcion_pendiente' && <p className="doc-ayuda">{t('documentos.indice_transcripcion_pendiente_ayuda')}</p>}
          <AnalisisDelIndiceDeDocumento documentoId={doc.id} />
          {puedeEditar && (
            <div><Button variant="secondary" icon={<RefreshCcw />} onClick={() => reindexar.mutate()} loading={reindexar.isPending}>{t('documentos.reindexar')}</Button></div>
          )}
        </div>
      </Section>
    </div>
  )
}

// ── Análisis del índice (PENDIENTE 50) ───────────────────────────────────────

/** Avisos del indexado que la pantalla sabe explicar (el resto no se muestra: nunca nombres técnicos). */
const AVISOS_DEL_INDICE = [
  'sin_vision_local', 'sin_proveedor_de_vision', 'vision_fallida', 'vision_tope_de_gasto', 'sin_modelo_de_imagen',
  'imagenes_truncadas', 'imagen_ilegible', 'fotogramas_sin_ffmpeg', 'fotogramas_fallidos', 'tablas_pdf_sin_pdfplumber',
  'tablas_pdf_fallidas',
] as const

/** Imágenes y fotogramas analizados, filas de tabla y datos personales detectados (por tipo, nunca los valores). */
function AnalisisDelIndiceDeDocumento({ documentoId }: { documentoId: string }) {
  const { t } = useAppLang()
  const { data } = useQuery({
    queryKey: CLAVES_DOCUMENTOS.estadoDeIndice(documentoId), queryFn: () => conocimientoApi.estadoDeDocumento(documentoId),
    retry: false,
  })
  const a = data?.detalle?.analisis
  if (!a || !Object.keys(a).length) return null
  const datos = Object.entries(a.datos_personales ?? {})
  const avisos = (data?.detalle?.error ?? '').split(',').map(x => x.trim())
    .filter((x): x is typeof AVISOS_DEL_INDICE[number] => (AVISOS_DEL_INDICE as readonly string[]).includes(x))
  return (
    <div className="u-stack-6">
      {!!a.imagenes && (
        <p className="doc-ayuda">
          {t('documentos.analisis_imagenes', { n: a.imagenes, descritas: a.descritas ?? 0, vectores: a.vectores_de_imagen ?? 0 })}
          {!!a.descritas && ` ${t(a.vision_local ? 'documentos.analisis_vision_local' : 'documentos.analisis_vision_empresa')}`}
        </p>
      )}
      {!!a.tablas && <p className="doc-ayuda">{t('documentos.analisis_tablas', { n: a.tablas })}</p>}
      {a.datos_personales_modo && a.datos_personales_modo !== 'no' && (
        <div className="u-wrap-6">
          <span>{t('documentos.analisis_datos_personales')}</span>
          {datos.length ? datos.map(([tipo, n]) => (
            <StatusBadge key={tipo} kind="warning" caps={false}>{`${t(`documentos.dato_personal_${tipo}`, t('documentos.dato_personal_otro'))} (${n})`}</StatusBadge>
          )) : <StatusBadge kind="success" caps={false}>{t('documentos.analisis_sin_datos_personales')}</StatusBadge>}
          {datos.length > 0 && <span className="doc-ayuda">{t(`documentos.analisis_modo_${a.datos_personales_modo}`)}</span>}
        </div>
      )}
      {avisos.map(x => <Aviso key={x} tono="aviso">{t(`documentos.indice_aviso_${x}`)}</Aviso>)}
    </div>
  )
}

// ── Historial ────────────────────────────────────────────────────────────────

export function PestanaHistorial({ documentoId }: { documentoId: string }) {
  const { t } = useAppLang()
  const { data = [], isLoading, isError, error } = useQuery({
    queryKey: CLAVES_DOCUMENTOS.historial(documentoId), queryFn: () => documentosApi.historial(documentoId), retry: false,
  })
  if (isError) return <Aviso tono="peligro">{extractErr(error)}</Aviso>
  return (
    <Tabla<EntradaDeAuditoria>
      etiqueta={t('documentos.pestana_historial')}
      filas={data}
      cargando={isLoading}
      densidad="compacta"
      vacio={{ icono: <History />, titulo: t('documentos.sin_historial') }}
      columnas={[
        { key: 'created_at', label: t('documentos.fecha'), render: (_v, e) => fmtDateTime(e.created_at) },
        { key: 'user_name', label: t('documentos.persona'), render: (_v, e) => e.user_name || '—' },
        { key: 'action', label: t('documentos.accion'), cabeceraDeFila: true, render: (_v, e) => t(`documentos.accion_${e.action}`, e.action) },
        { key: 'detalle', label: t('documentos.detalle'), sortable: false, render: (_v, e) => <span className="doc-ayuda">{resumenDeCambio(e)}</span> },
      ]}
    />
  )
}

function resumenDeCambio(e: EntradaDeAuditoria): string {
  const nuevo = e.new_values ?? {}
  return Object.entries(nuevo).slice(0, 4).map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`).join(' · ')
}
