/**
 * Ficha de una lección aprendida (revisión 2026-11): qué pasó, por qué, qué
 * hacer, los hechos medidos del origen, su estado (revisión y validación), sus
 * acciones de mejora y lo que ha dicho quien la recibió como recomendación.
 *
 * 17-12-2026 (PENDIENTE 88): se vota desde aquí, cada acción se abre y se corrige, y proyecto, cliente y personas
 * van con su nombre y enlace.
 */
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { leccionesApi } from '../../services/api'
import type { AccionDeMejora as Accion, Leccion, ValorDeUso } from '../../services/api'
import { Button, Modal, Spinner, UserSelect, Select, Input, EmptyState, Pulsable } from '../ui'
import { DatosDeFicha } from '../ui/FichaLateral'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import FormularioDeLeccion, { TablaDeHechos } from './FormularioDeLeccion'
import AccionDeLeccion from './AccionDeLeccion'
import VotosDeLeccion from './VotosDeLeccion'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import DateInput from '../ui/DateInput'
import './FichaDeLeccion.css'


export function ColorDeEstado(estado: string): string {
  return estado === 'validada' ? 'var(--success)' : estado === 'en_revision' ? 'var(--warning)' : estado === 'archivada' ? 'var(--text-3)' : 'var(--info)'
}

export default function FichaDeLeccion({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [editando, setEditando] = useState(false)
  const [accionAbierta, setAccionAbierta] = useState<Accion | null>(null)
  const [accion, setAccion] = useState({ descripcion: '', responsable_id: '', fecha_limite: '' })
  const { data: l, isLoading, isError, error } = useQuery({ queryKey: ['lecciones', 'ficha', id], queryFn: () => leccionesApi.detalle(id) })
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['lecciones'] }) }
  const fallo = (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
  const estado = useMutation({ mutationFn: (e: string) => leccionesApi.estado(id, e), onSuccess: refrescar, onError: fallo })
  const girando = (e: string) => estado.isPending && estado.variables === e
  const nuevaAccion = useMutation({
    mutationFn: () => leccionesApi.crearAccion(id, { descripcion: accion.descripcion, responsable_id: accion.responsable_id || null, fecha_limite: accion.fecha_limite || null }),
    onSuccess: () => { setAccion({ descripcion: '', responsable_id: '', fecha_limite: '' }); refrescar() }, onError: fallo,
  })
  const votar = useMutation({
    mutationFn: (valor: ValorDeUso) => leccionesApi.valorar(id, { contexto_tipo: 'leccion', valor }),
    onSuccess: () => { refrescar(); toast.success(t('lec.gracias')) }, onError: fallo,
  })
  const avanzar = useMutation({ mutationFn: ({ aid, e }: { aid: string; e: string }) => leccionesApi.editarAccion(aid, { estado: e }), onSuccess: refrescar, onError: fallo })

  if (editando && l) return <FormularioDeLeccion leccion={l} onClose={() => setEditando(false)} onGuardada={() => { setEditando(false); refrescar() }} />
  // Las acciones van en el pie, siempre a la vista: antes quedaban al final del texto, fuera de pantalla.
  const pie = l && (
    <>
      {l.puedo_editar && <Button variant="secondary" onClick={() => setEditando(true)}>{t('lec.editar')}</Button>}
      {l.estado === 'borrador' && l.puedo_editar && <Button variant="secondary" loading={girando('en_revision')} onClick={() => estado.mutate('en_revision')}>{t('lec.enviar_revision')}</Button>}
      {l.puedo_validar && l.estado !== 'validada' && l.estado !== 'archivada' && <Button loading={girando('validada')} onClick={() => estado.mutate('validada')}>{t('lec.validar')}</Button>}
      {l.puedo_validar && l.estado !== 'archivada' && <Button variant="ghost" loading={girando('archivada')} onClick={() => estado.mutate('archivada')}>{t('lec.archivar')}</Button>}
      {l.puedo_validar && l.estado === 'archivada' && <Button variant="secondary" loading={girando('validada')} onClick={() => estado.mutate('validada')}>{t('lec.reactivar')}</Button>}
    </>
  )
  return (
    <Modal open onClose={onClose} size="xl" title={l ? `${l.codigo} — ${l.titulo}` : '…'} subtitle={l?.origen_ref ?? undefined} footer={pie || undefined}>
      {isLoading ? <Spinner /> : isError ? <div role="alert" className="u-danger">{extractErr(error, GENERIC_ERROR_FALLBACK)}</div> : l && (
        <div className="fidele-grid-1">
          <div className="u-stack-16">
            <div className="u-wrap-center-8">
              <span className="fidele-box-1 ficha-de-leccion-valor-coloreado" style={{ '--ficha-de-leccion-color': ColorDeEstado(l.estado) } as CSSProperties}>{t(`lec.estado_${l.estado}`)}</span>
              <span className="u-text2-xs">{t(`lec.tipo_${l.tipo}`)} · {t(`lec.cat_${l.categoria}`, l.categoria)} · {t(`lec.sev_${l.severidad}`)}</span>
              {l.etiquetas && <span className="u-text3-xs">#{l.etiquetas.split(',').map(e => e.trim()).join(' #')}</span>}
            </div>
            <section><h4 className="fidele-titulo">{t('lec.recomendacion')}</h4><p className="fidele-texto2">{l.recomendacion}</p></section>
            <section><h4 className="fidele-titulo">{t('lec.que_paso')}</h4><p className="fidele-texto">{l.que_paso}</p></section>
            {l.causa && <section><h4 className="fidele-titulo">{t('lec.causa')}</h4><p className="fidele-texto">{l.causa}</p></section>}
            {l.impacto && <section><h4 className="fidele-titulo">{t('lec.impacto')}</h4><p className="fidele-texto">{l.impacto}</p></section>}

            <section>
              <h4 className="fidele-titulo">{t('lec.acciones')}</h4>
              {(l.acciones ?? []).length === 0 && <EmptyState compacto title={t('lec.sin_acciones')} />}
              {(l.acciones ?? []).map(a => (
                <div key={a.id} className="fidele-row-1">
                  <Pulsable onClick={() => setAccionAbierta(a)} className={`fidele-box-2 ${a.estado === 'hecha' ? 'ficha-de-leccion-sin-responsable' : 'ficha-de-leccion-con-responsable'}`}>{a.descripcion}</Pulsable>
                  <span className="u-text2-xs"><EnlaceAFicha tipo="persona" id={a.responsable_id} nombre={a.responsable_nombre ?? t('lec.sin_responsable')} /></span>
                  {a.fecha_limite && <span className={`fidele-txt-2 ${a.vencida ? 'ficha-de-leccion-estado-vencido' : 'ficha-de-leccion-estado-normal'}`}>{fmtDate(a.fecha_limite)}</span>}
                  <Select suelto aria-label={t('lec.estado_accion')} value={a.estado} disabled={!a.puedo_editar} onChange={e => avanzar.mutate({ aid: a.id, e: e.target.value })} className="fidele-campo" placeholder={false}>
                    {['abierta', 'en_curso', 'hecha', 'descartada'].map(s => <option key={s} value={s}>{t(`lec.accion_${s}`)}</option>)}
                  </Select>
                </div>
              ))}
              {l.puedo_editar && (
                <form onSubmit={e => { e.preventDefault(); if (accion.descripcion.trim().length >= 3) nuevaAccion.mutate() }}
                  className="fidele-grid-2">
                  <Input aria-label={t('lec.nueva_accion')} placeholder={t('lec.nueva_accion')} value={accion.descripcion} onChange={e => setAccion(v => ({ ...v, descripcion: e.target.value }))} inputClassName="fidele-campo" />
                  <UserSelect value={accion.responsable_id} onChange={(uid: string) => setAccion(v => ({ ...v, responsable_id: uid }))} placeholder={t('lec.responsable')} />
                  <DateInput aria-label={t('lec.fecha_limite')} value={accion.fecha_limite} onChange={e => setAccion(v => ({ ...v, fecha_limite: e.target.value }))} className="ficha-de-leccion-campo-fecha" />
                  <Button size="sm" type="submit" loading={nuevaAccion.isPending}>{t('lec.anadir')}</Button>
                </form>
              )}
            </section>
          </div>

          <aside className="fidele-stack-1">
            <section>
              <h4 className="fidele-titulo">{t('lec.te_ha_servido')}</h4>
              <div className="u-wrap-center-8">
                <VotosDeLeccion mio={l.mi_valoracion} usos={l.usos} votando={votar.isPending ? votar.variables : null} onVotar={v => votar.mutate(v)} />
              </div>
              <p className="u-text3-xs">{t(l.mi_valoracion ? 'lec.voto_cambiable' : 'lec.voto_para_que')}</p>
            </section>
            <DatosDeFicha datos={[
              { clave: 'proyecto', etiqueta: t('lec.origen_project'), valor: l.proyecto_id && <EnlaceAFicha tipo="proyecto" id={l.proyecto_id} codigo={l.proyecto_codigo} nombre={l.proyecto_nombre} /> },
              { clave: 'cliente', etiqueta: t('lec.cliente'), valor: l.cliente_id && <EnlaceAFicha tipo="cliente" id={l.cliente_id} nombre={l.cliente_nombre} /> },
              { clave: 'autor', etiqueta: t('lec.autor'), valor: l.autor_id && <EnlaceAFicha tipo="persona" id={l.autor_id} nombre={l.autor_nombre} /> },
              { clave: 'validada', etiqueta: t('lec.validada_por'), valor: l.validada_por && <EnlaceAFicha tipo="persona" id={l.validada_por} nombre={l.validada_por_nombre} /> },
            ].filter(d => d.valor)} />
            <section><h4 className="fidele-titulo">{t('lec.hechos')}</h4><TablaDeHechos hechos={l.hechos ?? []} /></section>
            {l.validada_en && <div className="u-text3-xs">{t('lec.validada_el', { fecha: fmtDate(l.validada_en) })}</div>}
          </aside>
        </div>
      )}
      {accionAbierta && <AccionDeLeccion accion={accionAbierta} onClose={() => setAccionAbierta(null)} onGuardada={() => { setAccionAbierta(null); refrescar() }} />}
    </Modal>
  )
}

export type { Leccion }
