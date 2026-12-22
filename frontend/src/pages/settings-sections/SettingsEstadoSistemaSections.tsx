// Secciones de nivel de log y estado del sistema en Ajustes. 23-11-2026: troceado de SettingsAdvancedSections sin cambio de comportamiento.
import { useState, useEffect } from 'react'
import { useToast } from '../../context/ToastContext'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import SeccionDeAjustes from './SeccionDeAjustes'
import { settingsApi, type LogLevel, type SettingOut } from '../../services/api/settings'
import { StatusBadge, Cargando, EmptyState, Aviso, Tabla, Segmentado, Button } from '../../components/ui'
import { formatearBytes } from '../../components/analitica/comun'
import { AlertTriangle, BarChart3, Bot, FileText, Lock, MonitorSmartphone, Package, Phone, Plug, Server, ShieldAlert, Wrench, Zap } from 'lucide-react'

type VentanaConLogger = Window & { __contecflowLogger?: { setLevel: (level: string) => void } }

export function LogLevelSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const [backendLevel, setBackendLevel] = useState('')
  const [frontendLevel, setFrontendLevel] = useState(() => {
    // 23-11-2026: localStorage puede estar bloqueado (modo privado): se usa el nivel por defecto.
    let guardado: string | null = null
    try { guardado = localStorage.getItem('contecflow_log_level') } catch { /* accesorio: sin almacenamiento */ }
    return guardado || (import.meta.env.DEV ? 'debug' : 'warn')
  })
  const qc = useQueryClient()

  const { data: serverLevel, isLoading } = useQuery({
    queryKey: ['log-level'],
    queryFn: () => settingsApi.logLevel().then(r => r.data),
  })

  useEffect(() => {
    if (serverLevel?.contecflow) {
      setBackendLevel(String(serverLevel.contecflow).toUpperCase())
    }
  }, [serverLevel])

  const handleSetBackend = async (level = backendLevel) => {
    if (!level) return
    try {
      const lvl = String(level).toUpperCase()
      setBackendLevel(lvl)
      await settingsApi.setLogLevel({ level: lvl as LogLevel })
      toast.success(t('settingsadvanced.nivel_backend_cambiado_a_lvl', { lvl }))
      qc.invalidateQueries({ queryKey: ['log-level'] })
    } catch (e) {
      toast.error(extractErr(e, t('settingsadvanced.error_al_cambiar_nivel_de_log')))
    }
  }

  const handleSetFrontend = (level: string) => {
    setFrontendLevel(level)
    try { localStorage.setItem('contecflow_log_level', level) } catch { /* accesorio: sin almacenamiento, el nivel solo dura esta sesión */ }
    const logger = (window as VentanaConLogger).__contecflowLogger
    if (logger) logger.setLevel(level)
    toast.success(t('settingsadvanced.nivel_frontend_cambiado_a_level_activo_hasta', { level: level.toUpperCase() }))
  }

  const LEVELS = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']

  return (
    <SeccionDeAjustes icon={<FileText size={18} />} title={t('settingsadvanced.nivel_de_log')} description={t('settingsadvanced.controla_la_verbosidad_del_backend_y_frontend')}>
      <div className="seadse-rejilla-ajustes">
        <div className="ds-card">
          <div className="seadse-titulo-con-icono seadse-con-icono"><Server size={16} aria-hidden />{t('settingsadvanced.servidor_fastapi_uvicorn')}</div>
          <div className="seadse-descripcion-seccion">
            {t('settingsadvanced.cambia_el_nivel_en_tiempo_real_sin')}
          </div>
          {!isLoading && serverLevel && (
            <div className="seadse-mensaje-exito">
              {t('settingsadvanced.nivel_actual')} <strong>{serverLevel.contecflow}</strong>
            </div>
          )}
          <Segmentado aria-label={t('settingsadvanced.servidor_fastapi_uvicorn')} valor={backendLevel}
            onChange={l => handleSetBackend(l)} opciones={LEVELS.map(l => ({ valor: l, etiqueta: l }))} />
        </div>

        <div className="ds-card">
          <div className="seadse-titulo-con-icono seadse-con-icono"><MonitorSmartphone size={16} aria-hidden />{t('settingsadvanced.navegador_react_vite')}</div>
          <div className="seadse-descripcion-seccion">
            {t('settingsadvanced.controla_la_consola_del_navegador_se_guarda')}
          </div>
          <div className="seadse-mensaje-exito">
            {t('settingsadvanced.nivel_actual')} <strong>{frontendLevel.toUpperCase()}</strong>
          </div>
          <Segmentado aria-label={t('settingsadvanced.navegador_react_vite')} valor={frontendLevel.toUpperCase()}
            onChange={l => handleSetFrontend(l.toLowerCase())} opciones={['DEBUG', 'INFO', 'WARN', 'ERROR', 'SILENT'].map(l => ({ valor: l, etiqueta: l }))} />
        </div>
      </div>
    </SeccionDeAjustes>
  )
}

// ── Estado del sistema (admin debug) ──────────────────────────────────────────

// `label` es el identificador del grupo; el texto visible sale de `settingsadvanced.<label>`.
const SYSTEM_KEY_GROUPS = [
  { label: 'sys_bi',   icon: <BarChart3 size={16} />, prefixes: ['bi.phase', 'bi.smart_alerts', 'bi.governance', 'bi.collaboration', 'bi.platform'] },
  { label: 'sys_etl',  icon: <Plug size={16} />,      prefixes: ['bi.etl', 'bi.o365', 'bi.intelligence'] },
  { label: 'sys_voz',  icon: <Phone size={16} />,     prefixes: ['sd.voice'] },
  { label: 'sys_ml',   icon: <Bot size={16} />,       prefixes: ['sd.ml_', 'sd.feedback', 'sd.auto_resolution', 'sd.assignment'] },
  { label: 'sys_sd',   icon: <Wrench size={16} />,    prefixes: ['sd.'] },
  { label: 'sys_olap', icon: <Zap size={16} />,       prefixes: ['olap.', 'cache_'] },
]

const isInternalKey = (key: string | null | undefined) => {
  if (!key) return false
  const k = String(key).toLowerCase()
  if (k.includes('.')) return true
  if (k.startsWith('bi_') || k.startsWith('sd_') || k.startsWith('ml_')) return true
  if (k.startsWith('_') || k.startsWith('cache_') || k.startsWith('feedback_')) return true
  return false
}

const groupForKey = (key: string) => {
  const k = String(key).toLowerCase()
  for (const g of SYSTEM_KEY_GROUPS) {
    if (g.prefixes.some(p => k.startsWith(p))) return g.label
  }
  return 'grupo_otros'
}

/** Fila de `/settings/general`; el ámbito y la fecha solo llegan si el backend los añade. */
type FilaAjuste = SettingOut & { organization_id?: string | null; organizationId?: string | null; updated_at?: string | null }

const dedupeSettingsByKey = (rows: FilaAjuste[]) => {
  const byKey = new Map<string, FilaAjuste>()
  for (const row of rows || []) {
    const key = String(row?.key || '')
    if (!key) continue
    const current = byKey.get(key)
    if (!current) {
      byKey.set(key, row)
      continue
    }

    const currentOrg = current.organization_id ?? current.organizationId ?? null
    const nextOrg = row.organization_id ?? row.organizationId ?? null
    if (!currentOrg && nextOrg) {
      byKey.set(key, row)
      continue
    }

    const currentUpdated = String(current.updated_at || '')
    const nextUpdated = String(row.updated_at || '')
    if (nextUpdated > currentUpdated) {
      byKey.set(key, row)
    }
  }
  return Array.from(byKey.values())
}

function tryFormatValue(raw: unknown): string | null {
  if (raw == null || raw === '') return null
  if (typeof raw === 'object') {
    try { return JSON.stringify(raw, null, 2) } catch { /* accesorio: solo es el formato de lectura */ return String(raw) }
  }
  if (typeof raw !== 'string') return String(raw)
  const trimmed = raw.trim()
  if ((trimmed.startsWith('{') && trimmed.endsWith('}')) || (trimmed.startsWith('[') && trimmed.endsWith(']'))) {
    try {
      return JSON.stringify(JSON.parse(trimmed), null, 2)
    } catch {
      /* accesorio: no era JSON válido; se enseña el texto tal cual */
      return raw
    }
  }
  return raw
}

function SystemSettingItem({ setting }: { setting: FilaAjuste }) {
  const { t } = useAppLang()
  const [expanded, setExpanded] = useState(false)
  const formatted = tryFormatValue(setting.value)
  const isJson = formatted && (formatted.startsWith('{') || formatted.startsWith('['))
  const lineCount = formatted ? formatted.split('\n').length : 0
  const preview = formatted
    ? formatted.split('\n').slice(0, 3).join('\n') + (lineCount > 3 ? '\n…' : '')
    : '—'

  return (
    <div className="ds-card ds-card--compacto seadse-tarjeta-contenido">
      <div className="seadse-fila-extremos-centrada">
        <code className="ds-codigo seadse-codigo-clave">{setting.key}</code>
        <Button variant="link" aria-expanded={expanded} onClick={() => setExpanded(v => !v)}>{expanded ? t('settingsadvanced.ocultar') : t('settingsadvanced.ver_completo')}</Button>
      </div>
      {setting.description && (
        <div className="seadse-nota-ajuste">
          {setting.description}
        </div>
      )}
      <pre className={`ds-codigo ds-codigo--bloque ds-card ds-card--compacto settings-advanced-sections-json-vista ${expanded ? 'settings-advanced-sections-json-expandido' : 'settings-advanced-sections-json-recogido'}`}>{expanded ? (formatted || '—') : preview}</pre>
      <div className="seadse-detalle-ajuste">
        {isJson ? t('settingsadvanced.n_lineas_json', { n: lineCount }) : t('settingsadvanced.n_caracteres', { n: (setting.value || '').length })}
      </div>
    </div>
  )
}

// Revisión 2026-11: se mide el rol con el que conecta la aplicación, no solo
// que haya políticas: con un superusuario las políticas existen y no actúan.
function AislamientoEnLaBase() {
  const { t } = useAppLang()
  const { data } = useQuery<{ armed: boolean; role?: string; tables_with_rls?: number; tables_expected?: number; reason?: string | null }>({
    queryKey: ['db-isolation'],
    queryFn: () => settingsApi.dbIsolation().then(r => r.data),
  })
  if (!data) return null
  return (
    <Aviso className="seadse-aviso-superior" tono={data.armed ? 'exito' : 'aviso'}
      icono={data.armed ? <Lock size={14} aria-hidden="true" /> : <ShieldAlert size={14} aria-hidden="true" />}
      titulo={data.armed ? t('settingsadvanced.rls_armado') : t('settingsadvanced.rls_desarmado')}>
      <div className="seadse-valor-ajuste">
        {t('settingsadvanced.rls_detalle', { rol: data.role ?? '—', n: data.tables_with_rls ?? 0, total: data.tables_expected ?? 0 })}
        {data.reason ? ` · ${data.reason}` : ''}
      </div>
    </Aviso>
  )
}

// PENDIENTE 79, pieza 7 (14-12-2026): tamaño de la base por tabla y aviso de crecimiento
// (`CRECIMIENTO_UMBRAL_TABLA_MB`). Solo superadmin (la base es de todas las empresas): a los demás la petición les
// da 403 y el bloque no aparece. Las tablas sin nombre traducido se suman en «Otras tablas»: nunca el nombre técnico.
const SIN_NOMBRE = '\u0000'

function CrecimientoDeLaBaseBloque() {
  const { t } = useAppLang()
  const { data } = useQuery({
    queryKey: ['db-growth'],
    queryFn: () => settingsApi.dbGrowth().then(r => r.data),
    retry: false,
  })
  if (!data) return null
  if (!data.disponible) return <Aviso tono="info">{t('settingsadvanced.crecimiento_sqlite')}</Aviso>
  const conNombre: { nombre: string; bytes: number; filas: number; supera: boolean }[] = []
  const otras = { n: 0, bytes: 0, filas: 0, supera: false }
  for (const fila of data.tablas) {
    const nombre = (t as unknown as (c: string, r: string) => string)(`tablasDeLaBase.${fila.codigo}`, SIN_NOMBRE)
    if (nombre === SIN_NOMBRE) {
      otras.n += 1; otras.bytes += fila.bytes; otras.filas += fila.filas; otras.supera = otras.supera || fila.supera
    } else {
      conNombre.push({ nombre, bytes: fila.bytes, filas: fila.filas, supera: fila.supera })
    }
  }
  const filas = otras.n ? [...conNombre, { nombre: t('settingsadvanced.crecimiento_otras', { n: otras.n }), ...otras }] : conNombre
  const numero = new Intl.NumberFormat()
  return (
    <div className="seadse-pila-secciones">
      <strong className="seadse-con-icono"><Server size={14} aria-hidden /> {t('settingsadvanced.crecimiento_titulo')}</strong>
      <div className="u-text3-xs-mt2">
        {data.umbral_bytes
          ? t('settingsadvanced.crecimiento_total', { total: formatearBytes(data.total_bytes), umbral: formatearBytes(data.umbral_bytes) })
          : t('settingsadvanced.crecimiento_sin_umbral', { total: formatearBytes(data.total_bytes) })}
      </div>
      {data.superan > 0 && <Aviso tono="aviso">{t('settingsadvanced.crecimiento_supera', { n: data.superan })}</Aviso>}
      <Tabla
        etiqueta={t('settingsadvanced.crecimiento_titulo')}
        densidad="compacta"
        filas={filas}
        claveDeFila={f => f.nombre}
        columnas={[
          { key: 'nombre', label: t('settingsadvanced.crecimiento_tabla'), cabeceraDeFila: true,
            render: (_v: never, f) => (f.supera ? <StatusBadge kind="warning">{f.nombre}</StatusBadge> : f.nombre) },
          { key: 'bytes', label: t('settingsadvanced.crecimiento_tamano'), alinear: 'derecha', sinSalto: true,
            render: (_v: never, f) => formatearBytes(f.bytes) },
          { key: 'filas', label: t('settingsadvanced.crecimiento_filas'), alinear: 'derecha', sinSalto: true,
            render: (_v: never, f) => numero.format(f.filas) },
        ]}
      />
    </div>
  )
}

export function SystemStateSection() {
  const { t } = useAppLang()
  const { data: settings = [], isLoading } = useQuery<FilaAjuste[]>({
    queryKey: ['settings-general'],
    queryFn: () => settingsApi.general().then(r => r.data),
  })

  const internal = dedupeSettingsByKey((settings || []).filter(s => isInternalKey(s.key)))
  // Agrupar por grupo lógico
  const grouped: Record<string, FilaAjuste[]> = {}
  for (const s of internal) {
    const label = groupForKey(s.key)
    if (!grouped[label]) grouped[label] = []
    grouped[label].push(s)
  }
  const orderedGroups = SYSTEM_KEY_GROUPS.map(g => g.label).filter(l => grouped[l]?.length)
  if (grouped['grupo_otros']?.length) orderedGroups.push('grupo_otros')
  const groupMeta = Object.fromEntries(SYSTEM_KEY_GROUPS.map(g => [g.label, g]))

  return (
    <SeccionDeAjustes icon={<Wrench size={18} />} title={t('settingsadvanced.estado_del_sistema')} description={t('settingsadvanced.lectura_del_estado_interno_persistido_por_servicios')}>
      <AislamientoEnLaBase />
      <CrecimientoDeLaBaseBloque />
      {isLoading ? (
        <Cargando compacto />
      ) : internal.length === 0 ? <EmptyState compacto title={t('settingsadvanced.sin_estado_interno_registrado')} /> : (
        <div className="seadse-pila-secciones">
          <div className="ds-card ds-card--compacto seadse-tarjeta-advertencia">
            <strong className="u-warning seadse-con-icono"><AlertTriangle size={14} aria-hidden />{t('settingsadvanced.vista_de_solo_lectura')}</strong>{' '}
            {t('settingsadvanced.estos_blobs_son_estado_interno_de_servicios')}{' '}
            {t('settingsadvanced.editarlos_directamente_puede_romper_el_modulo_correspondiente')}
          </div>

          {orderedGroups.map(label => {
            const meta = groupMeta[label]
            const items = grouped[label]
            return (
              <div key={label}>
                <div className="seadse-fila-extremos-ajustes">
                  <div>
                    <div className="seadse-rotulo-grupo seadse-con-icono">{meta?.icon || <Package size={16} />} {t(`settingsadvanced.${label}`)}</div>
                    {meta && (
                      <div className="u-text3-xs-mt2">
                        {t(`settingsadvanced.${label}_desc`)}
                      </div>
                    )}
                  </div>
                  <StatusBadge>{items.length}</StatusBadge>
                </div>
                <div className="seadse-rejilla-ajustes-ancha">
                  {items.map((s, idx) => {
                    const orgScope = s.organization_id ?? s.organizationId ?? 'global'
                    return <SystemSettingItem key={`${s.key}::${orgScope}::${idx}`} setting={s} />
                  })}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </SeccionDeAjustes>
  )
}
