/**
 * Políticas de IA (PENDIENTE 88): alta, edición y activación de los controles que revisan lo que se pide a la IA y lo que
 * responde. Antes la pantalla solo las enseñaba. No se borran: se desactivan, porque el registro de evaluaciones las cita.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Shield } from 'lucide-react'
import { Button, Checkbox, EmptyState, Input, Modal, PieDeModal, Pulsable, Select, StatusBadge, Textarea, useErroresDeCampo } from '../ui'
import { aiGovernanceApi, aiProvidersApi } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useRolesReales } from '../../hooks/useRolesReales'
import { extractErr } from '../../utils/helpers'
import type { AiPolicy } from '../../pages/AIHubComun'

const TODOS = '*'
const AMBITOS = ['prompt', 'output', 'both'] as const
const ACCIONES = ['block', 'redact', 'warn', 'log'] as const
const FORMAS = ['mask', 'partial', 'hash', 'remove'] as const

/** Casillas donde «ninguna marcada» significa «todas». */
function Casillas({ titulo, ayuda, opciones, elegidas, onChange }: {
  titulo: string; ayuda?: string; opciones: { id: string; etiqueta: string }[]; elegidas: string[]; onChange: (v: string[]) => void
}) {
  return (
    <fieldset className="ds-grupo-opciones">
      <legend>{titulo}</legend>
      {ayuda && <p className="u-text2-sm">{ayuda}</p>}
      <div className="ui-rejilla-campos">
        {opciones.map(o => (
          <Checkbox key={o.id} label={o.etiqueta} checked={elegidas.includes(o.id)}
            onChange={v => onChange(v ? [...elegidas, o.id] : elegidas.filter(x => x !== o.id))} />
        ))}
      </div>
    </fieldset>
  )
}

function Formulario({ politica, onClose }: { politica?: AiPolicy; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const roles = useRolesReales()
  const { data: rutas } = useQuery({ queryKey: ['ai-routing'], queryFn: () => aiProvidersApi.getRouting().then(r => r.data) })
  const { data: tipos = [] } = useQuery({ queryKey: ['ai-governance', 'pii-types'], queryFn: aiGovernanceApi.piiTypes, staleTime: Infinity })
  const [d, setD] = useState({
    name: politica?.name ?? '', description: politica?.description ?? '', scope: politica?.scope ?? 'both', action: politica?.action ?? 'redact',
    redact_strategy: politica?.redact_strategy ?? 'mask', forbidden_keywords: (politica?.forbidden_keywords ?? []).join(', '),
    max_prompt_tokens: politica?.max_prompt_tokens ?? 0, priority: politica?.priority ?? 0, is_active: politica?.is_active ?? true,
  })
  const [enModulos, setModulos] = useState((politica?.applies_to_modules ?? []).filter(x => x !== TODOS))
  const [enRoles, setRoles] = useState((politica?.applies_to_roles ?? []).filter(x => x !== TODOS))
  const [pii, setPii] = useState(politica?.pii_entity_types ?? [])
  const modulos = (rutas?.modules ?? []).map((m: { key: string; label: string }) => ({ id: m.key, etiqueta: t(`aihub.modulo.${m.key}`, m.label) }))
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => {
      const datos = { ...d, name: d.name.trim(), description: d.description.trim() || null, pii_entity_types: pii,
        forbidden_keywords: d.forbidden_keywords.split(',').map(x => x.trim()).filter(Boolean),
        applies_to_modules: enModulos.length ? enModulos : [TODOS], applies_to_roles: enRoles.length ? enRoles : [TODOS] }
      return politica ? aiGovernanceApi.updatePolicy(politica.id, datos) : aiGovernanceApi.createPolicy(datos)
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['ai-governance', 'policies'] }); toast.success(t('aihub.politica_guardada')); onClose() },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e)) },
  })
  return (
    <Modal open title={t(politica ? 'aihub.editar_politica' : 'aihub.nueva_politica')} onClose={onClose}>
      <div className="u-stack-14">
        <Input label={t('common.name')} value={d.name} maxLength={128} error={campos.de('name')} onChange={e => setD({ ...d, name: e.target.value })} />
        <Textarea label={t('common.description')} value={d.description} rows={2} error={campos.de('description')} onChange={e => setD({ ...d, description: e.target.value })} />
        <div className="ui-rejilla-campos">
          <Select label={t('aihub.policy_scope')} placeholder={false} value={d.scope} onChange={e => setD({ ...d, scope: e.target.value })}
            options={AMBITOS.map(a => ({ value: a, label: t(`aihub.scope_${a}`) }))} />
          <Select label={t('aihub.policy_action')} placeholder={false} value={d.action} onChange={e => setD({ ...d, action: e.target.value })}
            options={ACCIONES.map(a => ({ value: a, label: t(`aihub.act_${a}`) }))} />
          {d.action === 'redact' && <Select label={t('aihub.como_se_oculta')} placeholder={false} value={d.redact_strategy} onChange={e => setD({ ...d, redact_strategy: e.target.value })}
            options={FORMAS.map(a => ({ value: a, label: t(`aihub.forma_${a}`) }))} />}
        </div>
        <Casillas titulo={t('aihub.datos_que_detecta')} ayuda={t('aihub.ninguno_es_todos')} elegidas={pii} onChange={setPii}
          opciones={tipos.map(x => ({ id: x, etiqueta: t(`aihub.dato_${x}`, x) }))} />
        <Textarea label={t('aihub.palabras_prohibidas')} hint={t('aihub.separadas_por_comas')} rows={2} value={d.forbidden_keywords} onChange={e => setD({ ...d, forbidden_keywords: e.target.value })} />
        <Casillas titulo={t('aihub.en_que_funciones')} ayuda={t('aihub.ninguno_es_todos')} elegidas={enModulos} onChange={setModulos} opciones={modulos} />
        <Casillas titulo={t('aihub.policy_roles')} ayuda={t('aihub.ninguno_es_todos')} elegidas={enRoles} onChange={setRoles} opciones={roles} />
        <div className="ui-rejilla-campos">
          <Input label={t('aihub.tope_de_tokens')} hint={t('aihub.cero_sin_tope')} type="number" min={0} value={d.max_prompt_tokens} onChange={e => setD({ ...d, max_prompt_tokens: Number(e.target.value) })} />
          <Input label={t('aihub.prioridad')} hint={t('aihub.prioridad_ayuda')} type="number" value={d.priority} onChange={e => setD({ ...d, priority: Number(e.target.value) })} />
        </div>
        <Checkbox label={t('aihub.policy_active')} checked={d.is_active} onChange={v => setD({ ...d, is_active: v })} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!d.name.trim()} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function PoliticasDeIa({ politicas }: { politicas: AiPolicy[] }) {
  const t = useAppT()
  const roles = useRolesReales()
  const [abierta, setAbierta] = useState<AiPolicy | 'nueva' | null>(null)
  const nombreDeRol = (r: string) => roles.find(x => x.id === r)?.etiqueta ?? r
  return (
    <div className="ds-card ds-card--plano">
      <div className="aih-panel-head">
        <div className="aih-panel-title"><Shield size={14} aria-hidden="true" /> {t('aihub.politicas_configuradas')} ({politicas.length})</div>
        <Button size="sm" icon={<Plus />} onClick={() => setAbierta('nueva')}>{t('aihub.nueva_politica')}</Button>
      </div>
      {politicas.length === 0 ? (
        <EmptyState icon={<Shield />} title={t('aihub.policies_empty_title')} description={t('aihub.sin_policies_activas_los_guardrails_deteccion_pii')} />
      ) : (
        <div className="aih-scroll aih-scroll--240">
          {politicas.map(p => (
            <Pulsable key={p.id} className="aih-policy aih-fila" aria-label={t('settings_sections.editar_x', { nombre: p.name })} onClick={() => setAbierta(p)}>
              <div className="aih-policy-head">
                <span className="u-600">{p.name}</span>
                <StatusBadge kind={p.is_active ? 'success' : 'neutral'} caps={false}>{t(p.is_active ? 'aihub.policy_active' : 'aihub.policy_inactive')}</StatusBadge>
              </div>
              {p.description && <div className="u-text2-xs">{p.description}</div>}
              <div className="aih-policy-meta">
                {t('aihub.policy_scope')}: {t(`aihub.scope_${p.scope}`, p.scope || '—')}
                {' · '}{t('aihub.policy_action')}: {t(`aihub.act_${p.action}`, p.action || '—')}
                {' · '}{t('aihub.policy_roles')}: {(p.applies_to_roles || []).length === 0 || (p.applies_to_roles || []).includes(TODOS)
                  ? t('aihub.roles_all') : (p.applies_to_roles || []).map(nombreDeRol).join(', ')}
              </div>
            </Pulsable>
          ))}
        </div>
      )}
      {abierta && <Formulario politica={abierta === 'nueva' ? undefined : abierta} onClose={() => setAbierta(null)} />}
    </div>
  )
}
