/** Condiciones de una regla a la vista y en edición, con sus grupos anidados (PENDIENTE 88: un grupo dentro de otro no se podía tocar). */
import { useQuery } from '@tanstack/react-query'
import { Plus, X } from 'lucide-react'
import { Button, IconButton, Input, Radio, Select } from '../ui'
import { ProjectSelect, UserSelect } from '../ui/EntitySelect'
import { useListaDeProyectos } from '../../hooks/useListas'
import { useAppT } from '../../i18n/AppLangContext'
import { approvalsApi, usersApi } from '../../services/api'
import type { CondicionDeRegla } from '../../services/api/tipos-plataforma'
import { etiquetaDeCodigo, humanizar } from '../../lib/legible'
import { STALE_REFERENCE_DATA_MS } from '../../constants/timings'
import { nombresDeDias } from '../../utils/fechas'
import { aGrupo, condicionVacia, esGrupo, type GrupoDeCondiciones } from './grupos'

type Traducir = ReturnType<typeof useAppT>
const CAMPOS_DE_PERSONA = new Set(['user_id', 'assignee_id'])
const CAMPOS_DE_ESTADO = new Set(['status', 'old_status', 'priority', 'stage', 'old_stage', 'ticket_type', 'support_level'])
/** Solo se elige de una lista cuando se compara el valor entero; «contiene» es un texto libre. */
const DE_VALOR_ENTERO = new Set(['equals', 'not_equals'])
/** Grupos dentro de grupos que se ofrecen; lo que venga más hondo se edita igual. */
const NIVEL_MAXIMO = 2
/** El nombre de un valor de lista cerrada (estado, prioridad, tipo de solicitud, día de la semana). */
function nombreDelValor(t: Traducir, campo: string, valor: string): string {
  if (campo === 'entity_type') return t('approvals.entity_' + valor, humanizar(valor))
  if (campo === 'weekday') return nombresDeDias(1, undefined, 'long')[Number(valor) - 1] ?? valor
  return CAMPOS_DE_ESTADO.has(campo) ? etiquetaDeCodigo(t, 'estado', valor) : valor
}
/** Los flujos de aprobación, con su nombre. */
const useFlujos = (enabled: boolean) => useQuery({ queryKey: ['approval-workflows'], enabled, staleTime: STALE_REFERENCE_DATA_MS,
  queryFn: () => approvalsApi.listWorkflows().then(r => r.data) })
const nombreDelCampo = (t: Traducir, campo?: string) => campo ? t('automations.campo_' + campo, humanizar(campo)) : ''

/** El valor con nombre: nunca la clave ni el identificador. */
function ValorDeCondicion({ campo = '', valor }: { campo?: string; valor: unknown }) {
  const t = useAppT()
  const texto = String(valor ?? '')
  const { data: personas } = useQuery({ queryKey: ['users', 'directory'], queryFn: () => usersApi.directory().then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS, enabled: CAMPOS_DE_PERSONA.has(campo) })
  const { data: proyectos } = useListaDeProyectos(undefined, { enabled: campo === 'project_id' })
  const { data: flujos } = useFlujos(campo === 'workflow_id')
  if (campo === 'workflow_id') return <>{flujos?.find(f => f.id === texto)?.name ?? '—'}</>
  if (campo === 'project_id') return <>{proyectos?.find(p => p.id === texto)?.name ?? '—'}</>
  if (CAMPOS_DE_PERSONA.has(campo)) return <>{personas?.find(p => p.id === texto)?.full_name ?? '—'}</>
  return <>{nombreDelValor(t, campo, texto)}</>
}

/** «Estado es X y (Prioridad es Y o Z)», con los grupos entre paréntesis. */
export function FraseDeCondicion({ condicion }: { condicion: CondicionDeRegla }) {
  const t = useAppT()
  if (!esGrupo(condicion)) {
    return <>{nombreDelCampo(t, condicion.field)} {t('automations.op_' + condicion.operator, condicion.operator)} <strong className="u-text1"><ValorDeCondicion campo={condicion.field} valor={condicion.value} /></strong></>
  }
  const g = aGrupo(condicion)
  return (
    <>
      {g.conditions.map((c, i) => (
        <span key={i}>
          {i > 0 && ` ${t(g.match === 'any' ? 'automations.or_lbl' : 'automations.and_lbl')} `}
          {esGrupo(c) ? <>(<FraseDeCondicion condicion={c} />)</> : <FraseDeCondicion condicion={c} />}
        </span>
      ))}
    </>
  )
}

/** El campo donde se pone el valor: un selector si se sabe entre qué se elige, y si no, texto. */
function CampoDeValor({ condicion: c, valores, id, onChange }: { condicion: CondicionDeRegla; valores?: string[]; id: string; onChange: (v: string) => void }) {
  const t = useAppT()
  const campo = c.field ?? ''
  const valor = String(c.value ?? '')
  const esFlujo = campo === 'workflow_id'
  const { data: flujos = [] } = useFlujos(esFlujo)
  const label = t('automations.value_lbl')
  if (campo === 'project_id') return <ProjectSelect label={label} id={id} value={valor} onChange={v => onChange(v)} />
  if (CAMPOS_DE_PERSONA.has(campo)) return <UserSelect label={label} id={id} value={valor} onChange={v => onChange(v)} />
  if (esFlujo || (valores && DE_VALOR_ENTERO.has(c.operator || 'equals'))) {
    const opciones = esFlujo ? flujos.map(f => ({ value: f.id, label: f.name })) : (valores ?? []).map(v => ({ value: v, label: nombreDelValor(t, campo, v) }))
    // Un valor guardado que ya no se ofrece sigue a la vista: abrir la regla no puede cambiarla sin avisar.
    if (valor && !opciones.some(o => o.value === valor)) opciones.push({ value: valor, label: esFlujo ? '—' : nombreDelValor(t, campo, valor) })
    return <Select label={label} id={id} value={valor} placeholder={t('automations.select_lbl')} options={opciones} onChange={e => onChange(e.target.value)} />
  }
  return <Input label={label} id={id} value={valor} onChange={e => onChange(e.target.value)} placeholder={label} />
}

interface EditorProps {
  grupo: GrupoDeCondiciones
  onChange: (g: GrupoDeCondiciones) => void
  campos: string[]
  /** Valores posibles de cada campo de lista cerrada (los da el servidor con el disparador). */
  valores?: Record<string, string[]>
  operadores: string[]
  idPrefix: string
  nivel?: number
}

export function EditorDeCondiciones({ grupo, onChange, campos, valores, operadores, idPrefix, nivel = 0 }: EditorProps) {
  const t = useAppT()
  const { match, conditions } = grupo
  const poner = (i: number, c: CondicionDeRegla) => onChange({ match, conditions: conditions.map((x, j) => (j === i ? c : x)) })
  const quitar = (i: number) => onChange({ match, conditions: conditions.filter((_, j) => j !== i) })
  const anadir = (c: CondicionDeRegla) => onChange({ match, conditions: [...conditions, c] })
  // Al cambiar de campo, el valor del anterior ya no significa nada.
  const cambiar = (i: number, campo: string, valor: string) => poner(i, { ...conditions[i], ...(campo === 'field' ? { value: '' } : {}), [campo]: valor })

  return (
    <div className="aut-box aut-box--stack">
      {conditions.length > 1 && (
        <div role="radiogroup" aria-label={t('automations.match_lbl')} className="aut-match">
          {(['all', 'any'] as const).map(m => (
            <label key={m} className="aut-match-opt">
              <Radio aria-label={t('automations.match_' + m)} name={`${idPrefix}-match`} checked={match === m} onChange={() => onChange({ match: m, conditions })} />
              {t('automations.match_' + m)}
            </label>
          ))}
        </div>
      )}
      {conditions.map((c, i) => esGrupo(c) ? (
        <div key={i} role="group" aria-label={t('automations.grupo_n', { n: i + 1 })}>
          <div className="ds-row-between">
            <span className="u-text2-sm">{t('automations.grupo_n', { n: i + 1 })}</span>
            <IconButton ariaLabel={t('automations.quitar_grupo')} disabled={conditions.length === 1} onClick={() => quitar(i)}>
              <X size={14} aria-hidden="true" />
            </IconButton>
          </div>
          <EditorDeCondiciones grupo={aGrupo(c)} campos={campos} valores={valores} operadores={operadores} idPrefix={`${idPrefix}-g${i}`} nivel={nivel + 1}
            onChange={g => poner(i, { ...g })} />
        </div>
      ) : (
        <div key={i} className="aut-cond-row">
          <Select label={t('automations.field_lbl')} placeholder={false} id={`${idPrefix}-condition-field-${i}`} value={c.field || ''} onChange={e => cambiar(i, 'field', e.target.value)}>
            <option value="">{t('automations.select_lbl')}</option>
            {campos.map(f => <option key={f} value={f}>{nombreDelCampo(t, f)}</option>)}
          </Select>
          <Select label={t('automations.operator_lbl')} placeholder={false} id={`${idPrefix}-condition-operator-${i}`} value={c.operator || 'equals'} onChange={e => cambiar(i, 'operator', e.target.value)}>
            {operadores.map(o => <option key={o} value={o}>{t('automations.op_' + o, o)}</option>)}
          </Select>
          <CampoDeValor condicion={c} valores={valores?.[c.field ?? '']} id={`${idPrefix}-condition-value-${i}`} onChange={v => cambiar(i, 'value', v)} />
          <IconButton ariaLabel={t('automations.remove_condition')} disabled={conditions.length === 1} onClick={() => quitar(i)}>
            <X size={14} aria-hidden="true" />
          </IconButton>
        </div>
      ))}
      <div className="u-wrap-8">
        <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => anadir(condicionVacia())}>{t('automations.add_condition_row')}</Button>
        {nivel < NIVEL_MAXIMO && (
          <Button size="sm" variant="ghost" icon={<Plus />} onClick={() => anadir({ match: 'any', conditions: [condicionVacia()] })}>{t('automations.anadir_grupo')}</Button>
        )}
      </div>
    </div>
  )
}
