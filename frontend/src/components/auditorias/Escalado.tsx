/**
 * Auditorías F3 · Escalado (docs/AUDITORIAS.md §12.5): interruptores del planificador y del escalado, reglas de la
 * empresa (`ReglasDeLaEmpresa`) y de escalado (evento, tras cuántas horas, destino, condición y proceso BPM; `auditorias.administrar`) y registro de
 * escalados con su estado (resolver a mano con `auditorias.gestionar`). Los avisos van por el sistema común.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { BellRing, CheckCircle2, Plus, Trash2 } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Button, Card, GrupoDeOpciones, Input, Modal, PieDeModal, Segmentado, Select, SelectRico, StatusBadge,
  Switch, Tabla,
} from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_AUD_PLAN, audPlanApi } from '../../services/api/auditoriasPlanificacion'
import type { EscaladoAud, ReglaEscalado } from '../../services/api/auditoriasPlanificacion'
import { textoEn, useCatalogoAud, useOpcionesDePersonas } from './comun'
import { ReglasDeLaEmpresa } from './ReglasDeLaEmpresa'
import SoloLectura from '../fichas/SoloLectura'
import { humanizar } from '../../lib/legible'
import { puedeAbrir } from '../../permisos/navegacion'
import { CLAVES_AUD_IA, audIaApi } from '../../services/api/auditoriasIa'

const EVENTOS = ['auditoria_vencida', 'accion_vencida', 'nc_mayor', 'nota_roja']
const DESTINOS = ['responsable', 'auditado', 'nivel_superior', 'rol', 'usuario']
const ROLES = ['team_lead', 'pm', 'admin', 'employee', 'hr']

export default function Escalado() {
  const t = useAppT()
  const { lang } = useAppLang()
  const navegar = useNavigate()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const administra = puede('auditorias.administrar')
  const [abierta, setAbierta] = useState<ReglaEscalado | 'nueva' | null>(null)
  const [abiertos, setAbiertos] = useState('si')
  const { data: config } = useQuery({ queryKey: CLAVES_AUD_PLAN.configuracion, queryFn: audPlanApi.configuracion })
  const { data: reglas = [], isLoading } = useQuery({ queryKey: CLAVES_AUD_PLAN.reglas, queryFn: audPlanApi.reglas })
  const f = { solo_abiertos: abiertos === 'si' || undefined }
  const { data: escalados = [], isLoading: cargandoRegistro } = useQuery({ queryKey: CLAVES_AUD_PLAN.escalados(f), queryFn: () => audPlanApi.escalados(f) })
  const interruptor = useMutation({
    mutationFn: (d: Record<string, boolean>) => audPlanApi.guardarConfiguracion(d),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.configuracion }), onError: e => toast.error(extractErr(e)),
  })
  // F7 (D11, docs/AUDITORIAS.md §16.4): la IA de auditorías, opcional por empresa (apagada por defecto).
  const { data: ia } = useQuery({ queryKey: CLAVES_AUD_IA.configuracion, queryFn: audIaApi.configuracion })
  const interruptorIa = useMutation({
    mutationFn: (v: boolean) => audIaApi.guardarConfiguracion(v),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVES_AUD_IA.configuracion }), onError: e => toast.error(extractErr(e)),
  })
  const resolver = useMutation({
    mutationFn: (id: string) => audPlanApi.resolver(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.todo }), onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-16">
      <Card tamano="compacto">
        <div className="frm-fila">
          <Switch label={t('aud.esc_planificador_activo')} checked={!!config?.planificador_activo} disabled={!administra || !config}
            onChange={v => interruptor.mutate({ planificador_activo: v })} />
          <Switch label={t('aud.esc_escalado_activo')} checked={!!config?.escalado_activo} disabled={!administra || !config}
            onChange={v => interruptor.mutate({ escalado_activo: v })} />
          <Switch label={t('aud.ia_activada')} checked={!!ia?.ia_activada} disabled={!administra || !ia}
            ayuda={ia ? t(ia.hay_proveedor_local ? 'aud.ia_ayuda_con_local' : 'aud.ia_ayuda_sin_local',
              { tope: t(`aud.ia_nivel_${ia.tope_ia_externa}`) }) : undefined}
            onChange={v => interruptorIa.mutate(v)} />
        </div>
        {!administra && <p className="frm-apagado">{t('aud.solo_administra')}</p>}
      </Card>
      {administra && config && <ReglasDeLaEmpresa config={config} />}
      <div className="u-stack-12">
        <div className="frm-fila">
          <strong>{t('aud.esc_reglas')}</strong>
          {administra && <Button icon={<Plus />} onClick={() => setAbierta('nueva')}>{t('aud.esc_nueva_regla')}</Button>}
        </div>
        <Tabla<ReglaEscalado> etiqueta={t('aud.esc_reglas')} filas={reglas} cargando={isLoading} claveDeFila={r => r.id}
          onFila={setAbierta} vacio={{ icono: <BellRing />, titulo: t('aud.esc_sin_reglas') }}
          columnas={[
            { key: 'clave', label: t('aud.pl_nombre'), cabeceraDeFila: true, render: (_v, r) => textoEn(r.nombres, lang) || r.clave },
            { key: 'evento', label: t('aud.esc_evento'), render: (_v, r) => t(`aud.esc_evento_${r.evento}`) },
            { key: 'tras_horas', label: t('aud.esc_tras_horas'), alinear: 'derecha' },
            { key: 'destino', label: t('aud.esc_destino'), render: (_v, r) => t(`aud.esc_destino_${r.destino}`) },
            { key: 'proceso_bpm', label: t('aud.esc_proceso_bpm'), render: (_v, r) => <ProcesoBpm clave={r.proceso_bpm} /> },
            { key: 'activo', label: t('aud.estado'), render: (_v, r) => (
              <StatusBadge kind={r.activo ? 'success' : 'neutral'} caps={false}>{t(r.activo ? 'aud.pl_activo' : 'aud.pl_inactivo')}</StatusBadge>) },
          ]} />
      </div>
      <div className="u-stack-12">
        <BarraDeFiltros>
          <strong>{t('aud.esc_registro')}</strong>
          <Segmentado aria-label={t('aud.estado')} valor={abiertos} onChange={setAbiertos} opciones={[
            { valor: 'si', etiqueta: t('aud.esc_abiertos') }, { valor: 'no', etiqueta: t('aud.todos') }]} />
        </BarraDeFiltros>
        <Tabla<EscaladoAud> etiqueta={t('aud.esc_registro')} filas={escalados} cargando={cargandoRegistro} claveDeFila={e => e.id}
          onFila={e => { if (e.url) navegar(e.url) }} vacio={{ icono: <CheckCircle2 />, titulo: t('aud.esc_sin_escalados') }}
          columnas={[
            { key: 'en', label: t('aud.fecha'), cabeceraDeFila: true, render: (_v, e) => fmtDate(e.en) },
            { key: 'codigo', label: t('aud.codigo'), render: (_v, e) => e.codigo || '—' },
            { key: 'evento', label: t('aud.esc_evento'), render: (_v, e) => t(`aud.esc_evento_${e.evento}`) },
            { key: 'regla', label: t('aud.esc_regla'), render: (_v, e) => textoEn(e.regla_nombres, lang) || e.regla || '—' },
            { key: 'nivel', label: t('aud.esc_nivel'), alinear: 'derecha' },
            { key: 'destinatario', label: t('aud.esc_destinatario'), render: (_v, e) => e.destinatario || '—' },
            { key: 'bpm', label: t('aud.esc_proceso_bpm'), render: (_v, e) => e.bpm_instancia_id
              ? <StatusBadge kind="info" caps={false}>{t('aud.esc_bpm_abierto')}</StatusBadge> : <ProcesoBpm clave={e.proceso_bpm} /> },
            { key: 'resuelto_en', label: t('aud.estado'), render: (_v, e) => e.resuelto_en
              ? <StatusBadge kind="success" caps={false}>{t('aud.esc_resuelto', { fecha: fmtDate(e.resuelto_en) })}</StatusBadge>
              : <div className="frm-fila"><StatusBadge kind="warning" caps={false}>{t('aud.esc_abierto')}</StatusBadge>
                {puede('auditorias.gestionar') && <Button variant="secondary" loading={resolver.isPending} onClick={() => resolver.mutate(e.id)}>{t('aud.esc_resolver')}</Button>}</div> },
          ]} />
      </div>
      {abierta && <ModalRegla regla={abierta === 'nueva' ? null : abierta} onClose={() => setAbierta(null)} />}
    </div>
  )
}

/** El proceso BPM que abre el escalado, con enlace a su diagrama para quien puede verlo. */
function ProcesoBpm({ clave }: { clave?: string | null }) {
  const { puede } = useAuth()
  if (!clave) return <>—</>
  const ruta = `/bpm?proceso=${encodeURIComponent(clave)}`
  return puedeAbrir(ruta, puede) ? <Link to={ruta} onClick={e => e.stopPropagation()}>{humanizar(clave)}</Link> : <>{humanizar(clave)}</>
}

function ModalRegla({ regla, onClose }: { regla: ReglaEscalado | null; onClose: () => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const editable = useAuth().puede('auditorias.administrar')
  const { data: catalogo } = useCatalogoAud()
  const personas = useOpcionesDePersonas('').filter(o => o.valor)
  const [d, setD] = useState({
    clave: regla?.clave ?? '', es: regla?.nombres.es ?? '', en: regla?.nombres.en ?? '', zh: regla?.nombres.zh ?? '',
    evento: regla?.evento ?? 'auditoria_vencida', tras_horas: String(regla?.tras_horas ?? 24), destino: regla?.destino ?? 'responsable',
    destino_valor: regla?.destino_valor ?? '', proceso_bpm: regla?.proceso_bpm ?? '',
    nota_max: regla?.condicion?.nota_max !== undefined ? String(regla.condicion.nota_max) : '', activo: regla?.activo ?? true,
  })
  const [tipos, setTipos] = useState<string[]>(regla?.condicion?.tipos ?? [])
  const set = (k: keyof typeof d, v: string | boolean) => setD(x => ({ ...x, [k]: v }))
  const condicion = () => {
    const c: Record<string, unknown> = {}
    if (tipos.length) c.tipos = tipos
    if (d.evento === 'nota_roja' && d.nota_max !== '') c.nota_max = Number(d.nota_max)
    return c
  }
  const datos = () => ({
    ...(regla ? {} : { clave: d.clave }), nombres: { es: d.es, en: d.en, zh: d.zh }, evento: d.evento,
    tras_horas: Number(d.tras_horas || 0), destino: d.destino,
    destino_valor: ['rol', 'usuario'].includes(d.destino) ? d.destino_valor || null : null,
    proceso_bpm: d.proceso_bpm || null, condicion: condicion(), activo: d.activo,
  })
  const hecho = () => { qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.todo }); onClose() }
  const guardar = useMutation({
    mutationFn: () => regla ? audPlanApi.editarRegla(regla.id, datos()) : audPlanApi.crearRegla(datos()),
    onSuccess: hecho, onError: e => toast.error(extractErr(e)),
  })
  const borrar = useMutation({
    mutationFn: () => audPlanApi.borrarRegla(regla!.id),
    onSuccess: r => { toast.success(t(r.borrado ? 'aud.esc_regla_borrada' : 'aud.esc_regla_desactivada')); hecho() },
    onError: e => toast.error(extractErr(e)),
  })
  const completo = !!(d.es.trim() && d.en.trim() && d.zh.trim() && (regla || /^[a-z][a-z0-9_]{0,59}$/.test(d.clave)))
  return (
    <Modal open size="lg" title={regla ? textoEn(regla.nombres, lang) || regla.clave : t('aud.esc_nueva_regla')} onClose={onClose} cambiosSinGuardar={editable && completo}>
      <div className="u-stack-12">
        <SoloLectura si={!editable} className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Input label={t('aud.esc_clave')} value={d.clave} required disabled={!!regla} maxLength={60} hint={t('aud.esc_clave_ayuda')}
            onChange={e => set('clave', e.target.value.toLowerCase())} />
          {(['es', 'en', 'zh'] as const).map(i => <Input key={i} label={`${t('aud.pl_nombre')} (${i.toUpperCase()})`} value={d[i]} required maxLength={200}
            onChange={e => set(i, e.target.value)} />)}
          <Select label={t('aud.esc_evento')} value={d.evento} placeholder={false} onChange={e => set('evento', e.target.value)}
            options={EVENTOS.map(x => ({ value: x, label: t(`aud.esc_evento_${x}`) }))} />
          <Input label={t('aud.esc_tras_horas')} type="number" min={0} max={8784} value={d.tras_horas} onChange={e => set('tras_horas', e.target.value)} />
          <Select label={t('aud.esc_destino')} value={d.destino} placeholder={false} onChange={e => set('destino', e.target.value)}
            options={DESTINOS.map(x => ({ value: x, label: t(`aud.esc_destino_${x}`) }))} />
          {d.destino === 'rol' && <Select label={t('aud.lpa_rol')} value={d.destino_valor} placeholder={t('aud.lpa_sin_rol')}
            onChange={e => set('destino_valor', e.target.value)} options={ROLES.map(r => ({ value: r, label: t(`aud.lpa_rol_${r}`) }))} />}
          {d.destino === 'usuario' && <SelectRico label={t('aud.esc_destinatario')} valor={d.destino_valor} onChange={v => set('destino_valor', v)} opciones={personas} />}
          <Input label={t('aud.esc_proceso_bpm')} value={d.proceso_bpm} maxLength={60} hint={t('aud.esc_proceso_bpm_ayuda')}
            onChange={e => set('proceso_bpm', e.target.value.toLowerCase())} />
          {d.evento === 'nota_roja' && <Input label={t('aud.esc_nota_max')} type="number" min={0} max={1000} value={d.nota_max}
            hint={t('aud.esc_nota_max_ayuda')} onChange={e => set('nota_max', e.target.value)} />}
        </div>
        <GrupoDeOpciones tipo="checkbox" forma="lista" leyenda={t('aud.esc_solo_tipos')} valor={tipos} onChange={setTipos}
          opciones={(catalogo?.tipos ?? []).map(x => ({ valor: x.clave, titulo: textoEn(x.nombres, lang) || x.clave }))} />
        <Aviso tono="info">{t(`aud.esc_ayuda_${d.evento}`)}</Aviso>
        <Switch label={t('aud.pl_activo')} checked={!!d.activo} onChange={v => set('activo', v)} />
        </SoloLectura>
        <PieDeModal>
          {editable && <Button disabled={!completo} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.pl_guardar')}</Button>}
          {editable && regla && <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={async () => {
            if (await confirmar({ title: t('aud.esc_borrar_regla'), message: t('aud.esc_borrar_regla_ayuda'), danger: true, confirmLabel: t('aud.pl_borrar') })) borrar.mutate()
          }}>{t('aud.pl_borrar')}</Button>}
          <Button variant="secondary" onClick={onClose}>{t(editable ? 'aud.cancelar' : 'common.close')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
