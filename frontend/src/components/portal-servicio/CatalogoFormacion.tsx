/**
 * Pestaña «Catálogo» de `/formacion-portal` (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1): contenidos
 * de formación para los clientes con su circuito borrador → aprobado → publicado → retirado. Quien lo creó no lo
 * aprueba (SoD en el servidor). La ficha (`?curso=<código o id>`) sube el fichero, aprueba, publica, saca una versión
 * nueva o lo retira.
 */
import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, BookOpen, Check, CopyPlus, Pencil, Plus, Upload } from 'lucide-react'
import { Aviso, BarraDeFiltros, Button, Cargando, Modal, Section, Select, Tabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_PS, ESTADOS_DE_CURSO, TIPOS_DE_CONTENIDO, formacionApi } from '../../services/api/portalServicio'
import type { CursoFicha, CursoFila } from '../../services/api/portalServicio'
import { EstadoPS, useAvisoDeErrorPS, useEtiquetaPS, useOpcionesPS } from './comun'
import EditorDeCurso from './EditorDeCurso'

function FichaDeCurso({ codigo, onClose }: { codigo: string; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const fichero = useRef<HTMLInputElement>(null)
  const [editar, setEditar] = useState(false)
  const { data: c, isLoading, error } = useQuery({ queryKey: CLAVES_PS.curso(codigo), queryFn: () => formacionApi.ver(codigo) })
  const accion = useMutation({
    mutationFn: ({ hacer }: { hacer: () => Promise<CursoFicha>; ok: string }) => hacer(),
    onSuccess: (d, { ok }) => {
      qc.setQueryData(CLAVES_PS.curso(d.codigo), d)
      qc.invalidateQueries({ queryKey: CLAVES_PS.formacion })
      toast.success(ok)
    },
    onError: aviso,
  })
  if (isLoading || !c) {
    return <Modal open onClose={onClose} size="lg" title={codigo}>{error ? <Aviso tono="peligro">{t('portalServicio.error')}</Aviso> : <Cargando />}</Modal>
  }
  const hacer = (h: () => Promise<CursoFicha>, ok: string) => accion.mutate({ hacer: h, ok })
  const retirar = async () => {
    if (!await confirmar({ title: t('portalServicio.retirar_curso_titulo', { codigo: c.codigo }), message: t('portalServicio.retirar_curso_d'),
      confirmLabel: t('portalServicio.retirar') })) return
    hacer(() => formacionApi.retirar(c.codigo), t('portalServicio.curso_retirado'))
  }
  return (
    <Modal open onClose={onClose} size="lg" title={`${c.codigo} · ${c.titulo}`} subtitle={`${e('contenido', c.tipo)} · ${t('portalServicio.version_n', { n: c.version })}`}>
      <div className="u-stack-16">
        <div className="u-wrap-center-8"><EstadoPS catalogo="est_curso" valor={c.estado} /></div>
        <div className="u-wrap-8">
          {c.estado !== 'retirado' && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setEditar(true)}>{t('portalServicio.editar')}</Button>}
          {c.estado !== 'retirado' && <>
            <Button size="sm" variant="secondary" icon={<Upload />} loading={accion.isPending} onClick={() => fichero.current?.click()}>{t('portalServicio.subir_fichero')}</Button>
            <input ref={fichero} type="file" hidden aria-label={t('portalServicio.subir_fichero')}
              onChange={ev => { const f = ev.target.files?.[0]; if (f) hacer(() => formacionApi.subir(c.codigo, f), t('portalServicio.fichero_subido')); ev.target.value = '' }} />
          </>}
          {c.estado === 'borrador' && c.puede_aprobar && <Button size="sm" icon={<Check />} loading={accion.isPending}
            onClick={() => hacer(() => formacionApi.aprobar(c.codigo), t('portalServicio.curso_aprobado'))}>{t('portalServicio.aprobar')}</Button>}
          {c.estado === 'aprobado' && <Button size="sm" icon={<Upload />} loading={accion.isPending}
            onClick={() => hacer(() => formacionApi.publicar(c.codigo), t('portalServicio.curso_publicado'))}>{t('portalServicio.publicar')}</Button>}
          {c.estado === 'publicado' && <Button size="sm" variant="secondary" icon={<CopyPlus />} loading={accion.isPending}
            onClick={() => hacer(() => formacionApi.nuevaVersion(c.codigo), t('portalServicio.version_creada'))}>{t('portalServicio.nueva_version')}</Button>}
          {c.estado !== 'retirado' && <Button size="sm" variant="ghost" icon={<Ban />} onClick={() => { void retirar() }}>{t('portalServicio.retirar')}</Button>}
        </div>
        {c.estado === 'borrador' && !c.puede_aprobar && <Aviso tono="info">{t('portalServicio.sod_curso')}</Aviso>}
        <Section title={t('portalServicio.datos')}>
          <dl className="ps-datos">
            <dt>{t('portalServicio.idioma')}</dt><dd>{e('idioma', c.idioma)}</dd>
            <dt>{t('portalServicio.nivel')}</dt><dd>{e('nivel', c.nivel)}</dd>
            <dt>{t('portalServicio.categoria')}</dt><dd>{c.categoria ?? '—'}</dd>
            <dt>{t('portalServicio.duracion_h')}</dt><dd>{c.duracion_h ?? '—'}</dd>
            <dt>{t('portalServicio.etiquetas')}</dt><dd>{c.etiquetas.length ? c.etiquetas.join(', ') : '—'}</dd>
            <dt>{t('portalServicio.caduca_el')}</dt><dd>{c.caduca_el ? fmtDate(c.caduca_el) : '—'}</dd>
            <dt>{t('portalServicio.con_certificado')}</dt>
            <dd>{c.con_certificado ? (c.validez_meses ? t('portalServicio.validez_n', { n: c.validez_meses }) : t('common.yes')) : t('common.no')}</dd>
            <dt>{t('portalServicio.fichero')}</dt>
            <dd>{c.fichero ? (c.url_contenido ? <a href={c.url_contenido} target="_blank" rel="noreferrer noopener">{c.fichero}</a> : c.fichero) : '—'}</dd>
            {c.enlace && <><dt>{t('portalServicio.enlace')}</dt><dd><a href={c.enlace} target="_blank" rel="noreferrer noopener">{c.enlace}</a></dd></>}
            {c.ruta.length > 0 && <><dt>{t('portalServicio.cursos_de_la_ruta')}</dt><dd>{c.ruta.join(' → ')}</dd></>}
            <dt>{t('portalServicio.cuestionario')}</dt><dd>{c.con_cuestionario ? t('portalServicio.n_preguntas', { n: c.preguntas }) : '—'}</dd>
            <dt>{t('portalServicio.asignados')}</dt><dd>{`${c.completados}/${c.asignados}`}</dd>
          </dl>
        </Section>
        {c.descripcion && <Section title={t('portalServicio.descripcion')}><p className="ps-texto">{c.descripcion}</p></Section>}
      </div>
      {editar && <EditorDeCurso curso={c} onClose={() => setEditar(false)}
        onGuardado={() => { setEditar(false); qc.invalidateQueries({ queryKey: CLAVES_PS.curso(c.codigo) }) }} />}
    </Modal>
  )
}

export default function CatalogoFormacion({ abierto, onAbrir }: { abierto: string | null; onAbrir: (codigo: string | null) => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const op = useOpcionesPS()
  const [estado, setEstado] = useState('')
  const [tipo, setTipo] = useState('')
  const [nuevo, setNuevo] = useState(false)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'cursos', estado, tipo], queryFn: () => formacionApi.cursos({ estado, tipo }) })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('portalServicio.nuevo_contenido')}</Button>}>
        <Select suelto aria-label={t('portalServicio.estado')} placeholder={t('portalServicio.todos_los_estados')} value={estado}
          options={op('est_curso', ESTADOS_DE_CURSO)} onChange={ev => setEstado(ev.target.value)} />
        <Select suelto aria-label={t('portalServicio.tipo')} placeholder={t('portalServicio.todos_los_tipos')} value={tipo}
          options={op('contenido', TIPOS_DE_CONTENIDO)} onChange={ev => setTipo(ev.target.value)} />
      </BarraDeFiltros>
      <Tabla<CursoFila> etiqueta={t('portalServicio.pestana_catalogo')} filas={data} cargando={isLoading} claveDeFila={c => c.codigo} ordenable
        onFila={c => onAbrir(c.codigo)} vacio={{ icono: <BookOpen size={28} />, titulo: t('portalServicio.sin_cursos') }}
        columnas={[
          { key: 'codigo', label: t('portalServicio.codigo'), cabeceraDeFila: true },
          { key: 'titulo', label: t('portalServicio.titulo') },
          { key: 'tipo', label: t('portalServicio.tipo'), render: (_, c) => e('contenido', c.tipo), valorOrden: c => e('contenido', c.tipo) },
          { key: 'version', label: t('portalServicio.version'), alinear: 'derecha' },
          { key: 'estado', label: t('portalServicio.estado'), render: (_, c) => <EstadoPS catalogo="est_curso" valor={c.estado} /> },
          { key: 'asignados', label: t('portalServicio.asignados'), alinear: 'derecha', render: (_, c) => `${c.completados}/${c.asignados}` },
          { key: 'publicado', label: t('portalServicio.publicado_el'), render: (_, c) => (c.publicado ? fmtDate(c.publicado) : '—') },
        ]} />
      {nuevo && <EditorDeCurso curso={null} onClose={() => setNuevo(false)} onGuardado={codigo => { setNuevo(false); onAbrir(codigo) }} />}
      {abierto && <FichaDeCurso codigo={abierto} onClose={() => onAbrir(null)} />}
    </div>
  )
}
