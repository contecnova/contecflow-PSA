/**
 * Sesión UAT del portal: alta (con sus casos) y edición de los datos de la sesión (PENDIENTE 88). Una sesión que el
 * cliente ya firmó no se edita (es evidencia); los casos se añaden desde su ficha.
 */
import { useId, useMemo, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, X } from 'lucide-react'
import { portalApi } from '../../services/api'
import type { Entregable } from '../../services/api/tipos-alm'
import { Button, IconButton, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import DateInput from '../ui/DateInput'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormValidation } from '../../hooks/useFormValidation'
import { extractErr } from '../../utils/helpers'
import { crearEsquemaUat, type CasoNuevo, type EventoDeCampo, type FormUat, type SesionUat } from '../../pages/ClientPortalComun'

const VACIO: Required<FormUat> = { title: '', description: '', deliverable_id: '', test_environment: '', test_credentials: '', test_guide_url: '', available_from: '', deadline: '' }
const CASO_VACIO: CasoNuevo = { title: '', steps: '', expected_result: '' }
const CLAVES = Object.keys(VACIO) as Array<keyof FormUat>

function datosDe(sesion?: SesionUat): Required<FormUat> {
  if (!sesion) return VACIO
  return Object.fromEntries(CLAVES.map(k => [k, sesion[k] ?? ''])) as Required<FormUat>
}

export function CamposDeCaso({ caso, indice, onCambiar }: { caso: CasoNuevo; indice: number; onCambiar: (c: CasoNuevo) => void }) {
  const t = useAppT()
  const campo = (clave: keyof CasoNuevo, etiqueta: string) => (
    <Input aria-label={etiqueta} placeholder={etiqueta} value={caso[clave]} inputClassName="cpp-input" onChange={e => onCambiar({ ...caso, [clave]: e.target.value })} />
  )
  return <>
    {campo('title', t('client_portal.uat_test_case_title_placeholder', { index: indice }))}
    {campo('steps', t('client_portal.uat_test_case_steps_placeholder'))}
    {campo('expected_result', t('client_portal.uat_test_case_expected_placeholder'))}
  </>
}

export default function FormularioDeUat({ projectId, entregables, sesion, onClose }: {
  projectId: string; entregables: Entregable[]; sesion?: SesionUat; onClose: () => void
}) {
  const id = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [form, setForm] = useState<Required<FormUat>>(() => datosDe(sesion))
  const [casos, setCasos] = useState<CasoNuevo[]>([CASO_VACIO])
  const esquema = useMemo(() => crearEsquemaUat(t), [t])
  const validacion = useFormValidation(esquema)
  const errores = validacion.errors as Record<string, string | undefined>
  const campos = useErroresDeCampo()
  const errorDe = (k: keyof FormUat) => campos.de(k) ?? errores[k]
  const poner = (k: keyof FormUat) => (e: EventoDeCampo) => {
    setForm(f => ({ ...f, [k]: e.target.value }))
    validacion.clearFieldError(k)
    campos.limpiar(k)
  }
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: async (datos: FormUat) => {
      const cuerpo = Object.fromEntries(Object.entries(datos).map(([k, v]) => [k, v || null]))
      if (sesion) return portalApi.updateUat(sesion.id, cuerpo)
      const res = await portalApi.createUat(projectId, cuerpo)
      const conTitulo = casos.filter(c => c.title)
      for (const [order, c] of conTitulo.entries()) await portalApi.addTestCase(res.data.id, { ...c, order })
      return res
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['uat-team'] })
      void qc.invalidateQueries({ queryKey: ['uat-team-client'] })
      toast.success(t(sesion ? 'portaleq.uat_guardada' : 'portaleq.uat_creada'))
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('ai.generic_error'))) },
  })
  const enviar = () => {
    const r = validacion.validateForm(form)
    if (r.success) guardar.mutate(r.data)
  }
  return (
    <Modal open title={sesion ? `${t('portaleq.uat_editar')}: ${sesion.code}` : t('client_portal.uat_modal_new_title')} onClose={onClose}>
      <div className="u-stack-14">
        <div className="ui-rejilla-campos">
          <Input error={errorDe('title')} label={`${t('client_portal.uat_label_title')} *`} id={`${id}-1`} value={form.title} onChange={poner('title')} placeholder={t('client_portal.uat_placeholder_title')} />
          <Select error={errorDe('deliverable_id')} label={t('client_portal.uat_label_deliverable')} id={`${id}-2`} placeholder={t('client_portal.uat_unlinked')} value={form.deliverable_id} onChange={poner('deliverable_id')}>
            {entregables.map(d => <option key={d.id} value={d.id}>{d.code} — {d.name}</option>)}
          </Select>
        </div>
        <Textarea error={errorDe('description')} label={t('client_portal.uat_label_description')} id={`${id}-3`} value={form.description} onChange={poner('description')} rows={2} />
        <div className="ui-rejilla-campos">
          <Input error={errorDe('test_environment')} label={t('client_portal.uat_label_test_env_url')} id={`${id}-4`} value={form.test_environment} onChange={poner('test_environment')} placeholder={t('client_portal.uat_placeholder_test_env_url')} />
          <Input error={errorDe('test_guide_url')} label={t('portaleq.uat_guia')} id={`${id}-8`} value={form.test_guide_url} onChange={poner('test_guide_url')} placeholder="https://..." />
          <Input error={errorDe('test_credentials')} label={t('client_portal.uat_label_test_credentials')} id={`${id}-5`} value={form.test_credentials} onChange={poner('test_credentials')} placeholder={t('client_portal.uat_placeholder_test_credentials')} />
          <DateInput error={errorDe('available_from')} label={t('client_portal.uat_label_available_from')} id={`${id}-6`} value={form.available_from} onChange={poner('available_from')} />
          <DateInput error={errorDe('deadline')} label={t('client_portal.uat_label_deadline')} id={`${id}-7`} value={form.deadline} onChange={poner('deadline')} />
        </div>
        {!sesion && (
          <div>
            <div className="cpp-subtitle-accent">{t('client_portal.uat_test_cases')}</div>
            {casos.map((c, i) => (
              <div key={i} className="cpp-case">
                <CamposDeCaso caso={c} indice={i + 1} onCambiar={nuevo => setCasos(cs => cs.map((x, j) => j === i ? nuevo : x))} />
                <IconButton onClick={() => setCasos(cs => cs.filter((_, j) => j !== i))} className="cpp-case__remove"
                  ariaLabel={t('clientportalpage.quitar_caso', { index: i + 1 })}><X size={14} aria-hidden="true" /></IconButton>
              </div>
            ))}
            <Button variant="secondary" size="sm" icon={<Plus />} onClick={() => setCasos(cs => [...cs, CASO_VACIO])}>
              {t('client_portal.uat_add_test_case')}
            </Button>
          </div>
        )}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={enviar} disabled={guardar.isPending} loading={guardar.isPending}>
            {sesion ? t('common.save') : t('client_portal.uat_create_session')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
