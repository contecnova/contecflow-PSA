/**
 * Campos personalizados de una tarea (alta y edición), con el error de campo del kit.
 *
 * PENDIENTE 94 D (21-12-2026): un campo obligatorio vacío no se comprobaba en el formulario; la tarea se
 * guardaba y después los valores daban 422 (`campo_obligatorio`), con la tarea ya creada o cambiada. Ahora
 * se comprueba antes de enviar, con la misma regla que el servidor (`custom_fields_service`: vacío o solo
 * espacios); un sí/no no falta nunca: sin tocar se guarda «false».
 */
import { Checkbox, Input, Select } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { type CustomField, type CustomValues, etiquetaDeCampo } from './compartido'

/** Clave del error de un campo personalizado en `useErroresDeCampo`. */
export const claveDeCampo = (id: string): string => `cf_${id}`

const esSiNo = (f: Pick<CustomField, 'field_type'>) => f.field_type === 'boolean'

/** Ids de los campos obligatorios sin valor (los sí/no no cuentan: siempre tienen uno). */
export function obligatoriosVacios(campos: Pick<CustomField, 'id' | 'field_type' | 'is_required'>[], valores: CustomValues): string[] {
  return campos.filter(f => f.is_required && !esSiNo(f) && !String(valores[f.id] ?? '').trim()).map(f => f.id)
}

/** Los errores de campo de los obligatorios vacíos, para `useErroresDeCampo().fijar` (vacío si no falta ninguno). */
export function erroresDeObligatorios(campos: Pick<CustomField, 'id' | 'field_type' | 'is_required'>[], valores: CustomValues,
  texto: string): Record<string, string> {
  return Object.fromEntries(obligatoriosVacios(campos, valores).map(id => [claveDeCampo(id), texto]))
}

/** Lo que se manda a `setValues`: un sí/no sin tocar va como «false». */
export function valoresParaGuardar(campos: Pick<CustomField, 'id' | 'field_type'>[], valores: CustomValues) {
  return campos.map(f => ({ field_id: f.id, value: valores[f.id] ?? (esSiNo(f) ? 'false' : null) }))
}

interface Props {
  campos: CustomField[]
  valores: CustomValues
  onChange: (id: string, valor: string) => void
  error: (clave: string) => string | undefined
}

export function CamposPersonalizadosDeTarea({ campos, valores, onChange, error }: Props) {
  const t = useAppT()
  return (
    <>
      {campos.map(f => {
        const ancho = (f.field_type === 'text' || f.field_type === 'url') ? 'ui-rejilla-campos__ancho' : undefined
        const err = error(claveDeCampo(f.id))
        // 24-11-2026 (campos al kit): la etiqueta es la prop `label` del control del kit.
        if (f.field_type === 'select') return (
          <Select key={f.id} label={etiquetaDeCampo(f)} error={err} placeholder={false}
            value={valores[f.id] ?? ''} onChange={e => onChange(f.id, e.target.value)}>
            <option value="">{t('tasks.select_option')}</option>
            {(f.options || []).map(o => <option key={o} value={o}>{o}</option>)}
          </Select>
        )
        if (esSiNo(f)) return (
          <Checkbox key={f.id} label={etiquetaDeCampo(f)} checked={valores[f.id] === 'true'} onChange={m => onChange(f.id, m ? 'true' : 'false')} />
        )
        if (f.field_type === 'date') return (
          <DateInput key={f.id} label={etiquetaDeCampo(f)} error={err}
            value={String(valores[f.id] ?? '')} onChange={e => onChange(f.id, e.target.value)} />
        )
        return (
          <Input key={f.id} className={ancho} label={etiquetaDeCampo(f)} error={err}
            type={f.field_type === 'number' ? 'number' : f.field_type === 'url' ? 'url' : 'text'}
            value={valores[f.id] ?? ''} onChange={e => onChange(f.id, e.target.value)} />
        )
      })}
    </>
  )
}
