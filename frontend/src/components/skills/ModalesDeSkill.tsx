/** Catálogo de habilidades: corregir una y ver quién la tiene (PENDIENTE 88). */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Users } from 'lucide-react'
import { skillsApi } from '../../services/api'
import type { SkillDelCatalogo } from '../../services/api/tipos-alm'
import { Button, Cargando, EmptyState, Input, Modal, Select, StatusBadge, Textarea, useErroresDeCampo } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'

export function EditarSkill({ skill, categorias, onClose }: { skill: SkillDelCatalogo; categorias: { id: string; nombre: string }[]; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const inicial = { name: skill.name, category: skill.category, description: skill.description ?? '' }
  const [f, setF] = useState(inicial)
  const guardar = useMutation({
    mutationFn: () => skillsApi.updateCatalog(skill.id, { ...f, name: f.name.trim(), description: f.description.trim() || null }),
    onSuccess: () => {
      for (const clave of ['skills-catalog', 'skills-matrix', 'skills-por-persona']) qc.invalidateQueries({ queryKey: [clave] })
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e)) },
  })
  const poner = (k: keyof typeof inicial, v: string) => { campos.limpiar(k); setF(x => ({ ...x, [k]: v })) }
  return (
    <Modal open onClose={onClose} size="sm" title={t('skills.editar_skill')} cambiosSinGuardar={JSON.stringify(f) !== JSON.stringify(inicial)}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button disabled={!f.name.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </>}>
      <div className="u-stack-14">
        <Input label={t('skills.nombre_del_skill')} value={f.name} error={campos.de('name')} onChange={e => poner('name', e.target.value)} />
        <Select label={t('skills.category')} placeholder={false} value={f.category} error={campos.de('category')} onChange={e => poner('category', e.target.value)}>
          {categorias.map(c => <option key={c.id} value={c.id}>{c.nombre}</option>)}
        </Select>
        <Textarea label={t('skills.descripcion')} rows={3} value={f.description} error={campos.de('description')} onChange={e => poner('description', e.target.value)} />
      </div>
    </Modal>
  )
}

export function QuienTieneLaSkill({ skill, nivel, onClose }: { skill: SkillDelCatalogo; nivel: (codigo: string) => string; onClose: () => void }) {
  const t = useAppT()
  const { data: personas = [], isLoading, error } = useQuery({
    queryKey: ['skills-personas', skill.id], queryFn: () => skillsApi.search({ skill_ids: skill.id, min_level: 'basic' }).then(r => r.data),
  })
  return (
    <Modal open onClose={onClose} size="sm" title={t('skills.quien_tiene', { nombre: skill.name })}>
      {skill.description && <p className="u-text2-sm">{skill.description}</p>}
      {isLoading ? <Cargando compacto /> : error ? <p role="alert">{extractErr(error)}</p> : personas.length === 0
        ? <EmptyState compacto icon={<Users />} title={t('skills.nadie_la_tiene')} />
        : <div className="u-stack-8">
            {personas.map(p => (
              <div key={p.user_id} className="u-row-center-8">
                <EnlaceAFicha tipo="persona" id={p.user_id} nombre={p.user_name} />
                {p.matching_skills.map(s => <StatusBadge key={s.skill_id} caps={false}>{nivel(s.level)}</StatusBadge>)}
              </div>
            ))}
          </div>}
    </Modal>
  )
}
