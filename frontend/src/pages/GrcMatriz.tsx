// Pestaña Matriz de permisos de GRC. 23-11-2026: troceado de GrcPage sin cambio de comportamiento.
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from '../context/ToastContext'
import { grcApi } from '../services/api'
import type { MatrizDePermisos as PermMatrix } from '../services/api/tipos-grc'
import { Check, Loader2, RefreshCw, RotateCcw, X } from 'lucide-react'
import { Buscador, Button, Spinner, TablaSimple } from '../components/ui'
import { extractErr } from '../utils/helpers'
import { useAppT } from '../i18n/AppLangContext'
import { ACTIONS, type Role, moduleInfo, rolesDeReserva, usePermisos } from './GrcComun'

// ── Shared style atoms ────────────────────────────────────────────────────────

// ═══════════════════════════════════════════════════════════════════════════════
// 1. MATRIZ DE PERMISOS (wired to API)
// ═══════════════════════════════════════════════════════════════════════════════

export function MatrixTab({ roles }: { roles: Role[] }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [selRole, setSelRole] = useState('all')
  const [saving, setSaving] = useState<string | null>(null)
  const [filtro, setFiltro] = useState('')

  const { data, isLoading, refetch } = usePermisos()
  const matrix: PermMatrix = data?.matrix || {}
  const acciones = data?.actions || ACTIONS
  const modulos = (data?.modules || Object.keys(Object.values(matrix)[0] || {}))
    .map(moduleInfo(t))
    .filter(m => !filtro || `${m.id} ${m.label}`.toLowerCase().includes(filtro.toLowerCase()))
  // Las columnas son los roles que la matriz gobierna (los de la API); el
  // nombre y el color salen de los roles configurados si existen.
  const rolesDeLaMatriz: Role[] = (data?.roles || roles.map(r => r.id)).map(id =>
    roles.find(r => r.id === id) || rolesDeReserva(t).find(r => r.id === id) || { id, label: id, color: 'var(--text-2)' })

  const { mutate: resetMatrix, isPending: resetting } = useMutation({
    mutationFn: () => grcApi.seedPermissions(),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['grc-permissions'] }); toast.success(t('grc.matrix_reset_success')) },
    onError: e => toast.error(extractErr(e, t('grc.error'))),
  })

  const togglePerm = async (role: string, module: string, action: string, current: boolean) => {
    const key = `${role}/${module}/${action}`
    setSaving(key)
    try {
      await grcApi.updatePermission(role, module, action, { allowed: !current })
      qc.invalidateQueries({ queryKey: ['grc-permissions'] })
    } catch (e) {
      toast.error(extractErr(e, t('grc.error_save_permission')))
    } finally {
      setSaving(null)
    }
  }

  const displayRoles = selRole === 'all' ? rolesDeLaMatriz : rolesDeLaMatriz.filter((r: Role) => r.id === selRole)

  if (isLoading) return <Spinner />

  return (
    <div>
      <div className="grc-row">
        <div className="grc-barra-acciones">
          <span className="grc-label">{t('grc.role')}:</span>
          <Button size="sm" variant={selRole === 'all' ? 'primary' : 'secondary'} onClick={() => setSelRole('all')}>
            {t('grc.all')}
          </Button>
          {rolesDeLaMatriz.map(r => (
            <Button key={r.id} size="sm" variant={selRole === r.id ? 'primary' : 'secondary'} onClick={() => setSelRole(r.id)}>
              {r.label}
            </Button>
          ))}
        </div>
        <div className="u-row-8">
          <Buscador value={filtro} onChange={setFiltro} placeholder={t('pagina_grc.filtrar_modulos')}
            aria-label={t('pagina_grc.filtrar_modulos_2')} inputClassName="grc-page-buscador-refrescar" />
          <Button size="sm" variant="secondary" icon={<RefreshCw />} onClick={() => refetch()}>{t('grc.refresh')}</Button>
          <Button size="sm" variant="secondary" icon={<RotateCcw />} loading={resetting}
            onClick={() => { openConfirmGlobal({ message: t('grc.reset_confirm'), onConfirm: () => resetMatrix(), danger: true }) }}>
            {resetting ? t('grc.resetting') : t('grc.reset_to_default')}
          </Button>
        </div>
      </div>

      <div className="u-scroll-x">
        <TablaSimple claseTabla="grc-table">
          <thead>
            <tr className="grc-fila-cabecera-matriz">
              <th className="grc-th">{t('grc.module')}</th>
              {displayRoles.map(r => (
                <th key={r.id} colSpan={acciones.length}
                  className="grc-cabecera-columna-permiso grc-page-valor-coloreado" style={{ '--grc-page-color': r.color } as CSSProperties}>
                  {r.label}
                </th>
              ))}
            </tr>
            <tr className="u-border-b">
              <th aria-hidden="true" className="grc-cabecera-fija" />
              {displayRoles.map(r => acciones.map(a => (
                <th key={r.id + a} className="grc-cabecera-accion">
                  {t(`grc.action_${a}`)}
                </th>
              )))}
            </tr>
          </thead>
          <tbody>
            {modulos.map((mod, mIdx) => (
              <tr key={mod.id} className={`u-border-b ${mIdx % 2 === 0 ? 'grc-page-fila-alterna-oscura' : 'grc-page-fila-alterna-clara'}`}>
                <td className={`grc-td ${mIdx % 2 === 0 ? 'grc-page-fila-alterna-oscura' : 'grc-page-fila-alterna-clara'}`}>
                  {mod.label}
                </td>
                {displayRoles.map(role =>
                  acciones.map(action => {
                    const celda = matrix[role.id]?.[mod.id]?.[action];
                    const key = `${role.id}/${mod.id}/${action}`;
                    const isSaving = saving === key;
                    // Sin casilla: el módulo no tiene esa operación (nada que gobernar).
                    if (celda === undefined) return <td key={key} className="grc-celda-sin-permiso">—</td>;
                    const allowed = celda;
                    return (
                      <td
                        key={key}
                        className="grc-celda-permiso"
                        onClick={() => togglePerm(role.id, mod.id, action, allowed)}
                        title={`${role.label} · ${mod.label} · ${t(`grc.action_${action}`)}: ${allowed ? t('grc.allowed') : t('grc.denied')} — ${t('grc.click_to_change')}`}
                      >
                        <span className={`grc-icono-permiso ${isSaving ? 'grc-page-permiso-denegado' : 'grc-page-fila-opaca'}`}>
                          {isSaving ? <Loader2 size={14} className="grc-girando" aria-hidden />
                            : allowed ? <Check size={16} className="grc-permitido" aria-label={t('grc.allowed')} />
                            : <X size={16} className="grc-denegado" aria-label={t('grc.denied')} />}
                        </span>
                      </td>
                    );
                  })
                )}
              </tr>
            ))}
          </tbody>
        </TablaSimple>
      </div>

      <div className="grc-leyenda">
        <div className="grc-elemento-leyenda"><Check size={14} className="grc-permitido" aria-hidden /><span>{t('grc.allowed')}</span></div>
        <div className="grc-elemento-leyenda"><X size={14} className="grc-denegado" aria-hidden /><span>{t('grc.denied')}</span></div>
        <span className="grc-aviso-autoguardado">{t('grc.changes_auto_saved')}</span>
      </div>
    </div>
  )
}
