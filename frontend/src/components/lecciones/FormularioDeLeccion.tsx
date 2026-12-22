/**
 * Alta o edición de una lección aprendida (revisión 2026-11).
 *
 * Con origen (proyecto, ticket, problema…) se piden al servidor los HECHOS
 * medidos y una propuesta (de la IA si está activada); aquí se enseñan los
 * hechos al lado y la persona corrige la propuesta antes de guardarla.
 */
import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { leccionesApi } from '../../services/api'
import type { Hecho, Leccion } from '../../services/api'
import { Button, Modal, Spinner, Select, TablaSimple, Input, Textarea, PieDeModal } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { STALE_5_MIN_MS } from '../../constants/timings'
import './FormularioDeLeccion.css'

type Form = { titulo: string; tipo: string; categoria: string; severidad: string; que_paso: string; causa: string
  impacto: string; recomendacion: string; etiquetas: string }
const VACIO: Form = { titulo: '', tipo: 'evitar', categoria: '', severidad: 'media', que_paso: '', causa: '', impacto: '', recomendacion: '', etiquetas: '' }


export function valorDeHecho(v: Hecho['valor']): string {
  if (Array.isArray(v)) return v.join(' · ')
  if (typeof v === 'boolean') return v ? '✓' : '—'
  return String(v)
}

export function TablaDeHechos({ hechos }: { hechos: Hecho[] }) {
  const t = useAppT()
  if (!hechos.length) return <div className="u-text3-sm">{t('lec.sin_hechos')}</div>
  return (
    <TablaSimple claseTabla="u-table-sm">
      <tbody>{hechos.map(h => (
        <tr key={h.etiqueta} className="fodele-envoltorio">
          <td className="fodele-celda-etiqueta-hecho">{h.etiqueta}</td>
          <td className="fodele-celda-valor-hecho">{valorDeHecho(h.valor)}</td>
        </tr>))}
      </tbody>
    </TablaSimple>
  )
}

export default function FormularioDeLeccion({ origen, leccion, onClose, onGuardada }: {
  origen?: { tipo: string; id: string } | null; leccion?: Leccion | null; onClose: () => void; onGuardada: (l: Leccion) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const [form, setForm] = useState<Form>(VACIO)
  const [guardando, setGuardando] = useState(false)
  const cfg = useQuery({ queryKey: ['lecciones', 'config'], queryFn: leccionesApi.config, staleTime: STALE_5_MIN_MS })
  const borrador = useQuery({
    queryKey: ['lecciones', 'borrador', origen?.tipo, origen?.id], queryFn: () => leccionesApi.borrador(origen!.tipo, origen!.id),
    enabled: !!origen && !leccion, retry: false, staleTime: Infinity,
  })

  useEffect(() => {
    const p = leccion ?? borrador.data?.propuesta
    if (!p) return
    setForm({ titulo: p.titulo ?? '', tipo: p.tipo ?? 'evitar', categoria: p.categoria ?? '', severidad: p.severidad ?? 'media',
      que_paso: p.que_paso ?? '', causa: p.causa ?? '', impacto: p.impacto ?? '', recomendacion: p.recomendacion ?? '', etiquetas: p.etiquetas ?? '' })
  }, [leccion, borrador.data])
  useEffect(() => {
    if (!form.categoria && cfg.data?.categorias?.length) setForm(f => ({ ...f, categoria: cfg.data!.categorias[0] }))
  }, [cfg.data, form.categoria])

  const guardar = async (enviar: boolean) => {
    setGuardando(true)
    try {
      const cuerpo = { ...form, enviar_a_revision: enviar }
      const l = leccion
        ? await leccionesApi.editar(leccion.id, cuerpo)
        : await leccionesApi.crear({ ...cuerpo, origen_tipo: origen?.tipo ?? 'manual', origen_id: origen?.id })
      toast.success(t(leccion ? 'lec.guardada' : 'lec.creada', { codigo: l.codigo }))
      onGuardada(l)
    } catch (e) {
      toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
    } finally {
      setGuardando(false)
    }
  }
  const set = (k: keyof Form) => (e: { target: { value: string } }) => setForm(f => ({ ...f, [k]: e.target.value }))
  const hechos = leccion?.hechos ?? borrador.data?.hechos ?? []
  const listo = form.titulo.trim() && form.que_paso.trim() && form.recomendacion.trim() && form.categoria

  return (
    <Modal open onClose={onClose} size="lg" title={leccion ? `${leccion.codigo} — ${t('lec.editar')}` : t('lec.nueva')}
      subtitle={origen ? (borrador.data?.origen_ref ?? '…') : leccion?.origen_ref ?? undefined}>
      {origen && borrador.isLoading ? <Spinner /> : borrador.isError ? (
        <div role="alert" className="fodele-mensaje-error">{extractErr(borrador.error, GENERIC_ERROR_FALLBACK)}</div>
      ) : (
        <div className={`fodele-rejilla-formulario ${hechos.length ? 'formulario-de-leccion-rejilla-con-panel' : 'formulario-de-leccion-rejilla-simple'}`}>
          <div className="u-stack-12">
            {borrador.data && (
              <div className={`fodele-fila-ia ${borrador.data.ia ? 'formulario-de-leccion-propuesta-ia-activa' : 'formulario-de-leccion-propuesta-ia-inactiva'}`}>
                <Sparkles size={14} />{borrador.data.ia ? t('lec.propuesta_ia') : (borrador.data.aviso || t('lec.propuesta_hechos'))}
              </div>
            )}
            <Input label={t('lec.titulo')} aria-label={t('lec.titulo')} value={form.titulo} onChange={set('titulo')} maxLength={300} />
            <div className="ui-rejilla-campos">
              <Select label={t('lec.tipo')} aria-label={t('lec.tipo')} value={form.tipo} onChange={set('tipo')} placeholder={false}>
                  <option value="evitar">{t('lec.tipo_evitar')}</option><option value="repetir">{t('lec.tipo_repetir')}</option>
                </Select>
              <Select label={t('lec.categoria')} aria-label={t('lec.categoria')} value={form.categoria} onChange={set('categoria')} placeholder={false}>
                  {(cfg.data?.categorias ?? []).map(c => <option key={c} value={c}>{t(`lec.cat_${c}`, c)}</option>)}
                </Select>
              <Select label={t('lec.severidad')} aria-label={t('lec.severidad')} value={form.severidad} onChange={set('severidad')} placeholder={false}>
                  {['baja', 'media', 'alta'].map(s => <option key={s} value={s}>{t(`lec.sev_${s}`)}</option>)}
                </Select>
            </div>
            <Textarea label={t('lec.que_paso')} rows={4} aria-label={t('lec.que_paso')} value={form.que_paso} onChange={set('que_paso')} />
            <Textarea label={t('lec.causa')} rows={2} aria-label={t('lec.causa')} value={form.causa} onChange={set('causa')} />
            <Textarea label={t('lec.impacto')} rows={2} aria-label={t('lec.impacto')} value={form.impacto} onChange={set('impacto')} />
            <Textarea label={t('lec.recomendacion')} rows={3} aria-label={t('lec.recomendacion')} value={form.recomendacion} onChange={set('recomendacion')} placeholder={t('lec.recomendacion_ayuda')} />
            <Input label={t('lec.etiquetas')} aria-label={t('lec.etiquetas')} value={form.etiquetas} onChange={set('etiquetas')} placeholder="erp, migracion" />
            <PieDeModal>
              <Button variant="secondary" onClick={onClose}>{t('lec.cancelar')}</Button>
              <Button variant="secondary" disabled={!listo} loading={guardando} onClick={() => guardar(false)}>{t('lec.guardar_borrador')}</Button>
              {(!leccion || leccion.estado === 'borrador') && <Button disabled={!listo} loading={guardando} onClick={() => guardar(true)}>{t('lec.enviar_revision')}</Button>}
            </PieDeModal>
          </div>
          {hechos.length > 0 && (
            <aside aria-label={t('lec.hechos')} className="fodele-panel-hechos">
              <div className="fodele-titulo-hechos">{t('lec.hechos')}</div>
              <TablaDeHechos hechos={hechos} />
            </aside>
          )}
        </div>
      )}
    </Modal>
  )
}
