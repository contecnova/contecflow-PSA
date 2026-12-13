/**
 * Pestaña «Valor» de `/fde` (PENDIENTE 75, docs/FDE.md §1.4): resultados de valor comprometidos con la cuenta,
 * sus mediciones (serie con Recharts y los tokens del tema), los indicadores de la cuenta (tiempo hasta el primer
 * valor, % de objetivos cumplidos, ROI estimado) y «publicar en el portal» por resultado. El responsable es un
 * CONTACTO del cliente (lista de contactos del cliente de siempre).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Target, TrendingUp } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BarraDeFiltros, Button, CampoFecha, EmptyState, Input, KpiCard, LoadBar, Modal, PieDeModal, ProjectSelect, Select, Spinner, Switch, Tabla, TablaSimple, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { fmtDate, fmtNumber, fmtPct } from '../../utils/helpers'
import { useChartTheme } from '../../charts/useChartTheme'
import { tooltipDelTemaConBorde } from '../../constants/estilosGrafico'
import { clientsApi } from '../../services/api/activosClientes'
import { CLAVES_FDE, ESTADOS_DE_RESULTADO, FUENTES_DE_MEDICION, fdeApi } from '../../services/api/fde'
import type { FuenteMedicion, Resultado, ResultadoIn } from '../../services/api/fde'
import { EstadoFde, SelectorDeCuenta, useAvisoDeError, useEtiquetaFde, useOpcionesFde } from './comun'

/** Contactos del cliente (responsable del resultado o firma de una fase): nombre y cargo, nunca el id. */
export function useContactosDelCliente(clientId: string) {
  return useQuery({
    queryKey: ['clients', clientId, 'contacts'],
    queryFn: () => clientsApi.contacts(clientId).then(r => r.data),
    enabled: !!clientId,
  })
}

type Formulario = {
  indicador: string; unidad: string; proyecto: string; valor_partida: string; objetivo: string; fecha_comprometida: string
  estado: string; responsable_contacto_id: string; ahorro_anual: string; publicado_en_portal: boolean
}

const numero = (v: string) => (v.trim() === '' ? null : Number(v))

function FormularioDeResultado({ clientId, resultado, onClose }: { clientId: string; resultado: Resultado | null; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const moneda = useFormatoMoneda()
  const { tokens } = useChartTheme()
  const contactos = useContactosDelCliente(clientId)
  const [f, setF] = useState<Formulario>({
    indicador: resultado?.indicador ?? '', unidad: resultado?.unidad ?? '', proyecto: resultado?.proyecto?.codigo ?? '',
    valor_partida: resultado?.valor_partida?.toString() ?? '', objetivo: resultado?.objetivo?.toString() ?? '',
    fecha_comprometida: resultado?.fecha_comprometida ?? '', estado: resultado?.estado ?? 'propuesto',
    responsable_contacto_id: resultado?.responsable_contacto_id ?? '', ahorro_anual: resultado?.ahorro_anual?.toString() ?? '',
    publicado_en_portal: resultado?.publicado_en_portal ?? false,
  })
  const [proyectoId, setProyectoId] = useState('')
  const [m, setM] = useState<{ fecha: string; valor: string; fuente: FuenteMedicion; nota: string }>({ fecha: '', valor: '', fuente: 'manual', nota: '' })
  const poner = (p: Partial<Formulario>) => setF(x => ({ ...x, ...p }))
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_FDE.valor(clientId) })
  const guardar = useMutation({
    mutationFn: (d: ResultadoIn) => (resultado ? fdeApi.cambiarResultado(resultado.codigo, d) : fdeApi.crearResultado(d)),
    onSuccess: () => { toast.success(t('fde.guardado')); refrescar(); onClose() },
    onError: aviso,
  })
  const medir = useMutation({
    mutationFn: () => fdeApi.medir(resultado?.codigo ?? '', { fecha: m.fecha || null, valor: Number(m.valor), fuente: m.fuente, nota: m.nota || null }),
    onSuccess: () => { toast.success(t('fde.medicion_guardada')); setM({ fecha: '', valor: '', fuente: 'manual', nota: '' }); refrescar() },
    onError: aviso,
  })
  const enviar = () => guardar.mutate({
    ...(resultado ? {} : { client_id: clientId }), indicador: f.indicador.trim(), unidad: f.unidad || null,
    proyecto: f.proyecto || null, valor_partida: numero(f.valor_partida), objetivo: numero(f.objetivo),
    fecha_comprometida: f.fecha_comprometida || null, estado: f.estado as ResultadoIn['estado'],
    responsable_contacto_id: f.responsable_contacto_id || null, ahorro_anual: numero(f.ahorro_anual),
    publicado_en_portal: f.publicado_en_portal,
  })
  const serie = (resultado?.mediciones ?? []).map(x => ({ fecha: fmtDate(x.fecha), valor: x.valor }))
  return (
    <Modal open onClose={onClose} size="xl" title={resultado ? `${resultado.codigo} · ${resultado.indicador}` : t('fde.nuevo_resultado')} subtitle={t('fde.resultado_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input className="ui-rejilla-campos__ancho" label={t('fde.indicador')} required maxLength={255} value={f.indicador} onChange={ev => poner({ indicador: ev.target.value })} />
          <Input label={t('fde.unidad')} maxLength={30} value={f.unidad} onChange={ev => poner({ unidad: ev.target.value })} hint={t('fde.unidad_ayuda')} />
          <Input label={t('fde.valor_partida')} type="number" value={f.valor_partida} onChange={ev => poner({ valor_partida: ev.target.value })} />
          <Input label={t('fde.objetivo')} type="number" value={f.objetivo} onChange={ev => poner({ objetivo: ev.target.value })} />
          <CampoFecha label={t('fde.fecha_comprometida')} value={f.fecha_comprometida} onChange={v => poner({ fecha_comprometida: v })} />
          <Select label={t('fde.estado')} placeholder={false} value={f.estado} options={op('estado_resultado', ESTADOS_DE_RESULTADO)} onChange={ev => poner({ estado: ev.target.value })} />
          <ProjectSelect label={t('fde.proyecto_opcional')} value={proyectoId} placeholder={resultado?.proyecto ? `${resultado.proyecto.codigo} · ${resultado.proyecto.nombre}` : undefined}
            onChange={(id, p) => { setProyectoId(id); poner({ proyecto: p?.code ?? '' }) }} />
          <Select label={t('fde.responsable_cliente')} value={f.responsable_contacto_id} disabled={contactos.isLoading}
            options={(contactos.data ?? []).map(c => ({ value: c.id, label: c.job_title ? `${c.full_name} · ${c.job_title}` : c.full_name }))}
            onChange={ev => poner({ responsable_contacto_id: ev.target.value })} hint={t('fde.responsable_cliente_ayuda')} />
          <Input label={t('fde.ahorro_anual', { moneda: moneda.simbolo })} type="number" min={0} value={f.ahorro_anual} onChange={ev => poner({ ahorro_anual: ev.target.value })} />
          <Switch checked={f.publicado_en_portal} onChange={v => poner({ publicado_en_portal: v })} label={t('fde.publicar_en_portal')} ayuda={t('fde.publicar_en_portal_ayuda')} />
        </div>
        {resultado && (
          <section className="u-stack-12" aria-label={t('fde.mediciones')}>
            <h3 className="ds-eyebrow">{t('fde.mediciones')}</h3>
            {serie.length === 0 ? <EmptyState compacto icon={<TrendingUp />} title={t('fde.sin_mediciones')} /> : (
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={serie} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                  <CartesianGrid stroke={tokens.surface3} strokeDasharray="3 3" />
                  <XAxis dataKey="fecha" tick={{ fill: tokens.text3, fontSize: 'var(--text-xs)' }} minTickGap={24} />
                  <YAxis width={48} tick={{ fill: tokens.text3, fontSize: 'var(--text-xs)' }} />
                  <Tooltip contentStyle={tooltipDelTemaConBorde(tokens)} />
                  {resultado.objetivo != null && <ReferenceLine y={resultado.objetivo} stroke={tokens.success} strokeDasharray="4 3" label={{ value: t('fde.objetivo'), fill: tokens.text3, fontSize: 'var(--text-xs)' }} />}
                  {resultado.valor_partida != null && <ReferenceLine y={resultado.valor_partida} stroke={tokens.text3} strokeDasharray="2 3" label={{ value: t('fde.valor_partida'), fill: tokens.text3, fontSize: 'var(--text-xs)' }} />}
                  <Line type="monotone" dataKey="valor" name={resultado.unidad || t('fde.valor')} stroke={tokens.accent} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
            {resultado.mediciones.length > 0 && (
              <TablaSimple>
                <caption className="u-sr-only">{t('fde.mediciones')}</caption>
                <thead><tr><th scope="col">{t('fde.fecha')}</th><th scope="col">{t('fde.valor')}</th><th scope="col">{t('fde.fuente')}</th><th scope="col">{t('fde.nota')}</th></tr></thead>
                <tbody>
                  {[...resultado.mediciones].reverse().map((x, i) => (
                    <tr key={`${x.fecha}-${i}`}><td>{fmtDate(x.fecha)}</td><td>{fmtNumber(x.valor, 2)} {resultado.unidad ?? ''}</td><td>{e('fuente', x.fuente)}</td><td>{x.nota ?? '—'}</td></tr>
                  ))}
                </tbody>
              </TablaSimple>
            )}
            <div className="ui-rejilla-campos">
              <CampoFecha label={t('fde.fecha')} value={m.fecha} onChange={v => setM(x => ({ ...x, fecha: v }))} />
              <Input label={t('fde.valor')} type="number" required value={m.valor} onChange={ev => setM(x => ({ ...x, valor: ev.target.value }))} />
              <Select label={t('fde.fuente')} placeholder={false} value={m.fuente} options={op('fuente', FUENTES_DE_MEDICION)} onChange={ev => setM(x => ({ ...x, fuente: ev.target.value as FuenteMedicion }))} />
              <Textarea className="ui-rejilla-campos__ancho" label={t('fde.nota')} rows={2} maxLength={500} value={m.nota} onChange={ev => setM(x => ({ ...x, nota: ev.target.value }))} />
              <div className="ui-rejilla-campos__accion">
                <Button variant="secondary" icon={<Plus />} loading={medir.isPending} disabled={m.valor.trim() === '' || Number.isNaN(Number(m.valor))} onClick={() => medir.mutate()}>{t('fde.anotar_medicion')}</Button>
              </div>
            </div>
          </section>
        )}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!f.indicador.trim()} onClick={enviar}>{t('fde.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function ValorFde({ cuenta, onCuenta }: { cuenta: string; onCuenta: (clientId: string) => void }) {
  const t = useAppT()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const moneda = useFormatoMoneda()
  const [abierto, setAbierto] = useState<string | null>(null)
  const [nuevo, setNuevo] = useState(false)
  const { data, isLoading } = useQuery({ queryKey: CLAVES_FDE.valor(cuenta), queryFn: () => fdeApi.valor(cuenta), enabled: !!cuenta })
  const publicar = useMutation({
    mutationFn: ({ codigo, si }: { codigo: string; si: boolean }) => fdeApi.cambiarResultado(codigo, { publicado_en_portal: si }),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVES_FDE.valor(cuenta) }),
    onError: aviso,
  })
  const ind = data?.indicadores
  const resultado = abierto ? data?.resultados.find(r => r.codigo === abierto) ?? null : null
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={cuenta ? <Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('fde.nuevo_resultado')}</Button> : undefined}>
        <SelectorDeCuenta suelto valor={cuenta} onChange={onCuenta} />
      </BarraDeFiltros>
      {!cuenta ? <EmptyState icon={<Target />} title={t('fde.elige_cuenta')} description={t('fde.elige_cuenta_valor')} /> : isLoading || !data ? <Spinner /> : (
        <>
          {ind && (
            <div className="ds-grid-stats">
              <KpiCard label={t('fde.pct_objetivos')} value={ind.pct_objetivos_cumplidos == null ? '—' : fmtPct(ind.pct_objetivos_cumplidos)}
                sub={t('fde.conseguidos_de', { conseguidos: ind.conseguidos, total: ind.resultados })} />
              <KpiCard label={t('fde.dias_primer_valor')} value={ind.dias_hasta_primer_valor == null ? '—' : fmtNumber(ind.dias_hasta_primer_valor, 0)} />
              <KpiCard label={t('fde.ahorro_anual_total')} value={moneda(ind.ahorro_anual, { decimales: 0 })} sub={t('fde.coste_proyectos', { coste: moneda(ind.coste_proyectos, { decimales: 0 }) })} />
              <KpiCard label={t('fde.roi_estimado')} value={ind.roi_estimado_pct == null ? '—' : fmtPct(ind.roi_estimado_pct)} accent />
              <KpiCard label={t('fde.progreso_medio')} value={ind.progreso_medio == null ? '—' : fmtPct(ind.progreso_medio)} />
            </div>
          )}
          <Tabla<Resultado> etiqueta={t('fde.resultados')} filas={data.resultados} claveDeFila={r => r.codigo} ordenable
            onFila={r => setAbierto(r.codigo)} vacio={{ icono: <Target size={28} />, titulo: t('fde.sin_resultados') }}
            columnas={[
              { key: 'codigo', label: t('fde.resultado'), cabeceraDeFila: true, render: (_, r) => `${r.codigo} · ${r.indicador}`, valorOrden: r => r.codigo },
              { key: 'proyecto', label: t('fde.proyecto'), render: (_, r) => (r.proyecto ? `${r.proyecto.codigo} · ${r.proyecto.nombre}` : '—') },
              { key: 'objetivo', label: t('fde.partida_objetivo'), render: (_, r) => `${r.valor_partida == null ? '—' : fmtNumber(r.valor_partida, 2)} → ${r.objetivo == null ? '—' : fmtNumber(r.objetivo, 2)} ${r.unidad ?? ''}` },
              { key: 'ultima', label: t('fde.ultima_medicion'), render: (_, r) => (r.ultima ? `${fmtNumber(r.ultima.valor, 2)} · ${fmtDate(r.ultima.fecha)}` : '—') },
              { key: 'progreso', label: t('fde.progreso'), render: (_, r) => (r.progreso == null ? '—' : <LoadBar modo="avance" value={r.progreso} label={t('fde.progreso_de', { pct: fmtPct(r.progreso) })} />), valorOrden: r => r.progreso ?? -1 },
              { key: 'fecha_comprometida', label: t('fde.fecha_comprometida'), render: (_, r) => fmtDate(r.fecha_comprometida) },
              { key: 'estado', label: t('fde.estado'), render: (_, r) => <EstadoFde catalogo="estado_resultado" valor={r.estado} />, valorOrden: r => r.estado },
              { key: 'publicado_en_portal', label: t('fde.en_portal'), render: (_, r) => (
                <Switch checked={r.publicado_en_portal} aria-label={t('fde.publicar_resultado', { codigo: r.codigo })}
                  onChange={si => publicar.mutate({ codigo: r.codigo, si })} />
              ) },
            ]} />
        </>
      )}
      {resultado && <FormularioDeResultado key={resultado.codigo} clientId={cuenta} resultado={resultado} onClose={() => setAbierto(null)} />}
      {nuevo && <FormularioDeResultado clientId={cuenta} resultado={null} onClose={() => setNuevo(false)} />}
    </div>
  )
}
