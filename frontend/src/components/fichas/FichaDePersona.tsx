/**
 * Ficha de una persona, en el panel lateral, desde cualquier sitio donde salga su nombre (PENDIENTE 88).
 * El servidor decide cuánto enseña (`politica_de_visibilidad`): la ficha mínima o la completa; lo que no viene no sale.
 */
import { useQuery } from '@tanstack/react-query'
import { ListChecks } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { forecastApi, skillsApi, usersApi } from '../../services/api'
import { Avatar, Button, StatusBadge } from '../ui'
import { DatosDeFicha, FichaLateral, SeccionDeFicha, type DatoDeFicha } from '../ui/FichaLateral'
import { useAuth } from '../../context/AuthContext'
import { puedeAbrir } from '../../permisos/navegacion'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtHours } from '../../utils/helpers'
import EnlaceAFicha from './EnlaceAFicha'

export default function FichaDePersona({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const navigate = useNavigate()
  const { puede, user } = useAuth()
  const consulta = useQuery({ queryKey: ['users', 'ficha', id], queryFn: () => usersApi.get(id).then(r => r.data), retry: false })
  const { data: habilidades = [] } = useQuery({
    queryKey: ['skills', 'persona', id], queryFn: () => skillsApi.userSkills(id).then(r => r.data), retry: false, enabled: puedeAbrir('/skills', puede),
  })
  // La previsión de otro la ven los responsables; la propia, cada uno (guarda de `/resource-forecast/users/{id}`).
  const { data: prevision } = useQuery({
    queryKey: ['forecast-user', id, 'ficha'], queryFn: () => forecastApi.userDetail(id, { weeks: 4 }).then(r => r.data),
    retry: false, enabled: user?.id === id || puede('recursos.prevision'),
  })
  const proyectos = [...(prevision?.weeks ?? []).flatMap(w => w.breakdown).reduce((m, b) => {
    m.set(b.project_id, { nombre: b.project_name, horas: (m.get(b.project_id)?.horas ?? 0) + b.hours })
    return m
  }, new Map<string, { nombre: string; horas: number }>())]
  const verTareas = () => { onClose(); navigate(`/tasks?assignee=${encodeURIComponent(id)}`) }
  return (
    <FichaLateral titulo={t('fichas.persona')} cerrar={t('common.close')} tituloDeError={t('fichas.error_persona')} onClose={onClose} consulta={consulta}>
      {p => {
        const datos: DatoDeFicha[] = [
          { clave: 'puesto', etiqueta: t('fichas.puesto'), valor: p.job_title },
          { clave: 'departamento', etiqueta: t('fichas.departamento'), valor: p.department },
          { clave: 'externa', etiqueta: t('fichas.empresa_externa'), valor: p.external_company },
          { clave: 'correo', etiqueta: t('fichas.correo'), valor: p.email && <a href={`mailto:${p.email}`}>{p.email}</a> },
          { clave: 'telefono', etiqueta: t('fichas.telefono'), valor: p.phone && <a href={`tel:${p.phone}`}>{p.phone}</a> },
          { clave: 'responsable', etiqueta: t('fichas.responsable'), valor: p.manager_name && <EnlaceAFicha tipo="persona" id={p.manager_id} nombre={p.manager_name} /> },
        ].filter(d => d.valor)
        return (
          <>
            <div className="u-row-center-8">
              <Avatar name={p.full_name} size={44} url={p.avatar_url ?? undefined} />
              <h3 className="ds-ficha__resumen">{p.full_name}</h3>
              {p.is_active === false && <StatusBadge kind="neutral">{t('fichas.inactiva')}</StatusBadge>}
            </div>
            {datos.length > 0 && <SeccionDeFicha titulo={t('fichas.datos')}><DatosDeFicha datos={datos} /></SeccionDeFicha>}
            {prevision && (
              <SeccionDeFicha titulo={t('fichas.carga')}>
                <p>{t('fichas.carga_esta_semana', { pct: Math.round(prevision.weeks[0]?.load_pct ?? 0) })}</p>
                {proyectos.map(([pid, p]) => (
                  <div key={pid}><EnlaceAFicha tipo="proyecto" id={pid} nombre={p.nombre} /> · {fmtHours(p.horas)}</div>
                ))}
              </SeccionDeFicha>
            )}
            {habilidades.length > 0 && (
              <SeccionDeFicha titulo={t('fichas.habilidades')}>
                <div className="ficha-persona__acciones">
                  {habilidades.map(h => <StatusBadge key={h.skill_id} caps={false}>{h.skill_name}</StatusBadge>)}
                </div>
              </SeccionDeFicha>
            )}
            {puedeAbrir('/tasks', puede) && (
              <div className="ficha-persona__acciones">
                <Button variant="secondary" icon={<ListChecks />} onClick={verTareas}>{t('fichas.ver_tareas')}</Button>
              </div>
            )}
          </>
        )
      }}
    </FichaLateral>
  )
}
