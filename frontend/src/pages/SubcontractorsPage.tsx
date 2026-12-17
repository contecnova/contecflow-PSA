/**
 * SubcontractorsPage — subcontratistas, sus personas, asignaciones, horas y facturas.
 *
 * 16-11-2026: acción principal en la cabecera con icono (antes en el cuerpo con
 * "+" de texto); KPIs con KpiCard en .ds-grid-stats (antes centrados y con
 * cifra monoespaciada); el detalle ya tiene PageShell + PageHeader con migas
 * (antes se pintaba sin cabecera ni márgenes de página); pestañas con iconos;
 * vacíos con EmptyState e iconos lucide (antes 🤝👤📋🕐🧾); emojis de las
 * tarjetas y botones (📧👥✏🗑🏆🎉) cambiados por iconos lucide; estados con
 * StatusBadge y botones del kit.
 *
 * 19-11-2026 (proveedores y externalización, migración 189): alta con tipo
 * (persona freelance en un paso o empresa con modos), insignias de tipo, modos,
 * ciclo de vida y riesgo, KPIs del panorama y ficha con pestañas por tipo:
 * Resumen, Personas/Asignaciones/Horas (solo si tiene personas), Contratos y
 * precios, Servicios, Paquetes de trabajo, Consumo y facturación, Rendimiento y
 * Cumplimiento. Las pestañas nuevas viven en `pages/proveedores/`.
 *
 * PENDIENTE 28 (06-12-2026): filtro por rol de la ficha única de tercero (subcontrata, fabricante, entidad de
 * certificación, otro proveedor) con `?role=` de `GET /enterprise/subcontractors`.
 */
import { useState, useId } from 'react'
import { extractErr, fmtHours } from '../utils/helpers'
import { useToast } from '../context/ToastContext'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { enterpriseSubsApi, subcontractorsApi } from '../services/api'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Building2, CalendarClock, Clock, Coins, Handshake, HardHat, Mail, Pencil, Plus, Receipt, Scale, ShieldCheck, Trash2, UserRound, Users, X } from 'lucide-react'
import { Button, EmptyState, IconButton, KpiCard, Modal, PieDeModal, Spinner, useSort, SortableTH, CabeceraSinOrden, ViewToggle, Select, useErroresDeCampo, Input, Textarea } from '../components/ui'
import StatusBadge from '../components/ui/StatusBadge'
import { useAppT } from '../i18n/AppLangContext'
import { useOrgSettings } from '../hooks/useOrgSettings'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { proveedoresApi } from '../services/api/proveedores'
import { ROLES_DE_TERCERO, type RolDeTercero } from '../services/api/tipos-proveedores'
import { InsigniasDeProveedor, usePermisosDeProveedores } from './proveedores/comunes'
import AltaDeProveedor from './proveedores/AltaDeProveedor'
import './SubcontractorsPage.css'
import { type Sub, onKeyboardActivate } from './SubcontractorsComun'
import { SubDetail } from './SubcontractorsFicha'

// ── Página principal ──────────────────────────────────────────────────────────
export default function SubcontractorsPage() {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { currency, currencies: monedasDeLaEmpresa } = useOrgSettings()
  const fmtMoneda = useFormatoMoneda()
  const { gestionar } = usePermisosDeProveedores()
  const [idAbierto, abrirFicha, cerrarFicha] = useFichaEnUrl()
  const [showCreate, setShowCreate] = useState(false)

  const { data: dashboard } = useQuery({
    queryKey: ['sub-dashboard'],
    queryFn: () => enterpriseSubsApi.dashboard().then(r => r.data),
  })
  const [rol, setRol] = useState<RolDeTercero | ''>('')
  const { data: subs = [], isLoading } = useQuery<Sub[]>({
    queryKey: ['subcontractors', rol],
    queryFn: () => subcontractorsApi.list(rol ? { role: rol } : undefined).then(r => r.data),
  })
  // Panorama de proveedores (tipos, documentos, revisiones, estados de cuenta, previsión del mes).
  const { data: panorama } = useQuery({
    queryKey: ['suppliers', 'overview'],
    queryFn: () => proveedoresApi.panorama().then(r => r.data),
    retry: false,
  })
  // La ficha abierta (`?id=`) sale de la lista: clasificación, ciclo de vida y riesgo cambian desde la ficha.
  const selected = idAbierto ? subs.find(s => s.id === idAbierto) : undefined
  const [tipo, setTipo] = useState<'freelance' | 'company' | null>(null)
  const visibles = tipo ? subs.filter(s => (s.kind ?? 'company') === tipo) : subs
  const alternarTipo = (k: 'freelance' | 'company') => () => setTipo(x => (x === k ? null : k))

  const [showEdit, setShowEdit] = useState(false)
  const [editTarget, setEditTarget] = useState<Sub | null>(null)
  const [editForm, setEditForm] = useState<Record<string, string>>({})
  const [view, setView] = useState('grid')
  const { sort: subSort, setSort: setSubSort, sortedData: sortedSubs } = useSort<Sub>(visibles, 'name')

  const camposEdit = useErroresDeCampo()
  const msgEdit = (k: string) => camposEdit.de(k) ? <div className="u-field-error">{camposEdit.de(k)}</div> : null
  const { mutate: update, isPending: updating } = useMutation({
    onMutate: () => camposEdit.limpiar(),
    mutationFn: ({ id, ...d }: { id: string; [k: string]: unknown }) => subcontractorsApi.update(id, d),
    onSuccess: (_res) => {
      qc.invalidateQueries({ queryKey: ['subcontractors'] })
      setShowEdit(false)
      setEditTarget(null)
      toast.success(t('subcontractors.subcontratista_actualizado'))
    },
    onError: (e: unknown) => { if (!camposEdit.recoger(e)) toast.error(extractErr(e, t('common.error_update'))) },
  })
  const { mutate: remove } = useMutation({
    mutationFn: (id: string) => subcontractorsApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['subcontractors'] })
      qc.invalidateQueries({ queryKey: ['sub-dashboard'] })
      toast.success(t('subcontractors.subcontratista_eliminado'))
    },
    onError: e => toast.error(extractErr(e, t('common.error_delete'))),
  })

  const abrirEdicion = (s: Sub) => {
    setEditTarget(s)
    setEditForm({ name: s.name||'', company: s.company||'', email: s.email||'', phone: s.phone||'', country: s.country||'España', currency: s.currency||currency, vat_number: s.vat_number||'', notes: s.notes||'' })
    setShowEdit(true)
  }
  const confirmarEliminar = (s: Sub) =>
    openConfirmGlobal({ message: t('subcontractors.confirmar_eliminar', { name: s.name }), onConfirm: () => remove(s.id), danger: true })

  if (idAbierto && isLoading) return <PageShell><Spinner /></PageShell>
  if (selected) return <SubDetail key={selected.id} sub={selected} onBack={cerrarFicha} onCambio={() => void qc.invalidateQueries({ queryKey: ['subcontractors'] })} />

  return (
    <PageShell>
      <PageHeader icon={<HardHat />} title={t('subcontractors.title')} subtitle={t('subcontractors.subtitle')}
        actions={<>
          {gestionar && <Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('subcontractors.nuevo_subcontratista')}</Button>}
        </>} />

      <div className="u-stack-16">
      {/* KPIs */}
      {dashboard && (
        <div className="ds-grid-stats">
          <KpiCard icon={<Handshake />} label={t('subcontractors.kpi_activos')} value={dashboard.total_active_subs} />
          <KpiCard icon={<Clock />} label={t('subcontractors.hours_logged')} value={fmtHours(dashboard.total_hours_logged)} />
          <KpiCard icon={<Receipt />} label={t('subcontractors.kpi_facturas_pendientes')} value={dashboard.pending_invoices} warning={dashboard.pending_invoices > 0} />
        </div>
      )}
      {panorama && (
        <div className="ds-grid-stats">
          <KpiCard icon={<UserRound />} label={t('proveedores.kpi_freelance')} value={panorama.by_kind.freelance ?? 0} onClick={alternarTipo('freelance')} />
          <KpiCard icon={<Building2 />} label={t('proveedores.kpi_empresas')} value={panorama.by_kind.company ?? 0}
            sub={t('proveedores.kpi_modos', { personas: panorama.by_mode.staff_augmentation ?? 0, outsourcing: panorama.by_mode.outsourcing ?? 0, servicios: panorama.by_mode.managed_services ?? 0 })} onClick={alternarTipo('company')} />
          <KpiCard icon={<ShieldCheck />} label={t('proveedores.kpi_documentos')} value={panorama.documents_expired + panorama.documents_expiring}
            sub={t('proveedores.kpi_documentos_sub', { caducados: panorama.documents_expired, por_caducar: panorama.documents_expiring })}
            danger={panorama.documents_expired > 0} warning={panorama.documents_expiring > 0} />
          <KpiCard icon={<CalendarClock />} label={t('proveedores.kpi_revisiones')} value={panorama.reviews_overdue} warning={panorama.reviews_overdue > 0} />
          <KpiCard icon={<Scale />} label={t('proveedores.kpi_estados')} value={panorama.statements_pending_approval}
            sub={t('proveedores.kpi_disputados', { n: panorama.statements_disputed })} danger={panorama.statements_disputed > 0} />
          <KpiCard icon={<Coins />} label={t('proveedores.kpi_prevision_mes')} value={fmtMoneda(panorama.forecast_month, { moneda: panorama.currency })} />
        </div>
      )}

      {(subs.length > 0 || rol) && (
        <div className="sub-actions-bar">
          <Select label={t('subcontractors.filtro_rol')} id={`${idCampo}-rol`} value={rol}
            placeholder={t('subcontractors.todos_los_roles')}
            onChange={e => setRol(e.target.value as RolDeTercero | '')}
            options={ROLES_DE_TERCERO.map(r => ({ value: r, label: t(`proveedores.rol_${r}`) }))} />
          {tipo && <Button size="sm" variant="ghost" icon={<X />} onClick={() => setTipo(null)}>{t(tipo === 'freelance' ? 'proveedores.kpi_freelance' : 'proveedores.kpi_empresas')}</Button>}
          <ViewToggle view={view} onChange={setView} />
        </div>
      )}

      {isLoading ? (
        <Spinner />
      ) : subs.length === 0 && rol ? (
        <EmptyState icon={<Handshake />} title={t('subcontractors.sin_de_ese_rol')}
          description={t('subcontractors.sin_de_ese_rol_d', { rol: t(`proveedores.rol_${rol}`) })} />
      ) : subs.length === 0 ? (
        <EmptyState
          icon={<Handshake />}
          title={t('subcontractors.sin_subcontratistas')}
          description={t('subcontractors.vacio_descripcion')}
          action={gestionar ? <Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('subcontractors.nuevo_subcontratista')}</Button> : undefined}
        />
      ) : view === 'grid' ? (
        <div className="sub-grid">
          {sortedSubs.map(s => (
            <div key={s.id} onClick={() => abrirFicha(s.id)}
              role="button"
              tabIndex={0}
              onKeyDown={e => { if (e.target === e.currentTarget) onKeyboardActivate(e, () => abrirFicha(s.id)) }}
              className="ds-card sub-card"
            >
              <div className="sub-card-head">
                <div className="u-min0">
                  <div className="u-md-700">{s.name}</div>
                  {s.company && <div className="u-text2-xs">{s.company}</div>}
                </div>
              </div>
              <InsigniasDeProveedor sub={s} />
              {s.email && <div className="sub-mail"><Mail size={12} aria-hidden />{s.email}</div>}
              <div className="sub-card-meta">
                <Users size={12} aria-hidden />{t((s.worker_count || 0) === 1 ? 'subcontractors.n_persona' : 'subcontractors.n_personas', { n: s.worker_count || 0 })} · {t((s.assignment_count || 0) === 1 ? 'subcontractors.n_asignacion' : 'subcontractors.n_asignaciones', { n: s.assignment_count || 0 })}
              </div>
              {gestionar && (
              <div className="sub-card-actions">
                <Button size="sm" variant="secondary" icon={<Pencil />} onClick={e => { e.stopPropagation(); abrirEdicion(s) }}>
                  {t('subcontractors.edit')}
                </Button>
                <Button size="sm" variant="ghost" className="sub-borrar" icon={<Trash2 />} onClick={e => { e.stopPropagation(); confirmarEliminar(s) }}>
                  {t('subcontractors.delete')}
                </Button>
              </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className="ds-card ds-card--plano">
          <div className="sub-table-head">
            <SortableTH col="name" sort={subSort} onSort={setSubSort}>{t('subcontractors.col_empresa_nombre')}</SortableTH>
            <SortableTH col="code" sort={subSort} onSort={setSubSort}>{t('subcontractors.codigo')}</SortableTH>
            <SortableTH col="email" sort={subSort} onSort={setSubSort}>{t('subcontractors.email')}</SortableTH>
            <SortableTH col="worker_count" sort={subSort} onSort={setSubSort}>{t('subcontractors.kpi_personas')}</SortableTH>
            <SortableTH col="assignment_count" sort={subSort} onSort={setSubSort}>{t('subcontractors.kpi_asignaciones')}</SortableTH>
            <SortableTH col="is_active" sort={subSort} onSort={setSubSort}>{t('subcontractors.col_estado')}</SortableTH>
            <CabeceraSinOrden>{t('subcontractors.col_acciones')}</CabeceraSinOrden>
          </div>
          {sortedSubs.map(s => (
            <div key={s.id} className="sub-row"
              role="button"
              tabIndex={0}
              onKeyDown={e => { if (e.target === e.currentTarget) onKeyboardActivate(e, () => abrirFicha(s.id)) }}
              onClick={() => abrirFicha(s.id)}>
              <div>
                <div className="u-base-600">{s.name}</div>
                {s.company && <div className="u-text2-xs">{s.company}</div>}
                <InsigniasDeProveedor sub={s} compacto />
              </div>
              <span className="u-text2-mono-xs">{s.code || '—'}</span>
              <span className="u-text2-sm">{s.email || '—'}</span>
              <span className="u-sm">{s.worker_count || 0}</span>
              <span className="u-sm">{s.assignment_count || 0}</span>
              <span>
                <StatusBadge kind={s.is_active ? 'success' : 'danger'} caps={false}>
                  {s.is_active ? t('subcontractors.activo') : t('subcontractors.inactivo')}
                </StatusBadge>
              </span>
              <div className="sub-row-actions">
                {gestionar && <>
                <IconButton variante="caja" onClick={e => { e.stopPropagation(); abrirEdicion(s) }}
                  ariaLabel={t('subcontractors.editar_a', { name: s.name })} title={t('subcontractors.editar_a', { name: s.name })}><Pencil aria-hidden /></IconButton>
                <IconButton variante="caja" tono="peligro" onClick={e => { e.stopPropagation(); confirmarEliminar(s) }}
                  ariaLabel={t('subcontractors.eliminar_a', { name: s.name })} title={t('subcontractors.eliminar_a', { name: s.name })}><Trash2 aria-hidden /></IconButton>
                </>}
              </div>
            </div>
          ))}
        </div>
      )}

      {showCreate && <AltaDeProveedor onClose={() => setShowCreate(false)} onCreado={s => abrirFicha(s.id)} />}

      {showEdit && editTarget && (
        <Modal open title={t('subcontractors.editar_subcontratista')} onClose={() => { setShowEdit(false); setEditTarget(null) }}>
          <div className="ui-rejilla-campos">
            <Input error={camposEdit.de('name')} label={t('subcontractors.nombre_razon_social')} id={`${idCampo}-7`} value={editForm.name} onChange={e => setEditForm(f=>({...f,name:e.target.value}))} />
            <Input error={camposEdit.de('company')} label={t('subcontractors.empresa')} id={`${idCampo}-8`} value={editForm.company} onChange={e => setEditForm(f=>({...f,company:e.target.value}))} />
            <Input error={camposEdit.de('email')} label={t('subcontractors.email')} id={`${idCampo}-9`} type="email" value={editForm.email} onChange={e => setEditForm(f=>({...f,email:e.target.value}))} />
            <Input error={camposEdit.de('phone')} label={t('subcontractors.telefono')} id={`${idCampo}-10`} value={editForm.phone} onChange={e => setEditForm(f=>({...f,phone:e.target.value}))} />
            <Input error={camposEdit.de('vat_number')} label={t('subcontractors.nif_vat')} id={`${idCampo}-11`} value={editForm.vat_number} onChange={e => setEditForm(f=>({...f,vat_number:e.target.value}))} />
            <Select error={camposEdit.de('currency')} label={t('subcontractors.moneda')} placeholder={false} id={`${idCampo}-12`} value={editForm.currency} onChange={e => setEditForm(f=>({...f,currency:e.target.value}))}>
                {monedasDeLaEmpresa.map(c => <option key={c} value={c}>{c}</option>)}
              </Select>
          </div>
          <div className="u-mb-16">
            <Textarea label={t('subcontractors.notes')} id={`${idCampo}-13`} value={editForm.notes} onChange={e => setEditForm(f=>({...f,notes:e.target.value}))} />{msgEdit('notes')}
          </div>
          <PieDeModal>
            <Button variant="secondary" onClick={() => { setShowEdit(false); setEditTarget(null) }}>{t('common.cancel')}</Button>
            <Button onClick={() => update({id: editTarget.id, ...editForm})} loading={updating} disabled={!editForm.name || updating}>{t('subcontractors.save_changes')}</Button>
          </PieDeModal>
        </Modal>
      )}
      </div>
    </PageShell>
  )
}
