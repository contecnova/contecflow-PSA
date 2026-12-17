/** Marcadores del panel ejecutivo: guardar, abrir, editar y compartir (PENDIENTE 88). Solo los borra quien los creó (regla del servidor). */
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bookmark, Eye, Pencil, X } from 'lucide-react'
import { Button, EmptyState, IconButton, Input, Modal, PieDeModal, Switch, Textarea } from '../../ui'
import { useAuth } from '../../../context/AuthContext'
import { useConfirm } from '../../../context/ConfirmContext'
import { useToast } from '../../../context/ToastContext'
import { useAppT } from '../../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../../i18n/etiquetaCodigo'
import { biBookmarksApi } from '../../../services/api'
import type { MarcadorBi } from '../../../services/api/tipos-grc'
import { STALE_SHORT_MS } from '../../../constants/timings'
import { extractErr } from '../../../utils/helpers'
import { BLOQUES_DEL_PANEL, bloqueDe, rutaDelPanel } from './bloques'

const CLAVE = ['data-gov-bookmarks']

export default function Marcadores({ panel, dias, bloque }: { panel: string; dias: number; bloque: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { puede, user } = useAuth()
  const { confirmar } = useConfirm()
  const [nombre, setNombre] = useState('')
  const [editando, setEditando] = useState<MarcadorBi | null>(null)
  const { data } = useQuery({ queryKey: CLAVE, queryFn: () => biBookmarksApi.list().then(r => r.data), staleTime: STALE_SHORT_MS })
  const marcadores = data?.items ?? []
  const refrescar = () => { void qc.invalidateQueries({ queryKey: CLAVE }) }
  const onError = (e: unknown) => toast.error(extractErr(e, t('datagovernance.error_guardar')))
  const crear = useMutation({
    mutationFn: () => biBookmarksApi.create({ name: nombre.trim(), period_days: dias, active_tab: panel, shared: false, filters: { widget_id: bloque } }),
    onSuccess: () => { setNombre(''); refrescar() }, onError,
  })
  const borrar = useMutation({ mutationFn: (id: string) => biBookmarksApi.delete(id), onSuccess: refrescar, onError })
  const pedirBorrar = async (m: MarcadorBi) => {
    // 23-11-2026 (04 M4): borrar un marcador guardado pide confirmación.
    const si = await confirmar({ title: t('datagovernance.confirmar_borrar_marcador_titulo'), message: t('datagovernance.confirmar_borrar_marcador', { name: m.name }), danger: true, confirmLabel: t('datagovernance.eliminar') })
    if (si) borrar.mutate(m.id)
  }

  return (
    <div className="ds-card ds-card--plano dg-card">
      <div className="dg-card__head dg-card__head--gap8">
        <h3 className="dg-card__title">{t('datagovernance.bookmarks_de_dashboard')}</h3>
        {puede('bi.usar') && (
          <div className="u-row-center-8">
            <Input aria-label={t('datagovernance.nombre_del_bookmark')} value={nombre} onChange={e => setNombre(e.target.value)} maxLength={200}
              placeholder={t('datagovernance.nombre_del_bookmark')} inputClassName="dg-input dg-input--bookmark" />
            <Button size="sm" icon={<Bookmark />} disabled={!nombre.trim()} loading={crear.isPending} onClick={() => crear.mutate()}>{t('datagovernance.guardar_vista_actual')}</Button>
          </div>
        )}
      </div>
      <div className="dg-card__body dg-card__body--block">
        {!marcadores.length ? <EmptyState icon={<Bookmark />} title={t('datagovernance.sin_bookmarks_guardados')} /> : (
          <div className="dg-bm-grid">
            {marcadores.map(m => {
              const b = bloqueDe(m.filters)
              return (
                <div key={m.id} className="ds-card dg-card ds-card--compacto dg-bm">
                  <div className="u-row-between">
                    <span className="dg-bm__name"><Bookmark size={14} aria-hidden="true" />{m.name}</span>
                    {m.created_by === user?.id && (
                      <IconButton ariaLabel={t('datagovernance.eliminar_bookmark', { name: m.name })} onClick={() => void pedirBorrar(m)} className="dg-del"><X size={14} /></IconButton>
                    )}
                  </div>
                  <div className="u-text3-xs">
                    {t('datagovernance.pestana')} {etiquetaCodigo(t, 'datagovernance.panel', m.active_tab || 'executive')}{b && ` · ${t(BLOQUES_DEL_PANEL[b])}`}
                  </div>
                  {m.description && <div className="u-text2-xs">{m.description}</div>}
                  {m.shared && <span className="dg-badge dg-c-success">{t('datagovernance.compartido')}</span>}
                  <div className="u-wrap-8">
                    <Button size="sm" variant="secondary" icon={<Eye />} onClick={() => navigate(rutaDelPanel(b))}>{t('common.open')}</Button>
                    <Button size="sm" variant="ghost" icon={<Pencil />} onClick={() => setEditando(m)}>{t('common.edit')}</Button>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
      {editando && <EditarMarcador marcador={editando} onClose={() => setEditando(null)} onGuardado={() => { setEditando(null); refrescar() }} />}
    </div>
  )
}

function EditarMarcador({ marcador, onClose, onGuardado }: { marcador: MarcadorBi; onClose: () => void; onGuardado: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const [nombre, setNombre] = useState(marcador.name)
  const [descripcion, setDescripcion] = useState(marcador.description ?? '')
  const [compartido, setCompartido] = useState(marcador.shared)
  const guardar = useMutation({
    mutationFn: () => biBookmarksApi.update(marcador.id, { name: nombre.trim(), description: descripcion.trim(), shared: compartido }),
    onSuccess: onGuardado, onError: e => toast.error(extractErr(e, t('datagovernance.error_guardar'))),
  })
  return (
    <Modal open size="sm" title={t('common.edit')} subtitle={marcador.name} onClose={onClose}>
      <div className="u-stack-12">
        <Input label={t('common.name')} value={nombre} onChange={e => setNombre(e.target.value)} maxLength={200} required />
        <Textarea label={t('common.description')} value={descripcion} onChange={e => setDescripcion(e.target.value)} rows={2} maxLength={500} />
        <Switch label={t('datagovernance.compartir_con_todos')} checked={compartido} onChange={setCompartido} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!nombre.trim()} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
