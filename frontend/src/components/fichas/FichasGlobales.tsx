/** Pinta, encima de cualquier pantalla, la ficha pedida con `abrirFicha` (PENDIENTE 88). Vive en el marco. */
import { lazy, Suspense, useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { tasksApi } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { registrarAnfitrion, type FichaPedida } from './abrirFicha'

const DetalleDeTarea = lazy(() => import('../../pages/tareas/DetalleDeTarea').then(m => ({ default: m.TaskDetailModal })))
const FichaDePersona = lazy(() => import('./FichaDePersona'))

export default function FichasGlobales() {
  const [ficha, setFicha] = useState<FichaPedida | null>(null)
  useEffect(() => registrarAnfitrion(setFicha), [])
  if (!ficha) return null
  const cerrar = () => setFicha(null)
  return (
    <Suspense fallback={null}>
      {ficha.tipo === 'tarea'
        ? <FichaDeTarea key={ficha.id} id={ficha.id} onClose={cerrar} />
        : <FichaDePersona key={ficha.id} id={ficha.id} onClose={cerrar} />}
    </Suspense>
  )
}

export function FichaDeTarea({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  // Bajo `tasks`: al guardar la ficha se invalidan las tareas y esta se vuelve a leer.
  const { data, error } = useQuery({ queryKey: ['tasks', 'ficha', id], queryFn: () => tasksApi.get(id).then(r => r.data), retry: false })
  useEffect(() => {
    if (error) { toast.error(extractErr(error, t('fichas.error_tarea'))); onClose() }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- solo al fallar la lectura
  }, [error])
  return data ? <DetalleDeTarea task={data} open onClose={onClose} /> : null
}
