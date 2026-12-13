/**
 * «Mi formación» (PENDIENTE 76, bloque 7; docs/portal/FORMACION_DEL_PORTAL.md §4): lo pendiente (obligatorio con
 * plazo, lo vencido arriba y destacado), lo recomendado, lo completado y los certificados (PDF). Abrir un curso lleva
 * al visor (PortalFormacionVisor). Con el papel de responsable de formación, la pestaña «Mi equipo» muestra el avance
 * de la gente de su empresa.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Award, CheckCircle2, Download, GraduationCap, ListChecks, Sparkles, TriangleAlert, Users } from 'lucide-react'
import { AccionesDeFila, Button, Spinner, StatusBadge, Tabla } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, fmtDate, fmtPct } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalKpi, PortalPageHeader, PortalProgress, PortalTabs } from './PortalUI'
import { EstadoDeCurso, VisorDeFormacion } from './PortalFormacionVisor'
import { CLAVES_PSA, portalServicioAlertasApi } from './portalServicioAlertasApi'
import type { Certificado, Curso, PersonaDelEquipo } from './portalServicioAlertasApi'

function TablaDeCursos({ filas, vacio, onAbrir }: { filas: Curso[]; vacio: string; onAbrir: (codigo: string) => void }) {
  const t = useLang()
  return (
    <Tabla<Curso> etiqueta={t('ps.fo.titulo')} filas={filas} claveDeFila={c => c.codigo}
      vacio={{ icono: <GraduationCap />, titulo: vacio, descripcion: t('ps.fo.vacio_ayuda') }}
      columnas={[
        { key: 'titulo', label: t('ps.fo.curso'), cabeceraDeFila: true, render: (_v, c) => (
          <span className="u-stack-6"><span>{c.codigo} · {c.titulo}</span>
            {c.en_ruta && <span className="u-text3-xs">{t('ps.fo.parte_de_ruta', { ruta: c.en_ruta })}</span>}</span>) },
        { key: 'tipo', label: t('ps.fo.tipo'), render: (_v, c) => t(`ps.fo.tipo_${c.tipo}`) },
        { key: 'plazo', label: t('ps.fo.plazo'), render: (_v, c) => (c.plazo ? fmtDate(c.plazo) : '—') },
        { key: 'estado', label: t('ps.fo.estado'), render: (_v, c) => <EstadoDeCurso c={c} /> },
        { key: 'avance_pct', label: t('ps.fo.avance'), render: (_v, c) => <PortalProgress value={c.avance_pct} color="var(--accent)" showLabel /> },
        { key: 'acciones', label: <span className="u-sr-only">{t('ps.fo.acciones')}</span>, alinear: 'derecha', render: (_v, c) => (
          <AccionesDeFila><Button variant={c.completado ? 'secondary' : 'primary'} onClick={() => onAbrir(c.codigo)}>
            {t(c.completado ? 'ps.fo.repasar' : c.avance_pct > 0 ? 'ps.fo.continuar' : 'ps.fo.abrir')}</Button></AccionesDeFila>) },
      ]} />
  )
}

function Certificados({ filas }: { filas: Certificado[] }) {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const bajar = async (c: Certificado) => {
    try { downloadBlob(await portalServicioAlertasApi.pdfDeCertificado(c.codigo), `${c.codigo}.pdf`) } catch (e) { toast.error(error(e, t('ps.fo.error'))) }
  }
  return (
    <Tabla<Certificado> etiqueta={t('ps.fo.pestana_certificados')} filas={filas} claveDeFila={c => c.codigo}
      vacio={{ icono: <Award />, titulo: t('ps.fo.sin_certificados'), descripcion: t('ps.fo.sin_certificados_ayuda') }}
      columnas={[
        { key: 'nombre', label: t('ps.fo.certificado'), cabeceraDeFila: true, render: (_v, c) => `${c.codigo} · ${c.nombre}` },
        { key: 'obtenido', label: t('ps.fo.obtenido'), render: (_v, c) => fmtDate(c.obtenido) },
        { key: 'caduca', label: t('ps.fo.caduca'), render: (_v, c) => (c.caducado
          ? <StatusBadge kind="danger" caps={false}>{t('ps.fo.caducado_el', { fecha: fmtDate(c.caduca) })}</StatusBadge>
          : c.caduca ? fmtDate(c.caduca) : t('ps.fo.sin_caducidad')) },
        { key: 'acciones', label: <span className="u-sr-only">{t('ps.fo.acciones')}</span>, alinear: 'derecha', render: (_v, c) => (c.con_pdf
          ? <AccionesDeFila><Button variant="secondary" icon={<Download />} onClick={() => bajar(c)}>{t('ps.fo.descargar_pdf')}</Button></AccionesDeFila>
          : null) },
      ]} />
  )
}

function MiEquipo() {
  const t = useLang()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PSA.equipo, queryFn: portalServicioAlertasApi.equipo })
  if (isLoading || !data) return <Spinner />
  const r = data.resumen
  return (
    <div className="u-stack-16">
      <div className="ds-grid-stats">
        <PortalKpi icon={Users} label={t('ps.fo.personas')} value={r.personas} />
        <PortalKpi icon={CheckCircle2} tone="success" label={t('ps.fo.completadas')} value={r.pct == null ? '—' : fmtPct(r.pct)}
          sub={t('ps.fo.de_asignadas', { completadas: r.completadas, asignadas: r.asignadas })} />
        <PortalKpi icon={TriangleAlert} tone={r.vencidas > 0 ? 'danger' : 'default'} label={t('ps.fo.vencidas')} value={r.vencidas} />
      </div>
      <Tabla<PersonaDelEquipo> etiqueta={t('ps.fo.pestana_equipo')} filas={data.personas} claveDeFila={p => p.correo}
        vacio={{ icono: <Users />, titulo: t('ps.fo.equipo_vacio'), descripcion: t('ps.fo.equipo_vacio_ayuda') }}
        columnas={[
          { key: 'nombre', label: t('ps.fo.persona'), cabeceraDeFila: true, render: (_v, p) => (
            <span className="u-stack-6"><span>{p.nombre}</span><span className="u-text3-xs">{p.correo}</span></span>) },
          { key: 'asignadas', label: t('ps.fo.asignadas'), alinear: 'derecha' },
          { key: 'completadas', label: t('ps.fo.completadas'), alinear: 'derecha' },
          { key: 'vencidas', label: t('ps.fo.vencidas'), alinear: 'derecha', render: (_v, p) => (p.vencidas > 0
            ? <StatusBadge kind="danger" caps={false}>{p.vencidas}</StatusBadge> : p.vencidas) },
          { key: 'pct', label: t('ps.fo.avance'), render: (_v, p) => <PortalProgress value={p.pct ?? 0} color="var(--accent)" showLabel /> },
        ]} />
    </div>
  )
}

export function PortalFormacion() {
  const t = useLang()
  const [pestana, setPestana] = useState('pendientes')
  const [abierto, setAbierto] = useState<string | null>(null)
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PSA.formacion, queryFn: portalServicioAlertasApi.formacion })
  if (abierto) return <VisorDeFormacion codigo={abierto} onCerrar={() => setAbierto(null)} />
  const pendientes = (data?.obligatorias ?? []).filter(c => !c.completado)
  const recomendadas = (data?.recomendadas ?? []).filter(c => !c.completado)
  const completadas = [...(data?.obligatorias ?? []), ...(data?.recomendadas ?? [])].filter(c => c.completado)
  const r = data?.resumen
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('ps.fo.titulo')} subtitle={t('ps.fo.subtitulo')} icon={GraduationCap} />
      {isLoading || !data || !r ? <Spinner /> : (
        <>
          <div className="ds-grid-stats">
            <PortalKpi icon={ListChecks} label={t('ps.fo.pendientes')} value={pendientes.length + recomendadas.length} />
            <PortalKpi icon={CheckCircle2} tone="success" label={t('ps.fo.completadas')} value={r.pct == null ? '—' : fmtPct(r.pct)}
              sub={t('ps.fo.de_asignadas', { completadas: r.completadas, asignadas: r.total })} />
            <PortalKpi icon={TriangleAlert} tone={r.vencidas > 0 ? 'danger' : 'default'} label={t('ps.fo.vencidas')} value={r.vencidas} />
            <PortalKpi icon={Award} tone="accent" label={t('ps.fo.pestana_certificados')} value={data.certificados.length} />
          </div>
          <PortalTabs ariaLabel={t('ps.fo.titulo')} value={pestana} onChange={setPestana}
            tabs={[
              { id: 'pendientes', label: t('ps.fo.pestana_pendientes'), icon: <ListChecks />, badge: pendientes.length },
              { id: 'recomendadas', label: t('ps.fo.pestana_recomendadas'), icon: <Sparkles />, badge: recomendadas.length },
              { id: 'completadas', label: t('ps.fo.pestana_completadas'), icon: <CheckCircle2 /> },
              { id: 'certificados', label: t('ps.fo.pestana_certificados'), icon: <Award /> },
              ...(data.responsable ? [{ id: 'equipo', label: t('ps.fo.pestana_equipo'), icon: <Users /> }] : []),
            ]} />
          {pestana === 'pendientes' && <TablaDeCursos filas={pendientes} vacio={t('ps.fo.sin_pendientes')} onAbrir={setAbierto} />}
          {pestana === 'recomendadas' && <TablaDeCursos filas={recomendadas} vacio={t('ps.fo.sin_recomendadas')} onAbrir={setAbierto} />}
          {pestana === 'completadas' && <TablaDeCursos filas={completadas} vacio={t('ps.fo.sin_completadas')} onAbrir={setAbierto} />}
          {pestana === 'certificados' && <Certificados filas={data.certificados} />}
          {pestana === 'equipo' && data.responsable && <MiEquipo />}
        </>
      )}
    </div>
  )
}
