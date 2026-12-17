/** Condiciones de una regla a la vista y en edición, con sus grupos anidados (PENDIENTE 88: un grupo dentro de otro no se podía tocar). */
import { useQuery } from '@tanstack/react-query'
import { Plus, X } from 'lucide-react'
import { Button, IconButton, Input, Radio, Select } from '../ui'
import { ProjectSelect, UserSelect } from '../ui/EntitySelect'
import { useListaDeProyectos } from '../../hooks/useListas'
import { useAppT } from '../../i18n/AppLangContext'
import { usersApi } from '../../services/api'
import type { CondicionDeRegla } from '../../services/api/tipos-plataforma'
import { etiquetaDeCodigo, humanizar } from '../../lib/legible'
import { STALE_REFERENCE_DATA_MS } from '../../constants/timings'
import { aGrupo, condicionVacia, esGrupo, type GrupoDeCondiciones } from './grupos'

type Traducir = ReturnType<typeof useAppT>
const CAMPOS_DE_PERSONA = new Set(['user_id', 'assignee_id'])
const CAMPOS_DE_ESTADO = new Set(['status', 'old_status', 'priority', 'stage', 'old_stage'])
/** Grupos dentro de grupos que se ofrecen; lo que venga más hondo se edita igual. */
const NIVEL_MAXIMO = 2
const nombreDelCampo = (t: Traducir, campo?: string) => campo ? t('automations.campo_' + campo, humanizar(campo)) : ''

/** El valor con nombre: nunca la clave ni el identificador. */
function ValorDeCondicion({ campo = '', valor }: { campo?: string; valor: unknown }) {
  const t = useAppT()
  const texto = String(valor ?? '')
  const { data: personas } = useQuery({ queryKey: ['users', 'directory'], queryFn: () => usersApi.directory().then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS, enabled: CAMPOS_DE_PERSONA.has(campo) })
  const { data: proyectos } = useListaDeProyectos(undefined, { enabled: campo === 'project_id' })
  if (campo === 'project_id') return <>{proyectos?.find(p => p.id === texto)?.name ?? '—'}</>
  if (CAMPOS_DE_PERSONA.has(campo)) return <>{personas?.find(p => p.id === texto)?.full_name ?? '—'}</>
  return <>{CAMPOS_DE_ESTADO.has(campo) ? etiquetaDeCodigo(t, 'estado', texto) : texto}</>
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

interface EditorProps {
  grupo: GrupoDeCondiciones
  onChange: (g: GrupoDeCondiciones) => void
  campos: string[]
  operadores: string[]
  idPrefix: string
  nivel?: number
}

export function EditorDeCondiciones({ grupo, onChange, campos, operadores, idPrefix, nivel = 0 }: EditorProps) {
  const t = useAppT()
  const { match, conditions } = grupo
  const poner = (i: number, c: CondicionDeRegla) => onChange({ match, conditions: conditions.map((x, j) => (j === i ? c : x)) })
  const quitar = (i: number) => onChange({ match, conditions: conditions.filter((_, j) => j !== i) })
  const anadir = (c: CondicionDeRegla) => onChange({ match, conditions: [...conditions, c] })
  const cambiar = (i: number, campo: string, valor: string) => poner(i, { ...conditions[i], [campo]: valor })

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
          <EditorDeCondiciones grupo={aGrupo(c)} campos={campos} operadores={operadores} idPrefix={`${idPrefix}-g${i}`} nivel={nivel + 1}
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
          {c.field === 'project_id'
            ? <ProjectSelect label={t('automations.value_lbl')} id={`${idPrefix}-condition-value-${i}`} value={String(c.value || '')} onChange={id => cambiar(i, 'value', id)} />
            : CAMPOS_DE_PERSONA.has(c.field ?? '')
              ? <UserSelect label={t('automations.value_lbl')} id={`${idPrefix}-condition-value-${i}`} value={String(c.value || '')} onChange={id => cambiar(i, 'value', id)} />
              : <Input label={t('automations.value_lbl')} id={`${idPrefix}-condition-value-${i}`} value={c.value || ''} onChange={e => cambiar(i, 'value', e.target.value)} placeholder={t('automations.value_lbl')} />}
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
