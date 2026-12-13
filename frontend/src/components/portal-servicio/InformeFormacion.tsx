/**
 * Pestaña «Informe por cliente» de `/formacion-portal` (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.5):
 * resumen de todos los clientes (asignadas, completadas, vencidas, nota media, certificados y adopción del portal) y,
 * al elegir uno, su detalle por curso y por persona con descarga en CSV o PDF (en el idioma de la persona).
 * El cliente viaja por su clave solo en la URL de la API; en pantalla, código · nombre.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, BarChart2, Download } from 'lucide-react'
import { Button, Cargando, KpiCard, LoadBar, Section, Tabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_PS, formacionApi } from '../../services/api/portalServicio'
import type { InformeCurso, InformePersona, ResumenCliente } from '../../services/api/portalServicio'
import { textoCliente, textoPct, useEtiquetaPS } from './comun'

function Detalle({ clave, onVolver }: { clave: string; onVolver: () => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const toast = useToast()
  const [bajando, setBajando] = useState<'csv' | 'pdf' | null>(null)
  const { data, isLoading } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'informe', clave], queryFn: () => formacionApi.informe(clave) })
  const bajar = async (formato: 'csv' | 'pdf') => {
    setBajando(formato)
    try { downloadBlob(await formacionApi.descargar(clave, formato), `formacion-${data?.cliente?.codigo || 'cliente'}.${formato}`) }
    catch (err) { toast.error(extractErr(err, t('portalServicio.error'))) }
    finally { setBajando(null) }
  }
  if (isLoading || !data) return <Cargando />
  const { adopcion, certificados } = data
  return (
    <div className="u-stack-16">
      <div className="u-wrap-center-8">
        <Button size="sm" variant="ghost" icon={<ArrowLeft />} onClick={onVolver}>{t('portalServicio.volver')}</Button>
        <strong>{textoCliente(data.cliente)}</strong>
        <Button size="sm" variant="secondary" icon={<Download />} loading={bajando === 'csv'} onClick={() => { void bajar('csv') }}>{t('portalServicio.descargar_csv')}</Button>
        <Button size="sm" variant="secondary" icon={<Download />} loading={bajando === 'pdf'} onClick={() => { void bajar('pdf') }}>{t('portalServicio.descargar_pdf')}</Button>
      </div>
      <div className="u-wrap-8">
        <KpiCard label={t('portalServicio.adopcion')} value={textoPct(adopcion.pct)} sub={t('portalServicio.adopcion_d', { activos: adopcion.activos, usuarios: adopcion.usuarios, dias: adopcion.dias })} />
        <KpiCard label={t('portalServicio.certificados_vigentes')} value={certificados.vigentes} sub={t('portalServicio.certificados_d', { emitidos: certificados.emitidos, caducados: certificados.caducados })} />
      </div>
      <Section title={t('portalServicio.por_curso')}>
        <Tabla<InformeCurso> etiqueta={t('portalServicio.por_curso')} filas={data.cursos} claveDeFila={c => c.codigo} ordenable vacio={{ titulo: t('portalServicio.sin_datos') }}
          columnas={[
            { key: 'codigo', label: t('portalServicio.curso'), cabeceraDeFila: true, render: (_, c) => `${c.codigo} · ${c.titulo}` },
            { key: 'tipo', label: t('portalServicio.tipo'), render: (_, c) => e('contenido', c.tipo) },
            { key: 'asignadas', label: t('portalServicio.asignadas'), alinear: 'derecha' },
            { key: 'pct', label: t('portalServicio.completadas'), alinear: 'derecha', render: (_, c) => textoPct(c.pct, c.completadas, c.asignadas) },
            { key: 'vencidas', label: t('portalServicio.vencidas'), alinear: 'derecha' },
            { key: 'nota_media', label: t('portalServicio.nota_media'), alinear: 'derecha', render: (_, c) => c.nota_media ?? '—' },
          ]} />
      </Section>
      <Section title={t('portalServicio.por_persona')}>
        <Tabla<InformePersona> etiqueta={t('portalServicio.por_persona')} filas={data.personas} claveDeFila={(p, i) => `${p.correo ?? ''}-${p.curso}-${i}`} ordenable
          vacio={{ titulo: t('portalServicio.sin_datos') }}
          columnas={[
            { key: 'persona', label: t('portalServicio.persona'), cabeceraDeFila: true, render: (_, p) => [p.persona, p.correo].filter(Boolean).join(' · ') || '—' },
            { key: 'curso', label: t('portalServicio.curso'), render: (_, p) => `${p.curso} · ${p.titulo}` },
            { key: 'obligatoria', label: t('portalServicio.obligatoria'), render: (_, p) => (p.obligatoria ? t('portalServicio.obligatoria') : t('portalServicio.recomendada')) },
            { key: 'plazo', label: t('portalServicio.plazo'), render: (_, p) => (p.plazo ? fmtDate(p.plazo) : '—') },
            { key: 'avance_pct', label: t('portalServicio.avance'), render: (_, p) => <LoadBar value={p.avance_pct} modo="avance" label={`${p.avance_pct} %`} /> },
            { key: 'nota', label: t('portalServicio.nota_obtenida'), alinear: 'derecha', render: (_, p) => p.nota ?? '—' },
            { key: 'completado', label: t('portalServicio.completado_el'), render: (_, p) => (p.completado ? fmtDate(p.completado) : p.vencida ? t('portalServicio.vencida') : '—') },
          ]} />
      </Section>
    </div>
  )
}

export default function InformeFormacion() {
  const t = useAppT()
  const [elegido, setElegido] = useState<string | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'resumen'], queryFn: formacionApi.resumen })
  if (elegido) return <Detalle clave={elegido} onVolver={() => setElegido(null)} />
  return (
    <Tabla<ResumenCliente> etiqueta={t('portalServicio.pestana_informe')} filas={data} cargando={isLoading} claveDeFila={r => r.clave} ordenable
      onFila={r => setElegido(r.clave)} vacio={{ icono: <BarChart2 size={28} />, titulo: t('portalServicio.sin_datos') }}
      columnas={[
        { key: 'cliente', label: t('portalServicio.cliente'), cabeceraDeFila: true, render: (_, r) => textoCliente(r.cliente), valorOrden: r => r.cliente?.nombre },
        { key: 'asignadas', label: t('portalServicio.asignadas'), alinear: 'derecha' },
        { key: 'pct', label: t('portalServicio.completadas'), alinear: 'derecha', render: (_, r) => textoPct(r.pct, r.completadas, r.asignadas) },
        { key: 'vencidas', label: t('portalServicio.vencidas'), alinear: 'derecha' },
        { key: 'nota_media', label: t('portalServicio.nota_media'), alinear: 'derecha', render: (_, r) => r.nota_media ?? '—' },
        { key: 'certificados', label: t('portalServicio.certificados_vigentes'), alinear: 'derecha', render: (_, r) => r.certificados.vigentes, valorOrden: r => r.certificados.vigentes },
        { key: 'adopcion', label: t('portalServicio.adopcion'), alinear: 'derecha', render: (_, r) => textoPct(r.adopcion.pct), valorOrden: r => r.adopcion.pct ?? -1 },
      ]} />
  )
}
