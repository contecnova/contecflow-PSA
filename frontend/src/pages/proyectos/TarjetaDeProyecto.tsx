/**
 * Tarjeta de proyecto (vista de tarjetas) y desplegable de estado.
 * Troceado de ProjectsPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Button, LoadBar, Pulsable } from '../../components/ui'
import { Pencil, ArrowRight, ChevronDown } from 'lucide-react'
import { EtiquetaDeCatalogo } from '../../components/catalogos/Catalogo'
import { useAuth } from '../../context/AuthContext'
import { useAppT } from '../../i18n/AppLangContext'
import { alpha } from '../../constants/theme'
import { useTono } from '../../hooks/useOrgSettings'
import { ETIQUETA_DE_RIESGO, PROJECT_STATUSES, estaTerminado } from './compartido'
import type { ProjectSummary } from './compartido'
import { fmtFijo } from '../../utils/helpers'

function StatusDropdown({ project, onUpdate }: { project: Pick<ProjectSummary, 'status'>; onUpdate: (s: string) => void }) {
  const traducir = useAppT()
  const [open, setOpen] = useState(false)
  const cfg: Record<string, { color: string }> = {
    planning:  { color: 'var(--text-2)' },
    active:    { color: 'var(--accent)' },
    paused:    { color: 'var(--warning)' },
    closed:    { color: 'var(--success)' },
    on_hold:   { color: 'var(--warning)' },
    completed: { color: 'var(--success)' },
    cancelled: { color: 'var(--text-3)' },
    archived:  { color: 'var(--text-3)' },
  }
  const c = cfg[project.status] || cfg.planning
  const etiqueta = PROJECT_STATUSES.find(s => s.value === project.status)

  return (
    <div className="prj-box">
      <Pulsable className="prj-btn-xs" aria-haspopup="listbox" aria-expanded={open} aria-label={traducir('proyectos_ui.cambiar_estado')}
        onClick={e => { e.stopPropagation(); setOpen(o => !o) }}
        style={{ '--prj-btn-xs-border': `1px solid ${alpha(c.color, '40')}`, '--prj-btn-xs-background': alpha(c.color, '15'), '--prj-btn-xs-color': c.color } as CSSProperties}
      >
        {etiqueta ? traducir(etiqueta.label) : project.status} <ChevronDown size={12} aria-hidden />
      </Pulsable>
      {open && (
        <>
          <div className="prj-capa-cierre" role="presentation" onMouseDown={e => { e.stopPropagation(); setOpen(false) }} />
          <div className="prj-menu-flotante">
            {PROJECT_STATUSES.map(s => (
              <Pulsable className={`prj-opcion-estado${project.status === s.value ? ' prj-opcion-estado--actual' : ''}`} key={s.value} onClick={e => { e.stopPropagation(); onUpdate(s.value); setOpen(false) }}>
                {traducir(s.label)}
              </Pulsable>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

/** El estado, solo para leer: quien no gestiona proyectos no lo cambia. */
function EstadoDeProyecto({ estado }: { estado: string }) {
  const traducir = useAppT()
  const etiqueta = PROJECT_STATUSES.find(s => s.value === estado)
  return <Badge label={estado} display={etiqueta ? traducir(etiqueta.label) : undefined} _color={undefined} />
}

/** El estado, con su desplegable para quien dirige proyectos y en solo lectura para los demás. */
export function EstadoEditable({ project, onUpdate }: { project: Pick<ProjectSummary, 'status'>; onUpdate: (s: string) => void }) {
  return useAuth().puede('proyectos.dirigir') ? <StatusDropdown project={project} onUpdate={onUpdate} /> : <EstadoDeProyecto estado={project.status} />
}

export function ProjectCard({ project, onClick, onStatusChange, onEdit }: { project: ProjectSummary; onClick: (p: ProjectSummary) => void; onStatusChange: (id: string, s: string) => void; onEdit: (p: ProjectSummary) => void }) {
  const traducir = useAppT()
  const tono = useTono()
  const gestiona = useAuth().puede('proyectos.dirigir')
  return (
    <div className="ds-card prj-tarjeta"
    >
      <div className="prj-row">
        <Pulsable className="prj-btn-ghost" onClick={() => onClick(project)}>
          <div className="ds-muted prj-text-xs-mono">{project.code}</div>
          <div className="prj-nombre-proyecto">{project.name}</div>
          {project.pm_name && <div className="ds-muted prj-text">{traducir('proyectos_ui.pm_nombre', { nombre: project.pm_name })}</div>}
          {project.department && <div className="ds-muted">{traducir('proyectos_ui.depto_nombre', { nombre: project.department })}</div>}
          {project.client_name && <div className="ds-muted">{traducir('proyectos_ui.cliente_nombre', { nombre: project.client_name })}</div>}
        </Pulsable>
        <div className="prj-stack">
          <EstadoEditable project={project} onUpdate={status => onStatusChange(project.id, status)} />
          {/* PENDIENTE 109: un solo indicador, el riesgo del proyecto (el mismo que la cifra «En riesgo», el filtro, la
              columna de la lista y las reglas de BPM). La previsión del modelo va a la ficha. Nada en los terminados. */}
          {!estaTerminado(project.status) && project.risk_level && (
            <Badge label={project.risk_level} display={ETIQUETA_DE_RIESGO[project.risk_level] ? traducir(ETIQUETA_DE_RIESGO[project.risk_level]) : undefined} _color={undefined} />
          )}
        </div>
      </div>

      <Pulsable className="prj-boton-tarjeta" onClick={() => onClick(project)}>
        <div className="prj-row-muted">
          <span><EtiquetaDeCatalogo catalogo="project-types" clave={project.project_type} /></span>
          <span>{traducir('proyectos_ui.pct_completado', { n: fmtFijo(project.progress_pct ?? 0, 0) })}</span>
        </div>
        <LoadBar value={project.progress_pct ?? 0} label={undefined} />
      </Pulsable>

      <div className="prj-cabecera-tarjeta">
        <Pulsable className="prj-boton-fila" onClick={() => onClick(project)}>
          <span className="ds-muted">{traducir('proyectos_ui.equipo')} <span className="u-text1">{project.team_size}</span></span>
          {project.budget_amount && (
            <span className={`prj-presupuesto-tarjeta${tono('presupuesto', project.budget_used_pct) === 'danger' ? ' prj-presupuesto-tarjeta--excedido' : ''}`}>
              {traducir('proyectos_ui.pct_presupuesto', { n: fmtFijo(project.budget_used_pct ?? 0, 0) })}
            </span>
          )}
        </Pulsable>
        <div className="u-row-6">
          <Link to={`/projects/${project.id}`} onClick={e => e.stopPropagation()} className="prj-enlace-ver">
            {traducir('proyectos_ui.ver')} <ArrowRight size={12} />
          </Link>
          {gestiona && (
            <Button variant="secondary" size="sm" icon={<Pencil />} onClick={e => { e.stopPropagation(); onEdit(project) }}>
              {traducir('common.edit')}
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}
