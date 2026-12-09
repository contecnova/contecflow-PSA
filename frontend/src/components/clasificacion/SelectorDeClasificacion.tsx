/**
 * Nivel de clasificación de un proyecto o ticket (PENDIENTE 54, docs/seguridad/clasificacion_de_la_informacion.md).
 *
 * Pinta la marca del kit y, a quien tiene `clasificacion.asignar`, un selector con los niveles activos de la empresa
 * (por su nombre; nunca la clave técnica sola). El cambio va por código o número (`PUT /clasificacion/...`) y queda en
 * la auditoría del servidor.
 */
import { useMutation, useQuery } from '@tanstack/react-query'
import { MarcaDeClasificacion, Select, type MarcaDeClasificacionDatos } from '../ui'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { clasificacionApi } from '../../services/api/certificar'

interface Props {
  tipo: 'proyecto' | 'ticket'
  codigo: string
  marca: MarcaDeClasificacionDatos | null | undefined
  onCambio?: (marca: MarcaDeClasificacionDatos) => void
}

export default function SelectorDeClasificacion({ tipo, codigo, marca, onCambio }: Props) {
  const { t } = useAppLang()
  const toast = useToast()
  const { puede } = useAuth()
  const asigna = puede('clasificacion.asignar')
  const q = useQuery({ queryKey: ['clasificacion-niveles'], queryFn: () => clasificacionApi.niveles(), enabled: asigna,
    staleTime: 300_000 })
  const cambiar = useMutation({
    mutationFn: (nivel: string) => clasificacionApi.asignar(tipo, codigo, nivel || null),
    onSuccess: m => { toast.success(t('clasificacion.guardada')); onCambio?.(m) },
    onError: e => toast.error(extractErr(e, t('clasificacion.err'))),
  })
  if (!asigna) return <MarcaDeClasificacion marca={marca} />
  const opciones = [{ value: '', label: t('clasificacion.por_defecto') },
    ...(q.data ?? []).filter(n => n.activo).map(n => ({ value: n.clave, label: n.nombre || t(`documentos.clasif_${n.base}`) }))]
  return (
    <span className="u-row-6">
      <MarcaDeClasificacion marca={marca} />
      <Select suelto tamano="sm" aria-label={t('clasificacion.cambiar')} value={marca?.propia ? marca.clave : ''}
        disabled={cambiar.isPending} options={opciones} onChange={e => cambiar.mutate(e.target.value)} />
    </span>
  )
}
