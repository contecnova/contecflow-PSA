/**
 * Configuración → Empresa → Almacenamiento (PENDIENTE 52, docs/ALMACENAMIENTO.md).
 *
 * Solo la administración de la empresa (`org.administrar`).
 * - Destino propio S3 compatible: bucket, región, endpoint y claves en el registro cifrado de la empresa (los secretos
 *   no vuelven nunca) con su prueba de conexión de verdad (bucket, escribir cifrado, leer y borrar).
 * - Dónde se escribe (plataforma o propio) y el cifrado en reposo. Pasar a propio exige la prueba buena tras el último
 *   cambio (lo impide el servidor, `almacen_sin_verificar`).
 * - Migraciones de los ficheros entre destinos con su progreso; reanudar una interrumpida o con fallos sigue desde su
 *   cursor. Lo que retiene un bloqueo legal no se toca. Migraciones por su código (MIG-0001), nunca por id.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRightLeft, RotateCcw } from 'lucide-react'
import {
  Aviso, Button, EmptyState, FormField, LoadBar, Section, Segmentado, Select, Spinner, StatusBadge, Tabla,
  type ColumnaTabla, type StatusBadgeKind,
} from '../../components/ui'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import {
  almacenApi, type AlmacenLocal, type EstadoDeMigracion, type MigracionDeAlmacen, type ModoDeAlmacen,
} from '../../services/api/almacen'
import { IntegrationProviderEditor } from './SettingsAdvancedSections'
import './AlmacenamientoSection.css'

const TONO: Record<EstadoDeMigracion, StatusBadgeKind> = {
  pendiente: 'info', en_curso: 'warning', terminada: 'success', interrumpida: 'orange', fallida: 'danger',
}
const ABIERTAS: EstadoDeMigracion[] = ['pendiente', 'en_curso']
const REANUDABLES: EstadoDeMigracion[] = ['interrumpida', 'fallida']
const CLAVE = ['settings-almacen']
/** Tipos de fichero con límite propio y texto en es/en/zh; uno configurado a mano se pinta como lo escribió la empresa. */
const TIPOS_CON_LIMITE = ['video', 'presentacion', 'documento', 'imagen', 'otro']

/**
 * PENDIENTE 76: aviso cuando la plataforma guarda en disco local (sin S3): uso frente a la cuota, aviso al pasar del
 * porcentaje configurado, error si está lleno y cómo migrar (`setup migrar-almacen-s3`).
 */
function AlmacenamientoLocal({ local }: { local: AlmacenLocal }) {
  const { t } = useAppLang()
  const tono = local.lleno ? 'peligro' : local.aviso ? 'aviso' : 'info'
  // Sin medida todavía (el recorrido va aparte y puede tardar): se dice, no se enseña un cero.
  const uso = local.usado_mb === null ? t('almacenLocal.midiendo') : local.cuota_mb
    ? t('almacenLocal.uso_de', { usado: local.usado_mb, cuota: local.cuota_mb, pct: local.pct ?? 0 })
    : t('almacenLocal.uso_sin_cuota', { usado: local.usado_mb })
  const limites = Object.entries(local.limites_mb)
  return (
    <Section title={t('almacenLocal.titulo')} subtitle={t('almacenLocal.subtitulo')}>
      <div className="almacen-panel">
        <Aviso tono={tono} titulo={t(local.lleno ? 'almacenLocal.lleno' : local.aviso ? 'almacenLocal.casi_lleno' : 'almacenLocal.en_local', { pct: local.aviso_pct })}>
          {t('almacenLocal.migrar')}
        </Aviso>
        <div>
          <p className="almacen-tenue">{uso}</p>
          {local.cuota_mb && local.usado_mb !== null ? <LoadBar value={local.usado_mb} max={local.cuota_mb} height={8} label={uso} /> : null}
        </div>
        {limites.length > 0 && (
          <p className="almacen-tenue">{t('almacenLocal.limites', {
            lista: limites.map(([tipo, mb]) => `${TIPOS_CON_LIMITE.includes(tipo) ? t(`almacenLocal.tipo_${tipo}`) : tipo} ${mb} MB`).join(' · '),
          })}</p>
        )}
      </div>
    </Section>
  )
}

export default function AlmacenamientoSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({
    queryKey: CLAVE,
    queryFn: () => almacenApi.estado(),
    // Con una migración abierta, el progreso se refresca solo.
    refetchInterval: consulta => consulta.state.data?.migraciones.some(m => ABIERTAS.includes(m.estado)) ? 3000 : false,
  })
  const guardar = useMutation({
    mutationFn: (cambios: Parameters<typeof almacenApi.guardar>[0]) => almacenApi.guardar(cambios),
    onSuccess: d => { qc.setQueryData(CLAVE, d); toast.success(t('almacen.guardado')) },
    onError: e => toast.error(extractErr(e, t('almacen.err'))),
  })
  const accion = async (hacer: () => Promise<unknown>) => {
    try { await hacer(); toast.success(t('almacen.hecho')) }
    catch (e) { toast.error(extractErr(e, t('almacen.err'))) }
    finally { qc.invalidateQueries({ queryKey: CLAVE }) }
  }

  if (q.isLoading) return <Spinner label={t('almacen.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('almacen.err'))}</Aviso>
  const abierta = d.migraciones.some(m => ABIERTAS.includes(m.estado))

  const migrar = async (destino: ModoDeAlmacen) => {
    if (!await confirmar({ title: t(`almacen.migrar_a_${destino}`), message: t('almacen.migrar_d'),
      confirmLabel: t('almacen.migrar') })) return
    await accion(() => almacenApi.migrar(destino))
  }

  const verificacion = d.verificado_en
    ? <StatusBadge kind={d.verificacion_ok ? 'success' : 'danger'}>
        {t(d.verificacion_ok ? 'almacen.prueba_ok' : 'almacen.prueba_fallo', { fecha: fmtDateTime(d.verificado_en) })}
      </StatusBadge>
    : <StatusBadge kind="neutral">{t('almacen.sin_probar')}</StatusBadge>

  const columnas: ColumnaTabla<MigracionDeAlmacen>[] = [
    { key: 'codigo', label: t('almacen.col_migracion') },
    { key: 'sentido', label: t('almacen.col_sentido'), render: (_: never, m) =>
      `${t(`almacen.modo_${m.origen}`)} → ${t(`almacen.modo_${m.destino}`)}` },
    { key: 'estado', label: t('almacen.col_estado'), render: (_: never, m) => (
      <span><StatusBadge kind={TONO[m.estado] ?? 'neutral'}>{t(`almacen.estado_${m.estado}`)}</StatusBadge>
        {m.error && <><br /><span className="almacen-tenue">{m.error}</span></>}</span>) },
    { key: 'progreso', label: t('almacen.col_progreso'), render: (_: never, m) => (
      <span>
        <progress className="almacen-progreso" max={100} value={m.porcentaje} aria-label={t('almacen.col_progreso')} />
        {` ${m.hechos}/${m.total}`}<br />
        <span className="almacen-tenue">{t('almacen.contadores', {
          copiados: m.copiados, omitidos: m.omitidos, retenidos: m.retenidos, fallidos: m.fallidos })}</span>
      </span>) },
    { key: 'fechas', label: t('almacen.col_fechas'), render: (_: never, m) => (
      <span>{fmtDateTime(m.created_at)}{m.terminada_en && <><br /><span className="almacen-tenue">{fmtDateTime(m.terminada_en)}</span></>}</span>) },
    { key: 'acciones', label: t('almacen.col_acciones'), render: (_: never, m) => !REANUDABLES.includes(m.estado) ? null : (
      <Button size="sm" variant="secondary" icon={<RotateCcw />} disabled={abierta}
        onClick={() => { void accion(() => almacenApi.reanudar(m.codigo)) }}>{t('almacen.reanudar')}</Button>) },
  ]

  return (
    <div className="almacen-panel">
      {d.local?.local && <AlmacenamientoLocal local={d.local} />}
      <Section title={t('almacen.destino')} subtitle={t('almacen.destino_d')}>
        <IntegrationProviderEditor provider="almacen_empresa" label={t('integraciones_prov.almacen_empresa')} />
        <div className="almacen-fila">{verificacion}
          {d.verificacion_detalle && !d.verificacion_ok && <span className="almacen-tenue">{d.verificacion_detalle}</span>}
        </div>
      </Section>

      <Section title={t('almacen.uso')} subtitle={t('almacen.uso_d')}>
        {!d.completo && <Aviso tono="info">{t('almacen.aviso_incompleto')}</Aviso>}
        <div className="almacen-fila">
          <FormField label={t('almacen.modo')}>
            <Segmentado aria-label={t('almacen.modo')} valor={d.modo}
              opciones={d.modos.map(m => ({ valor: m, etiqueta: t(`almacen.modo_${m}`) }))}
              onChange={v => guardar.mutate({ modo: v as ModoDeAlmacen })} />
          </FormField>
          <FormField label={t('almacen.cifrado')} hint={t('almacen.cifrado_d')}>
            <Select value={d.cifrado} onChange={e => guardar.mutate({ cifrado: e.target.value })}>
              {d.cifrados.map(c => <option key={c || 'bucket'} value={c}>{t(`almacen.cifrado_${c ? c.replace(':', '_') : 'bucket'}`)}</option>)}
            </Select>
          </FormField>
        </div>
      </Section>

      <Section title={t('almacen.migraciones')} subtitle={t('almacen.migraciones_d')}
        actions={<div className="almacen-fila">
          <Button size="sm" icon={<ArrowRightLeft />} disabled={abierta || !d.completo}
            onClick={() => { void migrar('propio') }}>{t('almacen.migrar_a_propio')}</Button>
          <Button size="sm" variant="secondary" icon={<ArrowRightLeft />} disabled={abierta || !d.completo}
            onClick={() => { void migrar('plataforma') }}>{t('almacen.migrar_a_plataforma')}</Button>
        </div>}>
        {d.migraciones.length === 0
          ? <EmptyState compacto title={t('almacen.sin_migraciones')} />
          : <Tabla etiqueta={t('almacen.migraciones')} columnas={columnas} filas={d.migraciones} />}
      </Section>
    </div>
  )
}
