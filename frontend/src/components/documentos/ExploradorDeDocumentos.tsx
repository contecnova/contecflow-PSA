/**
 * Explorador de documentos (F3, docs/DOCUMENTOS.md §25): árbol de carpetas a la izquierda, lista o rejilla
 * con filtros (tipo, clasificación, estado de versión, etiquetas, ficha enlazada), búsqueda (por título en
 * la lista y en el contenido con la búsqueda híbrida del índice, F2), acciones de carpeta y acciones masivas.
 *
 * El mismo componente es la pestaña «Documentos» de proyecto, cliente, ticket y tarea (`DocumentosDeFicha`):
 * sin árbol, con los documentos enlazados con la ficha (`/by-project`, `/by-client`, `/by-ticket`, `/by-task`;
 * cliente por enlaces desde F4, D13; hito con `/by-milestone` desde F5) y subiendo a su carpeta.
 */
import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  FileSearch, FolderCog, FolderInput, FolderPlus, FolderX, LayoutGrid, List, PencilLine, Shield, Tag, Trash2, Upload,
} from 'lucide-react'
import {
  AccionesDeFila, Aviso, BarraDeFiltros, Buscador, Button, Card, Cargando, Chip, ClientSelect, EmptyState, IconButton, Modal, PieDeModal,
  ProjectSelect, Section, Segmentado, Select, SelectorDeContexto, Tabla, type ClaveDeFila,
} from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import {
  CLASIFICACIONES, CLAVES_DOCUMENTOS, conocimientoApi, documentosApi, ESTADOS_DE_VERSION,
  type Carpeta, type Clasificacion, type DocumentoGestorEnLista,
} from '../../services/api/documentosGestor'
import {
  etiquetaClasificacion, etiquetaEstado, fmtBytes, IconoDeFichero, nombreDeTipo, PastillaDeClasificacion, PastillaDeEstado,
  rutasLegibles, useCarpetas, useNombreDeTipo, useTipos, type Traductor,
} from './comun'
import ArbolDeCarpetas from './ArbolDeCarpetas'
import { ModalDeCarpeta, ModalMover, ModalPermisosDeCarpeta } from './DialogosDeCarpeta'
import FichaDeDocumento, { type DestinoDeCita } from './FichaDeDocumento'
import { CitaPulsable } from './PreguntarALosDocumentos'
import SubidaDeDocumento, { type FichaDeOrigen } from './SubidaDeDocumento'

export type DocumentoAbierto = { id: string; cita?: DestinoDeCita | null }

/** Estado que se enseña de un documento: el de su última versión (o vigente si tiene una). */
export function estadoDeDocumento(d: DocumentoGestorEnLista): string | null {
  return d.latest_version?.estado ?? (d.version_vigente != null ? 'vigente' : null)
}

/** Aplica los filtros de pantalla (los que el servidor no filtra o que salen de otra fuente). */
export function filtrarDocumentos(docs: DocumentoGestorEnLista[], f: { tipo?: string; clasificacion?: string; estado?: string; etiquetas?: string[]; texto?: string }) {
  const q = (f.texto || '').trim().toLowerCase()
  return docs.filter(d => (!f.tipo || d.tipo_id === f.tipo)
    && (!f.clasificacion || (d.clasificacion_efectiva ?? d.clasificacion) === f.clasificacion)
    && (!f.estado || estadoDeDocumento(d) === f.estado)
    && (!f.etiquetas?.length || f.etiquetas.every(x => d.tags?.includes(x)))
    && (!q || d.title.toLowerCase().includes(q) || (d.tags ?? []).some(x => x.includes(q))))
}

type Vinculo = '' | 'project' | 'client'

export default function ExploradorDeDocumentos({ ficha, abierto, onAbrir, subiendo, onSubiendo }: {
  /** En una ficha (proyecto, cliente, ticket, tarea): sin árbol y con sus documentos. */
  ficha?: FichaDeOrigen | null
  /** Documento abierto (lo controla la página por `?doc=`; si no, el propio explorador). */
  abierto?: DocumentoAbierto | null
  onAbrir?: (d: DocumentoAbierto | null) => void
  /** «Subir» desde la cabecera de la página. */
  subiendo?: boolean
  onSubiendo?: (v: boolean) => void
}) {
  const { t, lang } = useAppLang()
  const { puede } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const carpetasQ = useCarpetas()
  const carpetas = useMemo(() => carpetasQ.data ?? [], [carpetasQ.data])
  const rutas = useMemo(() => rutasLegibles(carpetas), [carpetas])
  const { data: tipos = [] } = useTipos()
  const nombreTipo = useNombreDeTipo()

  const [carpetaId, setCarpetaId] = useState<string | null>(null)
  const [vinculo, setVinculo] = useState<Vinculo>('')
  const [vinculoId, setVinculoId] = useState('')
  const [texto, setTexto] = useState('')
  const [tipo, setTipo] = useState('')
  const [clasificacion, setClasificacion] = useState('')
  const [estado, setEstado] = useState('')
  const [etiquetas, setEtiquetas] = useState<string[]>([])
  const [vista, setVista] = useState<'lista' | 'rejilla'>('lista')
  const [seleccion, setSeleccion] = useState<ClaveDeFila[]>([])
  const [abiertoLocal, setAbiertoLocal] = useState<DocumentoAbierto | null>(null)
  const [subidaLocal, setSubidaLocal] = useState(false)
  const [dialogo, setDialogo] = useState<null | 'nueva' | 'ajustes' | 'permisos' | 'mover-carpeta' | 'mover-docs' | 'clasificar'>(null)

  const docAbierto = onAbrir ? abierto ?? null : abiertoLocal
  const abrir = (d: DocumentoAbierto | null) => (onAbrir ? onAbrir(d) : setAbiertoLocal(d))
  const subida = onSubiendo ? !!subiendo : subidaLocal
  const setSubida = (v: boolean) => (onSubiendo ? onSubiendo(v) : setSubidaLocal(v))

  // De dónde salen los documentos: la ficha, el vínculo elegido o la carpeta (o todos).
  const origen = useMemo<FichaDeOrigen | null>(() => {
    if (ficha) return ficha
    if (vinculo && vinculoId) return { entidad: vinculo, id: vinculoId }
    return null
  }, [ficha, vinculo, vinculoId])
  const carpetaDeCliente = useMemo(() => (origen?.entidad === 'client'
    ? carpetas.find(c => c.entidad === 'client' && c.entidad_id === origen.id) ?? null : null), [origen, carpetas])

  const filtrosServidor = { page_size: 200, carpeta_id: origen ? undefined : carpetaId ?? undefined, search: !origen && texto.trim() ? texto.trim() : undefined }
  const lista = useQuery({
    queryKey: CLAVES_DOCUMENTOS.lista({ ...filtrosServidor, origen: origen ? `${origen.entidad}:${origen.id}` : null }),
    queryFn: () => {
      if (origen?.entidad === 'project') return documentosApi.porProyecto(origen.id)
      if (origen?.entidad === 'ticket') return documentosApi.porTicket(origen.id)
      if (origen?.entidad === 'task') return documentosApi.porTarea(origen.id)
      if (origen?.entidad === 'client') return documentosApi.porCliente(origen.id)
      if (origen?.entidad === 'milestone') return documentosApi.porHito(origen.id)
      return documentosApi.lista(filtrosServidor)
    },
  })
  const todos = useMemo(() => lista.data ?? [], [lista.data])
  const docs = useMemo(() => filtrarDocumentos(todos, { tipo, clasificacion, estado, etiquetas, texto: origen ? texto : '' }),
    [todos, tipo, clasificacion, estado, etiquetas, texto, origen])
  const todasLasEtiquetas = useMemo(() => [...new Set(todos.flatMap(d => d.tags ?? []))].sort().slice(0, 30), [todos])
  useEffect(() => setSeleccion([]), [carpetaId, origen])

  // Búsqueda en el contenido (índice de F2): solo con algo que buscar y fuera de una ficha.
  const q = texto.trim()
  const enContenido = useQuery({
    queryKey: CLAVES_DOCUMENTOS.busqueda(q, carpetaId),
    queryFn: () => conocimientoApi.buscar(q, carpetaId),
    enabled: !ficha && q.length >= 3 && puede('documentos.ver'),
    retry: false,
  })

  // Carpeta elegida: detalle (camino y lo que puedo hacer).
  const carpeta = useQuery({
    queryKey: CLAVES_DOCUMENTOS.carpeta(carpetaId ?? ''),
    queryFn: () => documentosApi.carpeta(carpetaId as string),
    enabled: !!carpetaId && !ficha,
  })
  const detalle = carpeta.data
  const puedeCrear = carpetaId ? !!detalle?.puede.crear : puede('documentos.gestionar')
  const administra = !!detalle?.puede.administrar
  const carpetaActual: Carpeta | null = carpetas.find(c => c.id === carpetaId) ?? null

  const refrescar = () => void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.todo })
  const tirarCarpeta = useMutation({
    mutationFn: (id: string) => documentosApi.tirarCarpeta(id),
    onSuccess: r => { refrescar(); setCarpetaId(carpetaActual?.padre_id ?? null); toast.success(t('documentos.carpeta_a_la_papelera', { carpetas: r.carpetas, documentos: r.documentos })) },
    onError: e => toast.error(extractErr(e)),
  })
  const moverCarpeta = useMutation({
    mutationFn: (destino: string) => documentosApi.moverCarpeta(carpetaId as string, destino),
    onSuccess: () => { refrescar(); setDialogo(null); toast.success(t('documentos.movida')) },
    onError: e => toast.error(extractErr(e)),
  })
  // Acciones masivas: una llamada por documento; se informa de cuántas fueron bien y cuántas no.
  const masiva = useMutation({
    mutationFn: async ({ accion, valor }: { accion: 'mover' | 'clasificar' | 'papelera'; valor?: string }) => {
      const ids = seleccion.map(String)
      const r = await Promise.allSettled(ids.map(id => accion === 'mover' ? documentosApi.mover(id, valor as string)
        : accion === 'clasificar' ? documentosApi.clasificar(id, (valor || null) as Clasificacion | null) : documentosApi.tirar(id)))
      return { bien: r.filter(x => x.status === 'fulfilled').length, mal: r.filter(x => x.status === 'rejected').length }
    },
    onSuccess: ({ bien, mal }) => {
      refrescar(); setSeleccion([]); setDialogo(null)
      if (mal) toast.error(t('documentos.masiva_parcial', { bien, mal }))
      else toast.success(t('documentos.masiva_hecha', { n: bien }))
    },
    onError: e => toast.error(extractErr(e)),
  })

  const hayFiltros = !!(texto || tipo || clasificacion || estado || etiquetas.length)
  const limpiar = () => { setTexto(''); setTipo(''); setClasificacion(''); setEstado(''); setEtiquetas([]) }

  return (
    <div className={`doc-explorador${ficha ? ' doc-explorador--ficha' : ''}`}>
      {!ficha && (
        <aside className="doc-explorador__arbol">
          <ArbolDeCarpetas carpetas={carpetas} cargando={carpetasQ.isLoading} seleccionada={origen ? null : carpetaId}
            onSeleccionar={id => { setCarpetaId(id); setVinculo(''); setVinculoId('') }} />
        </aside>
      )}
      <div className="doc-explorador__principal">
        {!ficha && (
          <SelectorDeContexto>
            <Select label={t('documentos.vinculado_con')} value={vinculo} placeholder={false}
              onChange={e => { setVinculo(e.target.value as Vinculo); setVinculoId('') }}
              options={[{ value: '', label: t('documentos.cualquier_ficha') }, { value: 'project', label: t('documentos.entidad_project') }, { value: 'client', label: t('documentos.entidad_client') }]} />
            {vinculo === 'project' && <ProjectSelect label={t('documentos.entidad_project')} value={vinculoId} onChange={id => setVinculoId(id)} />}
            {vinculo === 'client' && <ClientSelect label={t('documentos.entidad_client')} value={vinculoId} onChange={id => setVinculoId(id)} />}
          </SelectorDeContexto>
        )}

        {!ficha && !origen && (
          <div className="doc-explorador__carpeta">
            <nav aria-label={t('documentos.camino')} className="doc-camino">
              {carpetaId && detalle ? detalle.camino.map((c, i) => (
                <span key={c.id} className="doc-camino__paso">
                  {i > 0 && <span aria-hidden="true">/</span>}
                  {i < detalle.camino.length - 1
                    ? <Button variant="link" onClick={() => setCarpetaId(c.id)}>{c.nombre}</Button>
                    : <strong>{c.nombre}</strong>}
                </span>
              )) : <strong>{t('documentos.todos_los_documentos')}</strong>}
              {detalle && <PastillaDeClasificacion nivel={detalle.clasificacion_efectiva} titulo={t('documentos.clasificacion_efectiva')} />}
            </nav>
            <AccionesDeFila>
              {puedeCrear && <Button variant="secondary" icon={<FolderPlus />} onClick={() => setDialogo('nueva')}>{t('documentos.nueva_carpeta')}</Button>}
              {carpetaActual && administra && (
                <>
                  <IconButton variante="caja" ariaLabel={t('documentos.ajustes_de_carpeta', { nombre: carpetaActual.nombre })} onClick={() => setDialogo('ajustes')}><FolderCog /></IconButton>
                  <IconButton variante="caja" ariaLabel={t('documentos.permisos_de', { nombre: carpetaActual.nombre })} onClick={() => setDialogo('permisos')}><Shield /></IconButton>
                  {!carpetaActual.protegida && carpetaActual.padre_id && (
                    <>
                      <IconButton variante="caja" ariaLabel={t('documentos.mover_carpeta', { nombre: carpetaActual.nombre })} onClick={() => setDialogo('mover-carpeta')}><FolderInput /></IconButton>
                      <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.carpeta_a_papelera', { nombre: carpetaActual.nombre })}
                        onClick={async () => { if (await confirmar({ message: t('documentos.carpeta_a_papelera_confirmar', { nombre: carpetaActual.nombre }), danger: true })) tirarCarpeta.mutate(carpetaActual.id) }}>
                        <FolderX />
                      </IconButton>
                    </>
                  )}
                </>
              )}
            </AccionesDeFila>
          </div>
        )}
        {!ficha && origen?.entidad === 'client' && !carpetaDeCliente && !lista.isLoading && (lista.data ?? []).length === 0 && (
          <Aviso tono="info">{t('documentos.cliente_sin_carpeta')}</Aviso>
        )}

        <BarraDeFiltros aria-label={t('documentos.filtros')}
          acciones={(
            <>
              {hayFiltros && <Button variant="link" onClick={limpiar}>{t('documentos.limpiar_filtros')}</Button>}
              {ficha && <Button icon={<Upload />} onClick={() => setSubida(true)}>{t('documentos.subir')}</Button>}
            </>
          )}>
          <Buscador value={texto} onChange={setTexto} retardo={300} placeholder={t('documentos.buscar_ph')} aria-label={t('documentos.buscar')} />
          <Select suelto aria-label={t('documentos.tipo')} value={tipo} onChange={e => setTipo(e.target.value)} placeholder={t('documentos.todos_los_tipos')}
            options={tipos.map(x => ({ value: x.id, label: nombreDeTipo(x, lang) }))} />
          <Select suelto aria-label={t('documentos.clasificacion')} value={clasificacion} onChange={e => setClasificacion(e.target.value)} placeholder={t('documentos.todas_las_clasificaciones')}
            options={CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))} />
          <Select suelto aria-label={t('documentos.estado')} value={estado} onChange={e => setEstado(e.target.value)} placeholder={t('documentos.todos_los_estados')}
            options={ESTADOS_DE_VERSION.map(e => ({ value: e, label: etiquetaEstado(t as Traductor, e) }))} />
          <Segmentado aria-label={t('documentos.vista')} valor={vista} onChange={v => setVista(v as 'lista' | 'rejilla')}
            opciones={[{ valor: 'lista', etiqueta: t('documentos.vista_lista'), icon: <List /> }, { valor: 'rejilla', etiqueta: t('documentos.vista_rejilla'), icon: <LayoutGrid /> }]} />
        </BarraDeFiltros>

        {todasLasEtiquetas.length > 0 && (
          <div className="u-wrap-6" role="group" aria-label={t('documentos.etiquetas')}>
            {todasLasEtiquetas.map(x => (
              <Chip key={x} icon={<Tag />} activo={etiquetas.includes(x)}
                onClick={() => setEtiquetas(l => (l.includes(x) ? l.filter(y => y !== x) : [...l, x]))}>{x}</Chip>
            ))}
          </div>
        )}

        {seleccion.length > 0 && (
          <Card tamano="compacto">
            <div className="doc-masiva" role="group" aria-label={t('documentos.acciones_masivas')}>
              <span>{t('documentos.seleccionados', { n: seleccion.length })}</span>
              <Button variant="secondary" icon={<FolderInput />} onClick={() => setDialogo('mover-docs')}>{t('documentos.mover')}</Button>
              <Button variant="secondary" icon={<PencilLine />} onClick={() => setDialogo('clasificar')}>{t('documentos.clasificar')}</Button>
              <Button variant="danger" icon={<Trash2 />} loading={masiva.isPending}
                onClick={async () => { if (await confirmar({ message: t('documentos.masiva_papelera_confirmar', { n: seleccion.length }), danger: true })) masiva.mutate({ accion: 'papelera' }) }}>
                {t('documentos.a_la_papelera')}
              </Button>
              <Button variant="link" onClick={() => setSeleccion([])}>{t('documentos.quitar_seleccion')}</Button>
            </div>
          </Card>
        )}

        {lista.isError && <Aviso tono="peligro">{extractErr(lista.error)}</Aviso>}
        {vista === 'lista' ? (
          <Tabla<DocumentoGestorEnLista>
            etiqueta={t('documentos.documentos')}
            filas={docs}
            cabeceraFija
            cargando={lista.isLoading}
            ordenable
            ordenInicial={{ col: 'updated_at', dir: 'desc' }}
            seleccion={seleccion}
            onSeleccion={setSeleccion}
            onFila={d => abrir({ id: d.id })}
            filaActiva={docAbierto?.id ?? null}
            vacio={{
              icono: hayFiltros ? <FileSearch /> : <Upload />,
              titulo: t(hayFiltros ? 'documentos.sin_resultados' : 'documentos.sin_documentos'),
              descripcion: t(hayFiltros ? 'documentos.sin_resultados_desc' : 'documentos.sin_documentos_desc'),
            }}
            columnas={[
              { key: 'title', label: t('documentos.documento'), cabeceraDeFila: true, render: (_v, d) => (
                <span className="doc-celda-titulo">
                  <IconoDeFichero mime={d.latest_version?.file_mime_type} nombre={d.latest_version?.file_name} />
                  <span className="doc-pila">
                    <span>{d.title}</span>
                    {!ficha && !carpetaId && d.carpeta_id && <span className="doc-ayuda">{rutas.get(d.carpeta_id)}</span>}
                  </span>
                </span>
              ) },
              { key: 'tipo_id', label: t('documentos.tipo'), render: (_v, d) => nombreTipo(d.tipo_id), valorOrden: d => nombreTipo(d.tipo_id) },
              { key: 'clasificacion_efectiva', label: t('documentos.clasificacion'), render: (_v, d) => <PastillaDeClasificacion nivel={d.clasificacion_efectiva ?? d.clasificacion} /> },
              { key: 'estado', label: t('documentos.estado'), render: (_v, d) => <PastillaDeEstado estado={estadoDeDocumento(d)} />, valorOrden: d => estadoDeDocumento(d) },
              { key: 'version_count', label: t('documentos.versiones'), alinear: 'derecha' },
              { key: 'tamano', label: t('documentos.tamano'), alinear: 'derecha', render: (_v, d) => fmtBytes(d.latest_version?.file_size), valorOrden: d => d.latest_version?.file_size ?? 0 },
              { key: 'updated_at', label: t('documentos.actualizado'), render: (_v, d) => fmtDate(d.updated_at ?? d.created_at), valorOrden: d => d.updated_at ?? d.created_at },
              { key: 'created_by_name', label: t('documentos.autor') },
            ]}
          />
        ) : docs.length === 0 && !lista.isLoading ? (
          <EmptyState icon={hayFiltros ? <FileSearch /> : <Upload />} title={t(hayFiltros ? 'documentos.sin_resultados' : 'documentos.sin_documentos')}
            description={t(hayFiltros ? 'documentos.sin_resultados_desc' : 'documentos.sin_documentos_desc')} />
        ) : (
          <div className="doc-rejilla">
            {docs.map(d => (
              <Card key={d.id} tamano="compacto" accent={docAbierto?.id === d.id} onClick={() => abrir({ id: d.id })}>
                <div className="doc-tarjeta">
                  <IconoDeFichero mime={d.latest_version?.file_mime_type} nombre={d.latest_version?.file_name} />
                  <div className="doc-pila">
                    <strong className="doc-tarjeta__titulo">{d.title}</strong>
                    <span className="doc-ayuda">{nombreTipo(d.tipo_id)} · {fmtDate(d.updated_at ?? d.created_at)}</span>
                    <span className="u-wrap-6">
                      <PastillaDeClasificacion nivel={d.clasificacion_efectiva ?? d.clasificacion} />
                      <PastillaDeEstado estado={estadoDeDocumento(d)} />
                    </span>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}

        {!ficha && q.length >= 3 && (
          <Section title={t('documentos.en_el_contenido')} subtitle={enContenido.data ? t(`documentos.busqueda_${enContenido.data.modo}`, enContenido.data.modo) : undefined}>
            {enContenido.isLoading ? <Cargando compacto texto={t('documentos.buscando_en_documentos')} />
              : enContenido.isError ? <Aviso tono="info">{t('documentos.busqueda_no_disponible')}</Aviso>
                : !enContenido.data?.items.length ? <EmptyState compacto icon={<FileSearch />} title={t('documentos.sin_resultados_contenido')} />
                  : (
                    <div className="u-stack-6" role="list" aria-label={t('documentos.en_el_contenido')}>
                      {enContenido.data.items.map(c => (
                        <CitaPulsable key={`${c.n}-${c.fragmento_id ?? c.fuente_id}`} cita={c} onAbrir={(id, cita) => abrir({ id, cita })} />
                      ))}
                    </div>
                  )}
          </Section>
        )}
      </div>

      {subida && (
        <SubidaDeDocumento carpetas={carpetas} carpetaInicial={ficha ? carpetaDeCliente?.id ?? null : carpetaId} ficha={origen}
          onClose={() => setSubida(false)} onSubido={id => abrir({ id })} />
      )}
      {docAbierto && (
        <FichaDeDocumento key={docAbierto.id} documentoId={docAbierto.id} cita={docAbierto.cita} onClose={() => abrir(null)}
          onAbrirOtro={(id, cita) => abrir({ id, cita })} />
      )}
      {dialogo === 'nueva' && <ModalDeCarpeta padreId={carpetaId} onClose={() => setDialogo(null)} onHecho={id => setCarpetaId(id)} />}
      {dialogo === 'ajustes' && carpetaActual && <ModalDeCarpeta carpeta={carpetaActual} onClose={() => setDialogo(null)} />}
      {dialogo === 'permisos' && carpetaActual && <ModalPermisosDeCarpeta carpeta={carpetaActual} onClose={() => setDialogo(null)} />}
      {dialogo === 'mover-carpeta' && carpetaActual && (
        <ModalMover titulo={t('documentos.mover_carpeta', { nombre: carpetaActual.nombre })} carpetas={carpetas} excluirRamaDe={carpetaActual.id}
          actual={carpetaActual.padre_id} ocupado={moverCarpeta.isPending} onClose={() => setDialogo(null)} onMover={d => moverCarpeta.mutate(d)} />
      )}
      {dialogo === 'mover-docs' && (
        <ModalMover titulo={t('documentos.mover_seleccionados', { n: seleccion.length })} carpetas={carpetas} ocupado={masiva.isPending}
          onClose={() => setDialogo(null)} onMover={d => masiva.mutate({ accion: 'mover', valor: d })} />
      )}
      {dialogo === 'clasificar' && (
        <ModalClasificar n={seleccion.length} ocupado={masiva.isPending} onClose={() => setDialogo(null)}
          onClasificar={c => masiva.mutate({ accion: 'clasificar', valor: c })} />
      )}
    </div>
  )
}

function ModalClasificar({ n, ocupado, onClose, onClasificar }: { n: number; ocupado: boolean; onClose: () => void; onClasificar: (c: string) => void }) {
  const { t } = useAppLang()
  const [valor, setValor] = useState('')
  return (
    <Modal open onClose={onClose} size="sm" avisarSinGuardar={false} title={t('documentos.clasificar_seleccionados', { n })}>
      <div className="u-stack-12">
        <Select label={t('documentos.clasificacion_propia')} value={valor} onChange={e => setValor(e.target.value)} placeholder={t('documentos.clasif_heredada')}
          options={CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))} />
        <p className="doc-ayuda">{t('documentos.clasificar_ayuda')}</p>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('documentos.cancelar')}</Button>
          <Button onClick={() => onClasificar(valor)} loading={ocupado}>{t('documentos.clasificar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Pestaña «Documentos» de una ficha (proyecto, cliente, ticket, tarea y, desde F5, hito): el mismo explorador,
 *  sin árbol. El hito sube con su proyecto (`proyectoId`). */
export function DocumentosDeFicha({ entidad, id, proyectoId }: { entidad: FichaDeOrigen['entidad']; id: string; proyectoId?: string | null }) {
  const ficha = useMemo<FichaDeOrigen>(() => ({ entidad, id, proyectoId: proyectoId ?? null }), [entidad, id, proyectoId])
  return <ExploradorDeDocumentos ficha={ficha} />
}
