/**
 * Configuración › Documentos (`/settings/documentos`, capacidad `documentos.gestionar`; F3, docs/DOCUMENTOS.md §25).
 *
 * - Ajustes de la empresa (Config. dinámica, grupo `storage`): días en la papelera, clasificación por defecto
 *   y tope para la IA externa (los escribe quien administra la empresa: `org.administrar`).
 * - Tipos documentales: nombres es/en/zh, campos de metadatos (con sus etiquetas es/en/zh), clasificación
 *   mínima, retención y disposición, aprobación (flujo) y revisión periódica. Borrar un tipo con documentos
 *   lo desactiva.
 * - Tipo por defecto de cada carpeta (lo que toman los documentos que se suben ahí).
 * - Salud del índice de conocimiento (F4, solo con `documentos.administrar`): fuentes por estado, fragmentos,
 *   vectores, lo retenido por bloqueo legal, los fallidos y «Reindexar todo» (`POST /conocimiento/reindexar`).
 * - F5: marca sin conversor (`entregar`/`bloquear`) y ruta del conversor de ofimática (grupo `storage`); y del
 *   grupo `conocimiento`, preguntas en el portal, transcribir medios, tamaño máximo de un medio, docling y citas
 *   en NexusAssist.
 * - PENDIENTE 50 (docs/DOCUMENTOS.md §29): visión de imágenes y fotogramas (proveedor elegido por su nombre),
 *   búsqueda de imágenes, tablas de PDF y datos personales antes de indexar.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, FolderTree, ListChecks, Pencil, Plus, RefreshCcw, Settings2, Trash2, X } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, Card, Cargando, Checkbox, IconButton, Input, KpiCard, Modal, PieDeModal, Section, Select, StatusBadge, Switch, Tabla,
} from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppLang } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtNumber } from '../../utils/helpers'
import { aiProvidersApi, approvalsApi } from '../../services/api'
import { settingsApi, type RuntimeSetting } from '../../services/api/settings'
import {
  CLASIFICACIONES, CLAVES_DOCUMENTOS, documentosApi, TIPOS_DE_CAMPO,
  conocimientoApi,
  type CampoDeTipo, type Clasificacion, type Disposicion, type SaludDelIndice, type TipoDeCampo, type TipoDocumental, type TipoDocumentalIn,
} from '../../services/api/documentosGestor'
import { etiquetaClasificacion, etiquetaFuente, nombreDeTipo, rutasLegibles, useCarpetas, useTipos, type Traductor } from './comun'

/** Ajustes de Config. dinámica que pinta esta sección (grupo `storage`, docs/DOCUMENTOS.md §12; F5: marca sin
 *  conversor y ruta del conversor de ofimática). */
export const AJUSTES_DE_DOCUMENTOS = [
  'DOCUMENTOS_PAPELERA_DIAS', 'DOCUMENTOS_CLASIFICACION_POR_DEFECTO', 'CONOCIMIENTO_MAX_CLASIF_EXTERNA', 'DOCUMENTOS_MARCA_DESDE',
  'DOCUMENTOS_MARCA_SIN_CONVERSOR', 'DOCUMENTOS_CONVERSOR_OFIMATICA',
] as const
/** F5: ajustes del grupo `conocimiento` (portal, transcripción de medios, docling y citas de NexusAssist). */
export const AJUSTES_DE_CONOCIMIENTO = [
  'CONOCIMIENTO_PORTAL_ACTIVO', 'CONOCIMIENTO_TRANSCRIBIR', 'CONOCIMIENTO_MEDIO_MB_MAX', 'CONOCIMIENTO_DOCLING', 'CONOCIMIENTO_NEXUSASSIST_CITAS',
  // PENDIENTE 50 (docs/DOCUMENTOS.md §29): visión, búsqueda de imágenes, tablas de PDF y datos personales.
  'CONOCIMIENTO_VISION', 'CONOCIMIENTO_VISION_PROVEEDOR_ID', 'CONOCIMIENTO_VISION_MODELO', 'CONOCIMIENTO_VISION_TOKENS_MAX',
  'CONOCIMIENTO_VISION_LADO_MAX', 'CONOCIMIENTO_IMAGENES_MAX', 'CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS', 'CONOCIMIENTO_IMAGEN_VECTORES',
  'CONOCIMIENTO_IMAGEN_MODELO', 'CONOCIMIENTO_IMAGEN_MODELO_TEXTO', 'CONOCIMIENTO_UMBRAL_IMAGEN', 'CONOCIMIENTO_TABLAS_PDF',
  'CONOCIMIENTO_DATOS_PERSONALES', 'CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION', 'CONOCIMIENTO_DATOS_PERSONALES_TIPOS',
] as const
const AJUSTES_DE_CLASIFICACION = new Set(['DOCUMENTOS_CLASIFICACION_POR_DEFECTO', 'CONOCIMIENTO_MAX_CLASIF_EXTERNA', 'DOCUMENTOS_MARCA_DESDE',
  'CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION'])
/** Ajustes con una lista cerrada de valores (la etiqueta de cada uno es `documentos.ajuste_<CLAVE>_<valor>`). */
const AJUSTES_DE_LISTA: Record<string, string[]> = {
  DOCUMENTOS_MARCA_SIN_CONVERSOR: ['entregar', 'bloquear'],
  CONOCIMIENTO_DATOS_PERSONALES: ['no', 'detectar', 'enmascarar'],
}
/** PENDIENTE 50: ajustes que eligen un proveedor de IA (por su nombre, nunca su identificador). */
const AJUSTES_DE_PROVEEDOR = new Set(['CONOCIMIENTO_VISION_PROVEEDOR_ID'])
/** Ajustes de texto libre (ruta del binario de LibreOffice). */
const AJUSTES_DE_TEXTO = new Set(['DOCUMENTOS_CONVERSOR_OFIMATICA'])
const GRUPOS_DE_AJUSTES: { grupo: string; claves: readonly string[] }[] = [
  { grupo: 'storage', claves: AJUSTES_DE_DOCUMENTOS },
  { grupo: 'conocimiento', claves: AJUSTES_DE_CONOCIMIENTO },
]
type AjusteDeGrupo = RuntimeSetting & { grupo: string }
/** Los ajustes de F5 llevan su explicación (`documentos.ajuste_<CLAVE>_ayuda`). */
const AJUSTES_CON_AYUDA = new Set<string>(['DOCUMENTOS_MARCA_SIN_CONVERSOR', 'DOCUMENTOS_CONVERSOR_OFIMATICA', ...AJUSTES_DE_CONOCIMIENTO])
const IDIOMAS = ['es', 'en', 'zh'] as const
const DISPOSICIONES: Disposicion[] = ['papelera', 'aprobar', 'conservar']

export default function ConfigDocumentos() {
  const administra = useAuth().puede('documentos.administrar')
  return (
    <div className="u-stack-16">
      <AjustesDeEmpresa />
      <TiposDocumentales />
      <TipoPorCarpeta />
      {administra && <SaludDelIndiceDeConocimiento />}
    </div>
  )
}

type Fallido = SaludDelIndice['fallidos'][number] & { id: string }

/** Salud del índice de la empresa (`GET /conocimiento/estado`) y «Reindexar todo» (F4). */
function SaludDelIndiceDeConocimiento() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data, isLoading, isError, error } = useQuery({ queryKey: CLAVES_DOCUMENTOS.saludDelIndice, queryFn: conocimientoApi.salud, retry: false })
  const reindexar = useMutation({
    mutationFn: conocimientoApi.reindexarTodo,
    onSuccess: r => {
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.saludDelIndice })
      const lote = typeof r?.estado === 'object' && r.estado ? r.estado : r
      if (r?.estado === 'en_cola' || lote?.pendientes == null) toast.success(t('documentos.reindexar_en_cola'))
      else toast.success(t('documentos.reindexar_lanzado', { pendientes: lote.pendientes ?? 0, lote: lote.primer_lote ?? 0 }))
    },
    onError: e => toast.error(extractErr(e)),
  })
  const listaDeFallidos = useRef<HTMLDivElement>(null)
  const fallidos: Fallido[] = (data?.fallidos ?? []).map(f => ({ ...f, id: `${f.fuente}:${f.fuente_id}` }))
  const si = (v: boolean) => <StatusBadge kind={v ? 'success' : 'neutral'} caps={false}>{v ? t('documentos.si') : t('documentos.no')}</StatusBadge>
  return (
    <Section title={<><Activity size={16} aria-hidden="true" /> {t('documentos.cfg_salud')}</>} subtitle={t('documentos.cfg_salud_ayuda')}
      actions={(
        <Button variant="secondary" icon={<RefreshCcw />} loading={reindexar.isPending}
          onClick={async () => { if (await confirmar({ message: t('documentos.reindexar_todo_confirmar') })) reindexar.mutate() }}>
          {t('documentos.reindexar_todo')}
        </Button>
      )}>
      {isLoading ? <Cargando compacto /> : isError || !data ? <Aviso tono="peligro">{extractErr(error)}</Aviso> : (
        <div className="u-stack-12">
          <div className="ds-grid-stats">
            <KpiCard label={t('documentos.salud_indexadas')} value={fmtNumber(data.fuentes.indexado, 0)} />
            <KpiCard label={t('documentos.salud_pendientes')} value={fmtNumber(data.fuentes.pendiente, 0)} warning={data.fuentes.pendiente > 0} />
            <KpiCard label={t('documentos.salud_fallidas')} value={fmtNumber(data.fuentes.fallido, 0)} danger={data.fuentes.fallido > 0}
              onClick={fallidos.length ? () => listaDeFallidos.current?.scrollIntoView({ behavior: 'smooth', block: 'center' }) : undefined} />
            <KpiCard label={t('documentos.salud_sin_texto')} value={fmtNumber(data.fuentes.sin_texto, 0)} />
            <KpiCard label={t('documentos.salud_sin_indexar')} value={fmtNumber(data.sin_indexar, 0)} warning={data.sin_indexar > 0} />
            <KpiCard label={t('documentos.salud_fragmentos')} value={fmtNumber(data.fragmentos, 0)}
              sub={t('documentos.salud_con_vector', { n: fmtNumber(data.con_vector, 0) })} />
            <KpiCard label={t('documentos.salud_retenidos')} value={fmtNumber(data.retenidos_por_bloqueo, 0)} sub={t('documentos.salud_retenidos_ayuda')} />
          </div>
          <div className="u-wrap-6">
            <span className="doc-ayuda">{t('documentos.salud_texto_completo')}</span> {si(data.texto_completo)}
            <span className="doc-ayuda">{t('documentos.salud_pgvector')}</span> {si(data.pgvector)}
            <span className="doc-ayuda">
              {t('documentos.salud_vectores', { proveedor: data.vectores.proveedor || '—', firma: data.vectores.firma || '—' })}
            </span>
          </div>
          <div ref={listaDeFallidos}>
          <Tabla<Fallido>
            etiqueta={t('documentos.salud_lista_fallidos')}
            filas={fallidos}
            densidad="compacta"
            vacio={{ icono: <Activity />, titulo: t('documentos.salud_sin_fallidos') }}
            columnas={[
              { key: 'fuente', label: t('documentos.fuente'), cabeceraDeFila: true, render: (_v, f) => etiquetaFuente(t as Traductor, f.fuente), valorOrden: f => f.fuente },
              { key: 'titulo', label: t('documentos.documento'), render: (_v, f) => {
                const titulo = f.titulo || t('legible.elemento_no_disponible')
                return f.fuente === 'documento' ? <EnlaceAFicha tipo="documento" id={f.fuente_id} nombre={titulo} /> : titulo
              } },
              { key: 'intentos', label: t('documentos.intentos'), alinear: 'derecha' },
              { key: 'error', label: t('documentos.error'), render: (_v, f) => f.error || '—' },
            ]}
          />
          </div>
        </div>
      )}
    </Section>
  )
}

function AjustesDeEmpresa() {
  const { t } = useAppLang()
  const { puede } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const puedeEscribir = puede('org.administrar')
  // Grupos `storage` y (F5) `conocimiento`; si uno no responde, el otro se pinta igual.
  const grupos = useQueries({
    queries: GRUPOS_DE_AJUSTES.map(g => ({
      queryKey: ['settings', 'runtime', g.grupo],
      queryFn: () => settingsApi.runtimeGroup(g.grupo).then(r => r.data),
      retry: false,
      enabled: puedeEscribir,   // la lectura pide el mismo permiso: sin él, siempre 403
    })),
  })
  const isLoading = grupos.some(g => g.isLoading)
  const isError = grupos.every(g => g.isError)
  const deStorage = grupos[0]?.data
  const deConocimiento = grupos[1]?.data
  const ajustes = useMemo<AjusteDeGrupo[]>(() => [deStorage, deConocimiento].flatMap((datos, i) => (datos?.items ?? [])
    .filter(a => GRUPOS_DE_AJUSTES[i].claves.includes(a.key))
    .map(a => ({ ...a, grupo: GRUPOS_DE_AJUSTES[i].grupo }))), [deStorage, deConocimiento])
  const [valores, setValores] = useState<Record<string, string>>({})
  useEffect(() => setValores(Object.fromEntries(ajustes.map(a => [a.key, a.value == null ? '' : String(a.value)]))), [ajustes])
  const guardar = useMutation({
    mutationFn: async () => {
      for (const a of ajustes) if (String(a.value ?? '') !== (valores[a.key] ?? '')) await settingsApi.setRuntime(a.grupo, a.key, valores[a.key] ?? '')
    },
    onSuccess: () => {
      for (const g of GRUPOS_DE_AJUSTES) void qc.invalidateQueries({ queryKey: ['settings', 'runtime', g.grupo] })
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.clasificaciones })
      toast.success(t('documentos.ajustes_guardados'))
    },
    onError: e => toast.error(extractErr(e)),
  })
  const { data: proveedoresIa = [] } = useQuery<{ id: string; name: string }[]>({
    queryKey: ['ai-providers'], queryFn: () => aiProvidersApi.list().then(r => (r.data ?? []) as unknown as { id: string; name: string }[]),
    retry: false, enabled: puedeEscribir,
  })
  const poner = (clave: string, valor: string) => setValores(v => ({ ...v, [clave]: valor }))
  const ayuda = (clave: string) => (AJUSTES_CON_AYUDA.has(clave) ? t(`documentos.ajuste_${clave}_ayuda`) : undefined)
  const campo = (a: AjusteDeGrupo) => {
    const etiqueta = t(`documentos.ajuste_${a.key}`, a.label)
    if (AJUSTES_DE_CLASIFICACION.has(a.key)) {
      return <Select key={a.key} label={etiqueta} value={valores[a.key] ?? ''} disabled={!puedeEscribir} placeholder={false}
        onChange={e => poner(a.key, e.target.value)}
        options={CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))} />
    }
    if (AJUSTES_DE_PROVEEDOR.has(a.key)) {
      return <Select key={a.key} label={etiqueta} value={valores[a.key] ?? ''} disabled={!puedeEscribir} placeholder={false}
        hint={ayuda(a.key)} onChange={e => poner(a.key, e.target.value)}
        options={[{ value: '', label: t('documentos.proveedor_de_la_empresa') }, ...proveedoresIa.map(p => ({ value: p.id, label: p.name }))]} />
    }
    if (AJUSTES_DE_LISTA[a.key]) {
      return <Select key={a.key} label={etiqueta} value={valores[a.key] ?? ''} disabled={!puedeEscribir} placeholder={false}
        hint={ayuda(a.key)} onChange={e => poner(a.key, e.target.value)}
        options={AJUSTES_DE_LISTA[a.key].map(v => ({ value: v, label: t(`documentos.ajuste_${a.key}_${v}`, v) }))} />
    }
    if (a.type === 'bool') {
      return <Switch key={a.key} checked={valores[a.key] === 'true'} disabled={!puedeEscribir} label={etiqueta}
        ayuda={ayuda(a.key)} onChange={v => poner(a.key, v ? 'true' : 'false')} />
    }
    if (AJUSTES_DE_TEXTO.has(a.key) || a.type === 'str') {
      return <Input key={a.key} label={etiqueta} value={valores[a.key] ?? ''} disabled={!puedeEscribir} maxLength={500}
        hint={ayuda(a.key)} onChange={e => poner(a.key, e.target.value)} />
    }
    if (a.type === 'float') {
      return <Input key={a.key} label={etiqueta} type="number" min={0} max={1} step={0.05} value={valores[a.key] ?? ''} disabled={!puedeEscribir}
        hint={ayuda(a.key)} onChange={e => poner(a.key, e.target.value)} />
    }
    return <Input key={a.key} label={etiqueta} type="number" min={1} value={valores[a.key] ?? ''} disabled={!puedeEscribir}
      hint={ayuda(a.key)} onChange={e => poner(a.key, e.target.value)} />
  }
  return (
    <Section title={<><Settings2 size={16} aria-hidden="true" /> {t('documentos.cfg_ajustes')}</>} subtitle={t('documentos.cfg_ajustes_ayuda')}>
      {isLoading ? <Cargando compacto /> : isError || !ajustes.length ? <Aviso tono="info">{t('documentos.cfg_ajustes_no_disponibles')}</Aviso> : (
        <div className="u-stack-12">
          <div className="ui-rejilla-campos">{ajustes.map(campo)}</div>
          {!puedeEscribir && <p className="doc-ayuda">{t('documentos.cfg_solo_direccion')}</p>}
          {puedeEscribir && <div><Button onClick={() => guardar.mutate()} loading={guardar.isPending}>{t('documentos.guardar')}</Button></div>}
        </div>
      )}
    </Section>
  )
}

function TiposDocumentales() {
  const { t, lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data = [], isLoading } = useTipos(true)
  const [editando, setEditando] = useState<TipoDocumental | 'nuevo' | null>(null)
  const borrar = useMutation({
    mutationFn: (id: string) => documentosApi.borrarTipo(id),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['documentos', 'tipos'] }); toast.success(t('documentos.tipo_borrado')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Section title={<><ListChecks size={16} aria-hidden="true" /> {t('documentos.cfg_tipos')}</>} subtitle={t('documentos.cfg_tipos_ayuda')}
      actions={<Button icon={<Plus />} onClick={() => setEditando('nuevo')}>{t('documentos.nuevo_tipo')}</Button>}>
      <Tabla<TipoDocumental>
        etiqueta={t('documentos.cfg_tipos')}
        filas={data}
        cargando={isLoading}
        vacio={{ icono: <ListChecks />, titulo: t('documentos.sin_tipos') }}
        columnas={[
          { key: 'nombre', label: t('documentos.nombre'), cabeceraDeFila: true, render: (_v, x) => nombreDeTipo(x, lang), valorOrden: x => nombreDeTipo(x, lang) },
          { key: 'clave', label: t('documentos.clave') },
          { key: 'campos', label: t('documentos.campos'), alinear: 'derecha', render: (_v, x) => x.campos.length },
          { key: 'clasificacion_minima', label: t('documentos.clasificacion_minima'), render: (_v, x) => (x.clasificacion_minima ? etiquetaClasificacion(t as Traductor, x.clasificacion_minima) : '—') },
          { key: 'retencion_dias', label: t('documentos.retencion_dias'), render: (_v, x) => (x.retencion_dias ? t('documentos.n_dias', { n: x.retencion_dias }) : '—') },
          { key: 'disposicion', label: t('documentos.disposicion'), render: (_v, x) => t(`documentos.disposicion_${x.disposicion}`) },
          { key: 'requiere_aprobacion', label: t('documentos.aprobacion'), render: (_v, x) => (x.requiere_aprobacion ? t('documentos.si') : t('documentos.no')) },
          { key: 'activo', label: t('documentos.activo'), render: (_v, x) => <StatusBadge kind={x.activo ? 'success' : 'neutral'} caps={false}>{x.activo ? t('documentos.si') : t('documentos.no')}</StatusBadge> },
          { key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false, render: (_v, x) => (
            <AccionesDeFila>
              <IconButton variante="caja" ariaLabel={t('documentos.editar_tipo', { nombre: nombreDeTipo(x, lang) })} onClick={() => setEditando(x)}><Pencil /></IconButton>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.borrar_tipo', { nombre: nombreDeTipo(x, lang) })}
                onClick={async () => { if (await confirmar({ message: t('documentos.borrar_tipo_confirmar', { nombre: nombreDeTipo(x, lang) }), danger: true })) borrar.mutate(x.id) }}>
                <Trash2 />
              </IconButton>
            </AccionesDeFila>
          ) },
        ]}
      />
      {editando && <EditorDeTipo tipo={editando === 'nuevo' ? null : editando} onClose={() => setEditando(null)} />}
    </Section>
  )
}

const vacio3 = () => ({ es: '', en: '', zh: '' })

function EditorDeTipo({ tipo, onClose }: { tipo: TipoDocumental | null; onClose: () => void }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const flujos = useQuery({ queryKey: ['approvals', 'workflows', 'document'], queryFn: () => approvalsApi.listWorkflows({ entity_type: 'document' }).then(r => r.data), retry: false })
  const [f, setF] = useState<TipoDocumentalIn>(() => tipo ? { ...tipo, nombres: { ...vacio3(), ...tipo.nombres }, descripciones: { ...vacio3(), ...tipo.descripciones } } : {
    clave: '', nombres: vacio3(), descripciones: vacio3(), campos: [], clasificacion_minima: null, retencion_dias: null,
    disposicion: 'papelera', requiere_aprobacion: false, flujo_aprobacion_id: null, revision_meses: null, orden: 0, activo: true,
  })
  const [cambiado, setCambiado] = useState(false)
  const poner = <K extends keyof TipoDocumentalIn>(k: K, v: TipoDocumentalIn[K]) => { setF(x => ({ ...x, [k]: v })); setCambiado(true) }
  const ponerCampo = (i: number, c: Partial<CampoDeTipo>) => poner('campos', f.campos.map((x, j) => (j === i ? { ...x, ...c } : x)))
  const guardar = useMutation({
    mutationFn: () => {
      const descripciones = IDIOMAS.every(i => !(f.descripciones as Record<string, string>)[i]?.trim()) ? {} : f.descripciones
      const datos = { ...f, descripciones }
      // La clave no cambia una vez creada; el id no va en el cuerpo.
      const { clave, id: _id, ...resto } = datos as TipoDocumentalIn & { id?: string }
      return tipo ? documentosApi.cambiarTipo(tipo.id, resto) : documentosApi.crearTipo({ ...resto, clave })
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['documentos', 'tipos'] }); toast.success(t('documentos.tipo_guardado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  const nombresCompletos = IDIOMAS.every(i => (f.nombres as Record<string, string>)[i]?.trim())
  const camposCompletos = f.campos.every(c => c.clave.trim() && IDIOMAS.every(i => c.etiquetas[i]?.trim()))
  return (
    <Modal open onClose={onClose} size="lg" cambiosSinGuardar={cambiado}
      title={tipo ? t('documentos.editar_tipo', { nombre: f.nombres.es || tipo.clave }) : t('documentos.nuevo_tipo')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input label={t('documentos.clave')} required value={f.clave} disabled={!!tipo} maxLength={60} hint={t('documentos.clave_ayuda')}
            onChange={e => poner('clave', e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '_'))} />
          <Input label={t('documentos.orden')} type="number" value={f.orden} onChange={e => poner('orden', Number(e.target.value) || 0)} />
          {IDIOMAS.map(i => (
            <Input key={`n-${i}`} label={t(`documentos.nombre_${i}`)} required value={(f.nombres as Record<string, string>)[i] ?? ''} maxLength={200}
              onChange={e => poner('nombres', { ...f.nombres, [i]: e.target.value })} />
          ))}
          {IDIOMAS.map(i => (
            <Input key={`d-${i}`} label={t(`documentos.descripcion_${i}`)} value={(f.descripciones as Record<string, string>)[i] ?? ''} maxLength={500}
              onChange={e => poner('descripciones', { ...f.descripciones, [i]: e.target.value })} />
          ))}
        </div>

        <Card tamano="compacto">
          <div className="u-stack-12">
            <h3 className="doc-subtitulo">{t('documentos.politicas')}</h3>
            <div className="ui-rejilla-campos">
              <Select label={t('documentos.clasificacion_minima')} value={f.clasificacion_minima ?? ''} placeholder={t('documentos.sin_minima')}
                onChange={e => poner('clasificacion_minima', (e.target.value || null) as Clasificacion | null)}
                options={CLASIFICACIONES.map(c => ({ value: c, label: etiquetaClasificacion(t as Traductor, c) }))} />
              <Input label={t('documentos.retencion_dias')} type="number" min={1} value={f.retencion_dias ?? ''} hint={t('documentos.retencion_tipo_ayuda')}
                onChange={e => poner('retencion_dias', e.target.value === '' ? null : Math.max(1, Number(e.target.value) || 1))} />
              <Select label={t('documentos.disposicion')} value={f.disposicion} placeholder={false} hint={t(`documentos.disposicion_${f.disposicion}_ayuda`)}
                onChange={e => poner('disposicion', e.target.value as Disposicion)}
                options={DISPOSICIONES.map(d => ({ value: d, label: t(`documentos.disposicion_${d}`) }))} />
              <Input label={t('documentos.revision_meses')} type="number" min={1} value={f.revision_meses ?? ''} hint={t('documentos.revision_meses_ayuda')}
                onChange={e => poner('revision_meses', e.target.value === '' ? null : Math.max(1, Number(e.target.value) || 1))} />
              <Select label={t('documentos.flujo_aprobacion')} value={f.flujo_aprobacion_id ?? ''} placeholder={t('documentos.flujo_por_clave')}
                hint={t('documentos.flujo_aprobacion_ayuda')} onChange={e => poner('flujo_aprobacion_id', e.target.value || null)}
                options={(flujos.data ?? []).map(w => ({ value: w.id, label: w.name }))} />
            </div>
            <Switch checked={f.requiere_aprobacion} onChange={v => poner('requiere_aprobacion', v)} label={t('documentos.requiere_aprobacion')}
              ayuda={t('documentos.requiere_aprobacion_tipo_ayuda')} />
            {tipo && <Switch checked={f.activo ?? true} onChange={v => poner('activo', v)} label={t('documentos.activo')} />}
          </div>
        </Card>

        <div className="u-stack-12">
          <h3 className="doc-subtitulo">{t('documentos.campos_de_metadatos')}</h3>
          <p className="doc-ayuda">{t('documentos.campos_ayuda')}</p>
          {f.campos.map((c, i) => (
            <Card key={i} tamano="compacto">
              <div className="u-stack-8">
                <div className="doc-campo-cabecera">
                  <strong>{c.clave || t('documentos.campo_n', { n: i + 1 })}</strong>
                  <AccionesDeFila>
                    <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.quitar_campo', { clave: c.clave || i + 1 })}
                      onClick={() => poner('campos', f.campos.filter((_x, j) => j !== i))}><X /></IconButton>
                  </AccionesDeFila>
                </div>
                <div className="ui-rejilla-campos">
                  <Input label={t('documentos.clave')} required value={c.clave} maxLength={60}
                    onChange={e => ponerCampo(i, { clave: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '_') })} />
                  <Select label={t('documentos.tipo_de_campo')} value={c.tipo} placeholder={false} onChange={e => ponerCampo(i, { tipo: e.target.value as TipoDeCampo })}
                    options={TIPOS_DE_CAMPO.map(x => ({ value: x, label: t(`documentos.campo_${x}`) }))} />
                  {IDIOMAS.map(l => (
                    <Input key={l} label={t(`documentos.etiqueta_${l}`)} required value={c.etiquetas[l] ?? ''} maxLength={200}
                      onChange={e => ponerCampo(i, { etiquetas: { ...c.etiquetas, [l]: e.target.value } })} />
                  ))}
                  {c.tipo === 'lista' && (
                    <Input label={t('documentos.opciones')} hint={t('documentos.opciones_ayuda')} value={(c.opciones ?? []).join(', ')}
                      onChange={e => ponerCampo(i, { opciones: e.target.value.split(',').map(x => x.trim()).filter(Boolean) })} />
                  )}
                </div>
                <Checkbox checked={!!c.obligatorio} onChange={v => ponerCampo(i, { obligatorio: v })} label={t('documentos.obligatorio')} />
              </div>
            </Card>
          ))}
          <div>
            <Button variant="secondary" icon={<Plus />} onClick={() => poner('campos', [...f.campos, { clave: '', tipo: 'texto', obligatorio: false, etiquetas: vacio3() }])}>
              {t('documentos.anadir_campo')}
            </Button>
          </div>
        </div>
        {(!nombresCompletos || !camposCompletos) && <Aviso tono="info">{t('documentos.textos_es_en_zh')}</Aviso>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('documentos.cancelar')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!f.clave.trim() || !nombresCompletos || !camposCompletos}>
            {t('documentos.guardar')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function TipoPorCarpeta() {
  const { t, lang } = useAppLang()
  const administra = useAuth().puede('documentos.administrar')
  const toast = useToast()
  const qc = useQueryClient()
  const { data: carpetas = [], isLoading } = useCarpetas()
  const { data: tipos = [] } = useTipos()
  const rutas = useMemo(() => rutasLegibles(carpetas), [carpetas])
  const filas = useMemo(() => [...carpetas].sort((a, b) => (rutas.get(a.id) ?? '').localeCompare(rutas.get(b.id) ?? '')), [carpetas, rutas])
  const cambiar = useMutation({
    mutationFn: ({ id, tipo }: { id: string; tipo: string | null }) => documentosApi.cambiarCarpeta(id, { tipo_por_defecto_id: tipo }),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.carpetas }); toast.success(t('documentos.carpeta_guardada')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Section title={<><FolderTree size={16} aria-hidden="true" /> {t('documentos.cfg_carpetas')}</>} subtitle={t('documentos.cfg_carpetas_ayuda')}>
      <Tabla
        etiqueta={t('documentos.cfg_carpetas')}
        filas={filas}
        cargando={isLoading}
        densidad="compacta"
        vacio={{ icono: <FolderTree />, titulo: t('documentos.sin_carpetas') }}
        columnas={[
          { key: 'ruta', label: t('documentos.carpeta'), cabeceraDeFila: true, render: (_v, c) => rutas.get(c.id) ?? c.nombre },
          { key: 'tipo_por_defecto_id', label: t('documentos.tipo_por_defecto'), sortable: false, render: (_v, c) => (
            !administra && c.mi_nivel?.nivel !== 'admin' ? (tipos.find(x => x.id === c.tipo_por_defecto_id) ? nombreDeTipo(tipos.find(x => x.id === c.tipo_por_defecto_id)!, lang) : '—') : (
              <Select suelto tamano="sm" aria-label={t('documentos.tipo_por_defecto_de', { nombre: c.nombre })} value={c.tipo_por_defecto_id ?? ''} placeholder={false}
                onChange={e => cambiar.mutate({ id: c.id, tipo: e.target.value || null })}
                options={[{ value: '', label: t('documentos.el_de_la_categoria') }, ...tipos.map(x => ({ value: x.id, label: nombreDeTipo(x, lang) }))]} />
            )
          ) },
          { key: 'clasificacion_efectiva', label: t('documentos.clasificacion_efectiva'), render: (_v, c) => etiquetaClasificacion(t as Traductor, c.clasificacion_efectiva) },
          { key: 'retencion_efectiva', label: t('documentos.retencion_dias'), render: (_v, c) => (c.retencion_efectiva ? t('documentos.n_dias', { n: c.retencion_efectiva }) : '—') },
        ]}
      />
    </Section>
  )
}
