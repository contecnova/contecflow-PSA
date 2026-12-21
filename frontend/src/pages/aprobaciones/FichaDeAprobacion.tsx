/**
 * Ficha de una solicitud de aprobación (15-12-2026, encargo del usuario): al pulsar una solicitud de la bandeja se
 * ve qué se aprueba (datos clave y enlace a su pantalla), el circuito completo (quién decidió cada paso, cuándo y
 * con qué nota; quién puede decidir el actual; qué queda) y, si es mi turno, se decide desde aquí.
 *
 * Una sola petición al abrir (`GET /approvals/requests/{id}/detail`, en caché por solicitud con React Query).
 */
import { useId, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Check, ExternalLink, X } from 'lucide-react'
import { approvalsApi } from '../../services/api'
import type { DatoDeSolicitud, FichaDeSolicitud, PasoDeLaFicha } from '../../services/api/tipos-rendimiento'
import { Button, DatosDeFicha, EmptyState, EnlaceBoton, FichaLateral, LineaDeTiempo, SeccionDeFicha, StatusBadge, Textarea } from '../../components/ui'
import type { EstadoDePaso, PasoDeLinea, StatusBadgeKind } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { puedeAbrir } from '../../permisos/navegacion'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate, fmtDateTime, fmtNumber, fmtRelative, formatearMoneda } from '../../utils/helpers'
import { etiquetaDeTipo } from '../../lib/legible'
import type { T } from './compartido'

const PASO_EN_LINEA: Record<PasoDeLaFicha['estado'], EstadoDePaso> = {
  aprobado: 'hecho', rechazado: 'rechazado', en_curso: 'en_curso', pendiente: 'pendiente', omitido: 'omitido', no_alcanzado: 'omitido',
}
const TONO_DE_SOLICITUD: Record<FichaDeSolicitud['estado'], StatusBadgeKind> = {
  pending: 'warning', approved: 'success', rejected: 'danger', cancelled: 'neutral',
}

function valorDe(d: DatoDeSolicitud, t: T): string {
  switch (d.tipo) {
    case 'dinero': return d.moneda ? formatearMoneda(Number(d.valor), d.moneda) : fmtNumber(Number(d.valor), 2)
    case 'fecha': return fmtDate(String(d.valor))
    case 'numero': return fmtNumber(Number(d.valor), 2)
    // Sí/no con su significado («Facturable» / «No facturable»): se lee mejor y no repite la palabra en cada idioma.
    case 'si_no': return t(`approvals.ficha.valor.${d.clave}_${d.valor ? 'si' : 'no'}`)
    default: return String(d.valor)
  }
}

function DetalleDelPaso({ p, t }: { p: PasoDeLaFicha; t: T }) {
  const quedan = p.pueden_decidir_total - p.pueden_decidir.length
  return (
    <>
      {(p.informativo || p.origen || p.votos_necesarios > 1) && (
        <div className="ds-row-wrap apv-ficha__marcas">
          {p.informativo && <StatusBadge caps={false}>{t('approvals.ficha.informativo')}</StatusBadge>}
          {p.origen && <StatusBadge caps={false} kind="purple">{t('approvals.ficha.politica')}</StatusBadge>}
          {p.votos_necesarios > 1 && <StatusBadge caps={false}>{t('approvals.ficha.votos', { n: p.votos_necesarios })}</StatusBadge>}
        </div>
      )}
      {p.decisiones.map((d, i) => (
        <div key={i} className="apv-ficha__decision">
          <strong>{t(`approvals.ficha.decision.${d.decision}`)}</strong>{' '}
          {d.quien}{d.externo && ` (${t('approvals.ficha.externo')})`}
          {d.delegado_en && ` ${t('approvals.ficha.delegado_en', { quien: d.delegado_en })}`}
          {d.cuando && <span className="ds-muted"> · {fmtDateTime(d.cuando)}</span>}
          {d.nota && <blockquote className="apv-ficha__nota">{d.nota}</blockquote>}
        </div>
      ))}
      {(p.estado === 'en_curso' || p.estado === 'pendiente') && (
        p.pueden_decidir_total === 0
          ? <EmptyState compacto title={t('approvals.ficha.nadie')} />
          : <div className="ds-muted">
              {t('approvals.ficha.pueden', { nombres: p.pueden_decidir.join(', ') })}
              {quedan > 0 && ` ${t('approvals.ficha.y_mas', { n: quedan })}`}
            </div>
      )}
    </>
  )
}

function Contenido({ f, onDecidido }: { f: FichaDeSolicitud; onDecidido: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const idNota = useId()
  const { puede } = useAuth()
  const [nota, setNota] = useState('')
  const decidir = useMutation({
    mutationFn: (decision: 'approved' | 'rejected') => approvalsApi.decide(f.id, { decision, note: nota || undefined }),
    onSuccess: () => { toast.success(t('approvals.decision_registered')); onDecidido() },
    onError: e => toast.error(extractErr(e, t('approvals.error_generic'))),
  })
  const pasos: PasoDeLinea[] = f.circuito.map(p => ({
    clave: `${p.orden}-${p.nombre}`,
    titulo: <>{t('approvals.step_n', { order: p.orden })}: {p.nombre}</>,
    estado: PASO_EN_LINEA[p.estado],
    etiquetaEstado: t(`approvals.ficha.paso.${p.estado}`),
    detalle: <DetalleDelPaso p={p} t={t} />,
  }))
  return (
    <>
      <div>
        <div className="ds-row-wrap">
          <StatusBadge kind={TONO_DE_SOLICITUD[f.estado]}>{t(`approvals.ficha.estado.${f.estado}`)}</StatusBadge>
          <span className="ds-muted u-xs">{etiquetaDeTipo(t, f.tipo)}</span>
        </div>
        <h3 className="ds-ficha__resumen">{f.resumen || etiquetaDeTipo(t, f.tipo)}</h3>
        <div className="ds-muted">{t('approvals.ficha.pedida', { quien: f.solicitante ?? '—', cuando: fmtDateTime(f.creada) })}</div>
        {f.flujo && <div className="ds-muted">{t('approvals.ficha.flujo', { nombre: f.flujo })}</div>}
        {f.paso_actual_desde && <div className="apv-solicitud__urgente">{t('approvals.ficha.esperando', { cuando: fmtRelative(f.paso_actual_desde) })}</div>}
      </div>

      <SeccionDeFicha titulo={t('approvals.ficha.que_se_aprueba')}>
        {f.datos.length === 0
          ? <EmptyState compacto title={t('approvals.ficha.sin_datos')} />
          : <DatosDeFicha datos={f.datos.map(d => ({ clave: d.clave, etiqueta: t(`approvals.ficha.dato.${d.clave}`), valor: valorDe(d, t) }))} />}
        {f.pantalla && puedeAbrir(f.pantalla, puede) && (
          <EnlaceBoton to={f.pantalla} size="sm" variant="ghost" icon={<ExternalLink />}>{t('approvals.ficha.abrir')}</EnlaceBoton>
        )}
      </SeccionDeFicha>

      <SeccionDeFicha titulo={t('approvals.ficha.circuito')}>
        <LineaDeTiempo pasos={pasos} ariaLabel={t('approvals.ficha.circuito')} />
        {f.nota_final && <p className="apv-ficha__nota">{t('approvals.ficha.nota_final')}: {f.nota_final}</p>}
      </SeccionDeFicha>

      {f.puedo_decidir && (
        <section className="ds-card ds-card--compacto ds-stack-sm" aria-label={t('approvals.ficha.tu_turno')}>
          <strong>{t('approvals.ficha.tu_turno')}</strong>
          <Textarea id={idNota} label={t('approvals.ficha.nota')} rows={2} value={nota} onChange={e => setNota(e.target.value)} />
          <div className="apv-solicitud__botones">
            <Button size="sm" variant="secondary" icon={<X />} disabled={decidir.isPending || !nota.trim()}
              title={nota.trim() ? undefined : t('approvals.motivo_del_rechazo')} onClick={() => decidir.mutate('rejected')}>
              {t('approvals.reject_action')}
            </Button>
            <Button size="sm" icon={<Check />} loading={decidir.isPending} onClick={() => decidir.mutate('approved')}>
              {t('approvals.approve_action')}
            </Button>
          </div>
        </section>
      )}
    </>
  )
}

export default function FichaDeAprobacion({ id, onCerrar, onDecidido }: {
  id: string | null; onCerrar: () => void; onDecidido: () => void
}) {
  const t = useAppT()
  const q = useQuery({
    queryKey: ['approvals-detail', id],
    queryFn: () => approvalsApi.detalle(id as string).then(r => r.data),
    enabled: Boolean(id),
  })
  return (
    <FichaLateral open={Boolean(id)} onClose={onCerrar} titulo={t('approvals.ficha.titulo')} cerrar={t('approvals.ficha.cerrar')}
      tituloDeError={t('approvals.ficha.error')} consulta={q}>
      {f => <Contenido f={f} onDecidido={() => { onDecidido(); onCerrar() }} />}
    </FichaLateral>
  )
}
