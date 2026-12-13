/**
 * Asistente sobre los datos de SU cuenta (PENDIENTE 76, bloque 4; docs/portal/PORTAL_DE_VALOR.md §8): preguntas en
 * lenguaje natural («¿cuántas incidencias críticas tuvimos en el trimestre?», «¿qué se decidió en las últimas
 * reuniones?») que el servidor responde SOLO con herramientas de lectura acotadas a la empresa del cliente y a sus
 * permisos (el presupuesto y las facturas, con permiso de presupuesto). Cada pregunta queda auditada. Si pide algo
 * nuevo, propone una petición que el cliente confirma o descarta (nada se crea sin su confirmación). Sin IA
 * configurada responde con las tarjetas de datos.
 */
import { useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Bot, Check, Send, Sparkles, X } from 'lucide-react'
import { AccionesDeFila, Button, StatusBadge, Textarea } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtNumber, fmtPct } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalBanner, PortalCard, PortalEmpty, PortalPageHeader, formatMoney } from './PortalUI'
import { portalValorApi } from './portalValorApi'
import type { RespuestaDelAsistente } from './portalValorApi'

type Datos = Record<string, unknown>
type Fila = Record<string, unknown>
const lista = (v: unknown): Fila[] => (Array.isArray(v) ? (v as Fila[]) : [])
const txt = (v: unknown) => (v == null ? '—' : String(v))
const num = (v: unknown) => (typeof v === 'number' ? v : null)

/** Resumen legible de cada herramienta (nunca el JSON en crudo ni ids). */
function useResumenes(): Record<string, (d: Datos) => ReactNode> {
  const t = useLang()
  return {
    cuenta_incidencias: d => (
      <div className="u-stack-6">
        <span>{t('pv.asis_incidencias', { total: txt(d.total), dias: txt(d.dias), abiertas: txt(d.abiertas) })}</span>
        <span className="u-wrap-6">{Object.entries((d.por_prioridad as Record<string, number>) ?? {}).map(([p, n]) => (
          <StatusBadge key={p} kind="neutral" caps={false}>{t(`pv.prioridad_${p}`)}: {n}</StatusBadge>))}</span>
      </div>),
    cuenta_gasto: d => (
      <ul className="u-stack-6 u-lista">{lista(d.proyectos).map((p, i) => (
        <li key={i}>{txt(p.proyecto)}: {t('pv.asis_horas', { consumidas: fmtNumber(num(p.horas_consumidas), 0), previstas: fmtNumber(num(p.horas_previstas), 0) })}</li>))}</ul>),
    cuenta_decisiones: d => (
      <ul className="u-stack-6 u-lista">{lista(d.reuniones).map((r, i) => (
        <li key={i}><strong>{txt(r.reunion)}</strong> · {fmtDate(r.fecha as string)}{lista(r.decisiones).length > 0 && (
          <ul className="u-lista">{(r.decisiones as string[]).map((x, j) => <li key={j}>{x}</li>)}</ul>)}</li>))}</ul>),
    cuenta_aprobaciones: d => (
      <ul className="u-stack-6 u-lista">{lista(d.aprobaciones).map((a, i) => (
        <li key={i}>{txt(a.codigo)} · {txt(a.titulo)} · {t(`pv.aprobacion_${txt(a.estado)}`)}</li>))}</ul>),
    cuenta_facturas: d => (
      <ul className="u-stack-6 u-lista">{lista(d.resumen).map((r, i) => (
        <li key={i}>{t('pv.asis_facturas', { pendiente: formatMoney(num(r.pendiente), r.moneda as string), vencido: formatMoney(num(r.vencido), r.moneda as string) })}</li>))}</ul>),
    cuenta_valor: d => {
      const ind = (d.indicadores ?? {}) as Datos
      return <span>{t('pv.asis_valor', { conseguidos: txt(ind.conseguidos), total: txt(ind.resultados), pct: ind.pct_objetivos_cumplidos == null ? '—' : fmtPct(num(ind.pct_objetivos_cumplidos)) })}</span>
    },
  }
}

interface Turno { pregunta: string; r: RespuestaDelAsistente; propuesta: 'abierta' | 'confirmada' | 'descartada' }

export function PortalAsistenteCuenta() {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const resumenes = useResumenes()
  const [pregunta, setPregunta] = useState('')
  const [turnos, setTurnos] = useState<Turno[]>([])
  const historial = turnos.flatMap(x => [{ role: 'user', content: x.pregunta }, ...(x.r.respuesta ? [{ role: 'assistant', content: x.r.respuesta }] : [])]).slice(-10)
  const preguntar = useMutation({
    mutationFn: (texto: string) => portalValorApi.preguntar(texto, historial),
    onSuccess: (r, texto) => { setTurnos(x => [...x, { pregunta: texto, r, propuesta: 'abierta' }]); setPregunta('') },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  const cerrarPropuesta = (i: number, estado: Turno['propuesta']) => setTurnos(x => x.map((y, j) => (j === i ? { ...y, propuesta: estado } : y)))
  const confirmar = useMutation({
    mutationFn: ({ accion }: { accion: string; i: number }) => portalValorApi.confirmarPropuesta(accion),
    onSuccess: (r, { i }) => { toast.success(t('pv.peticion_creada', { codigo: r.codigo ?? '' })); cerrarPropuesta(i, 'confirmada') },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  const descartar = useMutation({
    mutationFn: ({ accion }: { accion: string; i: number }) => portalValorApi.cancelarPropuesta(accion),
    onSuccess: (_r, { i }) => cerrarPropuesta(i, 'descartada'),
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  const enviar = () => { const x = pregunta.trim(); if (x) preguntar.mutate(x) }
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.asistente_titulo')} subtitle={t('pv.asistente_subtitulo')} icon={Bot} />
      {turnos.length === 0 && <PortalEmpty icon={Sparkles} title={t('pv.asistente_vacio')} description={t('pv.asistente_ejemplos')} />}
      {turnos.map((x, i) => (
        <div key={i} className="u-stack-8">
          <PortalCard tamano="compacto"><strong>{x.pregunta}</strong></PortalCard>
          <PortalCard>
            <div className="u-stack-12">
              {x.r.respuesta ? <p>{x.r.respuesta}</p> : <span className="u-text3-xs">{t('pv.asistente_sin_ia')}</span>}
              {x.r.herramientas.map(h => (
                <div key={h} className="u-stack-6">
                  <span className="ds-eyebrow">{t(`pv.herramienta_${h}`)}</span>
                  {resumenes[h]?.(x.r.datos[h] ?? {})}
                </div>
              ))}
              {x.r.herramientas.length === 0 && <span className="u-text3-xs">{t('pv.asistente_sin_datos')}</span>}
            </div>
          </PortalCard>
          {x.r.propuesta && x.propuesta === 'abierta' && (
            <PortalBanner tone="info" icon={<Sparkles size={18} />} title={t('pv.propuesta_titulo')} body={x.r.propuesta.titulo}
              action={<AccionesDeFila>
                <Button variant="secondary" icon={<X />} loading={descartar.isPending} onClick={() => descartar.mutate({ accion: x.r.propuesta!.accion, i })}>{t('pv.descartar')}</Button>
                <Button icon={<Check />} loading={confirmar.isPending} onClick={() => confirmar.mutate({ accion: x.r.propuesta!.accion, i })}>{t('pv.crear_peticion')}</Button>
              </AccionesDeFila>} />
          )}
          {x.r.propuesta && x.propuesta !== 'abierta' && (
            <span className="u-text3-xs">{t(x.propuesta === 'confirmada' ? 'pv.propuesta_confirmada' : 'pv.propuesta_descartada')}</span>
          )}
        </div>
      ))}
      <div className="ui-rejilla-campos ui-rejilla-campos--con-accion">
        <Textarea className="ui-rejilla-campos__ancho" label={t('pv.tu_pregunta')} rows={2} maxLength={2000} value={pregunta}
          onChange={e => setPregunta(e.target.value)} placeholder={t('pv.pregunta_ejemplo')}
          onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); enviar() } }} />
        <div className="ui-rejilla-campos__accion">
          <Button icon={<Send />} loading={preguntar.isPending} disabled={!pregunta.trim()} onClick={enviar}>{t('pv.preguntar')}</Button>
        </div>
      </div>
    </div>
  )
}
