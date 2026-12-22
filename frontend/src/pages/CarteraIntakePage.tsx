/**
 * CarteraIntakePage — /portfolio/intake (rev. 173).
 *
 * Intake de propuestas → puntuación por criterios configurables → fases
 * (stage-gate, decididas por el motor de aprobaciones o, sin flujo, por admin
 * o PM) → proyecto. Cada propuesta enseña la capacidad que pide frente a la
 * libre del equipo en su ventana de fechas.
 *
 * 16-11-2026: pasada de diseño. Título = el del menú; el filtro de estado va
 * en una barra bajo la cabecera con el campo del kit; vacío con icono y botón;
 * tarjetas `ds-card`; el formulario usa Input del kit (antes campos propios
 * pequeños); el enlace «Ver proyecto» toma el color de acento, no el azul del
 * navegador.
 *
 * 19-11-2026: la pestaña «Configuración» (criterios y fases) vive en
 * Configuración → Proyectos y trabajo → Entrada a la cartera
 * (`/settings/cartera`, components/cartera/ConfigCartera.tsx). Aquí no hay
 * botón «Configurar» y `?tab=config` redirige allí.
 */
import { useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRightCircle, CheckCircle2, FolderPlus, Inbox, Plus, XCircle } from 'lucide-react'
import Page from '../components/ui/Page'
import { Button, ClientSelect, EmptyState, Input, Modal, PieDeModal, Spinner, StatusBadge, Select, TablaSimple, useErroresDeCampo, Textarea, Chip, UserSelect } from '../components/ui'
import FichaDePropuesta, { ConvertirPropuesta, KIND, sePuedeEditar } from '../components/cartera/FichaDePropuesta'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { carteraApi, portfolioApi, templatesApi, type Propuesta } from '../services/api'
import { useAppT } from '../i18n/AppLangContext'
import { useToast } from '../context/ToastContext'
import { useConfirm } from '../context/ConfirmContext'
import { useAuth } from '../context/AuthContext'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { extractErr, fmtDate } from '../utils/helpers'
import FiltroTipoDeCliente, { type TipoDeCliente } from '../components/FiltroTipoDeCliente'
import '../components/planificador/planificador.css'
import './CarteraIntakePage.css'

export default function CarteraIntakePage() {
  const t = useAppT()
  const [searchParams] = useSearchParams()
  const [editando, setEditando] = useState<Propuesta | 'nueva' | null>(null)
  // La configuración vive en Configuración (19-11-2026): los enlaces antiguos redirigen.
  if (searchParams.get('tab') === 'config') return <Navigate to="/settings/cartera" replace />
  return (
    <Page icon={<Inbox size={18} />} title={t('nav.portfolio_intake')} subtitle={t('cartera.subtitulo')}
      actions={<Button icon={<Plus />} onClick={() => setEditando('nueva')}>{t('cartera.nueva_propuesta')}</Button>}>
      <ListaDePropuestas onEditar={setEditando} onNueva={() => setEditando('nueva')} />
      {editando && <FormularioDePropuesta propuesta={editando === 'nueva' ? null : editando} onClose={() => setEditando(null)} />}
    </Page>
  )
}

function ListaDePropuestas({ onEditar, onNueva }: { onEditar: (p: Propuesta) => void; onNueva: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const { pedirTexto } = useConfirm()
  const qc = useQueryClient()
  const dinero = useFormatoMoneda()
  const gestiona = useAuth().puede('cartera.gestionar')
  const [estado, setEstado] = useState('')
  const [tipo, setTipo] = useState<TipoDeCliente>('')
  const [ficha, abrirFicha, cerrarFicha] = useFichaEnUrl()
  const [convirtiendo, setConvirtiendo] = useState<Propuesta | null>(null)
  const { data: propuestas = [], isLoading } = useQuery({
    queryKey: ['propuestas', estado, tipo],
    queryFn: () => carteraApi.propuestas(estado || undefined, tipo || undefined),
  })
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['propuestas'] }); qc.invalidateQueries({ queryKey: ['propuesta'] }) }
  const onError = (e: unknown) => toast.error(extractErr(e, t('cartera.error')))
  const enviar = useMutation({ mutationFn: (id: string) => carteraApi.enviar(id), onSuccess: () => { toast.success(t('cartera.enviada')); refrescar() }, onError })
  const decidir = useMutation({
    mutationFn: ({ id, ok, motivo }: { id: string; ok: boolean; motivo?: string }) => carteraApi.decidir(id, ok, motivo),
    onSuccess: refrescar, onError,
  })
  // Rechazar pide el motivo (opcional); cancelar el diálogo no rechaza.
  const rechazar = async (id: string) => {
    const motivo = await pedirTexto({ message: t('cartera.motivo') })
    if (motivo !== null) decidir.mutate({ id, ok: false, motivo: motivo.trim() || undefined })
  }

  return (
    <div className="u-stack-16">
      <div className="ds-toolbar">
        <Select suelto placeholder={false} className="ds-input cit-filtro" aria-label={t('cartera.filtrar_estado')} value={estado} onChange={e => setEstado(e.target.value)}>
          <option value="">{t('cartera.todos_los_estados')}</option>
          {Object.keys(KIND).map(k => <option key={k} value={k}>{t(`cartera.estado_${k}`)}</option>)}
        </Select>
        <FiltroTipoDeCliente className="ds-input cit-filtro" value={tipo} onChange={setTipo} />
      </div>
      {isLoading ? <Spinner /> : propuestas.length === 0 ? (
        <EmptyState icon={<Inbox />} title={t('cartera.sin_propuestas')} description={t('cartera.sin_propuestas_desc')}
          ctaLabel={t('cartera.nueva_propuesta')} onCta={onNueva} />
      ) : (
        <div className="ds-card cit-tabla-card plan-tabla-scroll">
          <TablaSimple claseTabla="plan-tabla">
            <thead>
              <tr>
                <th>{t('cartera.col_propuesta')}</th><th className="plan-num">{t('cartera.col_puntuacion')}</th>
                <th>{t('cartera.col_estado')}</th><th>{t('cartera.col_fase')}</th>
                <th className="plan-num">{t('cartera.col_presupuesto')}</th><th>{t('cartera.col_ventana')}</th><th><span className="u-sr-only">{t('common.col_acciones')}</span></th>
              </tr>
            </thead>
            <tbody>
              {propuestas.map(p => (
                  <tr key={p.id}>
                    <td>
                      <Chip activo={ficha === p.id} onClick={() => abrirFicha(p.id)}>{p.title}</Chip>
                      {p.client_name && <div className="plan-muted">{p.client_name}{p.client_kind === 'interno' ? ` · ${t('internos.filtro_internos')}` : ''}</div>}
                    </td>
                    <td className="plan-num">{p.score ?? '—'}</td>
                    <td><StatusBadge kind={KIND[p.status]}>{t(`cartera.estado_${p.status}`)}</StatusBadge></td>
                    <td>{p.current_gate ? `${p.gate_index + 1}/${p.gates_total} · ${p.current_gate.name}` : p.gates_total ? t('cartera.todas_superadas') : '—'}</td>
                    <td className="plan-num">{p.estimated_budget == null ? '—' : dinero(p.estimated_budget)}</td>
                    <td>{p.wanted_start ? `${fmtDate(p.wanted_start)} – ${fmtDate(p.wanted_end)}` : '—'}</td>
                    <td>
                      <span className="plan-row">
                        {sePuedeEditar(p) && <Button size="sm" variant="subtle" onClick={() => onEditar(p)}>{t('cartera.editar')}</Button>}
                        {['draft', 'in_progress'].includes(p.status) && <Button size="sm" icon={<ArrowRightCircle />} onClick={() => enviar.mutate(p.id)}>{t('cartera.enviar_a_fase')}</Button>}
                        {gestiona && p.status === 'in_review' && p.approval_status !== 'pending' && <>
                          <Button size="sm" variant="subtle" icon={<CheckCircle2 />} onClick={() => decidir.mutate({ id: p.id, ok: true })}>{t('cartera.aprobar_fase')}</Button>
                          <Button size="sm" variant="ghost" icon={<XCircle />} onClick={() => rechazar(p.id)}>{t('cartera.rechazar')}</Button>
                        </>}
                        {p.status === 'in_review' && p.approval_status === 'pending' && <span className="plan-muted">{t('cartera.en_bandeja')}</span>}
                        {gestiona && p.status === 'approved' && <Button size="sm" icon={<FolderPlus />} onClick={() => setConvirtiendo(p)}>{t('cartera.convertir')}</Button>}
                        {p.project_id && <Link className="cit-enlace" to={`/projects/${p.project_id}`}>{t('cartera.ver_proyecto')}</Link>}
                      </span>
                    </td>
                  </tr>
              ))}
            </tbody>
          </TablaSimple>
        </div>
      )}
      {ficha && <FichaDePropuesta id={ficha} onEditar={onEditar} onClose={cerrarFicha} />}
      {convirtiendo && <ConvertirPropuesta propuesta={convirtiendo} onClose={() => setConvirtiendo(null)} />}
    </div>
  )
}

function FormularioDePropuesta({ propuesta, onClose }: { propuesta: Propuesta | null; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: criterios = [] } = useQuery({ queryKey: ['cartera-criterios'], queryFn: carteraApi.criterios })
  const [f, setF] = useState({
    title: propuesta?.title ?? '', description: propuesta?.description ?? '',
    estimated_budget: propuesta?.estimated_budget ?? '', estimated_hours: propuesta?.estimated_hours ?? '',
    wanted_start: propuesta?.wanted_start ?? '', wanted_end: propuesta?.wanted_end ?? '',
    client_id: propuesta?.client_id ?? '', sponsor_id: propuesta?.sponsor_id ?? '',
    portfolio_id: propuesta?.portfolio_id ?? '', template_id: propuesta?.template_id ?? '',
  })
  const { data: carteras = [] } = useQuery({ queryKey: ['portfolios'], queryFn: () => portfolioApi.list().then(r => r.data) })
  const { data: plantillas = [] } = useQuery({ queryKey: ['project-templates'], queryFn: () => templatesApi.list().then(r => r.data) })
  const [roles, setRoles] = useState(propuesta?.roles_needed ?? [])
  const [notas, setNotas] = useState<Record<string, number>>(propuesta?.scores ?? {})
  const camposB = useErroresDeCampo()
  const msgB = (k: string) => camposB.de(k) ? <div className="u-field-error">{camposB.de(k)}</div> : null
  const guardar = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: () => {
      const cuerpo = {
        title: f.title.trim(), description: f.description || null,
        estimated_budget: f.estimated_budget === '' ? null : Number(f.estimated_budget),
        estimated_hours: f.estimated_hours === '' ? null : Number(f.estimated_hours),
        wanted_start: f.wanted_start || null, wanted_end: f.wanted_end || null,
        client_id: f.client_id || null, sponsor_id: f.sponsor_id || null, portfolio_id: f.portfolio_id || null, template_id: f.template_id || null,
        roles_needed: roles.filter(r => r.role.trim()), scores: notas,
      }
      return propuesta ? carteraApi.editarPropuesta(propuesta.id, cuerpo) : carteraApi.crearPropuesta(cuerpo)
    },
    onSuccess: () => { toast.success(t('cartera.guardada')); qc.invalidateQueries({ queryKey: ['propuestas'] }); qc.invalidateQueries({ queryKey: ['propuesta'] }); onClose() },
    onError: (e: unknown) => { camposB.recoger(e); toast.error(extractErr(e, t('cartera.error'))) },
  })
  const campo = (k: keyof typeof f, etiqueta: string, tipo = 'text') => (
    <Input label={etiqueta} type={tipo} value={String(f[k] ?? '')} onChange={e => setF(x => ({ ...x, [k]: e.target.value }))} />
  )
  return (
    <Modal open onClose={onClose} title={propuesta ? t('cartera.editar_propuesta') : t('cartera.nueva_propuesta')}>
      <form className="plan-stack" onSubmit={e => { e.preventDefault(); if (f.title.trim()) guardar.mutate() }}>
        <div className="ui-rejilla-campos plan-form">
          {campo('title', t('cartera.campo_titulo'))}
          {campo('estimated_budget', t('cartera.campo_presupuesto'), 'number')}
          {campo('estimated_hours', t('cartera.campo_horas'), 'number')}
          {campo('wanted_start', t('cartera.campo_inicio'), 'date')}
          {campo('wanted_end', t('cartera.campo_fin'), 'date')}
          <ClientSelect label={t('cartera.cliente')} value={f.client_id} onChange={id => setF(x => ({ ...x, client_id: id }))} />
          <UserSelect label={t('cartera.patrocinador')} value={f.sponsor_id} onChange={id => setF(x => ({ ...x, sponsor_id: id }))} />
          <Select label={t('cartera.cartera')} placeholder="—" value={f.portfolio_id} onChange={e => setF(x => ({ ...x, portfolio_id: e.target.value }))}
            options={carteras.map(c => ({ value: c.id, label: c.name }))} />
          <Select label={t('cartera.plantilla')} placeholder="—" value={f.template_id} onChange={e => setF(x => ({ ...x, template_id: e.target.value }))}
            options={plantillas.map(c => ({ value: c.id, label: c.name }))} />
        </div>
        <div className="ui-field">
          <Textarea label={t('cartera.campo_descripcion')} id="cit-descripcion" value={f.description} onChange={e => { camposB.limpiar('description'); setF(x => ({ ...x, description: e.target.value })) }} />{msgB('description')}
        </div>
        <div className="ds-card plan-stack">
          <h3 className="plan-card__titulo">{t('cartera.roles_que_pide')}</h3>
          {roles.map((r, i) => (
            <div key={i} className="plan-row">
              <Input inputClassName="ds-input cit-rol" aria-label={t('cartera.col_rol')} value={r.role} onChange={e => setRoles(rs => rs.map((x, j) => j === i ? { ...x, role: e.target.value } : x))} />{msgB('role')}
              <Input type="number" min={0} inputClassName="ds-input cit-num" aria-label={t('cartera.col_pedidas')} value={r.hours}
                onChange={e => setRoles(rs => rs.map((x, j) => j === i ? { ...x, hours: Number(e.target.value) } : x))} />{msgB('hours')}
              <Button size="sm" variant="ghost" onClick={() => setRoles(rs => rs.filter((_, j) => j !== i))}>{t('cartera.quitar')}</Button>
            </div>
          ))}
          <div><Button size="sm" variant="subtle" icon={<Plus />} onClick={() => setRoles(rs => [...rs, { role: '', hours: 0 }])}>{t('cartera.anadir_rol')}</Button></div>
        </div>
        {criterios.filter(c => c.is_active).length > 0 && (
          <div className="ds-card plan-stack">
            <h3 className="plan-card__titulo">{t('cartera.puntuacion')}</h3>
            {criterios.filter(c => c.is_active).map(c => (
              <label key={c.id} className="plan-row plan-row--between">
                <span>{c.name}{c.inverse ? ` · ${t('cartera.inverso')}` : ''} <span className="plan-muted">{t('cartera.peso', { n: c.weight })}</span></span>
                <input type="range" min={0} max={10} step={1} value={notas[c.id] ?? 0} aria-label={c.name}
                  onChange={e => setNotas(n => ({ ...n, [c.id]: Number(e.target.value) }))} />
                <span className="plan-num">{notas[c.id] ?? 0}</span>
              </label>
            ))}
          </div>
        )}
        <PieDeModal><Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button><Button type="submit" loading={guardar.isPending} disabled={!f.title.trim()}>{t('cartera.guardar')}</Button></PieDeModal>
      </form>
    </Modal>
  )
}
