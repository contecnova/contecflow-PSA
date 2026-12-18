/**
 * Configuración → Seguridad → Clasificación de la información (PENDIENTE 54,
 * docs/seguridad/clasificacion_de_la_informacion.md).
 *
 * Catálogo de niveles de la empresa encima de los cuatro de D6: los de D6 se personalizan (nombre, color, si se
 * exportan, si son de prototipo) y no se borran; los propios se crean con su base D6 y se borran si nadie los usa.
 * La base decide los efectos (exportación hasta el máximo de la empresa e IA externa hasta su tope).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import {
  Aviso, Button, Checkbox, Input, MarcaDeClasificacion, Section, Select, Spinner, StatusBadge, Tabla, Textarea,
  type ColumnaTabla,
} from '../../components/ui'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { claveLibre } from '../../lib/claves'
import { clasificacionApi, type NivelDeClasificacion, type NivelIn } from '../../services/api/certificar'

const CLAVE = ['clasificacion-admin']
const VACIO: NivelIn & { clave: string } = { clave: '', nombre: '', descripcion: '', base: 'confidencial', color: '',
  exportable: true, prototipo: false, activo: true }

export default function ClasificacionSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: CLAVE, queryFn: () => clasificacionApi.admin() })
  const [form, setForm] = useState<(NivelIn & { clave: string }) | null>(null)
  const [nuevo, setNuevo] = useState(false)
  const recargar = () => { qc.invalidateQueries({ queryKey: CLAVE }); qc.invalidateQueries({ queryKey: ['clasificacion-niveles'] }) }
  const guardar = useMutation({
    mutationFn: (f: NivelIn & { clave: string }) => {
      const clave = f.clave || claveLibre(f.nombre ?? '', (q.data?.niveles ?? []).map(n => n.clave), 20, 'nivel')
      return clasificacionApi.guardar(clave, f)
    },
    onSuccess: () => { toast.success(t('clasificacion.guardada')); setForm(null); recargar() },
    onError: e => toast.error(extractErr(e, t('clasificacion.err'))),
  })

  if (q.isLoading) return <Spinner label={t('clasificacion.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('clasificacion.err'))}</Aviso>
  const esD6 = (clave: string) => d.bases.includes(clave)

  const editar = (n: NivelDeClasificacion) => { setNuevo(false); setForm({ ...n, nombre: n.nombre ?? '', descripcion: n.descripcion ?? '' }) }
  const borrar = async (n: NivelDeClasificacion) => {
    if (!await confirmar({ title: t('clasificacion.borrar_titulo', { nivel: n.nombre ?? n.clave }),
      message: t(esD6(n.clave) ? 'clasificacion.restablecer_d' : 'clasificacion.borrar_d'),
      confirmLabel: t(esD6(n.clave) ? 'clasificacion.restablecer' : 'clasificacion.borrar'), danger: true })) return
    try { await clasificacionApi.borrar(n.clave); toast.success(t('clasificacion.guardada')); recargar() }
    catch (e) { toast.error(extractErr(e, t('clasificacion.err'))) }
  }

  const columnas: ColumnaTabla<NivelDeClasificacion>[] = [
    { key: 'marca', label: t('clasificacion.col_nivel'), render: (_: never, n) =>
      <MarcaDeClasificacion marca={{ clave: n.clave, nombre: n.nombre, base: n.base, color: n.color, prototipo: n.prototipo, efectiva: n.base }} /> },
    { key: 'base', label: t('clasificacion.col_base'), render: (_: never, n) => t(`documentos.clasif_${n.base}`) },
    { key: 'exporta', label: t('clasificacion.col_exporta'), render: (_: never, n) =>
      <StatusBadge kind={n.sale_en_exportaciones ? 'success' : 'neutral'}>{t(n.sale_en_exportaciones ? 'common.yes' : 'common.no')}</StatusBadge> },
    { key: 'uso', label: t('clasificacion.col_uso'), render: (_: never, n) => String(n.en_uso ?? 0) },
    { key: 'acciones', label: t('clasificacion.col_acciones'), render: (_: never, n) => (
      <div className="u-row-6">
        <Button size="sm" variant="secondary" onClick={() => editar(n)}>{t('clasificacion.editar')}</Button>
        {(n.propio || n.nombre || n.prototipo || !n.exportable) &&
          <Button size="sm" variant="ghost" onClick={() => { void borrar(n) }}>
            {t(esD6(n.clave) ? 'clasificacion.restablecer' : 'clasificacion.borrar')}</Button>}
      </div>) },
  ]

  return (
    <div className="u-stack-16">
      <Aviso tono="info">{t('clasificacion.explicacion', { maximo: t(`documentos.clasif_${d.max_exportacion}`) })}</Aviso>
      <Section title={t('clasificacion.niveles')}
        actions={<Button size="sm" icon={<Plus />} onClick={() => { setNuevo(true); setForm({ ...VACIO }) }}>{t('clasificacion.nuevo')}</Button>}>
        <Tabla etiqueta={t('clasificacion.niveles')} columnas={columnas} filas={d.niveles} />
      </Section>
      {form && (
        <Section title={nuevo ? t('clasificacion.nuevo') : t('clasificacion.editar_x', { nivel: form.nombre || t(`documentos.clasif_${form.base}`) })}>
          <div className="u-stack-10">
            <Input label={t('clasificacion.nombre')} required={!esD6(form.clave)} value={form.nombre ?? ''}
              hint={esD6(form.clave) ? t('clasificacion.nombre_d6_d') : undefined}
              onChange={e => setForm({ ...form, nombre: e.target.value })} />
            <Textarea label={t('clasificacion.descripcion')} value={form.descripcion ?? ''}
              onChange={e => setForm({ ...form, descripcion: e.target.value })} />
            {!esD6(form.clave) && (
              <Select label={t('clasificacion.col_base')} value={form.base ?? ''} hint={t('clasificacion.base_d')}
                onChange={e => setForm({ ...form, base: e.target.value })}
                options={d.bases.map(b => ({ value: b, label: t(`documentos.clasif_${b}`) }))} />
            )}
            <Select label={t('clasificacion.color')} value={form.color ?? ''}
              onChange={e => setForm({ ...form, color: e.target.value })}
              options={[{ value: '', label: t('clasificacion.color_defecto') },
                ...d.colores.map(c => ({ value: c, label: t(`clasificacion.color_${c}`) }))]} />
            <Checkbox label={t('clasificacion.exportable')} ayuda={t('clasificacion.exportable_d')} checked={!!form.exportable}
              onChange={m => setForm({ ...form, exportable: m })} />
            <Checkbox label={t('clasificacion.prototipo')} ayuda={t('clasificacion.prototipo_d')} checked={!!form.prototipo}
              onChange={m => setForm({ ...form, prototipo: m })} />
            <div className="u-row-6">
              <Button loading={guardar.isPending} disabled={!esD6(form.clave) && !form.nombre?.trim()} onClick={() => guardar.mutate(form)}>{t('clasificacion.guardar')}</Button>
              <Button variant="ghost" onClick={() => setForm(null)}>{t('clasificacion.cancelar')}</Button>
            </div>
          </div>
        </Section>
      )}
    </div>
  )
}
