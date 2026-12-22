/** Plantillas de correo: se abren, y las propias se editan con el mismo formulario del alta (PENDIENTE 88: una vez creadas no se podían tocar). */
import { useId, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Input, Modal, PieDeModal, Pulsable, Select, Textarea, StatusBadge } from '../ui'
import SoloLectura from '../fichas/SoloLectura'
import { useConfirm } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { useAppT } from '../../i18n/AppLangContext'
import { emailApi } from '../../services/api'
import type { PlantillaDeCorreo } from '../../services/api/tipos'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { extractErr } from '../../utils/helpers'
import { etiq, type NewTemplateForm } from '../../pages/EnterpriseComun'

const CATEGORIAS = ['automation', 'alert', 'report', 'invoice']
const VACIA: NewTemplateForm = { name: '', subject: '', body_html: '', category: 'automation' }

export function FormularioDePlantillaDeCorreo({ plantilla, onClose }: { plantilla?: PlantillaDeCorreo; onClose: () => void }) {
  const t = useAppT()
  const id = useId()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const { puede } = useAuth()
  const [form, setForm] = useState<NewTemplateForm>(plantilla
    ? { name: plantilla.name, subject: plantilla.subject, body_html: plantilla.body_html ?? '', category: plantilla.category } : VACIA)
  const soloVer = !!plantilla?.is_system || !puede('cab.gestionar')
  const hecho = () => { void qc.invalidateQueries({ queryKey: ['email-tpl'] }); onClose() }
  const alFallar = (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
  const guardar = useMutation({
    mutationFn: async () => { if (plantilla) await emailApi.updateTemplate(plantilla.id, form); else await emailApi.createTemplate(form) },
    onSuccess: hecho, onError: alFallar,
  })
  const borrar = useMutation({ mutationFn: (pid: string) => emailApi.deleteTemplate(pid), onSuccess: hecho, onError: alFallar })
  const pedirBorrar = async (p: PlantillaDeCorreo) => {
    if (await confirmar({ title: t('common.delete'), message: t('settings_sections.eliminar_x', { nombre: p.name }), danger: true, confirmLabel: t('common.delete') })) borrar.mutate(p.id)
  }
  return (
    <Modal open title={plantilla ? plantilla.name : t('enterprise.nueva_plantilla_de_email')} onClose={onClose}>
      <SoloLectura si={soloVer} className="u-stack-14">
        <Input label={t('pagina_ent.nombre')} id={`${id}-nombre`} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} />
        <Input label={<>{t('pagina_ent.asunto_usa')}{' '}{'{{variable}}'})</>} id={`${id}-asunto`} value={form.subject} onChange={e => setForm(f => ({ ...f, subject: e.target.value }))} />
        <Select label={t('enterprise.categoria')} placeholder={false} id={`${id}-categoria`} value={form.category} onChange={e => setForm(f => ({ ...f, category: e.target.value }))}>
          {[...new Set([...CATEGORIAS, form.category])].map(c => <option key={c} value={c}>{etiq(t, 'pagina_ent.tpl_cat', c)}</option>)}
        </Select>
        {!plantilla?.is_system && <Textarea label={t('enterprise.html_del_cuerpo')} id={`${id}-cuerpo`} value={form.body_html} onChange={e => setForm(f => ({ ...f, body_html: e.target.value }))} rows={8} />}
      </SoloLectura>
      {plantilla?.is_system && <p className="u-text2-sm">{t('pagina_ent.plantilla_de_serie')}</p>}
      <PieDeModal>
        {plantilla && !soloVer && <Button variant="danger" loading={borrar.isPending} onClick={() => { void pedirBorrar(plantilla) }}>{t('common.delete')}</Button>}
        <Button variant="secondary" onClick={onClose}>{soloVer ? t('common.close') : t('pagina_ent.cancelar')}</Button>
        {!soloVer && (
          <Button loading={guardar.isPending} onClick={() => guardar.mutate()} disabled={!form.name || !form.subject || !form.body_html}>
            {plantilla ? t('common.save') : t('pagina_ent.crear')}
          </Button>
        )}
      </PieDeModal>
    </Modal>
  )
}

export default function PlantillasDeCorreo({ plantillas }: { plantillas: PlantillaDeCorreo[] }) {
  const t = useAppT()
  const [abierta, setAbierta] = useState<PlantillaDeCorreo | null>(null)
  return (
    <>
      {plantillas.map(p => (
        <Pulsable key={p.id} className="ds-card ds-card--compacto enterprise-page-boton-separado ent-plantilla" onClick={() => setAbierta(p)}>
          <div className="ent-fila-etiquetas">
            <StatusBadge kind="accent" caps={false}>{etiq(t, 'pagina_ent.tpl_cat', p.category)}</StatusBadge>
            {p.is_system && <StatusBadge caps={false}>{t('pagina_ent.sistema')}</StatusBadge>}
          </div>
          <div className="ent-nombre-plantilla">{p.name}</div>
          <div className="ent-asunto-plantilla">{p.subject}</div>
        </Pulsable>
      ))}
      {abierta && <FormularioDePlantillaDeCorreo plantilla={abierta} onClose={() => setAbierta(null)} />}
    </>
  )
}
