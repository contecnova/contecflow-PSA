/**
 * Pestaña «Externos y portales» de `/auditorias` (docs/AUDITORIAS.md §14, F5). Solo kit.
 *
 * - **Autoevaluaciones** (`auditorias.gestionar`): asignar un formulario publicado a proveedores o clientes (lo
 *   responden en su portal), seguir lo asignado fuera y, en las de un proveedor ya revisadas, pasarlas a su
 *   evaluación de riesgo de Proveedores (D-19: propuesta desde las etiquetas de riesgo que confirma una persona).
 * - **Enlaces de auditores externos** (`auditorias.administrar`): conceder (una auditoría o un plan; lectura o
 *   ejecución; días; código por correo), el enlace se ve UNA vez, revocar y ver el registro de cada acceso.
 * - **Configuración** (`auditorias.administrar`): código por correo obligatorio, plazo máximo e intentos.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, Copy, History, Link2, Plus, ShieldAlert, Users } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, Card, DateInput, EnlaceBoton, GrupoDeOpciones, Input, Modal, PieDeModal, Segmentado,
  Select, StatusBadge, Switch, Tabla,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate, fmtDateTime } from '../../utils/helpers'
import { audApi, CLAVES_AUD } from '../../services/api/auditorias'
import { certApi } from '../../services/api/certificaciones'
import { CLAVES_EXT, extApi } from '../../services/api/auditoriasExternos'
import { CLAVES_AUD_PLAN, audPlanApi } from '../../services/api/auditoriasPlanificacion'
import type { AccesoExterno, AsignadaFuera, ConfigExternos, RegistroDeAcceso } from '../../services/api/auditoriasExternos'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { EstadoAud, SemaforoAud, textoEn, useCatalogoAud } from './comun'

export default function Externos(): JSX.Element {
  const { puede } = useAuth()
  return (
    <div className="u-stack-16">
      {puede('auditorias.gestionar') && <Autoevaluaciones />}
      {puede('auditorias.administrar') && <Enlaces />}
      {puede('auditorias.administrar') && <Configuracion />}
    </div>
  )
}

// ── Autoevaluaciones de proveedores y clientes ───────────────────────────────

function Autoevaluaciones() {
  const t = useAppT()
  const [destino, setDestino] = useState('')
  const [asignar, setAsignar] = useState(false)
  const [riesgo, setRiesgo] = useState<AsignadaFuera | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_EXT.asignadas(destino), queryFn: () => extApi.asignadas(destino || undefined) })
  return (
    <Card>
      <div className="u-stack-12">
        <div className="u-row-between">
          <strong>{t('aud.ext_autoevaluaciones')}</strong>
          <Button icon={<Plus />} onClick={() => setAsignar(true)}>{t('aud.ext_asignar')}</Button>
        </div>
        <p className="frm-apagado">{t('aud.ext_autoevaluaciones_ayuda')}</p>
        <Segmentado aria-label={t('aud.ext_destino')} valor={destino} onChange={setDestino} opciones={[
          { valor: '', etiqueta: t('aud.origen_todos') }, { valor: 'proveedor', etiqueta: t('aud.ext_proveedores') },
          { valor: 'cliente', etiqueta: t('aud.ext_clientes') }, { valor: 'auditor', etiqueta: t('aud.ext_auditores') }]} />
        <Tabla<AsignadaFuera> etiqueta={t('aud.ext_autoevaluaciones')} filas={data} cargando={isLoading} claveDeFila={a => a.id}
          vacio={{ icono: <Users />, titulo: t('aud.ext_nada_asignado') }}
          columnas={[
            { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, a) => `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` },
            { key: 'destino', label: t('aud.ext_destino'), render: (_v, a) => `${t(`aud.ext_ejecutor_${a.ejecutor_externo}`)} · ${a.destino ?? '—'}` },
            { key: 'ventana_hasta', label: t('aud.ext_fecha_limite'), render: (_v, a) => fmtDate(a.ventana_hasta ?? a.fecha_prevista) },
            { key: 'estado', label: t('aud.estado'), render: (_v, a) => <EstadoAud valor={a.estado} /> },
            { key: 'semaforo', label: t('frm.semaforo'), render: (_v, a) => <SemaforoAud valor={a.semaforo} nota={a.nota} /> },
            { key: 'acciones', label: '', render: (_v, a) => (
              <AccionesDeFila>
                <EnlaceBoton to={`/auditorias/${a.id}`} variant="secondary">{t('aud.sc_abrir')}</EnlaceBoton>
                {a.ejecutor_externo === 'proveedor' && ['en_revision', 'cerrada'].includes(a.estado) && (
                  <Button variant="secondary" icon={<ShieldAlert />} onClick={() => setRiesgo(a)}>{t('aud.ext_riesgo')}</Button>)}
              </AccionesDeFila>) },
          ]} />
      </div>
      {asignar && <Asignar onClose={() => setAsignar(false)} />}
      {riesgo && <Riesgo auditoria={riesgo} onClose={() => setRiesgo(null)} />}
    </Card>
  )
}

function Asignar({ onClose }: { onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoAud()
  const [destino, setDestino] = useState<'proveedor' | 'cliente'>('proveedor')
  const [ids, setIds] = useState<string[]>([])
  const [plantilla, setPlantilla] = useState('')
  const [tipo, setTipo] = useState('autoevaluacion')
  const [fecha, setFecha] = useState('')
  const [titulo, setTitulo] = useState('')
  const { data: destinos = [] } = useQuery({ queryKey: CLAVES_EXT.destinos(destino), queryFn: () => extApi.destinos(destino) })
  const familias = destino === 'proveedor' ? ['proveedor', 'autoevaluacion'] : ['cliente', 'autoevaluacion']
  const tipos = (catalogo?.tipos ?? []).filter(x => familias.includes(x.familia))
  const guardar = useMutation({
    mutationFn: () => extApi.asignar({ destino, ids, tipo, plantilla_id: plantilla || undefined, titulo: titulo || undefined,
      fecha_prevista: fecha || undefined, ventana_hasta: fecha || undefined }),
    onSuccess: r => {
      void qc.invalidateQueries({ queryKey: CLAVES_EXT.todo })
      void qc.invalidateQueries({ queryKey: CLAVES_AUD.todo })
      toast.success(t('aud.ext_asignadas', { n: r.creadas.length }))
      if (r.sin_contactos.length) toast.error(t('aud.ext_sin_contactos', { lista: r.sin_contactos.join(', ') }))
      onClose()
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open size="lg" title={t('aud.ext_asignar')} subtitle={t('aud.ext_asignar_ayuda')} onClose={onClose}
      cambiosSinGuardar={ids.length > 0}>
      <div className="u-stack-12">
        <Segmentado aria-label={t('aud.ext_destino')} valor={destino} onChange={x => { setDestino(x as 'proveedor' | 'cliente'); setIds([]) }}
          opciones={[{ valor: 'proveedor', etiqueta: t('aud.ext_proveedores') }, { valor: 'cliente', etiqueta: t('aud.ext_clientes') }]} />
        <GrupoDeOpciones tipo="checkbox" leyenda={t('aud.ext_destinatarios')} valor={ids} onChange={setIds}
          opciones={destinos.map(d => ({ valor: d.id, titulo: d.nombre,
            ayuda: d.contactos ? t('aud.ext_n_contactos', { n: d.contactos }) : t('aud.ext_sin_contactos_corto') }))} />
        <Select label={t('aud.tipo')} value={tipo} onChange={e => setTipo(e.target.value)}
          options={tipos.map(x => ({ value: x.clave, label: textoEn(x.nombres, 'es') || x.clave }))} />
        <Select label={t('aud.formulario')} value={plantilla} onChange={e => setPlantilla(e.target.value)}
          options={[{ value: '', label: t('aud.ext_formulario_del_tipo') },
            ...(catalogo?.plantillas ?? []).map(p => ({ value: p.id, label: textoEn(p.nombres, 'es') || p.clave }))]} />
        <Input label={t('aud.titulo_col')} value={titulo} maxLength={300} onChange={e => setTitulo(e.target.value)} />
        <DateInput label={t('aud.ext_fecha_limite')} value={fecha} onChange={e => setFecha(e.target.value)} />
        <Aviso tono="info">{t('aud.ext_asignar_aviso')}</Aviso>
        <PieDeModal>
          <Button icon={<Plus />} disabled={!ids.length} loading={guardar.isPending} onClick={() => guardar.mutate()}>
            {t('aud.ext_asignar_n', { n: ids.length })}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Riesgo({ auditoria, onClose }: { auditoria: AsignadaFuera; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: CLAVES_EXT.riesgo(auditoria.id), queryFn: () => extApi.riesgo(auditoria.id) })
  const [criterios, setCriterios] = useState<Record<string, number> | null>(null)
  const actuales = criterios ?? data?.criterios ?? {}
  const crear = useMutation({
    mutationFn: () => extApi.crearRiesgo(auditoria.id, { criteria: actuales }),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVES_EXT.riesgo(auditoria.id) }); toast.success(t('aud.ext_riesgo_hecho')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  const criteriosTodos = ['data_access', 'criticality', 'dependency', 'financial', 'location', 'security']
  return (
    <Modal open size="md" title={`${auditoria.codigo} · ${t('aud.ext_riesgo')}`} subtitle={data?.proveedor.nombre} onClose={onClose}>
      <div className="u-stack-12">
        <Aviso tono="info">{t('aud.ext_riesgo_ayuda')}</Aviso>
        {data && data.evaluaciones.length > 0 && <Aviso tono="exito">{t('aud.ext_riesgo_ya')}</Aviso>}
        <div className="ui-rejilla-campos">
          {criteriosTodos.map(c => (
            <Input key={c} label={t(`aud.ext_criterio_${c}`)} type="number" min={1} max={5} value={actuales[c] ?? ''}
              hint={data?.detalle[c] ? t('aud.ext_cumplimiento', { pct: data.detalle[c].cumplimiento }) : t('aud.ext_sin_preguntas')}
              onChange={e => setCriterios(() => {
                const sig = { ...actuales }
                if (e.target.value === '') delete sig[c]
                else sig[c] = Math.max(1, Math.min(5, Number(e.target.value)))
                return sig
              })} />))}
        </div>
        {data && !data.se_puede && data.evaluaciones.length === 0 && <Aviso tono="aviso">{t('aud.ext_riesgo_no_se_puede')}</Aviso>}
        {data?.nivel && <StatusBadge kind="neutral" caps={false}>{t('aud.ext_nivel_propuesto', { nivel: data.nivel, score: data.score ?? '—' })}</StatusBadge>}
        <PieDeModal>
          <Button icon={<ShieldAlert />} disabled={!data?.se_puede || Object.keys(actuales).length === 0} loading={crear.isPending}
            onClick={() => crear.mutate()}>{t('aud.ext_riesgo_confirmar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Enlaces de auditores externos ────────────────────────────────────────────

function Enlaces() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const [conceder, setConceder] = useState(false)
  const [nuevo, setNuevo] = useState<AccesoExterno | null>(null)
  const [registro, setRegistro] = useState<AccesoExterno | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_EXT.accesos(), queryFn: () => extApi.accesos() })
  const revocar = useMutation({
    mutationFn: (id: string) => extApi.revocar(id),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVES_EXT.todo }); toast.success(t('aud.ext_revocado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const pedirRevocar = async (x: AccesoExterno) => {
    if (await confirmar({ title: t('aud.ext_revocar'), message: t('aud.ext_revocar_ayuda'), danger: true })) revocar.mutate(x.id)
  }
  return (
    <Card>
      <div className="u-stack-12">
        <div className="u-row-between">
          <strong>{t('aud.ext_enlaces')}</strong>
          <Button icon={<Link2 />} onClick={() => setConceder(true)}>{t('aud.ext_conceder')}</Button>
        </div>
        <p className="frm-apagado">{t('aud.ext_enlaces_ayuda')}</p>
        <Tabla<AccesoExterno> etiqueta={t('aud.ext_enlaces')} filas={data} cargando={isLoading} claveDeFila={x => x.id}
          vacio={{ icono: <Link2 />, titulo: t('aud.ext_sin_enlaces') }}
          columnas={[
            { key: 'auditor', label: t('aud.ext_auditor'), cabeceraDeFila: true },
            { key: 'auditoria', label: t('aud.ext_alcance'), render: (_v, x) => (x.auditoria ? <EnlaceAFicha tipo="auditoria" id={x.auditoria_id} nombre={x.auditoria} /> : x.plan ?? '—') },
            { key: 'modo', label: t('aud.ext_modo'), render: (_v, x) => t(`aud.ext_modo_${x.modo}`) },
            { key: 'hasta', label: t('aud.ext_hasta'), render: (_v, x) => fmtDateTime(x.hasta) },
            { key: 'vigente', label: t('aud.estado'), render: (_v, x) => (
              <StatusBadge kind={x.vigente ? 'success' : 'neutral'} caps={false}>
                {x.revocado_en ? t('aud.ext_revocado') : x.vigente ? (x.bloqueado_hasta ? t('aud.ext_bloqueado') : t('aud.ext_vigente')) : t('aud.ext_caducado')}
              </StatusBadge>) },
            { key: 'usos', label: t('aud.ext_usos'), alinear: 'derecha' },
            { key: 'acciones', label: '', render: (_v, x) => (
              <AccionesDeFila>
                <Button variant="secondary" icon={<History />} onClick={() => setRegistro(x)}>{t('aud.ext_registro')}</Button>
                {!x.revocado_en && <Button variant="secondary" icon={<Ban />} onClick={() => { void pedirRevocar(x) }}>{t('aud.ext_revocar')}</Button>}
              </AccionesDeFila>) },
          ]} />
      </div>
      {conceder && <Conceder onClose={() => setConceder(false)} onHecho={x => { setConceder(false); setNuevo(x) }} />}
      {nuevo && <EnlaceNuevo acceso={nuevo} onClose={() => setNuevo(null)} />}
      {registro && <Registro acceso={registro} onClose={() => setRegistro(null)} />}
    </Card>
  )
}

function Conceder({ onClose, onHecho }: { onClose: () => void; onHecho: (x: AccesoExterno) => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: auditores = [] } = useQuery({ queryKey: ['cert', 'auditores'], queryFn: certApi.auditores })
  const { data: auditorias = [] } = useQuery({ queryKey: CLAVES_AUD.lista({ origen: 'auditorias' }), queryFn: () => audApi.lista({ origen: 'auditorias' }) })
  const [auditor, setAuditor] = useState('')
  const [auditoria, setAuditoria] = useState('')
  // F6 (docs/AUDITORIAS.md §15.5): el alcance puede ser un PLAN (la API lo admitía desde F5; faltaba en pantalla).
  const [porPlan, setPorPlan] = useState<'auditoria' | 'plan'>('auditoria')
  const [plan, setPlan] = useState('')
  const { data: planes = [] } = useQuery({ queryKey: CLAVES_AUD_PLAN.planes({}), queryFn: () => audPlanApi.planes(),
    enabled: porPlan === 'plan' })
  const [modo, setModo] = useState('ejecucion')
  const [dias, setDias] = useState(7)
  const [codigo, setCodigo] = useState(false)
  const [idioma, setIdioma] = useState('')
  const guardar = useMutation({
    mutationFn: () => extApi.conceder({ auditor_id: auditor, ...(porPlan === 'plan' ? { plan_id: plan } : { auditoria_id: auditoria }),
      modo, dias, exige_codigo: codigo, idioma: idioma || undefined }),
    onSuccess: x => { void qc.invalidateQueries({ queryKey: CLAVES_EXT.todo }); onHecho(x) },
    onError: e => toast.error(extractErr(e)),
  })
  const abiertas = auditorias.filter(a => !['cerrada', 'anulada'].includes(a.estado))
  return (
    <Modal open size="md" title={t('aud.ext_conceder')} subtitle={t('aud.ext_conceder_ayuda')} onClose={onClose}>
      <div className="u-stack-12">
        <Select label={t('aud.ext_auditor')} value={auditor} onChange={e => setAuditor(e.target.value)} required
          options={[{ value: '', label: '—' }, ...auditores.filter(a => a.activo && !a.suprimido)
            .map(a => ({ value: a.id, label: `${a.nombre}${a.entidad ? ` · ${a.entidad}` : ''}` }))]} />
        <Segmentado aria-label={t('aud.ext_alcance')} valor={porPlan} onChange={v => setPorPlan(v as 'auditoria' | 'plan')} opciones={[
          { valor: 'auditoria', etiqueta: t('aud.ext_alcance_auditoria') }, { valor: 'plan', etiqueta: t('aud.ext_alcance_plan') }]} />
        {porPlan === 'auditoria'
          ? <Select label={t('aud.ext_alcance')} value={auditoria} onChange={e => setAuditoria(e.target.value)} required
            options={[{ value: '', label: '—' }, ...abiertas.map(a => ({ value: a.id, label: `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` }))]} />
          : <Select label={t('aud.ext_alcance_plan')} value={plan} onChange={e => setPlan(e.target.value)} required
            hint={t('aud.ext_alcance_plan_ayuda')}
            options={[{ value: '', label: '—' }, ...planes.filter(x => x.activo).map(x => ({ value: x.id, label: `${x.codigo} · ${x.nombre}` }))]} />}
        <Segmentado aria-label={t('aud.ext_modo')} valor={modo} onChange={setModo} opciones={[
          { valor: 'ejecucion', etiqueta: t('aud.ext_modo_ejecucion') }, { valor: 'lectura', etiqueta: t('aud.ext_modo_lectura') }]} />
        <Input label={t('aud.ext_dias')} type="number" min={1} max={365} value={dias} onChange={e => setDias(Number(e.target.value || 1))} />
        <Select label={t('aud.ext_idioma')} value={idioma} onChange={e => setIdioma(e.target.value)}
          options={[{ value: '', label: t('aud.ext_idioma_empresa') }, ...['es', 'en', 'fr', 'de', 'it', 'pt', 'pl', 'zh'].map(c => ({ value: c, label: c }))]} />
        <Switch label={t('aud.ext_exige_codigo')} checked={codigo} onChange={setCodigo} />
        <Aviso tono="info">{t('aud.ext_conceder_aviso')}</Aviso>
        <PieDeModal>
          <Button icon={<Link2 />} disabled={!auditor || (porPlan === 'plan' ? !plan : !auditoria)} loading={guardar.isPending}
            onClick={() => guardar.mutate()}>
            {t('aud.ext_conceder')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function EnlaceNuevo({ acceso, onClose }: { acceso: AccesoExterno; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const url = `${window.location.origin}${acceso.url ?? ''}`
  return (
    <Modal open size="md" title={t('aud.ext_enlace_creado')} onClose={onClose}>
      <div className="u-stack-12">
        <Aviso tono="aviso">{t('aud.ext_enlace_una_vez')}</Aviso>
        <Input label={t('aud.ext_enlace')} value={url} readOnly />
        <PieDeModal>
          <Button icon={<Copy />} onClick={() => { void navigator.clipboard?.writeText(url).then(() => toast.success(t('aud.ext_copiado'))) }}>
            {t('aud.ext_copiar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Registro({ acceso, onClose }: { acceso: AccesoExterno; onClose: () => void }) {
  const t = useAppT()
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_EXT.registro(acceso.id), queryFn: () => extApi.registro(acceso.id) })
  return (
    <Modal open size="lg" title={`${t('aud.ext_registro')} · ${acceso.auditor ?? ''}`} onClose={onClose}>
      <Tabla<RegistroDeAcceso> etiqueta={t('aud.ext_registro')} filas={data} cargando={isLoading} claveDeFila={(r, i) => `${r.en}-${i}`}
        vacio={{ icono: <History />, titulo: t('aud.ext_registro_vacio') }}
        columnas={[
          { key: 'en', label: t('aud.ext_cuando'), cabeceraDeFila: true, render: (_v, r) => fmtDateTime(r.en) },
          { key: 'recurso', label: t('aud.ext_que') },
          { key: 'detalle', label: t('aud.ext_detalle'), render: (_v, r) => r.detalle ?? '—' },
          { key: 'ip', label: 'IP', render: (_v, r) => r.ip ?? '—' },
        ]} />
    </Modal>
  )
}

// ── Configuración de externos ────────────────────────────────────────────────

function Configuracion() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: CLAVES_EXT.config, queryFn: extApi.config })
  const [d, setD] = useState<Partial<ConfigExternos> | null>(null)
  const actual = { ...(data ?? {}), ...(d ?? {}) } as Partial<ConfigExternos>
  const guardar = useMutation({
    mutationFn: () => extApi.guardarConfig(d ?? {}),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVES_EXT.config }); setD(null); toast.success(t('aud.guardado')) },
    onError: e => toast.error(extractErr(e)),
  })
  if (!data) return null
  return (
    <Card>
      <div className="u-stack-12">
        <strong>{t('aud.ext_configuracion')}</strong>
        <Switch label={t('aud.ext_cfg_codigo')} checked={!!actual.externos_codigo} onChange={v => setD(x => ({ ...(x ?? {}), externos_codigo: v }))} />
        <div className="ui-rejilla-campos">
          <Input label={t('aud.ext_cfg_max_dias')} type="number" min={1} max={365} value={actual.externos_max_dias ?? ''}
            onChange={e => setD(x => ({ ...(x ?? {}), externos_max_dias: Number(e.target.value || 1) }))} />
          <Input label={t('aud.ext_cfg_intentos')} type="number" min={1} max={20} value={actual.externos_intentos_max ?? ''}
            onChange={e => setD(x => ({ ...(x ?? {}), externos_intentos_max: Number(e.target.value || 1) }))} />
        </div>
        {/* PENDIENTE 37 (§17.4): auditoría in situ sola cuando una autoevaluación llega en rojo. */}
        <Switch label={t('aud.ext_cfg_in_situ_si_rojo')} checked={!!actual.in_situ_si_rojo}
          onChange={v => setD(x => ({ ...(x ?? {}), in_situ_si_rojo: v }))} />
        <div className="ui-rejilla-campos">
          <Input label={t('aud.ext_cfg_in_situ_dias')} type="number" min={1} max={365} value={actual.in_situ_dias ?? ''}
            hint={t('aud.ext_cfg_in_situ_dias_ayuda')} onChange={e => setD(x => ({ ...(x ?? {}), in_situ_dias: Number(e.target.value || 1) }))} />
        </div>
        <div className="frm-fila">
          <Button disabled={!d} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.guardar')}</Button>
        </div>
      </div>
    </Card>
  )
}
