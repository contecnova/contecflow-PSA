/**
 * «Constructor de informes» (`/informes`): el ÚNICO generador de informes (30-11-2026, D4;
 * docs/MOTOR_ANALITICO.md §15.1). API: `/analitica/informes` (`informesApi`, services/api/analitica.ts).
 *
 * Antes había cuatro: el constructor de entidades (`/reports/*`, columnas sueltas de ~20 tablas), los presets
 * de `/bi/reports/v2/*`, los de `/bi/intelligence/reports/*` y el catálogo de informes de facturación. Ahora un
 * informe es una lista de BLOQUES y cada bloque es una métrica del catálogo del motor con su consulta
 * (dimensiones de la métrica, periodo relativo, grano y límite). Se ejecuta por el camino gobernado: cada
 * bloque sale con su gráfico/tabla, el origen del dato (métrica, versión y motor) y su recibo, y queda
 * auditado (canal `informe`). Un bloque que el motor no sirve trae su error con código (`err_srv.<code>`) y
 * el informe sigue con los demás.
 *
 * - Lista por categoría con su origen: de serie (sistema), personalizado por la empresa, propio o compartido.
 *   Los migrados que lo piden llevan «Revisar».
 * - Ver, ejecutar y exportar (CSV, Excel, PDF; `exportar.usar`) con `analitica.metricas` + `informes.usar`.
 * - Crear, editar, personalizar uno de serie y borrar (o volver al de serie) solo con `informes.gestionar`.
 *
 * `?informe=<clave>` abre un informe (clave de sistema, alias de un preset antiguo o id). `/report-builder`
 * redirige aquí una versión (pages/analitica/rutas.ts).
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { ArrowDown, ArrowLeft, ArrowUp, BarChart2, FileDown, FileSpreadsheet, FileText, Pencil, Play, Plus, RotateCcw, Trash2, X } from 'lucide-react'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import {
  Aviso, Buscador, Button, Card, Cargando, Checkbox, Chip, EmptyState, IconButton, Input, Modal, PieDeModal, Select,
  SelectorDeContexto, StatusBadge, Switch, Tabla, Textarea,
} from '../components/ui'
import type { StatusBadgeKind } from '../components/ui'
import FiltrosDeMetrica from '../components/analitica/FiltrosDeMetrica'
import RespuestaAnalitica from '../components/analitica/RespuestaAnalitica'
import { filasDeFiltros, filtrosDeFilas } from '../components/analitica/filtros'
import type { FilaDeFiltro } from '../components/analitica/filtros'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useAppT } from '../i18n/AppLangContext'
import { downloadBlob, extractErr } from '../utils/helpers'
import { etiquetaDeCodigo, nombreDeFichero } from '../lib/legible'
import {
  CATEGORIAS_DE_INFORME, CLAVES_ANALITICA, FORMATOS_DE_INFORME, GRAFICOS, GRANOS, MAX_BLOQUES_DE_INFORME,
  PERIODOS_DE_INFORME, analiticaApi, etiquetaDeDimension, informesApi, respuestaDeBloque,
} from '../services/api/analitica'
import type {
  BloqueDeInforme, BloqueEjecutado, CuerpoDeInforme, ErrorDeBloque, FormatoDeInforme, Informe, InformeEjecutado,
  Metrica, OrigenDeInforme, PeriodoDeInforme,
} from '../services/api/analitica'

type Traducir = ReturnType<typeof useAppT>
type ModoDelEditor = 'nuevo' | 'editar' | 'personalizar'

const TONO_ORIGEN: Record<OrigenDeInforme, StatusBadgeKind> = {
  sistema: 'neutral', empresa: 'info', propio: 'success', compartido: 'info',
}
const ICONO_FORMATO: Record<FormatoDeInforme, JSX.Element> = {
  csv: <FileDown />, xlsx: <FileSpreadsheet />, pdf: <FileText />,
}

/** Informes por categoría (en el orden del catálogo) y, dentro, por nombre. */
export function ordenarInformes(lista: Informe[]): Informe[] {
  const pos = (c: string) => {
    const i = (CATEGORIAS_DE_INFORME as readonly string[]).indexOf(c)
    return i < 0 ? CATEGORIAS_DE_INFORME.length : i
  }
  return [...lista].sort((a, b) => pos(a.categoria) - pos(b.categoria) || a.nombre.localeCompare(b.nombre))
}

/** Texto del error de un bloque: su `err_srv.<code>` o, si no hay traducción, el genérico. */
export function textoDeErrorDeBloque(t: Traducir, e: ErrorDeBloque): string {
  const clave = `err_srv.${e.code}`
  const texto = t(clave, e.params ?? {})
  return texto && texto !== clave ? texto : t('constructorinformes.bloque_error_generico')
}

/** Qué puede hacer quien mira con este informe (y si lo guarda por POST con clave o por PUT con id). */
export function accionesDeInforme(inf: Informe, gestiona: boolean) {
  return {
    personalizar: gestiona && inf.origen === 'sistema',
    editar: gestiona && (inf.origen === 'empresa' || (inf.origen === 'propio' && inf.editable)),
    borrar: gestiona && inf.origen === 'propio' && inf.editable && !!inf.id,
    restaurar: gestiona && inf.origen === 'empresa' && !!inf.id,
  }
}

const etiquetaCategoria = (t: Traducir, c: string) => t(`constructorinformes.cat_${c}`, c)

// ── Página ─────────────────────────────────────────────────────────────────

export default function ReportBuilderPage(): JSX.Element {
  const t = useAppT()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const usa = puede('analitica.metricas')
  const gestiona = puede('informes.gestionar')
  const [params, setParams] = useSearchParams()
  const abierto = params.get('informe')
  const [editor, setEditor] = useState<{ modo: ModoDelEditor; base: Informe | null } | null>(null)

  const abrir = (clave: string | null) => {
    const sig = new URLSearchParams(params)
    if (clave) sig.set('informe', clave)
    else sig.delete('informe')
    setParams(sig, { replace: true })
  }

  return (
    <PageShell>
      <PageHeader
        icon={<BarChart2 />}
        title={t('nav.report_builder')}
        subtitle={t('constructorinformes.subtitulo')}
        showListExport={false}
        actions={gestiona && usa
          ? <Button icon={<Plus />} onClick={() => setEditor({ modo: 'nuevo', base: null })}>{t('constructorinformes.nuevo')}</Button>
          : undefined}
      />
      {!usa ? (
        <Aviso tono="aviso">{t('constructorinformes.sin_metricas')}</Aviso>
      ) : abierto ? (
        <VistaDeInforme clave={abierto} gestiona={gestiona} onVolver={() => abrir(null)}
          onEditar={(modo, base) => setEditor({ modo, base })} />
      ) : (
        <ListaDeInformes onAbrir={inf => abrir(inf.clave)} />
      )}
      {editor && (
        <EditorDeInforme modo={editor.modo} base={editor.base} onClose={() => setEditor(null)}
          onGuardado={inf => {
            setEditor(null)
            void qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.informes })
            void qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.informe(inf.clave) })
            abrir(inf.clave)
          }} />
      )}
    </PageShell>
  )
}

// ── Lista ──────────────────────────────────────────────────────────────────

function ListaDeInformes({ onAbrir }: { onAbrir: (inf: Informe) => void }) {
  const t = useAppT()
  const [busqueda, setBusqueda] = useState('')
  const [categoria, setCategoria] = useState('')
  const [origen, setOrigen] = useState('')
  const { data: informes = [], isLoading, error } = useQuery({ queryKey: CLAVES_ANALITICA.informes, queryFn: informesApi.listar })
  const filas = useMemo(() => {
    const q = busqueda.trim().toLowerCase()
    return ordenarInformes(informes).filter(i => (!categoria || i.categoria === categoria) && (!origen || i.origen === origen)
      && (!q || `${i.nombre} ${i.descripcion} ${i.clave}`.toLowerCase().includes(q)))
  }, [informes, busqueda, categoria, origen])
  return (
    <div className="u-stack-12">
      <SelectorDeContexto>
        <Buscador label={t('constructorinformes.buscar')} aria-label={t('constructorinformes.buscar')} value={busqueda}
          onChange={setBusqueda} placeholder={t('constructorinformes.buscar')} />
        <Select label={t('constructorinformes.categoria')} value={categoria} onChange={e => setCategoria(e.target.value)}
          options={[{ value: '', label: t('constructorinformes.todas_las_categorias') },
            ...CATEGORIAS_DE_INFORME.map(c => ({ value: c, label: etiquetaCategoria(t, c) }))]} />
        <Select label={t('constructorinformes.origen')} value={origen} onChange={e => setOrigen(e.target.value)}
          options={[{ value: '', label: t('constructorinformes.todos_los_origenes') },
            ...(['sistema', 'empresa', 'propio', 'compartido'] as const).map(o => ({ value: o, label: t(`constructorinformes.origen_${o}`) }))]} />
      </SelectorDeContexto>
      {error && <Aviso tono="peligro">{extractErr(error)}</Aviso>}
      <Tabla<Informe> etiqueta={t('constructorinformes.tabla')} filas={filas} cargando={isLoading}
        claveDeFila={i => i.id ?? i.clave} onFila={onAbrir}
        vacio={{ icono: <BarChart2 />, titulo: t('constructorinformes.sin_informes'), descripcion: t('constructorinformes.sin_informes_desc') }}
        columnas={[
          { key: 'nombre', label: t('constructorinformes.nombre'), cabeceraDeFila: true, render: (_v, i) => (
            <span className="u-stack-6">
              <span>{i.nombre}</span>
              {i.descripcion && <span className="u-text3-xs">{i.descripcion}</span>}
            </span>) },
          { key: 'categoria', label: t('constructorinformes.categoria'), render: (_v, i) => etiquetaCategoria(t, i.categoria) },
          { key: 'origen', label: t('constructorinformes.origen'), render: (_v, i) => (
            <span className="u-wrap-6">
              <StatusBadge kind={TONO_ORIGEN[i.origen] ?? 'neutral'} caps={false}>{t(`constructorinformes.origen_${i.origen}`)}</StatusBadge>
              {i.revisar && <StatusBadge kind="warning" caps={false}>{t('constructorinformes.revisar')}</StatusBadge>}
            </span>) },
          { key: 'bloques', label: t('constructorinformes.bloques'), alinear: 'derecha', render: (_v, i) => i.bloques.length },
        ]} />
    </div>
  )
}

// ── Un informe: ver, ejecutar, exportar y gestionar ────────────────────────

function VistaDeInforme({ clave, gestiona, onVolver, onEditar }: {
  clave: string; gestiona: boolean; onVolver: () => void; onEditar: (modo: ModoDelEditor, base: Informe) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const exporta = puede('exportar.usar')
  const { data: inf, isLoading, error } = useQuery({ queryKey: CLAVES_ANALITICA.informe(clave), queryFn: () => informesApi.ver(clave) })
  const { data: metricas = [] } = useQuery({ queryKey: CLAVES_ANALITICA.metricas(), queryFn: () => analiticaApi.metricas() })
  const nombreDeMetrica = (c: string) => metricas.find(m => m.clave === c)?.etiqueta || etiquetaDeCodigo(t, 'analitica.metrica', c)
  const ejecutar = useMutation({ mutationFn: () => informesApi.ejecutar(clave), onError: e => toast.error(extractErr(e)) })
  const exportar = useMutation({
    mutationFn: (formato: FormatoDeInforme) => informesApi.exportar(clave, formato).then(blob => downloadBlob(blob, `${nombreDeFichero(inf?.nombre || clave)}.${formato}`)),
    onError: e => toast.error(extractErr(e)),
  })
  const borrar = useMutation({
    mutationFn: (id: string) => informesApi.borrar(id),
    onSuccess: () => {
      toast.success(t('constructorinformes.borrado'))
      void qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.informes })
      void qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.informe(clave) })
      if (inf?.origen === 'propio') onVolver()
    },
    onError: e => toast.error(extractErr(e)),
  })

  if (isLoading) return <Cargando texto={t('constructorinformes.cargando')} />
  if (error || !inf) {
    return (
      <div className="u-stack-12">
        <div><Button variant="ghost" icon={<ArrowLeft />} onClick={onVolver}>{t('constructorinformes.volver')}</Button></div>
        <Aviso tono="peligro">{error ? extractErr(error) : t('constructorinformes.no_encontrado')}</Aviso>
      </div>
    )
  }
  const acciones = accionesDeInforme(inf, gestiona)
  return (
    <div className="u-stack-12">
      <div className="u-row-between u-wrap-8">
        <Button variant="ghost" icon={<ArrowLeft />} onClick={onVolver}>{t('constructorinformes.volver')}</Button>
        <div className="u-wrap-8">
          {acciones.personalizar && (
            <Button variant="secondary" icon={<Pencil />} onClick={() => onEditar('personalizar', inf)}>{t('constructorinformes.personalizar')}</Button>
          )}
          {acciones.editar && (
            <Button variant="secondary" icon={<Pencil />} onClick={() => onEditar('editar', inf)}>{t('constructorinformes.editar')}</Button>
          )}
          {acciones.restaurar && (
            <Button variant="secondary" icon={<RotateCcw />} loading={borrar.isPending} onClick={() => openConfirmGlobal({
              message: t('constructorinformes.restaurar_confirm', { nombre: inf.nombre }), onConfirm: () => borrar.mutate(inf.id as string),
            })}>{t('constructorinformes.restaurar')}</Button>
          )}
          {acciones.borrar && (
            <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={() => openConfirmGlobal({
              message: t('constructorinformes.borrar_confirm', { nombre: inf.nombre }), danger: true, onConfirm: () => borrar.mutate(inf.id as string),
            })}>{t('constructorinformes.borrar')}</Button>
          )}
          {exporta && FORMATOS_DE_INFORME.map(f => (
            <Button key={f} variant="secondary" icon={ICONO_FORMATO[f]} disabled={exportar.isPending}
              loading={exportar.isPending && exportar.variables === f} onClick={() => exportar.mutate(f)}>
              {t(`constructorinformes.exportar_${f}`)}
            </Button>
          ))}
          <Button icon={<Play />} loading={ejecutar.isPending} onClick={() => ejecutar.mutate()}>{t('constructorinformes.ejecutar')}</Button>
        </div>
      </div>
      <Card>
        <div className="u-stack-8">
          <span className="u-text1-sm-600">{inf.nombre}</span>
          {inf.descripcion && <span className="u-text2-sm">{inf.descripcion}</span>}
          <div className="u-wrap-6">
            <StatusBadge kind={TONO_ORIGEN[inf.origen] ?? 'neutral'} caps={false}>{t(`constructorinformes.origen_${inf.origen}`)}</StatusBadge>
            <StatusBadge kind="neutral" caps={false}>{etiquetaCategoria(t, inf.categoria)}</StatusBadge>
            {inf.bloques.map((b, i) => <Chip key={`${b.metrica}-${i}`}>{nombreDeMetrica(b.metrica)}</Chip>)}
          </div>
        </div>
      </Card>
      {inf.revisar && <Aviso tono="aviso">{t('constructorinformes.revisar_aviso')}</Aviso>}
      {ejecutar.data ? <ResultadoDelInforme resultado={ejecutar.data} /> : (
        <EmptyState icon={<Play />} title={t('constructorinformes.sin_ejecutar')} description={t('constructorinformes.sin_ejecutar_desc')} />
      )}
    </div>
  )
}

function ResultadoDelInforme({ resultado }: { resultado: InformeEjecutado }) {
  return (
    <div className="u-stack-12">
      {resultado.bloques.map((b, i) => <BloqueDelResultado key={`${b.metrica}-${i}`} bloque={b} grafico={resultado.informe.grafico} />)}
    </div>
  )
}

function BloqueDelResultado({ bloque: b, grafico }: { bloque: BloqueEjecutado; grafico: string }) {
  const t = useAppT()
  const respuesta = useMemo(() => respuestaDeBloque(b, grafico), [b, grafico])
  return (
    <Card>
      <div className="u-stack-10">
        <div className="u-stack-6">
          <span className="u-text1-sm-600">{b.etiqueta || b.metrica}</span>
          <span className="u-text3-xs" title={t('constructorinformes.origen_del_bloque')}>
            {t('constructorinformes.metrica_y_version', { metrica: b.etiqueta || b.metrica, version: b.version || '—' })}
          </span>
        </div>
        {b.error
          ? <Aviso tono="peligro" titulo={t('constructorinformes.bloque_error')}><span>{textoDeErrorDeBloque(t, b.error)}</span></Aviso>
          : <RespuestaAnalitica respuesta={respuesta} />}
      </div>
    </Card>
  )
}

// ── Editor ─────────────────────────────────────────────────────────────────

/** El bloque mientras se edita: sus filtros, tal como se escriben. */
type BloqueEnEdicion = BloqueDeInforme & { filas: FilaDeFiltro[] }
const BLOQUE_VACIO: BloqueEnEdicion = { metrica: '', dimensiones: [], periodo: 'sin_periodo', grano: null, limite: 0, filas: [] }

/** Lo que se manda al guardar (pura: la prueban los tests). Con `personalizar`, la clave del de serie. */
export function cuerpoDeInforme(modo: ModoDelEditor, base: Informe | null, campos: Omit<CuerpoDeInforme, 'clave'>): CuerpoDeInforme {
  const bloques = campos.bloques.map(b => {
    const limpio: BloqueDeInforme = { metrica: b.metrica, dimensiones: b.dimensiones, periodo: b.periodo, limite: Math.max(0, Math.floor(Number(b.limite) || 0)) }
    if (b.grano) limpio.grano = b.grano
    if (b.filtros?.length) limpio.filtros = b.filtros
    return limpio
  })
  const usaClave = modo === 'personalizar' || (modo === 'editar' && base?.origen === 'empresa')
  return { ...campos, nombre: campos.nombre.trim(), descripcion: campos.descripcion.trim(), bloques, ...(usaClave && base ? { clave: base.clave } : {}) }
}

function EditorDeInforme({ modo, base, onClose, onGuardado }: {
  modo: ModoDelEditor; base: Informe | null; onClose: () => void; onGuardado: (inf: Informe) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const [nombre, setNombre] = useState(base?.nombre ?? '')
  const [descripcion, setDescripcion] = useState(base?.descripcion ?? '')
  const [categoria, setCategoria] = useState<string>(base?.categoria ?? 'otros')
  const [grafico, setGrafico] = useState(base?.grafico ?? 'table')
  const [publico, setPublico] = useState(base?.is_public ?? false)
  const [bloques, setBloques] = useState<BloqueEnEdicion[]>(base?.bloques.length ? base.bloques.map(b => ({ ...BLOQUE_VACIO, ...b, filas: filasDeFiltros(b.filtros) })) : [{ ...BLOQUE_VACIO }])
  const [intentado, setIntentado] = useState(false)
  const { data: metricas = [], isLoading: cargandoMetricas } = useQuery({ queryKey: CLAVES_ANALITICA.metricas(), queryFn: () => analiticaApi.metricas() })
  const disponibles = useMemo(() => metricas.filter(m => m.estado !== 'retirada'), [metricas])
  const deSerie = base?.origen === 'sistema' || base?.origen === 'empresa'
  const faltaNombre = !deSerie && !nombre.trim()
  const faltaMetrica = bloques.some(b => !b.metrica)

  const guardar = useMutation({
    mutationFn: () => {
      const cuerpo = cuerpoDeInforme(modo, base, { nombre, descripcion, categoria, grafico, is_public: publico,
        bloques: bloques.map(({ filas, ...b }) => ({ ...b, filtros: filtrosDeFilas(filas) })) })
      return modo === 'editar' && base?.origen === 'propio' && base.id ? informesApi.cambiar(base.id, cuerpo) : informesApi.crear(cuerpo)
    },
    onSuccess: inf => { toast.success(t('constructorinformes.guardado')); onGuardado(inf) },
    onError: e => toast.error(extractErr(e)),
  })
  const cambiar = (i: number, cambio: Partial<BloqueEnEdicion>) => setBloques(bs => bs.map((b, j) => (j === i ? { ...b, ...cambio } : b)))
  const mover = (i: number, d: -1 | 1) => setBloques(bs => {
    const sig = [...bs]
    ;[sig[i], sig[i + d]] = [sig[i + d], sig[i]]
    return sig
  })
  const titulo = t(`constructorinformes.editor_${modo}`)

  return (
    <Modal open size="lg" title={titulo} subtitle={base?.nombre} onClose={onClose}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Input label={t('constructorinformes.nombre')} value={nombre} onChange={e => setNombre(e.target.value)} maxLength={255}
            required={!deSerie} error={intentado && faltaNombre ? t('constructorinformes.nombre_obligatorio') : undefined} />
          <Select label={t('constructorinformes.categoria')} value={categoria} onChange={e => setCategoria(e.target.value)}
            options={CATEGORIAS_DE_INFORME.map(c => ({ value: c, label: etiquetaCategoria(t, c) }))} />
          <Select label={t('constructorinformes.grafico')} value={grafico} onChange={e => setGrafico(e.target.value)}
            options={GRAFICOS.map(g => ({ value: g, label: t(`analitica.grafico_${g}`) }))} />
          {!deSerie && (
            <Switch checked={publico} onChange={setPublico} label={t('constructorinformes.publico')} ayuda={t('constructorinformes.publico_ayuda')} />
          )}
        </div>
        <Textarea label={t('constructorinformes.descripcion')} value={descripcion} onChange={e => setDescripcion(e.target.value)} rows={2} maxLength={500} />
        <div className="u-row-between">
          <span className="u-text2-sm">{t('constructorinformes.bloques')}</span>
          <Button variant="secondary" icon={<Plus />} disabled={bloques.length >= MAX_BLOQUES_DE_INFORME}
            title={bloques.length >= MAX_BLOQUES_DE_INFORME ? t('constructorinformes.max_bloques', { n: MAX_BLOQUES_DE_INFORME }) : undefined}
            onClick={() => setBloques(bs => [...bs, { ...BLOQUE_VACIO }])}>{t('constructorinformes.anadir_bloque')}</Button>
        </div>
        {cargandoMetricas && <Cargando compacto texto={t('constructorinformes.cargando_metricas')} />}
        {bloques.map((b, i) => (
          <EditorDeBloque key={i} indice={i} total={bloques.length} bloque={b} metricas={disponibles}
            error={intentado && !b.metrica ? t('constructorinformes.metrica_obligatoria') : undefined}
            onCambiar={c => cambiar(i, c)} onMover={d => mover(i, d)} onQuitar={() => setBloques(bs => bs.filter((_x, j) => j !== i))} />
        ))}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('constructorinformes.cancelar')}</Button>
          <Button loading={guardar.isPending} disabled={!bloques.length} onClick={() => {
            setIntentado(true)
            if (faltaNombre || faltaMetrica) return
            guardar.mutate()
          }}>{t('constructorinformes.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function EditorDeBloque({ indice, total, bloque: b, metricas, error, onCambiar, onMover, onQuitar }: {
  indice: number; total: number; bloque: BloqueEnEdicion; metricas: Metrica[]; error?: string
  onCambiar: (c: Partial<BloqueEnEdicion>) => void; onMover: (d: -1 | 1) => void; onQuitar: () => void
}) {
  const t = useAppT()
  const m = metricas.find(x => x.clave === b.metrica)
  const fuera = !!b.metrica && !m && metricas.length > 0
  return (
    <Card inset tamano="compacto">
      <div className="u-stack-10">
        <div className="u-row-between">
          <span className="u-text1-sm-600">{t('constructorinformes.bloque_n', { n: indice + 1 })}</span>
          <div className="u-wrap-6">
            <IconButton ariaLabel={t('constructorinformes.subir_bloque')} disabled={indice === 0} onClick={() => onMover(-1)}><ArrowUp /></IconButton>
            <IconButton ariaLabel={t('constructorinformes.bajar_bloque')} disabled={indice === total - 1} onClick={() => onMover(1)}><ArrowDown /></IconButton>
            <IconButton ariaLabel={t('constructorinformes.quitar_bloque')} tono="peligro" disabled={total <= 1} onClick={onQuitar}><X /></IconButton>
          </div>
        </div>
        <div className="ui-rejilla-campos">
          <Select label={t('constructorinformes.metrica')} value={b.metrica} error={error}
            onChange={e => onCambiar({ metrica: e.target.value, dimensiones: [], filas: [] })}
            options={[{ value: '', label: t('constructorinformes.elige_metrica') },
              ...(fuera ? [{ value: b.metrica, label: t('constructorinformes.metrica_no_disponible', { clave: b.metrica }) }] : []),
              ...metricas.map(x => ({ value: x.clave, label: x.etiqueta || x.clave }))]} />
          <Select label={t('constructorinformes.periodo')} value={b.periodo} onChange={e => onCambiar({ periodo: e.target.value as PeriodoDeInforme })}
            options={PERIODOS_DE_INFORME.map(p => ({ value: p, label: t(`constructorinformes.periodo_${p}`) }))} />
          <Select label={t('constructorinformes.grano')} value={b.grano ?? ''} disabled={b.periodo === 'sin_periodo'}
            onChange={e => onCambiar({ grano: (e.target.value || null) as BloqueDeInforme['grano'] })}
            options={[{ value: '', label: t('constructorinformes.sin_grano') }, ...GRANOS.map(g => ({ value: g, label: t(`analitica.grano_${g}`) }))]} />
          <Input label={t('constructorinformes.limite')} type="number" min={0} step={1} value={String(b.limite)}
            hint={t('constructorinformes.limite_ayuda')} onChange={e => onCambiar({ limite: Math.max(0, Number(e.target.value) || 0) })} />
        </div>
        {m && (m.dimensiones.length > 0 ? (
          <fieldset className="ds-grupo-opciones u-stack-6">
            <legend>{t('constructorinformes.dimensiones')}</legend>
            <div className="u-wrap-10">
              {m.dimensiones.map(d => (
                <Checkbox key={d} label={etiquetaDeDimension(m, d)} checked={b.dimensiones.includes(d)}
                  onChange={v => onCambiar({ dimensiones: v ? [...b.dimensiones, d] : b.dimensiones.filter(x => x !== d) })} />
              ))}
            </div>
          </fieldset>
        ) : <span className="u-text3-xs">{t('constructorinformes.sin_dimensiones')}</span>)}
        {m && <FiltrosDeMetrica metrica={m} filas={b.filas} onCambiar={filas => onCambiar({ filas })} />}
        {!m && b.filas.length > 0 && <span className="u-text3-xs">{t('constructorinformes.filtros_conservados', { n: b.filas.length })}</span>}
      </div>
    </Card>
  )
}
