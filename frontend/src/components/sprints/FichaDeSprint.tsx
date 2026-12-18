/**
 * Ficha de un sprint en cualquier estado (PENDIENTE 88): objetivo, fechas, cifras, tareas y retrospectiva.
 * PENDIENTE 90: con `onReordenar`, cada tarea se sube o se baja con botones (teclado y táctil, como `EditorDeMenu`);
 * el movimiento se anuncia en `aria-live` y el foco sigue a la tarea movida.
 */
import { useEffect, useRef, useState } from 'react'
import { ChevronDown, ChevronUp, MessageSquareText, Pencil } from 'lucide-react'
import type { SprintDelProyecto } from '../../services/api/tipos-proyectos'
import { Button, EmptyState, IconButton, StatusBadge } from '../ui'
import { Drawer } from '../ui/Drawer'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'

export default function FichaDeSprint({ sprint: s, onClose, onEditar, onRetro, onReordenar }: {
  sprint: SprintDelProyecto; onClose: () => void; onEditar?: () => void; onRetro: () => void
  /** Sin él (sin permiso o sprint cerrado), la lista es de solo lectura. */
  onReordenar?: (taskIds: string[]) => void
}) {
  const t = useAppT()
  const [anuncio, setAnuncio] = useState('')
  const [enfocar, setEnfocar] = useState<string | null>(null)
  const lista = useRef<HTMLUListElement | null>(null)
  const titulo = t('sprints.sprint_n_nombre', { n: s.number ?? '', name: s.name })
  const fecha = (f?: string | null) => (f ? fmtDate(f) : t('sprints.sin_fecha'))
  const tareas = s.tasks ?? []

  // Tras mover, el foco sigue en el botón de la tarea movida (en un extremo, en su compañero).
  useEffect(() => {
    if (!enfocar || !lista.current) return
    const [id, dir] = enfocar.split('|')
    const sel = (d: string) => lista.current?.querySelector<HTMLButtonElement>(`[data-enfoque="${CSS.escape(`${id}|${d}`)}"]`)
    const boton = sel(dir)
    if (boton && !boton.disabled) boton.focus()
    else sel(dir === 'subir' ? 'bajar' : 'subir')?.focus()
    setEnfocar(null)
  }, [enfocar, s.tasks])

  const mover = (desde: number, dir: 'subir' | 'bajar') => {
    const hasta = dir === 'subir' ? desde - 1 : desde + 1
    if (!onReordenar || hasta < 0 || hasta >= tareas.length) return
    const ids = tareas.map(x => x.id)
    const [movida] = ids.splice(desde, 1)
    ids.splice(hasta, 0, movida)
    onReordenar(ids)
    setAnuncio(t('sprints.tarea_movida', { nombre: tareas[desde].title, pos: hasta + 1, total: tareas.length }))
    setEnfocar(`${movida}|${dir}`)
  }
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
            {onReordenar && <div className="u-sr-only" aria-live="polite" role="status">{anuncio}</div>}
            <ul className="spr-ficha-tareas" ref={lista}>
              {tareas.map((x, i) => (
                <li key={x.id}>
                  <EnlaceAFicha tipo="tarea" id={x.id} codigo={x.code} nombre={x.title} />
                  <span className="u-row-center-8">
                    <StatusBadge kind={x.status === 'done' ? 'success' : x.status === 'blocked' ? 'danger' : 'neutral'} caps={false}>{t(`sprints.estado_${x.status}`, x.status ?? '')}</StatusBadge>
                    {onReordenar && (
                      <>
                        <IconButton ariaLabel={t('sprints.subir_tarea', { nombre: x.title })} disabled={i === 0} data-enfoque={`${x.id}|subir`}
                          onClick={() => mover(i, 'subir')}><ChevronUp size={14} /></IconButton>
                        <IconButton ariaLabel={t('sprints.bajar_tarea', { nombre: x.title })} disabled={i === tareas.length - 1} data-enfoque={`${x.id}|bajar`}
                          onClick={() => mover(i, 'bajar')}><ChevronDown size={14} /></IconButton>
                      </>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </SeccionDeFicha>
        </div>
      </div>
    </Drawer>
  )
}
