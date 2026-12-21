/**
 * Fichas del portal interno (15-12-2026): cada elemento de «Mi departamento» se abre aquí.
 * Quien usa el portal no suele tener permiso en Proyectos ni en el Service Desk, así que el detalle
 * sale de `/internal-portal` (acotado a la unidad, igual que las listas). Ver docs/CLIENTES_INTERNOS.md §5.
 */
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { Drawer, EmptyState, EstadoDeError, IconButton, LoadBar, Pulsable, Spinner } from '../../components/ui'
import StatusBadge from '../../components/ui/StatusBadge'
import { portalInternoApi } from '../../services/api/clientesInternos'
import type { Peticion } from '../../services/api/clientesInternos'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDate, fmtNumber } from '../../utils/helpers'
import { useT } from './comunes'
import { etiquetaInterna } from './logica'

export type FichaAbierta =
  | { tipo: 'proyecto'; id: string }
  | { tipo: 'uat'; id: string }
  | { tipo: 'ticket'; id: string }
  | { tipo: 'cargo'; id: string }
  | { tipo: 'peticion'; peticion: Peticion }

function useEstado() {
  const tApp = useAppT()
  return (codigo: string | null | undefined) => (codigo ? etiquetaCodigo(tApp, 'estado', codigo) : '—')
}

/** Marco común: cabecera con título, subtítulo y cerrar; cuerpo con sus bloques. */
function Marco({ titulo, sub, insignias, onClose, children }: {
  titulo: string; sub?: ReactNode; insignias?: ReactNode; onClose: () => void; children: ReactNode
}) {
  const t = useT()
  return (
    <Drawer onClose={onClose} size="lg" variant="borde" ariaLabel={titulo} avisarSinGuardar={false}>
      <div className="int-ficha">
        <header className="int-ficha__cabecera">
          <div className="u-min0 u-flex1">
            <h2 className="int-ficha__titulo">{titulo}</h2>
            {sub && <div className="int-sub">{sub}</div>}
            {insignias && <div className="u-wrap-6 int-mt">{insignias}</div>}
          </div>
          <IconButton ariaLabel={t('common.close')} onClick={onClose} data-cierra-dialogo=""><X /></IconButton>
        </header>
        {children}
      </div>
    </Drawer>
  )
}

function Bloque({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="int-ficha__bloque">
      <h3 className="int-bloque__titulo">{titulo}</h3>
      {children}
    </section>
  )
}

function Texto({ valor }: { valor: string | null | undefined }) {
  const t = useT()
  // Sin descripción es un dato que falta, no una lista vacía: texto atenuado en su sitio (PENDIENTE 94).
  return valor?.trim() ? <p className="int-ficha__texto">{valor}</p> : <p className="int-ficha__texto ds-muted">{t('internos.ficha_sin_descripcion')}</p>
}

function Carga({ cargando, error, children }: { cargando: boolean; error: unknown; children: () => ReactNode }) {
  if (error) return <EstadoDeError error={error} />
  if (cargando) return <Spinner />
  return <>{children()}</>
}

function FichaProyecto({ cid, id, onClose, onAbrir }: { cid: string; id: string; onClose: () => void; onAbrir: (f: FichaAbierta) => void }) {
  const t = useT()
  const estado = useEstado()
  const fmtMoneda = useFormatoMoneda()
  const q = useQuery({ queryKey: ['internal-portal', cid, 'project', id], queryFn: () => portalInternoApi.proyecto(cid, id) })
  const p = q.data
  const titulo = p ? (p.code ? `${p.code} · ${p.name}` : p.name) : t('internos.tab_proyectos')
  return (
    <Marco titulo={titulo} onClose={onClose}
      sub={p && [p.manager_name && `${t('internos.ficha_responsable')}: ${p.manager_name}`, `${fmtDate(p.start_date)} – ${fmtDate(p.end_date)}`].filter(Boolean).join(' · ')}
      insignias={p && <StatusBadge kind="neutral" caps={false}>{estado(p.status)}</StatusBadge>}>
      <Carga cargando={q.isLoading} error={q.error}>{() => p && (
        <>
          {p.progress != null && <Bloque titulo={t('internos.ficha_avance')}><LoadBar value={p.progress} label={`${fmtNumber(p.progress, 0)}%`} /></Bloque>}
          <Bloque titulo={t('internos.descripcion')}><Texto valor={p.description} /></Bloque>
          <Bloque titulo={t('internos.ficha_hitos')}>
            {!p.milestones.length ? <EmptyState compacto title={t('internos.ficha_sin_hitos')} /> : (
              <ul className="int-ficha__lista">
                {p.milestones.map(h => (
                  <li key={h.id} className="int-ficha__fila">
                    <div className="u-min0 u-flex1">
                      <div className="int-item__titulo">{h.name}</div>
                      <div className="int-sub">{[h.due_date && t('internos.para_el', { fecha: fmtDate(h.due_date) }), h.amount != null && fmtMoneda(h.amount)].filter(Boolean).join(' · ')}</div>
                    </div>
                    {h.is_completed
                      ? <StatusBadge kind="success" caps={false}>{t('internos.ficha_completado')}</StatusBadge>
                      : h.billing_status && <StatusBadge kind="neutral" caps={false}>{estado(h.billing_status)}</StatusBadge>}
                  </li>
                ))}
              </ul>
            )}
          </Bloque>
          <Bloque titulo={t('internos.ficha_uat')}>
            {!p.uat.length ? <EmptyState compacto title={t('internos.ficha_sin_uat')} /> : (
              <ul className="int-ficha__lista">
                {p.uat.map(s => (
                  <li key={s.id}>
                    <Pulsable className="int-ficha__fila int-ficha__fila--boton" onClick={() => onAbrir({ tipo: 'uat', id: s.id })}
                      aria-label={t('internos.ficha_abrir', { nombre: s.title })}>
                      <div className="u-min0 u-flex1">
                        <div className="int-item__titulo">{s.code ? `${s.code} · ${s.title}` : s.title}</div>
                        {s.deadline && <div className="int-sub">{t('internos.para_el', { fecha: fmtDate(s.deadline) })}</div>}
                      </div>
                      <StatusBadge kind="neutral" caps={false}>{estado(s.status)}</StatusBadge>
                      {s.signed && <StatusBadge kind="success" caps={false}>{t('internos.firmada')}</StatusBadge>}
                    </Pulsable>
                  </li>
                ))}
              </ul>
            )}
          </Bloque>
        </>
      )}</Carga>
    </Marco>
  )
}

const TONO_CASO: Record<string, 'success' | 'danger' | 'warning' | 'neutral'> = { passed: 'success', failed: 'danger', conditional: 'warning' }

function FichaUat({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useT()
  const estado = useEstado()
  const q = useQuery({ queryKey: ['internal-portal', 'uat', id], queryFn: () => portalInternoApi.uatDetalle(id) })
  const s = q.data
  return (
    <Marco titulo={s ? (s.code ? `${s.code} · ${s.title}` : s.title) : t('internos.ficha_uat')} onClose={onClose}
      sub={s && [s.project_name, s.deadline && t('internos.para_el', { fecha: fmtDate(s.deadline) }), s.test_environment].filter(Boolean).join(' · ')}
      insignias={s && (
        <>
          <StatusBadge kind={TONO_CASO[s.status] || 'neutral'} caps={false}>{estado(s.status)}</StatusBadge>
          {s.signed && <StatusBadge kind="success" caps={false}>{t('internos.firmada')}</StatusBadge>}
        </>
      )}>
      <Carga cargando={q.isLoading} error={q.error}>{() => s && (
        <>
          <Bloque titulo={t('internos.descripcion')}><Texto valor={s.description} /></Bloque>
          {(s.signed || s.result) && (
            <Bloque titulo={t('internos.ficha_resultado')}>
              <div className="u-wrap-6">
                {s.result && <StatusBadge kind={TONO_CASO[s.result] || 'neutral'} caps={false}>{estado(s.result)}</StatusBadge>}
                {s.signed_at && <span className="int-sub">{s.signed_by_name
                  ? t('internos.ficha_firmada_por', { nombre: s.signed_by_name, fecha: fmtDate(s.signed_at) })
                  : t('internos.ficha_firmada_el', { fecha: fmtDate(s.signed_at) })}</span>}
              </div>
              {s.notes && <p className="int-ficha__texto int-mt">{s.notes}</p>}
            </Bloque>
          )}
          {s.test_guide_url && (
            <Bloque titulo={t('internos.ficha_guia')}>
              <a className="int-enlace" href={s.test_guide_url} target="_blank" rel="noopener noreferrer">{s.test_guide_url}</a>
            </Bloque>
          )}
          <Bloque titulo={t('internos.ficha_casos')}>
            {!s.cases.length ? <EmptyState compacto title={t('internos.ficha_sin_casos')} /> : (
              <ul className="int-ficha__lista">
                {s.cases.map(c => (
                  <li key={c.id} className="ds-card ds-card--compacto int-ficha__caso">
                    <div className="int-ficha__fila">
                      <div className="int-item__titulo u-flex1">{c.title}</div>
                      <StatusBadge kind={TONO_CASO[c.status] || 'neutral'} caps={false}>{estado(c.status)}</StatusBadge>
                    </div>
                    {c.steps && <div className="int-sub"><strong>{t('internos.ficha_pasos')}:</strong> {c.steps}</div>}
                    {c.expected_result && <div className="int-sub"><strong>{t('internos.ficha_esperado')}:</strong> {c.expected_result}</div>}
                    {c.actual_result && <div className="int-sub"><strong>{t('internos.ficha_obtenido')}:</strong> {c.actual_result}</div>}
                    {c.notes && <div className="int-sub">{c.notes}</div>}
                  </li>
                ))}
              </ul>
            )}
          </Bloque>
          {!!s.issues.length && (
            <Bloque titulo={t('internos.ficha_incidencias')}>
              <ul className="int-ficha__lista">
                {s.issues.map(i => (
                  <li key={i.id} className="int-ficha__fila">
                    <div className="u-min0 u-flex1">
                      <div className="int-item__titulo">{i.title}</div>
                      {i.description && <div className="int-sub">{i.description}</div>}
                    </div>
                    {i.severity && <StatusBadge kind={i.severity === 'blocker' || i.severity === 'high' ? 'danger' : 'neutral'} caps={false}>{estado(i.severity)}</StatusBadge>}
                    {i.status && <StatusBadge kind="neutral" caps={false}>{estado(i.status)}</StatusBadge>}
                  </li>
                ))}
              </ul>
            </Bloque>
          )}
        </>
      )}</Carga>
    </Marco>
  )
}

function FichaTicket({ cid, id, onClose }: { cid: string; id: string; onClose: () => void }) {
  const t = useT()
  const estado = useEstado()
  const q = useQuery({ queryKey: ['internal-portal', cid, 'ticket', id], queryFn: () => portalInternoApi.ticket(cid, id) })
  const k = q.data
  return (
    <Marco titulo={k ? [k.number, k.title].filter(Boolean).join(' · ') : t('internos.tab_tickets')} onClose={onClose}
      sub={k && [fmtDate(k.created_at), k.resolved_at ? t('internos.ficha_resuelto', { fecha: fmtDate(k.resolved_at) })
        : k.sla_resolution_due && t('internos.ficha_vence', { fecha: fmtDate(k.sla_resolution_due) })].filter(Boolean).join(' · ')}
      insignias={k && (
        <>
          {k.priority && <StatusBadge kind="neutral" caps={false}>{estado(k.priority)}</StatusBadge>}
          <StatusBadge kind="neutral" caps={false}>{estado(k.status)}</StatusBadge>
          <StatusBadge kind={k.sla_resolution_breached ? 'danger' : 'success'} caps={false}>
            {k.sla_resolution_breached ? t('internos.fuera_de_plazo') : t('internos.en_plazo')}
          </StatusBadge>
        </>
      )}>
      <Carga cargando={q.isLoading} error={q.error}>{() => k && (
        <>
          <Bloque titulo={t('internos.descripcion')}><Texto valor={k.description} /></Bloque>
          <Bloque titulo={t('internos.ficha_conversacion')}>
            {!k.comments.length ? <EmptyState compacto title={t('internos.ficha_sin_comentarios')} /> : (
              <ul className="int-ficha__lista">
                {k.comments.map(c => (
                  <li key={c.id} className="ds-card ds-card--compacto int-ficha__caso">
                    <div className="int-ficha__fila">
                      <span className="int-item__titulo u-flex1">{c.author_name || '—'}</span>
                      {c.is_solution && <StatusBadge kind="success" caps={false}>{t('internos.ficha_solucion')}</StatusBadge>}
                      <span className="int-sub">{fmtDate(c.created_at)}</span>
                    </div>
                    <p className="int-ficha__texto">{c.body}</p>
                  </li>
                ))}
              </ul>
            )}
          </Bloque>
        </>
      )}</Carga>
    </Marco>
  )
}

function FichaCargo({ cid, id, onClose }: { cid: string; id: string; onClose: () => void }) {
  const t = useT()
  const fmtMoneda = useFormatoMoneda()
  const q = useQuery({ queryKey: ['internal-portal', cid, 'charge', id], queryFn: () => portalInternoApi.cargo(cid, id) })
  const c = q.data
  const m = (n: number | null | undefined) => (n == null ? '—' : fmtMoneda(n, { moneda: c?.currency }))
  return (
    <Marco titulo={c ? [c.number, c.period].filter(Boolean).join(' · ') : t('internos.tab_cargos')} onClose={onClose}
      sub={c && `${t('internos.col_importe')}: ${m(c.total)}`}
      insignias={c && <StatusBadge kind="neutral" caps={false}>{etiquetaInterna(t, 'cargo_estado_', c.status)}</StatusBadge>}>
      <Carga cargando={q.isLoading} error={q.error}>{() => c && (
        <Bloque titulo={t('internos.ficha_lineas')}>
          {!c.lines.length ? <EmptyState compacto title={t('internos.sin_cargos')} /> : (
            <ul className="int-ficha__lista">
              {c.lines.map((l, i) => (
                <li key={l.id || i} className="int-ficha__fila">
                  <div className="u-min0 u-flex1">
                    <div className="int-item__titulo">{l.description || etiquetaInterna(t, 'fuente_', String(l.source))}</div>
                    <div className="int-sub">{[l.project_name, etiquetaInterna(t, 'fuente_', String(l.source)),
                      l.quantity != null && `${t('internos.ficha_cantidad')}: ${fmtNumber(l.quantity, 2)}`,
                      l.unit_amount != null && `${t('internos.ficha_precio')}: ${m(l.unit_amount)}`].filter(Boolean).join(' · ')}</div>
                  </div>
                  <span className="int-td--num">{m(l.amount)}</span>
                </li>
              ))}
            </ul>
          )}
        </Bloque>
      )}</Carga>
    </Marco>
  )
}

function FichaPeticion({ p, onClose }: { p: Peticion; onClose: () => void }) {
  const t = useT()
  const estado = useEstado()
  return (
    <Marco titulo={p.title} onClose={onClose} sub={fmtDate(p.created_at)}
      insignias={<StatusBadge kind="neutral" caps={false}>{estado(p.status)}</StatusBadge>}>
      <Bloque titulo={t('internos.descripcion')}><Texto valor={p.description} /></Bloque>
    </Marco>
  )
}

/** Pinta la ficha abierta (o nada). Las fichas de proyecto abren las de sus UAT. */
export function FichaDelPortal({ cid, ficha, onAbrir, onClose }: {
  cid: string; ficha: FichaAbierta | null; onAbrir: (f: FichaAbierta) => void; onClose: () => void
}) {
  if (!ficha) return null
  switch (ficha.tipo) {
    case 'proyecto': return <FichaProyecto cid={cid} id={ficha.id} onClose={onClose} onAbrir={onAbrir} />
    case 'uat': return <FichaUat id={ficha.id} onClose={onClose} />
    case 'ticket': return <FichaTicket cid={cid} id={ficha.id} onClose={onClose} />
    case 'cargo': return <FichaCargo cid={cid} id={ficha.id} onClose={onClose} />
    case 'peticion': return <FichaPeticion p={ficha.peticion} onClose={onClose} />
  }
}
