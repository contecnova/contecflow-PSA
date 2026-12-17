/**
 * Proyecto en vivo (PENDIENTE 76, bloque 3; docs/portal/PORTAL_DE_VALOR.md §7): por cada proyecto visible, el roadmap
 * en tres columnas (entregado, en curso, próximo) con la demo de cada entrega, el presupuesto consumido frente al
 * previsto con la previsión al cierre (solo con permiso de presupuesto) y los riesgos que el equipo hace visibles,
 * escritos para el cliente.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ExternalLink, FolderKanban, Map } from 'lucide-react'
import { Button, EnlaceBoton, Select, Spinner, StatusBadge, Tabla } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { fmtDate, fmtNumber, fmtPct } from '../../utils/helpers'
import { useLang } from './portalClientContext'
import { PortalCard, PortalEmpty, PortalKpi, PortalPageHeader, PortalProgress, PortalSection, formatMoney } from './PortalUI'
import { CLAVES_PV, portalValorApi } from './portalValorApi'
import type { ElementoDeRoadmap, ProyectoEnVivo } from './portalValorApi'

const TONO_DE_NIVEL: Record<string, StatusBadgeKind> = { low: 'neutral', medium: 'info', high: 'warning', critical: 'danger' }
const COLUMNAS = ['entregado', 'en_curso', 'proximo'] as const
type Fase = ProyectoEnVivo['presupuesto'] extends infer P ? P extends { fases: (infer F)[] } ? F : never : never

const VISIBLES = 12

function Roadmap({ p }: { p: ProyectoEnVivo }) {
  const t = useLang()
  const [enteras, setEnteras] = useState<readonly string[]>([])
  return (
    <div className="ds-grid-cards">
      {COLUMNAS.map(col => (
        <PortalCard key={col}>
          <div className="u-stack-10">
            <div className="u-row-between"><strong>{t(`pv.roadmap_${col}`)}</strong><StatusBadge kind="neutral" caps={false}>{p.roadmap[col].length}</StatusBadge></div>
            {p.roadmap[col].length === 0 && <span className="u-text3-xs">{t('pv.nada_aqui')}</span>}
            {p.roadmap[col].slice(0, enteras.includes(col) ? undefined : VISIBLES).map((e: ElementoDeRoadmap, i) => (
              <div key={`${e.codigo ?? e.nombre}-${i}`} className="u-stack-6">
                <span>{e.codigo ? `${e.codigo} · ${e.nombre}` : e.nombre}</span>
                <span className="u-wrap-6 u-text3-xs">
                  <span>{t(`pv.elemento_${e.tipo}`)} · {fmtDate(e.fecha)}</span>
                  {e.demo_url && <EnlaceBoton href={e.demo_url} externo variant="ghost" size="sm" icon={<ExternalLink />}>{t('pv.ver_demo')}</EnlaceBoton>}
                </span>
              </div>
            ))}
            {p.roadmap[col].length > VISIBLES && !enteras.includes(col) && (
              <Button variant="ghost" size="sm" onClick={() => setEnteras(x => [...x, col])}>{t('portaldashboard.ver_todas')} ({p.roadmap[col].length})</Button>
            )}
          </div>
        </PortalCard>
      ))}
    </div>
  )
}

function Presupuesto({ p }: { p: ProyectoEnVivo }) {
  const t = useLang()
  const b = p.presupuesto
  if (!b) return null
  return (
    <PortalSection title={t('pv.presupuesto')} hint={t('pv.presupuesto_ayuda')}>
      <div className="u-stack-12">
        <div className="ds-grid-stats">
          <PortalKpi label={t('pv.horas_consumidas')} value={`${fmtNumber(b.horas_consumidas, 0)} h`}
            sub={b.horas_previstas ? t('pv.de_previstas', { n: fmtNumber(b.horas_previstas, 0) }) : undefined}
            footer={b.pct_consumido != null ? <PortalProgress value={b.pct_consumido} /> : undefined} />
          <PortalKpi label={t('pv.avance')} value={fmtPct(b.avance_pct)} footer={<PortalProgress value={b.avance_pct} color="var(--accent)" />} />
          <PortalKpi label={t('pv.prevision_al_cierre')} value={b.prevision_cierre_horas == null ? '—' : `${fmtNumber(b.prevision_cierre_horas, 0)} h`}
            tone={b.desviacion_pct != null && b.desviacion_pct > 10 ? 'warning' : 'default'}
            sub={b.desviacion_pct == null ? undefined : t('pv.desviacion', { pct: fmtPct(b.desviacion_pct) })} />
          {b.contrato != null && (
            <PortalKpi label={t('pv.facturado')} value={formatMoney(b.facturado, b.moneda)} sub={t('pv.de_contrato', { importe: formatMoney(b.contrato, b.moneda) })} />
          )}
        </div>
        {b.fases.length > 0 && (
          <Tabla<Fase> etiqueta={t('pv.por_fase')} filas={b.fases} claveDeFila={(f, i) => `${f.nombre}-${i}`}
            columnas={[
              { key: 'nombre', label: t('pv.fase'), cabeceraDeFila: true },
              { key: 'previstas', label: t('pv.horas_previstas'), alinear: 'derecha', render: (_v, f) => (f.previstas == null ? '—' : fmtNumber(f.previstas, 0)) },
              { key: 'consumidas', label: t('pv.horas_consumidas'), alinear: 'derecha', render: (_v, f) => fmtNumber(f.consumidas, 0) },
              { key: 'pct', label: t('pv.consumido'), render: (_v, f) => (f.previstas ? <PortalProgress value={(f.consumidas / f.previstas) * 100} showLabel /> : '—') },
            ]} />
        )}
      </div>
    </PortalSection>
  )
}

function Riesgos({ p }: { p: ProyectoEnVivo }) {
  const t = useLang()
  return (
    <PortalSection title={t('pv.riesgos')} hint={t('pv.riesgos_ayuda')}>
      {p.riesgos.length === 0 ? <PortalEmpty icon={AlertTriangle} title={t('pv.sin_riesgos')} /> : (
        <div className="u-stack-8">
          {p.riesgos.map(r => (
            <PortalCard key={r.codigo} tamano="compacto">
              <div className="u-row-between">
                <span>{r.descripcion}</span>
                <span className="u-wrap-6">
                  <StatusBadge kind={TONO_DE_NIVEL[r.nivel] ?? 'neutral'} caps={false}>{t(`pv.nivel_${r.nivel}`)}</StatusBadge>
                  {r.en_seguimiento && <StatusBadge kind="info" caps={false}>{t('pv.en_seguimiento')}</StatusBadge>}
                </span>
              </div>
            </PortalCard>
          ))}
        </div>
      )}
    </PortalSection>
  )
}

export function PortalProyectoEnVivo() {
  const t = useLang()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PV.proyecto, queryFn: portalValorApi.proyecto })
  const [elegido, setElegido] = useState<string | null>(null)
  const proyectos = data?.proyectos ?? []
  const p = proyectos.find(x => x.codigo === elegido) ?? proyectos[0]
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.proyecto_titulo')} subtitle={t('pv.proyecto_subtitulo')} icon={Map} />
      {isLoading ? <Spinner /> : !p ? <PortalEmpty icon={FolderKanban} title={t('pv.sin_proyectos')} /> : <>
        {proyectos.length > 1 && (
          <div className="ui-rejilla-campos">
            <Select label={t('pv.proyecto')} placeholder={false} value={p.codigo} onChange={e => setElegido(e.target.value)}
              options={proyectos.map(x => ({ value: x.codigo, label: `${x.codigo} · ${x.nombre}` }))} />
          </div>
        )}
        <div className="u-wrap-10 u-text2-sm">
          <span>{t('pv.inicio')}: {fmtDate(p.inicio)}</span>
          <span>{t('pv.fin_previsto')}: {fmtDate(p.fin_previsto)}</span>
          <StatusBadge kind="neutral" caps={false}>{t(`pv.proyecto_${p.estado}`)}</StatusBadge>
        </div>
        <PortalSection title={t('pv.roadmap')}><Roadmap p={p} /></PortalSection>
        <Presupuesto p={p} />
        <Riesgos p={p} />
      </>}
    </div>
  )
}
