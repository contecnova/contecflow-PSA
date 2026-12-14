/**
 * Redactar o editar el borrador de una alerta del portal (PENDIENTE 76, bloque 6; docs/portal/PORTAL_SERVICIO.md §2).
 *
 * Tipo, gravedad, idioma, título, cuerpo, pasos, enlaces, vigencia, si pide medida, curso vinculado (por código) y
 * destino: todos, clientes, afectados (productos de la CMDB o despliegues activos), papeles o personas. Las opciones
 * de destino salen de `GET /portal-alertas/opciones`; su valor (clave interna) solo viaja, se pinta código · nombre.
 * Solo se edita en borrador (lo impide el servidor igualmente).
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button, CampoFecha, Checkbox, IconButton, Input, Modal, PieDeModal, Select, Textarea } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import {
  CLAVES_PS, GRAVEDADES, IDIOMAS_DEL_PORTAL, MODOS_DE_DESTINO, TIPOS_DE_ALERTA, alertasApi, formacionApi,
} from '../../services/api/portalServicio'
import type { AlertaFicha, AlertaIn, Destino, EnlaceDeAlerta, ModoDestino } from '../../services/api/portalServicio'
import { ListaDeEleccion, useAvisoDeErrorPS, useOpcionesPS } from './comun'
import { useTextoPapel } from './destino'

const ZONA = Intl.DateTimeFormat().resolvedOptions().timeZone

interface Formulario {
  tipo: string; gravedad: string; idioma: string; titulo: string; cuerpo: string; pasos: string
  enlaces: EnlaceDeAlerta[]; vigente_desde: string; vigente_hasta: string; pide_medida: boolean; curso: string
  destino: Required<Destino>
}

const DESTINO_VACIO: Required<Destino> = { modo: 'todos', clientes: [], productos: [], despliegues: false, papeles: [], personas: [] }

function inicial(a: AlertaFicha | null, idioma: string): Formulario {
  return {
    tipo: a?.tipo ?? 'novedad', gravedad: a?.gravedad ?? 'info', idioma: a?.idioma ?? idioma, titulo: a?.titulo ?? '',
    cuerpo: a?.cuerpo ?? '', pasos: a?.pasos ?? '', enlaces: a?.enlaces ?? [], vigente_desde: a?.vigente_desde ?? '',
    vigente_hasta: a?.vigente_hasta ?? '', pide_medida: a?.pide_medida ?? false, curso: a?.curso?.codigo ?? '',
    destino: { ...DESTINO_VACIO, ...(a?.destino ?? {}) },
  }
}

/** Solo lo que pide el modo elegido (el resto no viaja). */
function destinoLimpio(d: Required<Destino>): Destino {
  if (d.modo === 'clientes') return { modo: d.modo, clientes: d.clientes }
  if (d.modo === 'afectados') return { modo: d.modo, productos: d.productos, despliegues: d.despliegues }
  if (d.modo === 'rol') return { modo: d.modo, papeles: d.papeles, clientes: d.clientes }
  if (d.modo === 'personas') return { modo: d.modo, personas: d.personas }
  return { modo: 'todos' }
}

export default function EditorDeAlerta({ alerta, onClose, onGuardada }: {
  alerta: AlertaFicha | null; onClose: () => void; onGuardada: (codigo: string) => void
}) {
  const t = useAppT()
  const op = useOpcionesPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const papel = useTextoPapel()
  const conCursos = useAuth().puede('formacion.gestionar')
  const { lang } = useAppLang()
  const [f, setF] = useState<Formulario>(() => inicial(alerta, lang))
  const poner = <K extends keyof Formulario>(k: K, v: Formulario[K]) => setF(x => ({ ...x, [k]: v }))
  const ponerDestino = (cambios: Partial<Destino>) => setF(x => ({ ...x, destino: { ...x.destino, ...cambios } }))

  const { data: opciones } = useQuery({ queryKey: CLAVES_PS.opciones, queryFn: alertasApi.opciones, staleTime: 60_000 })
  const { data: cursos = [] } = useQuery({
    queryKey: [...CLAVES_PS.formacion, 'publicados'], queryFn: () => formacionApi.cursos({ estado: 'publicado' }), enabled: conCursos,
  })
  const listas = useMemo(() => ({
    clientes: (opciones?.clientes ?? []).map(c => ({ valor: c.valor, etiqueta: c.codigo ? `${c.codigo} · ${c.nombre}` : c.nombre })),
    productos: (opciones?.productos ?? []).map(p => ({ valor: p.valor, etiqueta: p.nombre })),
    personas: (opciones?.personas ?? []).map(p => ({ valor: p.valor, etiqueta: [p.nombre, p.correo].filter(Boolean).join(' · ') })),
  }), [opciones])

  const guardar = useMutation({
    mutationFn: () => {
      const datos: AlertaIn = {
        tipo: f.tipo, gravedad: f.gravedad, idioma: f.idioma, titulo: f.titulo.trim(), cuerpo: f.cuerpo || null,
        pasos: f.pasos || null, enlaces: f.enlaces.filter(e => e.texto.trim() && e.url.trim()),
        vigente_desde: f.vigente_desde || null, vigente_hasta: f.vigente_hasta || null, pide_medida: f.pide_medida,
        destino: destinoLimpio(f.destino), curso: f.curso || null,
      }
      return alerta ? alertasApi.editar(alerta.codigo, datos) : alertasApi.crear(datos)
    },
    onSuccess: a => {
      toast.success(t(alerta ? 'portalServicio.alerta_guardada' : 'portalServicio.alerta_creada', { codigo: a.codigo }))
      qc.invalidateQueries({ queryKey: CLAVES_PS.alertas })
      onGuardada(a.codigo)
    },
    onError: aviso,
  })

  const enlace = (i: number, cambios: Partial<EnlaceDeAlerta>) =>
    poner('enlaces', f.enlaces.map((e, j) => (j === i ? { ...e, ...cambios } : e)))
  const d = f.destino

  return (
    <Modal open onClose={onClose} size="lg" title={alerta ? t('portalServicio.editar_alerta', { codigo: alerta.codigo }) : t('portalServicio.nueva_alerta')}
      subtitle={t('portalServicio.editor_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Select label={t('portalServicio.tipo')} placeholder={false} value={f.tipo} options={op('tipo', TIPOS_DE_ALERTA)} onChange={e => poner('tipo', e.target.value)} />
          <Select label={t('portalServicio.gravedad')} placeholder={false} value={f.gravedad} options={op('gravedad', GRAVEDADES)} onChange={e => poner('gravedad', e.target.value)} />
          <Select label={t('portalServicio.idioma')} placeholder={false} value={f.idioma} options={op('idioma', IDIOMAS_DEL_PORTAL)} onChange={e => poner('idioma', e.target.value)} />
          <Input label={t('portalServicio.titulo')} required maxLength={300} value={f.titulo} onChange={e => poner('titulo', e.target.value)} />
          <CampoFecha label={t('portalServicio.vigente_desde')} modo="fechaHora" zona={ZONA} value={f.vigente_desde} onChange={v => poner('vigente_desde', v)} />
          <CampoFecha label={t('portalServicio.vigente_hasta')} modo="fechaHora" zona={ZONA} value={f.vigente_hasta} onChange={v => poner('vigente_hasta', v)} />
          {conCursos
            ? <Select label={t('portalServicio.curso_vinculado')} placeholder={t('portalServicio.sin_curso')} value={f.curso}
                options={cursos.map(c => ({ value: c.codigo, label: `${c.codigo} · ${c.titulo}` }))} onChange={e => poner('curso', e.target.value)} />
            : <Input label={t('portalServicio.curso_vinculado')} hint={t('portalServicio.curso_por_codigo')} maxLength={30} value={f.curso} onChange={e => poner('curso', e.target.value.trim())} />}
          <Checkbox label={t('portalServicio.pide_medida')} ayuda={t('portalServicio.pide_medida_ayuda')} checked={f.pide_medida} onChange={m => poner('pide_medida', m)} />
        </div>
        <div className="ui-rejilla-campos">
          <Textarea label={t('portalServicio.cuerpo')} rows={6} maxLength={20000} value={f.cuerpo} onChange={e => poner('cuerpo', e.target.value)} />
          <Textarea label={t('portalServicio.pasos')} hint={t('portalServicio.pasos_ayuda')} rows={4} maxLength={10000} value={f.pasos} onChange={e => poner('pasos', e.target.value)} />
        </div>

        <fieldset className="ds-grupo-opciones ps-eleccion">
          <legend className="ps-eleccion__titulo">{t('portalServicio.enlaces')}</legend>
          {f.enlaces.map((e, i) => (
            <div key={i} className="ui-rejilla-campos">
              <Input label={t('portalServicio.enlace_texto')} maxLength={200} value={e.texto} onChange={ev => enlace(i, { texto: ev.target.value })} />
              <Input label={t('portalServicio.enlace_url')} type="url" maxLength={500} value={e.url} onChange={ev => enlace(i, { url: ev.target.value })} />
              <div className="ui-rejilla-campos__accion">
                <IconButton variante="caja" tono="peligro" ariaLabel={t('portalServicio.quitar_enlace')} onClick={() => poner('enlaces', f.enlaces.filter((_, j) => j !== i))}><Trash2 /></IconButton>
              </div>
            </div>
          ))}
          <div><Button size="sm" variant="secondary" icon={<Plus />} disabled={f.enlaces.length >= 20}
            onClick={() => poner('enlaces', [...f.enlaces, { texto: '', url: '' }])}>{t('portalServicio.anadir_enlace')}</Button></div>
        </fieldset>

        <div className="ui-rejilla-campos">
          <Select label={t('portalServicio.destino')} placeholder={false} value={d.modo} options={op('modo', MODOS_DE_DESTINO)}
            onChange={e => ponerDestino({ modo: e.target.value as ModoDestino })} />
          {d.modo === 'afectados' && (
            <Checkbox label={t('portalServicio.con_despliegues')} ayuda={t('portalServicio.con_despliegues_ayuda')} checked={d.despliegues} onChange={m => ponerDestino({ despliegues: m })} />
          )}
        </div>
        {(d.modo === 'clientes' || d.modo === 'rol') && (
          <ListaDeEleccion etiqueta={d.modo === 'rol' ? t('portalServicio.clientes_opcional') : t('portalServicio.clientes')}
            opciones={listas.clientes} elegidos={d.clientes} onChange={v => ponerDestino({ clientes: v })} />
        )}
        {d.modo === 'afectados' && (
          <ListaDeEleccion etiqueta={t('portalServicio.productos')} opciones={listas.productos} elegidos={d.productos} onChange={v => ponerDestino({ productos: v })} />
        )}
        {d.modo === 'rol' && (
          <ListaDeEleccion etiqueta={t('portalServicio.papeles')} opciones={(opciones?.papeles ?? []).map(p => ({ valor: p, etiqueta: papel(p) }))}
            elegidos={d.papeles} onChange={v => ponerDestino({ papeles: v })} />
        )}
        {d.modo === 'personas' && (
          <ListaDeEleccion etiqueta={t('portalServicio.personas')} opciones={listas.personas} elegidos={d.personas} onChange={v => ponerDestino({ personas: v })} />
        )}

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={f.titulo.trim().length < 3} onClick={() => guardar.mutate()}>{t('portalServicio.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
