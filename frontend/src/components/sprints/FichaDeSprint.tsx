/** Ficha de un sprint en cualquier estado (PENDIENTE 88): objetivo, fechas, cifras, tareas y retrospectiva. */
import { MessageSquareText, Pencil } from 'lucide-react'
import type { SprintDelProyecto } from '../../services/api/tipos-proyectos'
import { Button, EmptyState, StatusBadge } from '../ui'
import { Drawer } from '../ui/Drawer'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'

export default function FichaDeSprint({ sprint: s, onClose, onEditar, onRetro }: {
  sprint: SprintDelProyecto; onClose: () => void; onEditar?: () => void; onRetro: () => void
}) {
  const t = useAppT()
  const titulo = t('sprints.sprint_n_nombre', { n: s.number ?? '', name: s.name })
  const fecha = (f?: string | null) => (f ? fmtDate(f) : t('sprints.sin_fecha'))
  const tareas = s.tasks ?? []
  const textos = [
    { clave: 'objetivo', etiqueta: t('sprints.objetivo_del_sprint'), valor: s.goal },
    { clave: 'bien', etiqueta: t('sprints.que_fue_bien'), valor: s.went_well },
    { clave: 'mejorar', etiqueta: t('sprints.a_mejorar'), valor: s.to_improve },
    { clave: 'acciones', etiqueta: t('sprints.acciones'), valor: s.action_items },
  ].filter(x => x.valor)
  return (
    <Drawer open onClose={onClose} ariaLabel={titulo} size="lg">
      <div className="ds-ficha">
        <header className="ds-row-between ds-ficha__cabecera">
          <h2 className="ds-ficha__titulo">{titulo}</h2>
          <Button size="sm" variant="ghost" onClick={onClose} data-cierra-dialogo="">{t('common.close')}</Button>
        </header>
        <div className="ds-ficha__cuerpo ds-stack-lg">
          <div className="u-wrap-center-8">
            {onEditar && <Button variant="secondary" icon={<Pencil />} onClick={onEditar}>{t('common.edit')}</Button>}
            <Button variant="secondary" icon={<MessageSquareText />} onClick={onRetro}>{t('sprints.retro')}</Button>
          </div>
          <DatosDeFicha datos={[
            { clave: 'fechas', etiqueta: t('sprints.fechas'), valor: `${fecha(s.start_date)} → ${fecha(s.end_date)}` },
            { clave: 'puntos', etiqueta: t('sprints.puntos'), valor: t('sprints.pts_planificados_completados', { p: s.planned_points || 0, c: s.completed_points || 0 }) },
            { clave: 'velocidad', etiqueta: t('sprints.velocity'), valor: s.velocity ?? '—' },
            ...textos,
          ]} />
          <SeccionDeFicha titulo={t('sprints.tareas_n', { n: tareas.length })}>
            {tareas.length === 0 && <EmptyState compacto title={t('sprints.sprint_sin_tareas')} />}
            <ul className="spr-ficha-tareas">
              {tareas.map(x => (
                <li key={x.id}>
                  <EnlaceAFicha tipo="tarea" id={x.id} codigo={x.code} nombre={x.title} />
                  <StatusBadge kind={x.status === 'done' ? 'success' : x.status === 'blocked' ? 'danger' : 'neutral'} caps={false}>{t(`sprints.estado_${x.status}`, x.status ?? '')}</StatusBadge>
                </li>
              ))}
            </ul>
          </SeccionDeFicha>
        </div>
      </div>
    </Drawer>
  )
}
