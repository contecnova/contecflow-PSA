/** Un envío de un formulario público entero: quién, qué contestó a cada pregunta y el ticket o la tarea que creó. */
import { DatosDeFicha, Modal } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppLang } from '../../i18n/AppLangContext'
import { fmtDateTime } from '../../utils/helpers'
import { humanizar } from '../../lib/legible'
import { preguntasDe } from '../../lib/formularios/modulos'
import type { EnvioDeFormulario, FormularioPublico } from '../../services/api/tipos-documentos'

/** El texto de cada pregunta y de cada opción en el idioma de la persona; sin definición, la clave legible. */
function useTextosDelFormulario(form: FormularioPublico) {
  const { t, lang } = useAppLang()
  const preguntas = form.formulario ? preguntasDe(form.formulario) : []
  const enIdioma = (x?: Record<string, string>) => x?.[lang] || x?.es || Object.values(x ?? {}).find(Boolean)
  const valor = (clave: string, v: unknown): string => {
    if (v == null || v === '') return '—'
    if (typeof v === 'boolean') return t(v ? 'common.yes' : 'common.no')
    if (Array.isArray(v)) return v.map(x => valor(clave, x)).join(', ')
    if (typeof v === 'object') return JSON.stringify(v)
    const opcion = preguntas.find(p => p.clave === clave)?.opciones?.find(o => o.clave === String(v))
    return enIdioma(opcion?.textos) ?? String(v)
  }
  const pregunta = (clave: string) => {
    const antiguo = form.fields?.find(f => f.name === clave || f.key === clave)
    return enIdioma(preguntas.find(p => p.clave === clave)?.textos)
      ?? (typeof antiguo?.label === 'string' ? antiguo.label : humanizar(clave))
  }
  return { pregunta, valor }
}

export default function FichaDeEnvio({ form, envio: e, onClose }: { form: FormularioPublico; envio: EnvioDeFormulario; onClose: () => void }) {
  const { t } = useAppLang()
  const { pregunta, valor } = useTextosDelFormulario(form)
  const creado = e.created_entity_label || t('legible.elemento_no_disponible')
  return (
    <Modal open title={e.subject} onClose={onClose}>
      <DatosDeFicha datos={[
        { clave: 'fecha', etiqueta: t('public_forms.col_date'), valor: fmtDateTime(e.submitted_at) },
        { clave: 'quien', etiqueta: t('public_forms.col_sender'), valor: [e.submitter_name, e.submitter_email].filter(Boolean).join(' · ') || '—' },
        { clave: 'prioridad', etiqueta: t('public_forms.col_priority'), valor: e.priority ? t(`public_forms.priority_${e.priority}`) : '—' },
        { clave: 'categoria', etiqueta: t('public_forms.envio_categoria'), valor: e.category || '—' },
        { clave: 'descripcion', etiqueta: t('common.description'), valor: <span className="u-prewrap">{e.description || '—'}</span> },
        ...Object.entries(e.extra_fields ?? {}).map(([clave, v]) => ({
          clave: `campo_${clave}`, etiqueta: pregunta(clave), valor: <span className="u-prewrap">{valor(clave, v)}</span> })),
        { clave: 'creado', etiqueta: t('public_forms.col_ticket'), valor: e.created_entity_id
          ? <EnlaceAFicha tipo={(e.created_entity_type ?? form.form_type) === 'task' ? 'tarea' : 'ticket'} id={e.created_entity_id} nombre={creado} /> : '—' },
      ]} />
    </Modal>
  )
}
