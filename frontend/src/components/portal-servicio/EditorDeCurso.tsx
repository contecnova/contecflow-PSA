/**
 * Nuevo contenido de formación del portal o edición (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1):
 * curso, documento, presentación, vídeo, enlace, cuestionario o ruta (varios cursos en orden). Editar un curso lo
 * devuelve a borrador hasta que otra persona lo apruebe (SoD en el servidor). El fichero se sube aparte, en la ficha.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button, CampoFecha, Checkbox, IconButton, Input, Modal, PieDeModal, Select, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { CLAVES_PS, IDIOMAS_DEL_PORTAL, NIVELES_DE_CURSO, TIPOS_DE_CONTENIDO, formacionApi } from '../../services/api/portalServicio'
import type { CursoFicha, CursoIn, Pregunta } from '../../services/api/portalServicio'
import { ListaDeEleccion, useAvisoDeErrorPS, useOpcionesPS } from './comun'

interface Formulario {
  titulo: string; tipo: string; descripcion: string; categoria: string; duracion_h: string; enlace: string
  proveedor: string; idioma: string; nivel: string; etiquetas: string; caduca_el: string; con_certificado: boolean
  validez_meses: string; ruta: string[]; preguntas: Pregunta[]
}

function inicial(c: CursoFicha | null): Formulario {
  return {
    titulo: c?.titulo ?? '', tipo: c?.tipo ?? 'curso', descripcion: c?.descripcion ?? '', categoria: c?.categoria ?? '',
    duracion_h: c?.duracion_h != null ? String(c.duracion_h) : '', enlace: c?.enlace ?? '', proveedor: '',
    idioma: c?.idioma ?? '', nivel: c?.nivel ?? '', etiquetas: (c?.etiquetas ?? []).join(', '), caduca_el: c?.caduca_el ?? '',
    con_certificado: c?.con_certificado ?? false, validez_meses: c?.validez_meses != null ? String(c.validez_meses) : '',
    ruta: c?.ruta ?? [], preguntas: c?.cuestionario?.preguntas ?? [],
  }
}

const num = (v: string) => (v.trim() === '' ? null : Number(v))

/** Editor de cuestionario: preguntas con 2-10 opciones y la correcta marcada. */
function EditorDeCuestionario({ preguntas, onChange }: { preguntas: Pregunta[]; onChange: (p: Pregunta[]) => void }) {
  const t = useAppT()
  const cambiar = (i: number, p: Partial<Pregunta>) => onChange(preguntas.map((x, j) => (j === i ? { ...x, ...p } : x)))
  return (
    <fieldset className="ds-grupo-opciones ps-eleccion">
      <legend className="ps-eleccion__titulo">{t('portalServicio.cuestionario')}</legend>
      {preguntas.map((p, i) => (
        <div key={i} className="ps-pregunta">
          <div className="ui-rejilla-campos">
            <Input label={t('portalServicio.pregunta_n', { n: i + 1 })} maxLength={500} value={p.texto} onChange={e => cambiar(i, { texto: e.target.value })} />
            <Select label={t('portalServicio.correcta')} placeholder={false} value={String(p.correcta)}
              options={p.opciones.map((o, k) => ({ value: String(k), label: o || t('portalServicio.opcion_n', { n: k + 1 }) }))}
              onChange={e => cambiar(i, { correcta: Number(e.target.value) })} />
            <div className="ui-rejilla-campos__accion">
              <IconButton variante="caja" tono="peligro" ariaLabel={t('portalServicio.quitar_pregunta')} onClick={() => onChange(preguntas.filter((_, j) => j !== i))}><Trash2 /></IconButton>
            </div>
          </div>
          <div className="ui-rejilla-campos">
            {p.opciones.map((o, k) => (
              <Input key={k} label={t('portalServicio.opcion_n', { n: k + 1 })} maxLength={300} value={o}
                onChange={e => cambiar(i, { opciones: p.opciones.map((x, m) => (m === k ? e.target.value : x)) })} />
            ))}
          </div>
          <div className="u-wrap-8">
            <Button size="sm" variant="ghost" icon={<Plus />} disabled={p.opciones.length >= 10}
              onClick={() => cambiar(i, { opciones: [...p.opciones, ''] })}>{t('portalServicio.anadir_opcion')}</Button>
            <Button size="sm" variant="ghost" disabled={p.opciones.length <= 2}
              onClick={() => cambiar(i, { opciones: p.opciones.slice(0, -1), correcta: Math.min(p.correcta, p.opciones.length - 2) })}>{t('portalServicio.quitar_opcion')}</Button>
          </div>
        </div>
      ))}
      <div><Button size="sm" variant="secondary" icon={<Plus />} disabled={preguntas.length >= 100}
        onClick={() => onChange([...preguntas, { texto: '', opciones: ['', ''], correcta: 0 }])}>{t('portalServicio.anadir_pregunta')}</Button></div>
    </fieldset>
  )
}

export default function EditorDeCurso({ curso, onClose, onGuardado }: {
  curso: CursoFicha | null; onClose: () => void; onGuardado: (codigo: string) => void
}) {
  const t = useAppT()
  const op = useOpcionesPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const [f, setF] = useState<Formulario>(() => inicial(curso))
  const poner = <K extends keyof Formulario>(k: K, v: Formulario[K]) => setF(x => ({ ...x, [k]: v }))
  const { data: cursos = [] } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'cursos', '', ''], queryFn: () => formacionApi.cursos(), enabled: f.tipo === 'ruta' })
  const opcionesRuta = useMemo(() => cursos.filter(c => c.codigo !== curso?.codigo && c.tipo !== 'ruta')
    .map(c => ({ valor: c.codigo, etiqueta: `${c.codigo} · ${c.titulo}` })), [cursos, curso])

  const guardar = useMutation({
    mutationFn: () => {
      const preguntas = f.preguntas.filter(p => p.texto.trim() && p.opciones.length >= 2 && p.opciones.every(o => o.trim()))
      const datos: CursoIn = {
        titulo: f.titulo.trim(), tipo: f.tipo, descripcion: f.descripcion || null, categoria: f.categoria || null,
        duracion_h: num(f.duracion_h), enlace: f.enlace || null, idioma: f.idioma || null, nivel: f.nivel || null,
        etiquetas: f.etiquetas.split(',').map(x => x.trim()).filter(Boolean), caduca_el: f.caduca_el || null,
        con_certificado: f.con_certificado, validez_meses: f.con_certificado ? num(f.validez_meses) : null,
        ruta: f.tipo === 'ruta' ? f.ruta : undefined,
        // Al editar, quitar todas las preguntas borra el cuestionario (null); al crear, sin preguntas no viaja.
        cuestionario: f.tipo === 'ruta' ? undefined : preguntas.length ? { preguntas } : curso ? null : undefined,
      }
      if (f.proveedor.trim()) datos.proveedor = f.proveedor.trim()
      return curso ? formacionApi.editar(curso.codigo, datos) : formacionApi.crear(datos)
    },
    onSuccess: c => {
      toast.success(t(curso ? 'portalServicio.curso_guardado' : 'portalServicio.curso_creado', { codigo: c.codigo }))
      qc.invalidateQueries({ queryKey: CLAVES_PS.formacion })
      onGuardado(c.codigo)
    },
    onError: aviso,
  })

  return (
    <Modal open onClose={onClose} size="lg" title={curso ? t('portalServicio.editar_curso', { codigo: curso.codigo }) : t('portalServicio.nuevo_contenido')}
      subtitle={curso && curso.estado !== 'borrador' ? t('portalServicio.editar_vuelve_borrador') : t('portalServicio.curso_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input label={t('portalServicio.titulo')} required maxLength={300} value={f.titulo} onChange={e => poner('titulo', e.target.value)} />
          <Select label={t('portalServicio.tipo')} placeholder={false} value={f.tipo} options={op('contenido', TIPOS_DE_CONTENIDO)} onChange={e => poner('tipo', e.target.value)} />
          <Select label={t('portalServicio.idioma')} placeholder={t('portalServicio.cualquier_idioma')} value={f.idioma} options={op('idioma', IDIOMAS_DEL_PORTAL)} onChange={e => poner('idioma', e.target.value)} />
          <Select label={t('portalServicio.nivel')} placeholder={t('portalServicio.sin_nivel')} value={f.nivel} options={op('nivel', NIVELES_DE_CURSO)} onChange={e => poner('nivel', e.target.value)} />
          <Input label={t('portalServicio.categoria')} maxLength={100} value={f.categoria} onChange={e => poner('categoria', e.target.value)} />
          <Input label={t('portalServicio.duracion_h')} type="number" min={0} max={1000} step={0.5} value={f.duracion_h} onChange={e => poner('duracion_h', e.target.value)} />
          {(f.tipo === 'enlace' || f.tipo === 'video' || f.tipo === 'curso') && (
            <Input label={t('portalServicio.enlace')} type="url" maxLength={500} value={f.enlace} onChange={e => poner('enlace', e.target.value)} />
          )}
          <Input label={t('portalServicio.proveedor')} maxLength={200} value={f.proveedor} onChange={e => poner('proveedor', e.target.value)} />
          <Input label={t('portalServicio.etiquetas')} hint={t('portalServicio.etiquetas_ayuda')} maxLength={600} value={f.etiquetas} onChange={e => poner('etiquetas', e.target.value)} />
          <CampoFecha label={t('portalServicio.caduca_el')} value={f.caduca_el} onChange={v => poner('caduca_el', v)} />
          <Checkbox label={t('portalServicio.con_certificado')} checked={f.con_certificado} onChange={m => poner('con_certificado', m)} />
          {f.con_certificado && (
            <Input label={t('portalServicio.validez_meses')} type="number" min={1} max={240} value={f.validez_meses} onChange={e => poner('validez_meses', e.target.value)} />
          )}
        </div>
        <div className="ui-rejilla-campos">
          <Textarea label={t('portalServicio.descripcion')} rows={4} maxLength={10000} value={f.descripcion} onChange={e => poner('descripcion', e.target.value)} />
        </div>
        {f.tipo === 'ruta'
          ? <ListaDeEleccion etiqueta={t('portalServicio.cursos_de_la_ruta')} opciones={opcionesRuta} elegidos={f.ruta} onChange={v => poner('ruta', v)} />
          : <EditorDeCuestionario preguntas={f.preguntas} onChange={p => poner('preguntas', p)} />}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={f.titulo.trim().length < 2} onClick={() => guardar.mutate()}>{t('portalServicio.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
