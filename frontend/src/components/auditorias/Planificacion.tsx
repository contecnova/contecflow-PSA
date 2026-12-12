/**
 * Auditorías F3 · Planificación (docs/AUDITORIAS.md §12): programas anuales, planes recurrentes (RRULE, ámbitos,
 * auditores y estrategia, banco LPA), calendario del mes (rejilla común persona × día, con las ocurrencias aún no
 * generadas; F6: también por semana y reprogramar arrastrando) y cumplimiento del plan (a tiempo, tarde, vencidas,
 * pendientes). Escribir pide `auditorias.gestionar`;
 * el servidor decide el resto. Solo kit; la rejilla de formularios con tokens está en `Auditorias.css`.
 */
import { useMemo, useState } from 'react'
import type { DragEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { CalendarClock, CalendarDays, CalendarRange, CheckCircle2, Clock, FolderKanban, Play, Plus, Trash2 } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Button, Card, Cargando, DateInput, GrupoDeOpciones, Input, KpiCard, Modal, NavegadorDeMes,
  NavegadorDeSemana, PieDeModal, RejillaPersonaDia, Segmentado, Select, SelectRico, StatusBadge, Switch, Tabla, Textarea,
  columnasDeDias, lunesDe, rangoDeLaSemana, rangoDelMes,
} from '../ui'
import type { FilaDeRejilla } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { audApi } from '../../services/api/auditorias'
import type { ResumenAud } from '../../services/api/auditorias'
import { CLAVES_AUD_PLAN, audPlanApi } from '../../services/api/auditoriasPlanificacion'
import type { GrupoCumplimiento, PlanAud, ProgramaAud } from '../../services/api/auditoriasPlanificacion'
import { EstadoAud, textoEn, useCatalogoAud, useOpcionesDePersonas } from './comun'

type Vista = 'programas' | 'planes' | 'calendario' | 'cumplimiento'

export default function Planificacion() {
  const t = useAppT()
  const [vista, setVista] = useState<Vista>('planes')
  return (
    <div className="u-stack-16">
      <Segmentado aria-label={t('aud.planificacion')} valor={vista} onChange={v => setVista(v as Vista)} opciones={[
        { valor: 'programas', etiqueta: t('aud.pl_programas') }, { valor: 'planes', etiqueta: t('aud.pl_planes') },
        { valor: 'calendario', etiqueta: t('aud.pl_calendario') }, { valor: 'cumplimiento', etiqueta: t('aud.pl_cumplimiento') }]} />
      {vista === 'programas' && <Programas />}
      {vista === 'planes' && <Planes />}
      {vista === 'calendario' && <Calendario />}
      {vista === 'cumplimiento' && <Cumplimiento />}
    </div>
  )
}

const TONO_PROGRAMA = { borrador: 'neutral', aprobado: 'info', en_curso: 'accent', cerrado: 'success' } as const

function EstadoPrograma({ valor }: { valor: string }) {
  const t = useAppT()
  return <StatusBadge kind={TONO_PROGRAMA[valor as keyof typeof TONO_PROGRAMA] ?? 'neutral'} caps={false}>{t(`aud.pl_estado_${valor}`)}</StatusBadge>
}

// ── Programas ────────────────────────────────────────────────────────────────

function Programas() {
  const t = useAppT()
  const { puede } = useAuth()
  const gestiona = puede('auditorias.gestionar')
  const [abierto, setAbierto] = useState<ProgramaAud | 'nuevo' | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_AUD_PLAN.programas(), queryFn: () => audPlanApi.programas() })
  return (
    <div className="u-stack-12">
      {gestiona && <div className="frm-fila"><Button icon={<Plus />} onClick={() => setAbierto('nuevo')}>{t('aud.pl_nuevo_programa')}</Button></div>}
      <Tabla<ProgramaAud> etiqueta={t('aud.pl_programas')} filas={data} cargando={isLoading} claveDeFila={p => p.id} ordenable
        onFila={p => setAbierto(p)} vacio={{ icono: <FolderKanban />, titulo: t('aud.pl_sin_programas') }}
        columnas={[
          { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true },
          { key: 'nombre', label: t('aud.pl_nombre') },
          { key: 'anio', label: t('aud.pl_anio'), render: (_v, p) => p.anio ?? '—' },
          { key: 'estado', label: t('aud.estado'), render: (_v, p) => <EstadoPrograma valor={p.estado} /> },
          { key: 'planes', label: t('aud.pl_planes'), alinear: 'derecha' },
          { key: 'auditorias', label: t('aud.auditorias'), alinear: 'derecha', render: (_v, p) => `${p.hechas} / ${p.auditorias}` },
          { key: 'responsable', label: t('aud.responsable'), render: (_v, p) => p.responsable || '—' },
        ]} />
      {abierto && <ModalPrograma programa={abierto === 'nuevo' ? null : abierto} gestiona={gestiona} onClose={() => setAbierto(null)} />}
    </div>
  )
}

function ModalPrograma({ programa, gestiona, onClose }: { programa: ProgramaAud | null; gestiona: boolean; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const personas = useOpcionesDePersonas(t('aud.sin_asignar'))
  const [d, setD] = useState({
    nombre: programa?.nombre ?? '', anio: String(programa?.anio ?? new Date().getFullYear()), objetivos: programa?.objetivos ?? '',
    riesgos: programa?.riesgos ?? '', alcance: programa?.alcance ?? '', responsable_id: programa?.responsable_id ?? '',
  })
  const set = (k: keyof typeof d, v: string) => setD(x => ({ ...x, [k]: v }))
  const cerrado = programa?.estado === 'cerrado'
  const datos = () => ({ ...d, anio: d.anio ? Number(d.anio) : null, responsable_id: d.responsable_id || null })
  const hecho = () => { qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.todo }); onClose() }
  const guardar = useMutation({
    mutationFn: () => programa ? audPlanApi.editarPrograma(programa.id, datos()) : audPlanApi.crearPrograma(datos()),
    onSuccess: hecho, onError: e => toast.error(extractErr(e)),
  })
  const estado = useMutation({
    mutationFn: (nuevo: string) => audPlanApi.estadoPrograma(programa!.id, nuevo),
    onSuccess: hecho, onError: e => toast.error(extractErr(e)),
  })
  const soloLectura = !gestiona || cerrado
  return (
    <Modal open size="lg" title={programa ? `${programa.codigo} · ${programa.nombre}` : t('aud.pl_nuevo_programa')} onClose={onClose}
      cambiosSinGuardar={!soloLectura && !!d.nombre}>
      <div className="u-stack-12">
        {programa && <div className="frm-fila"><EstadoPrograma valor={programa.estado} />
          {programa.aprobado_por && <span className="frm-apagado">{t('aud.pl_aprobado_por', { quien: programa.aprobado_por, fecha: fmtDate(programa.aprobado_en) })}</span>}</div>}
        <div className="ui-rejilla-campos">
          <Input label={t('aud.pl_nombre')} value={d.nombre} required maxLength={300} disabled={soloLectura} onChange={e => set('nombre', e.target.value)} />
          <Input label={t('aud.pl_anio')} type="number" min={2000} max={2100} value={d.anio} disabled={soloLectura} onChange={e => set('anio', e.target.value)} />
          <SelectRico label={t('aud.responsable')} valor={d.responsable_id} onChange={v => set('responsable_id', v)} opciones={personas} disabled={soloLectura} />
        </div>
        <Textarea label={t('aud.pl_objetivos')} value={d.objetivos} rows={2} disabled={soloLectura} onChange={e => set('objetivos', e.target.value)} />
        <Textarea label={t('aud.pl_riesgos')} value={d.riesgos} rows={2} disabled={soloLectura} onChange={e => set('riesgos', e.target.value)} />
        <Textarea label={t('aud.pl_alcance')} value={d.alcance} rows={2} disabled={soloLectura} onChange={e => set('alcance', e.target.value)} />
        {programa?.estado === 'borrador' && <Aviso tono="info">{t('aud.pl_borrador_no_genera')}</Aviso>}
        <PieDeModal>
          {!soloLectura && <Button disabled={!d.nombre.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.pl_guardar')}</Button>}
          {gestiona && programa?.transiciones.map(x => (
            <Button key={x} variant="secondary" loading={estado.isPending} onClick={() => estado.mutate(x)}>{t(`aud.pl_pasar_${x}`)}</Button>))}
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Planes ───────────────────────────────────────────────────────────────────

function Planes() {
  const t = useAppT()
  const { lang } = useAppLang()
  const { puede } = useAuth()
  const gestiona = puede('auditorias.gestionar')
  const [programa, setPrograma] = useState('')
  const [abierto, setAbierto] = useState<PlanAud | 'nuevo' | null>(null)
  const { data: programas = [] } = useQuery({ queryKey: CLAVES_AUD_PLAN.programas(), queryFn: () => audPlanApi.programas() })
  const filtros = { programa_id: programa || undefined }
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_AUD_PLAN.planes(filtros), queryFn: () => audPlanApi.planes(filtros) })
  return (
    <div className="u-stack-12">
      <BarraDeFiltros>
        <Select suelto aria-label={t('aud.pl_programa')} value={programa} placeholder={t('aud.pl_todos_los_programas')}
          onChange={e => setPrograma(e.target.value)} options={programas.map(p => ({ value: p.id, label: `${p.codigo} · ${p.nombre}` }))} />
        {gestiona && <Button icon={<Plus />} onClick={() => setAbierto('nuevo')}>{t('aud.pl_nuevo_plan')}</Button>}
      </BarraDeFiltros>
      <Tabla<PlanAud> etiqueta={t('aud.pl_planes')} filas={data} cargando={isLoading} claveDeFila={p => p.id} ordenable
        onFila={p => setAbierto(p)} vacio={{ icono: <CalendarClock />, titulo: t('aud.pl_sin_planes') }}
        columnas={[
          { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, p) => (
            <div className="u-stack-6"><span>{p.codigo}</span><span className="frm-apagado">{p.nombre}</span></div>) },
          { key: 'tipo', label: t('aud.tipo'), render: (_v, p) => textoEn(p.tipo_nombres, lang) || p.tipo },
          { key: 'ambitos', label: t('aud.pl_ambitos'), render: (_v, p) => p.ambitos.length ? p.ambitos.join(', ') : '—' },
          { key: 'regla_efectiva', label: t('aud.pl_recurrencia'), render: (_v, p) => <code>{p.regla_efectiva ?? '—'}</code> },
          { key: 'nivel_lpa', label: t('aud.lpa_nivel'), render: (_v, p) => p.nivel_lpa ?? '—' },
          { key: 'estrategia', label: t('aud.pl_estrategia'), render: (_v, p) => t(`aud.pl_estrategia_${p.estrategia}`) },
          { key: 'proximas', label: t('aud.pl_proxima'), render: (_v, p) => fmtDate(p.proximas[0] ?? null) },
          { key: 'activo', label: t('aud.estado'), render: (_v, p) => (
            <StatusBadge kind={p.activo ? 'success' : 'neutral'} caps={false}>{t(p.activo ? 'aud.pl_activo' : 'aud.pl_inactivo')}</StatusBadge>) },
        ]} />
      {abierto && <ModalPlan plan={abierto === 'nuevo' ? null : abierto} gestiona={gestiona} programas={programas}
        onClose={() => setAbierto(null)} />}
    </div>
  )
}

const DIAS = ['MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU']

/** Partes de una RRULE (solo las que edita la pantalla; el resto se conserva en el texto). */
function partes(regla: string): Record<string, string> {
  return Object.fromEntries(regla.split(';').filter(x => x.includes('=')).map(x => x.split('=', 2) as [string, string]))
}
function componer(p: Record<string, string>): string {
  const orden = ['FREQ', 'INTERVAL', 'BYDAY', 'BYMONTHDAY', 'BYMONTH', 'BYSETPOS', 'COUNT', 'UNTIL']
  return orden.filter(k => p[k]).map(k => `${k}=${p[k]}`).join(';')
}

function EditorDeRecurrencia({ valor, onChange, disabled, nivel }: { valor: string; onChange: (v: string) => void; disabled?: boolean; nivel?: string }) {
  const t = useAppT()
  const toast = useToast()
  const p = partes(valor)
  const cambiar = (k: string, v: string) => onChange(componer({ ...p, [k]: v }))
  const ver = useMutation({
    mutationFn: () => audPlanApi.previsualizar({ rrule: valor || null, nivel_lpa: nivel ? Number(nivel) : null, n: 8 }),
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Card tamano="compacto">
      <div className="u-stack-12">
        <strong>{t('aud.pl_recurrencia')}</strong>
        <div className="ui-rejilla-campos">
          <Select label={t('aud.pl_frecuencia')} value={p.FREQ ?? ''} disabled={disabled} placeholder={t('aud.pl_sin_recurrencia')}
            onChange={e => onChange(e.target.value ? componer({ ...p, FREQ: e.target.value }) : '')}
            options={['DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY'].map(f => ({ value: f, label: t(`aud.pl_freq_${f.toLowerCase()}`) }))} />
          <Input label={t('aud.pl_cada')} type="number" min={1} max={1000} value={p.INTERVAL ?? ''} disabled={disabled || !p.FREQ}
            onChange={e => cambiar('INTERVAL', e.target.value)} />
          <Input label={t('aud.pl_dia_del_mes')} value={p.BYMONTHDAY ?? ''} disabled={disabled || !p.FREQ} hint={t('aud.pl_dia_del_mes_ayuda')}
            onChange={e => cambiar('BYMONTHDAY', e.target.value.replace(/[^0-9,-]/g, ''))} />
        </div>
        <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={t('aud.pl_dias_semana')} disabled={disabled || !p.FREQ}
          valor={(p.BYDAY ?? '').split(',').filter(Boolean)} onChange={v => cambiar('BYDAY', DIAS.filter(x => v.includes(x)).join(','))}
          opciones={DIAS.map(x => ({ valor: x, titulo: t(`aud.pl_dia_${x.toLowerCase()}`) }))} />
        <Input label={t('aud.pl_regla')} value={valor} disabled={disabled} maxLength={500} hint={t('aud.pl_regla_ayuda')}
          onChange={e => onChange(e.target.value.toUpperCase())} />
        <div className="frm-fila">
          <Button variant="secondary" icon={<CalendarDays />} loading={ver.isPending} onClick={() => ver.mutate()}>{t('aud.pl_ver_fechas')}</Button>
          {ver.data && <span className="frm-apagado">{ver.data.fechas.map(f => fmtDate(f)).join(' · ') || t('aud.pl_sin_fechas')}</span>}
        </div>
      </div>
    </Card>
  )
}

function ModalPlan({ plan, gestiona, programas, onClose }: { plan: PlanAud | null; gestiona: boolean; programas: ProgramaAud[]; onClose: () => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const { data: catalogo } = useCatalogoAud()
  const { data: niveles = [] } = useQuery({ queryKey: CLAVES_AUD_PLAN.niveles, queryFn: audPlanApi.niveles })
  const { data: bancos = [] } = useQuery({ queryKey: CLAVES_AUD_PLAN.bancos, queryFn: audPlanApi.bancos })
  const personas = useOpcionesDePersonas('').filter(o => o.valor)
  const [d, setD] = useState({
    nombre: plan?.nombre ?? '', tipo: plan?.tipo ?? '', plantilla_id: plan?.plantilla_id ?? '', programa_id: plan?.programa_id ?? '',
    rrule: plan?.rrule ?? '', ventana_dias: String(plan?.ventana_dias ?? 7), aviso_dias: String(plan?.aviso_dias ?? 2),
    antelacion_dias: String(plan?.antelacion_dias ?? 14), nivel_lpa: plan?.nivel_lpa ? String(plan.nivel_lpa) : '',
    estrategia: plan?.estrategia ?? 'fija', banco_clave: plan?.banco_clave ?? '', banco_preguntas: plan?.banco_preguntas ? String(plan.banco_preguntas) : '',
    banco_seleccion: plan?.banco_seleccion ?? 'aleatoria', activo: plan?.activo ?? true,
  })
  const [ambitos, setAmbitos] = useState<string[]>(plan?.ambito_ids ?? [])
  const [auditores, setAuditores] = useState<string[]>(plan?.auditores ?? [])
  const set = (k: keyof typeof d, v: string | boolean) => setD(x => ({ ...x, [k]: v }))
  const num = (v: string) => (v === '' ? null : Number(v))
  const datos = () => ({
    nombre: d.nombre, tipo: d.tipo, plantilla_id: d.plantilla_id || null, programa_id: d.programa_id || null, rrule: d.rrule || null,
    ventana_dias: num(d.ventana_dias) ?? 0, aviso_dias: num(d.aviso_dias) ?? 0, antelacion_dias: num(d.antelacion_dias) ?? 0,
    nivel_lpa: num(d.nivel_lpa), estrategia: d.estrategia, ambito_ids: ambitos, auditores,
    banco_clave: d.banco_clave || null, banco_preguntas: d.banco_clave ? num(d.banco_preguntas) : null,
    banco_seleccion: d.banco_clave ? d.banco_seleccion : null, activo: d.activo,
  })
  const hecho = () => { qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.todo }); onClose() }
  const guardar = useMutation({
    mutationFn: () => plan ? audPlanApi.editarPlan(plan.id, datos()) : audPlanApi.crearPlan(datos()),
    onSuccess: hecho, onError: e => toast.error(extractErr(e)),
  })
  const generar = useMutation({
    mutationFn: () => audPlanApi.generar(plan!.id),
    onSuccess: r => { toast.success(t('aud.pl_generadas', { n: r.creadas, saltadas: r.saltadas, sin_auditor: r.sin_auditor })); qc.invalidateQueries({ queryKey: CLAVES_AUD_PLAN.todo }) },
    onError: e => toast.error(extractErr(e)),
  })
  const borrar = useMutation({
    mutationFn: () => audPlanApi.borrarPlan(plan!.id),
    onSuccess: r => { toast.success(t(r.borrado ? 'aud.pl_plan_borrado' : 'aud.pl_plan_desactivado')); hecho() },
    onError: e => toast.error(extractErr(e)),
  })
  const tipoSel = catalogo?.tipos.find(x => x.clave === d.tipo)
  const soloLectura = !gestiona
  return (
    <Modal open size="lg" title={plan ? `${plan.codigo} · ${plan.nombre}` : t('aud.pl_nuevo_plan')} onClose={onClose}
      cambiosSinGuardar={!soloLectura && !!d.nombre}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Input label={t('aud.pl_nombre')} value={d.nombre} required maxLength={300} disabled={soloLectura} onChange={e => set('nombre', e.target.value)} />
          <Select label={t('aud.tipo')} value={d.tipo} required disabled={soloLectura} placeholder={t('aud.elige_tipo')} onChange={e => set('tipo', e.target.value)}
            options={(catalogo?.tipos ?? []).map(x => ({ value: x.clave, label: textoEn(x.nombres, lang) || x.clave }))} />
          <Select label={t('aud.plantilla')} value={d.plantilla_id} disabled={soloLectura} placeholder={t('aud.plantilla_del_tipo')}
            onChange={e => set('plantilla_id', e.target.value)}
            options={(catalogo?.plantillas ?? []).map(p => ({ value: p.id, label: `${textoEn(p.nombres, lang) || p.clave} · v${p.version_vigente ?? '—'}` }))} />
          <Select label={t('aud.pl_programa')} value={d.programa_id} disabled={soloLectura} placeholder={t('aud.pl_sin_programa')}
            onChange={e => set('programa_id', e.target.value)}
            options={programas.filter(p => p.estado !== 'cerrado').map(p => ({ value: p.id, label: `${p.codigo} · ${p.nombre}` }))} />
          <Select label={t('aud.lpa_nivel')} value={d.nivel_lpa} disabled={soloLectura} placeholder={t('aud.lpa_sin_nivel')}
            onChange={e => set('nivel_lpa', e.target.value)}
            options={niveles.filter(n => n.activo).map(n => ({ value: String(n.nivel), label: `${n.nivel} · ${textoEn(n.nombres, lang)}` }))} />
        </div>
        <EditorDeRecurrencia valor={d.rrule} onChange={v => set('rrule', v)} disabled={soloLectura} nivel={d.nivel_lpa} />
        {!d.rrule && d.nivel_lpa && <Aviso tono="info">{t('aud.pl_usa_frecuencia_del_nivel')}</Aviso>}
        <div className="ui-rejilla-campos">
          <Input label={t('aud.pl_ventana_dias')} type="number" min={0} max={366} value={d.ventana_dias} disabled={soloLectura} onChange={e => set('ventana_dias', e.target.value)} />
          <Input label={t('aud.pl_aviso_dias')} type="number" min={0} max={90} value={d.aviso_dias} disabled={soloLectura} onChange={e => set('aviso_dias', e.target.value)} />
          <Input label={t('aud.pl_antelacion_dias')} type="number" min={0} max={366} value={d.antelacion_dias} disabled={soloLectura} onChange={e => set('antelacion_dias', e.target.value)} />
          <Select label={t('aud.pl_estrategia')} value={d.estrategia} placeholder={false} disabled={soloLectura} onChange={e => set('estrategia', e.target.value)}
            options={['fija', 'rotacion', 'aleatoria', 'por_carga'].map(x => ({ value: x, label: t(`aud.pl_estrategia_${x}`) }))} />
        </div>
        <GrupoDeOpciones tipo="checkbox" forma="lista" leyenda={t('aud.pl_ambitos')} valor={ambitos} onChange={setAmbitos} disabled={soloLectura}
          opciones={(catalogo?.ambitos ?? []).map(a => ({ valor: a.id, titulo: `${'· '.repeat(a.profundidad)}${a.nombre}`, ayuda: t(`aud.pl_nivel_ambito_${a.nivel}`) }))} />
        <GrupoDeOpciones tipo="checkbox" forma="lista" leyenda={t('aud.pl_auditores')} valor={auditores} onChange={setAuditores} disabled={soloLectura}
          opciones={personas.map(o => ({ valor: o.valor, titulo: o.etiqueta }))} />
        {!auditores.length && d.nivel_lpa && <Aviso tono="info">{t('aud.pl_auditores_del_nivel')}</Aviso>}
        {tipoSel?.exige_independencia && <Aviso tono="info">{t('aud.pl_independencia')}</Aviso>}
        <div className="ui-rejilla-campos">
          <Select label={t('aud.lpa_banco')} value={d.banco_clave} disabled={soloLectura} placeholder={t('aud.lpa_sin_banco')}
            onChange={e => set('banco_clave', e.target.value)}
            options={bancos.filter(b => b.activo).map(b => ({ value: b.clave, label: textoEn(b.nombres, lang) || b.clave }))} />
          <Input label={t('aud.lpa_preguntas_por_auditoria')} type="number" min={1} max={50} value={d.banco_preguntas}
            disabled={soloLectura || !d.banco_clave} onChange={e => set('banco_preguntas', e.target.value)} />
          <Select label={t('aud.lpa_seleccion')} value={d.banco_seleccion} placeholder={false} disabled={soloLectura || !d.banco_clave}
            onChange={e => set('banco_seleccion', e.target.value)}
            options={['aleatoria', 'rotativa'].map(x => ({ value: x, label: t(`aud.lpa_seleccion_${x}`) }))} />
        </div>
        <Switch label={t('aud.pl_activo')} checked={!!d.activo} disabled={soloLectura} onChange={v => set('activo', v)} />
        {plan && (
          <Card tamano="compacto">
            <div className="u-stack-6">
              <strong>{t('aud.pl_proximas')}</strong>
              <span className="frm-apagado">{plan.proximas.map(f => fmtDate(f)).join(' · ') || t('aud.pl_sin_fechas')}</span>
              <span className="frm-apagado">{t('aud.pl_generado_hasta', { fecha: fmtDate(plan.generado_hasta) })}</span>
            </div>
          </Card>)}
        <PieDeModal>
          {!soloLectura && <Button disabled={!d.nombre.trim() || !d.tipo} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.pl_guardar')}</Button>}
          {gestiona && plan && <Button variant="secondary" icon={<Play />} loading={generar.isPending} onClick={() => generar.mutate()}>{t('aud.pl_generar')}</Button>}
          {gestiona && plan && <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={async () => {
            if (await confirmar({ title: t('aud.pl_borrar_plan'), message: t('aud.pl_borrar_plan_ayuda'), danger: true, confirmLabel: t('aud.pl_borrar') })) borrar.mutate()
          }}>{t('aud.pl_borrar')}</Button>}
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Calendario (rejilla común persona × día) ─────────────────────────────────

interface FilaCal extends FilaDeRejilla { auditorias: Map<string, ResumenAud[]>; previstas: Map<string, number> }

function tonoDe(lista: ResumenAud[]) {
  if (lista.some(a => a.vencida)) return 'danger' as const
  if (lista.some(a => ['planificada', 'asignada', 'en_curso'].includes(a.estado))) return 'info' as const
  return 'success' as const
}

function Calendario() {
  const t = useAppT()
  const navegar = useNavigate()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  // F6 (docs/AUDITORIAS.md §15.4): vista de mes o de semana y reprogramar arrastrando (o con «Reprogramar» de la
  // lista del día, la alternativa con teclado). Solo `auditorias.gestionar` y solo las que aún se planifican.
  const gestiona = puede('auditorias.gestionar')
  const [unidad, setUnidad] = useState<'mes' | 'semana'>('mes')
  const [mes, setMes] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1))
  const [lunes, setLunes] = useState(() => lunesDe(new Date()))
  const [dia, setDia] = useState<string | null>(null)
  const [reprogramar, setReprogramar] = useState<ResumenAud | null>(null)
  const { desde, hasta } = unidad === 'mes' ? rangoDelMes(mes) : rangoDeLaSemana(lunes)
  const f = { desde, hasta }
  const { data, isLoading } = useQuery({ queryKey: CLAVES_AUD_PLAN.calendario(f), queryFn: () => audPlanApi.calendario(f) })
  const mover = useMutation({
    mutationFn: ({ a, fecha }: { a: ResumenAud; fecha: string }) => audApi.editar(a.id, datosDeReprogramacion(a, fecha)),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['aud'] }); toast.success(t('aud.pl_reprogramada')); setReprogramar(null) },
    onError: e => toast.error(extractErr(e)),
  })
  const filas = useMemo<FilaCal[]>(() => {
    const porAuditor = new Map<string, FilaCal>()
    const fila = (id: string, nombre: string) => {
      if (!porAuditor.has(id)) porAuditor.set(id, { id, nombre, auditorias: new Map(), previstas: new Map() })
      return porAuditor.get(id)!
    }
    for (const a of data?.auditorias ?? []) {
      if (!a.fecha_prevista) continue
      const x = fila(a.auditor_usuario_id ?? '_sin', a.auditor ?? t('aud.sin_asignar'))
      x.auditorias.set(a.fecha_prevista, [...(x.auditorias.get(a.fecha_prevista) ?? []), a])
    }
    for (const p of data?.previstas ?? []) {
      const x = fila('_previstas', t('aud.pl_previstas'))
      x.sinAvatar = true
      x.previstas.set(p.fecha, (x.previstas.get(p.fecha) ?? 0) + p.ambitos)
    }
    return [...porAuditor.values()]
  }, [data, t])
  const delDia = (data?.auditorias ?? []).filter(a => a.fecha_prevista === dia)
  const movible = (a: ResumenAud) => gestiona && a.origen === 'auditorias' && REPROGRAMABLES.includes(a.estado)
  if (isLoading) return <Cargando />
  return (
    <div className="u-stack-12">
      <BarraDeFiltros>
        <Segmentado aria-label={t('aud.pl_vista_calendario')} valor={unidad} onChange={v => { setUnidad(v as 'mes' | 'semana'); setDia(null) }}
          opciones={[{ valor: 'mes', etiqueta: t('aud.pl_vista_mes') }, { valor: 'semana', etiqueta: t('aud.pl_vista_semana') }]} />
        {unidad === 'mes'
          ? <NavegadorDeMes mes={mes} onCambiar={m => { setMes(m); setDia(null) }} />
          : <NavegadorDeSemana lunes={lunes} onCambiar={l => { setLunes(l); setDia(null) }} />}
      </BarraDeFiltros>
      {filas.length === 0
        ? <Aviso tono="info">{t(unidad === 'mes' ? 'aud.pl_mes_vacio' : 'aud.pl_semana_vacia')}</Aviso>
        : <RejillaPersonaDia<FilaCal> titulo={t('aud.pl_calendario')} cabeceraFilas={t('aud.auditor')} filas={filas}
          columnas={columnasDeDias(desde, hasta)} unidad={unidad === 'semana' ? 'semana' : 'dia'}
          leyenda={[{ clave: 'pendiente', etiqueta: t('aud.pl_leyenda_pendiente'), tono: 'info' },
            { clave: 'hecha', etiqueta: t('aud.pl_leyenda_hecha'), tono: 'success' },
            { clave: 'vencida', etiqueta: t('aud.pl_leyenda_vencida'), tono: 'danger' },
            { clave: 'prevista', etiqueta: t('aud.pl_leyenda_prevista'), tono: 'neutral', tentativa: true }]}
          notaLeyenda={gestiona ? t('aud.pl_arrastrar_ayuda') : undefined}
          celda={(fila, col) => {
            const lista = fila.auditorias.get(col.clave)
            // Soltar en cualquier día de la rejilla cambia la fecha (el auditor no cambia: se reasigna en la ficha).
            const soltar = gestiona ? {
              onDragOver: (e: DragEvent<HTMLButtonElement>) => { if (e.dataTransfer.types.includes(TIPO_DND)) e.preventDefault() },
              onDrop: (e: DragEvent<HTMLButtonElement>) => {
                const id = e.dataTransfer.getData(TIPO_DND)
                const a = (data?.auditorias ?? []).find(x => x.id === id)
                e.preventDefault()
                if (a && a.fecha_prevista !== col.clave) mover.mutate({ a, fecha: col.clave })
              },
            } : undefined
            if (lista?.length) {
              const movibles = lista.filter(movible)
              // Se arrastra la celda si tiene UNA auditoría reprogramable; con varias, «Reprogramar» en la lista del día.
              const arrastre = movibles.length === 1 ? {
                draggable: true,
                onDragStart: (e: DragEvent<HTMLButtonElement>) => { e.dataTransfer.setData(TIPO_DND, movibles[0].id); e.dataTransfer.effectAllowed = 'move' },
              } : {}
              return { tono: tonoDe(lista), contenido: unidad === 'semana' ? lista.map(a => a.codigo).join(' · ') : lista.length,
                detalle: lista.map(a => a.codigo).join(', '), boton: { ...soltar, ...arrastre } }
            }
            const n = fila.previstas.get(col.clave)
            if (n) return { tono: 'neutral', tentativa: true, contenido: n, detalle: t('aud.pl_previstas'), boton: soltar }
            return soltar ? { boton: soltar } : null
          }}
          onCelda={(_fila, col) => setDia(col.clave)} />}
      {dia && (
        <Tabla<ResumenAud> etiqueta={fmtDate(dia)} filas={delDia} claveDeFila={a => a.id}
          onFila={a => navegar(a.origen === 'auditorias' ? `/auditorias/${a.id}` : '/certificaciones?tab=auditorias')}
          vacio={{ icono: <CalendarRange />, titulo: t('aud.pl_dia_sin_auditorias') }}
          columnas={[
            { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true },
            { key: 'titulo', label: t('aud.titulo_col'), render: (_v, a) => a.titulo || '—' },
            { key: 'ambito', label: t('aud.ambito'), render: (_v, a) => a.ambito || '—' },
            { key: 'auditor', label: t('aud.auditor'), render: (_v, a) => a.auditor || '—' },
            { key: 'estado', label: t('aud.estado'), render: (_v, a) => <div className="frm-fila"><EstadoAud valor={a.estado} />{a.vencida && <EstadoAud valor="vencida" />}</div> },
            { key: 'acciones', label: t('aud.pl_col_acciones'), sortable: false, render: (_v, a) => (movible(a)
              ? <Button size="sm" variant="secondary" icon={<CalendarClock />} onClick={e => { e.stopPropagation(); setReprogramar(a) }}>
                {t('aud.pl_reprogramar')}</Button>
              : null) },
          ]} />)}
      {reprogramar && (
        <Reprogramar auditoria={reprogramar} cargando={mover.isPending} onClose={() => setReprogramar(null)}
          onGuardar={fecha => mover.mutate({ a: reprogramar, fecha })} />)}
    </div>
  )
}

/** Tipo de arrastre propio (otras zonas de la página no aceptan lo que se suelta aquí). */
const TIPO_DND = 'application/x-contecflow-auditoria'
/** Estados en que la auditoría aún se planifica (el servidor solo deja editar la fecha en ellos). */
const REPROGRAMABLES = ['planificada', 'asignada']

/** La fecha nueva y, si tenía ventana, la ventana desplazada los mismos días. */
function datosDeReprogramacion(a: ResumenAud, fecha: string): Record<string, string> {
  const datos: Record<string, string> = { fecha_prevista: fecha }
  if (a.ventana_hasta && a.fecha_prevista) {
    const dias = Math.round((Date.parse(`${fecha}T00:00:00Z`) - Date.parse(`${a.fecha_prevista}T00:00:00Z`)) / 86400000)
    const fin = new Date(Date.parse(`${a.ventana_hasta}T00:00:00Z`) + dias * 86400000)
    datos.ventana_hasta = fin.toISOString().slice(0, 10)
  }
  return datos
}

function Reprogramar({ auditoria, cargando, onClose, onGuardar }: {
  auditoria: ResumenAud; cargando: boolean; onClose: () => void; onGuardar: (fecha: string) => void
}) {
  const t = useAppT()
  const [fecha, setFecha] = useState(auditoria.fecha_prevista ?? '')
  return (
    <Modal open title={t('aud.pl_reprogramar')} subtitle={auditoria.codigo} onClose={onClose} cambiosSinGuardar={fecha !== auditoria.fecha_prevista}>
      <div className="u-stack-12">
        <DateInput label={t('aud.fecha_prevista')} value={fecha} onChange={e => setFecha(e.target.value)} required />
        {auditoria.ventana_hasta && <Aviso tono="info">{t('aud.pl_reprogramar_ventana')}</Aviso>}
        <PieDeModal>
          <Button disabled={!fecha || fecha === auditoria.fecha_prevista} loading={cargando} onClick={() => onGuardar(fecha)}>{t('aud.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Cumplimiento del plan ────────────────────────────────────────────────────

export function TablaDeCumplimiento({ grupos, etiqueta, nombre }: { grupos: GrupoCumplimiento[]; etiqueta: string; nombre: (g: GrupoCumplimiento) => string }) {
  const t = useAppT()
  return (
    <Tabla<GrupoCumplimiento> etiqueta={etiqueta} filas={grupos} claveDeFila={(g, i) => `${g.clave ?? '-'}-${i}`} ordenable
      vacio={{ icono: <CheckCircle2 />, titulo: t('aud.pl_sin_datos') }}
      columnas={[
        { key: 'clave', label: etiqueta, cabeceraDeFila: true, render: (_v, g) => nombre(g) },
        { key: 'total', label: t('aud.pl_total'), alinear: 'derecha' },
        { key: 'a_tiempo', label: t('aud.pl_a_tiempo'), alinear: 'derecha' },
        { key: 'tarde', label: t('aud.pl_tarde'), alinear: 'derecha' },
        { key: 'vencida', label: t('aud.pl_vencidas'), alinear: 'derecha' },
        { key: 'pendiente', label: t('aud.pl_pendientes'), alinear: 'derecha' },
        { key: 'cumplimiento', label: t('aud.pl_cumplimiento'), alinear: 'derecha', valorOrden: g => g.cumplimiento ?? -1,
          render: (_v, g) => g.cumplimiento === null ? '—' : `${g.cumplimiento} %` },
      ]} />
  )
}

function Cumplimiento() {
  const t = useAppT()
  const { lang } = useAppLang()
  const { data: catalogo } = useCatalogoAud()
  const anioActual = new Date().getFullYear()
  const [anio, setAnio] = useState(String(anioActual))
  const [agrupar, setAgrupar] = useState('plan')
  const f = { desde: `${anio}-01-01`, hasta: `${anio}-12-31`, agrupar }
  const { data, isLoading } = useQuery({ queryKey: CLAVES_AUD_PLAN.cumplimiento(f), queryFn: () => audPlanApi.cumplimiento(f) })
  const nombre = (g: GrupoCumplimiento) => {
    if (g.clave === null || g.clave === undefined) return t('aud.pl_sin_grupo')
    if (agrupar === 'tipo') return textoEn(catalogo?.tipos.find(x => x.clave === g.clave)?.nombres, lang) || String(g.clave)
    if (agrupar === 'nivel_lpa') return `${t('aud.lpa_nivel')} ${g.clave}`
    return g.nombre || String(g.clave)
  }
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Select suelto aria-label={t('aud.pl_anio')} value={anio} placeholder={false} onChange={e => setAnio(e.target.value)}
          options={[anioActual - 2, anioActual - 1, anioActual, anioActual + 1].map(a => ({ value: String(a), label: String(a) }))} />
        <Segmentado aria-label={t('aud.pl_agrupar')} valor={agrupar} onChange={setAgrupar} opciones={['plan', 'programa', 'tipo', 'nivel_lpa'].map(x => (
          { valor: x, etiqueta: t(`aud.pl_agrupar_${x}`) }))} />
      </BarraDeFiltros>
      {isLoading || !data ? <Cargando /> : (
        <>
          <div className="ds-grid-stats">
            <KpiCard icon={<CheckCircle2 />} label={t('aud.pl_cumplimiento')} value={data.total.cumplimiento === null ? '—' : `${data.total.cumplimiento} %`} />
            <KpiCard icon={<CalendarDays />} label={t('aud.pl_total')} value={data.total.total} />
            <KpiCard icon={<Clock />} label={t('aud.pl_tarde')} value={data.total.tarde} warning={data.total.tarde > 0} />
            <KpiCard icon={<CalendarRange />} label={t('aud.pl_vencidas')} value={data.total.vencida} danger={data.total.vencida > 0} />
            <KpiCard icon={<CalendarClock />} label={t('aud.pl_pendientes')} value={data.total.pendiente} />
          </div>
          <TablaDeCumplimiento grupos={data.grupos} etiqueta={t(`aud.pl_agrupar_${agrupar}`)} nombre={nombre} />
        </>)}
    </div>
  )
}
