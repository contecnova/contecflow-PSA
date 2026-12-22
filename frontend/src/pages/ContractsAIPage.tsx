/**
 * ContractsAIPage — H22 (Item H22 cerrado).
 *
 * Analizador de contratos con IA. Soporta dos vías de entrada:
 *   1. Pegar texto del contrato (textarea)
 *   2. Subir PDF (extracción de texto vía pypdf en backend)
 *
 * Opcionalmente se enlaza a un proyecto (parámetro URL ``?project_id=X``).
 * Lista histórica de análisis con vista de detalle por contrato (cláusulas
 * agrupadas por tipo, badges de riesgo, citas verbatim del contrato).
 */
import { useState, useMemo, useId, useRef } from 'react'
import type { CSSProperties } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { contractsAIApi } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import type { ClausulaDeContratoIa, ContratoIa, ContratoIaDetalle } from '../services/api/tipos-finanzas'
import { useToast } from '../context/ToastContext'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Button, Card, Spinner, EmptyState, Drawer, Tabs, IconButton, Select, Textarea, Input, ContractSelect, FormField } from '../components/ui'
import { Coins, DoorOpen, FileText, Flag, Lock, Package, Paperclip, Ruler, ShieldAlert, Sparkles, Timer, TriangleAlert, Upload, X, type LucideIcon } from 'lucide-react'
import { extractErr, fmtDate, fmtDateTime, fmtNumber } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAppLang } from '../i18n/AppLangContext'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import './ContractsAIPage.css'

type ContractItem = ContratoIa
type ContractClause = ClausulaDeContratoIa
type ContractDetail = ContratoIaDetalle

// Etiqueta en i18n: `contractsaipage.clausula_<tipo>`.
const CLAUSE_TYPES = ['payment', 'penalty', 'deliverable', 'milestone', 'sla', 'termination', 'scope', 'confidentiality']

const CLAUSE_TYPE_ICON: Record<string, LucideIcon> = {
  payment:         Coins,
  penalty:         TriangleAlert,
  deliverable:     Package,
  milestone:       Flag,
  sla:             Timer,
  termination:     DoorOpen,
  scope:           Ruler,
  confidentiality: Lock,
}

/** El nombre que se envía al analizar texto pegado: no se enseña tal cual. */
const NOMBRE_TEXTO_PEGADO = 'pasted_text.txt'

const RISK_COLOR: Record<string, string> = {
  high:   'var(--danger)',
  medium: 'var(--warning)',
  low:    'var(--success)',
}

/** Color de datos → custom property que consume `.cai-risk`. */
const riskVar = (level: string): CSSProperties =>
  ({ '--cai-color': RISK_COLOR[level] || 'var(--text-2)' } as CSSProperties)


function ContractDetailPanel({ contractId, onClose }: { contractId: string | number | null; onClose: () => void }) {
  const fmtMoneda = useFormatoMoneda()
  const { t } = useAppLang()
  const idTitulo = useId()
  const { data, isLoading } = useQuery<ContractDetail | null>({
    queryKey: ['contracts-ai', contractId],
    queryFn:  () => contractsAIApi.get(contractId ?? '').then(r => r.data),
    enabled:  !!contractId,
  })

  // Agrupar cláusulas por tipo
  const groups = useMemo<Record<string, ContractClause[]>>(() => {
    if (!data?.clauses) return {}
    const out: Record<string, ContractClause[]> = {}
    for (const cl of data.clauses) {
      const key = cl.clause_type || 'other'
      if (!out[key]) out[key] = []
      out[key].push(cl)
    }
    return out
  }, [data])

  // PENDIENTE 90: el análisis se enlaza con el contrato de la aplicación (se elige por código y nombre).
  const qc = useQueryClient()
  const toast = useToast()
  const enlazar = useMutation({
    mutationFn: (contrato: string) => contractsAIApi.link(String(contractId), contrato || null).then(r => r.data),
    onSuccess: d => { qc.setQueryData(['contracts-ai', contractId], d); qc.invalidateQueries({ queryKey: ['contracts-ai'] }); toast.success(t('contractsaipage.contrato_enlazado')) },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  if (!contractId) return null

  const nivel = (r: string) => (RISK_COLOR[r] ? t(`contractsaipage.riesgo_${r}`) : r)

  return (
    <Drawer onClose={onClose} variant="borde" zIndex="var(--z-modal)"
      backdrop="var(--overlay-light)"
      ariaLabelledby={data ? idTitulo : undefined} ariaLabel={data ? undefined : t('contractsaipage.analisis_de_contrato')} size="lg">
      <div className="cai-panel">
        {isLoading ? <Spinner /> : !data ? <EmptyState icon={<FileText />} title={t('contractsai.no_encontrado')} /> : (
          <>
            <div className="cai-panel__head">
              <div className="u-min0">
                <h2 id={idTitulo} className="cai-panel__title">
                  {data.filename === NOMBRE_TEXTO_PEGADO ? t('contractsaipage.texto_pegado') : (data.filename || t('contractsaipage.analisis_de_contrato'))}
                </h2>
                <div className="cai-panel__meta">
                  <EnlaceAFicha tipo="cliente" id={data.client_id} nombre={data.client_name} /> · {fmtDateTime(data.created_at)}
                  {data.project_id && <> · <EnlaceAFicha tipo="proyecto" id={data.project_id} codigo={data.project_code} nombre={data.project_name} /></>}
                  {data.contract_id && <> · <EnlaceAFicha tipo="contrato" id={data.contract_id} codigo={data.contract_code} nombre={data.contract_name} /></>}
                  {data.risk_level && (
                    <span className="cai-risk cai-risk--head" style={riskVar(data.risk_level)}>
                      {t('contractsaipage.riesgo_nivel', { nivel: nivel(data.risk_level) })}
                    </span>
                  )}
                </div>
              </div>
              <IconButton onClick={onClose} ariaLabel={t('contractsaipage.cerrar')} data-cierra-dialogo=""><X size={16} /></IconButton>
            </div>

            <div className="cai-bloque-margen-inferior">
              <FormField label={t('contractsaipage.contrato')} hint={t('contractsaipage.contrato_ayuda')}>
                <ContractSelect value={data.contract_id ?? ''} placeholder={t('contractsaipage.sin_contrato')} onChange={id => enlazar.mutate(id)} />
              </FormField>
            </div>

            {data.scope_summary && (
              <Card className="cai-bloque-margen-inferior">
                <h4 className="cai-subheading">
                  {t('contractsai.resumen_del_alcance')}
                </h4>
                <div className="cai-summary">
                  {data.scope_summary}
                </div>
              </Card>
            )}

            {data.total_value != null && (
              <Card className="cai-bloque-margen-inferior cai-kpis">
                <div>
                  <div className="cai-kpi__label">{t('contractsaipage.valor_total')}</div>
                  <div className="cai-kpi__value">{fmtMoneda(data.total_value)}</div>
                </div>
                {(data.scope_creep_alerts ?? 0) > 0 && (
                  <div>
                    <div className="cai-kpi__label">{t('contractsaipage.scope_creep')}</div>
                    <div className="cai-kpi__value cai-kpi__value--warning">
                      {t('contractsaipage.n_alertas', { count: data.scope_creep_alerts ?? 0 })}
                    </div>
                  </div>
                )}
              </Card>
            )}

            <h3 className="cai-heading">
              {t('contractsaipage.clausulas_extraidas_n', { count: data.clauses?.length || 0 })}
            </h3>
            {Object.entries(groups).map(([type, list]) => (
              <div key={type} className="cai-group">
                <h4 className="cai-group__title">
                  {(() => { const Icono = CLAUSE_TYPE_ICON[type] ?? FileText; return <Icono size={15} aria-hidden="true" /> })()}
                  {CLAUSE_TYPES.includes(type) ? t(`contractsaipage.clausula_${type}`) : type} ({list.length})
                </h4>
                {list.map((cl) => (
                  <div key={cl.id} className={cl.is_at_risk ? 'ds-card cai-clause is-at-risk' : 'ds-card cai-clause'}>
                    <div className="cai-clause__title">
                      {cl.is_at_risk && <span className="u-danger cai-ico" title={t('contractsaipage.en_riesgo')}><TriangleAlert size={14} aria-label={t('contractsaipage.en_riesgo')} /></span>}
                      {cl.title}
                    </div>
                    {cl.description && (
                      <div className="cai-clause__desc">
                        {cl.description}
                      </div>
                    )}
                    {cl.is_at_risk && cl.risk_reason && (
                      <div className="cai-clause__risk cai-ico">
                        <ShieldAlert size={14} aria-hidden="true" />{cl.risk_reason}
                      </div>
                    )}
                    {(cl.impact_amount != null || cl.due_date) && (
                      <div className="cai-clause__meta">
                        {cl.impact_amount != null && t('contractsaipage.impacto', { importe: fmtMoneda(cl.impact_amount) })}
                        {cl.impact_amount != null && cl.due_date && ' · '}
                        {cl.due_date && t('contractsaipage.vencimiento', { fecha: fmtDate(cl.due_date) })}
                      </div>
                    )}
                    {cl.original_text && (
                      <details className="cai-clause__quote-wrap">
                        <summary>{t('contractsaipage.ver_cita')}</summary>
                        <blockquote className="cai-clause__quote">
                          {cl.original_text}
                        </blockquote>
                      </details>
                    )}
                  </div>
                ))}
              </div>
            ))}
          </>
        )}
      </div>
    </Drawer>
  )
}


export default function ContractsAIPage(): JSX.Element {
  const idCampo = useId()
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [params] = useSearchParams()
  const initialProjectId = params.get('project_id') || ''

  const [mode, setMode] = useState<'text' | 'pdf'>('text')
  const [text, setText] = useState('')
  const [pdfFile, setPdfFile] = useState<File | null>(null)
  const [projectId, setProjectId] = useState(initialProjectId)
  const [clientName, setClientName] = useState('')
  const [openContractId, abrirAnalisis, cerrarAnalisis] = useFichaEnUrl()
  const selectorPdf = useRef<HTMLInputElement>(null)

  // 23-11-2026 (04 A8): lista compartida de proyectos.
  const { data: projects = [] } = useListaDeProyectos()

  const { data: contracts = [], isLoading } = useQuery<ContractItem[]>({
    queryKey: ['contracts-ai', { project_id: initialProjectId }],
    queryFn:  () => contractsAIApi.list(
      initialProjectId ? { project_id: initialProjectId } : {}
    ).then(r => r.data),
  })

  const { mutate: analyzeText, isPending: isAnalyzingText } = useMutation({
    mutationFn: () => contractsAIApi.analyze({
      project_id: projectId || null,
      client_name: clientName || null,
      filename: 'pasted_text.txt',
      contract_text: text,
    }),
    onSuccess: () => {
      toast.success(t('contractsaipage.texto_analizado'))
      setText('')
      qc.invalidateQueries({ queryKey: ['contracts-ai'] })
    },
    onError: e => toast.error(extractErr(e, t('contractsaipage.error_texto'))),
  })

  const { mutate: analyzePdf, isPending: isAnalyzingPdf } = useMutation({
    mutationFn: () => {
      const fd = new FormData()
      fd.append('file', pdfFile as Blob)
      if (projectId)  fd.append('project_id', projectId)
      if (clientName) fd.append('client_name', clientName)
      return contractsAIApi.analyzePdf(fd)
    },
    onSuccess: () => {
      toast.success(t('contractsaipage.pdf_analizado'))
      setPdfFile(null)
      qc.invalidateQueries({ queryKey: ['contracts-ai'] })
    },
    onError: e => toast.error(extractErr(e, t('contractsaipage.error_pdf'))),
  })

  const isAnalyzing = isAnalyzingText || isAnalyzingPdf
  const canSubmit = mode === 'text' ? text.trim().length > 100 : !!pdfFile
  const nivel = (r: string) => (RISK_COLOR[r] ? t(`contractsaipage.riesgo_${r}`) : r)

  return (
    <PageShell>
      <PageHeader
        icon={<FileText />}
        title={t('contractsaipage.titulo')}
        subtitle={t('contractsaipage.subtitulo')}
        showListExport={false}
      />
      <div className="ds-page">

      <Card>
        {/* Formulario de análisis: Intro en un campo analiza como el botón. */}
        <form onSubmit={e => { e.preventDefault(); if (canSubmit && !isAnalyzing) { if (mode === 'text') analyzeText(); else analyzePdf() } }}>
        {/* Modo de entrada */}
        <Tabs
          items={[
            { id: 'text', label: t('contractsaipage.modo_texto'), icon: <FileText size={14} /> },
            { id: 'pdf',  label: t('contractsaipage.modo_pdf'),   icon: <Upload size={14} /> },
          ]}
          active={mode}
          onChange={id => setMode(id as 'text' | 'pdf')}
          className="cai-modes"
        />

        {/* Common fields */}
        <div className="cai-fields">
          <div className="u-flex1">
            <Select label={t('contractsaipage.proyecto_opcional')} placeholder={false} id={`${idCampo}-1`}
              value={projectId}
              onChange={e => setProjectId(e.target.value)}
            >
              <option value="">{t('contractsai.sin_proyecto_ad_hoc')}</option>
              {projects.map((p) => <option key={p.id} value={String(p.id)}>{p.code} — {p.name}</option>)}
            </Select>
          </div>
          <div className="u-flex1">
            <Input label={t('contractsaipage.cliente_opcional')} id={`${idCampo}-2`}
              type="text"
              value={clientName}
              onChange={e => setClientName(e.target.value)}
              placeholder={t('contractsai.nombre_del_cliente')}
            />
          </div>
        </div>

        {/* Input by mode */}
        {mode === 'text' ? (
          <>
            <Textarea aria-label={t('contractsai.pega_aqui_el_texto_del_contrato_minimo')} aria-describedby={`${idCampo}-contador`} value={text} onChange={e => setText(e.target.value)} placeholder={t('contractsai.pega_aqui_el_texto_del_contrato_minimo')} rows={12} inputClassName="cai-input cai-textarea" />
            <div id={`${idCampo}-contador`} className="cai-counter">
              {t('contractsaipage.n_caracteres', { count: fmtNumber(text.length, 0) })}
            </div>
          </>
        ) : (
          <div className="cai-dropzone">
            <input
              ref={selectorPdf}
              type="file"
              hidden
              accept=".pdf,application/pdf"
              aria-label={t('contractsaipage.archivo_pdf')}
              aria-describedby={`${idCampo}-pdf-hint`}
              onChange={e => setPdfFile(e.target.files?.[0] || null)}
            />
            <Button variant="secondary" icon={<Upload />} onClick={() => selectorPdf.current?.click()}>
              {t('contractsaipage.elegir_pdf')}
            </Button>
            {pdfFile && (
              <div className="cai-file cai-ico">
                <Paperclip size={14} aria-hidden="true" />{t('contractsaipage.archivo_kb', { name: pdfFile.name, kb: fmtNumber(Math.round(pdfFile.size / 1024), 0) })}
              </div>
            )}
            <div id={`${idCampo}-pdf-hint`} className="cai-file-hint">
              {t('contractsai.max_10_mb_solo_pdfs_con_texto')}
            </div>
          </div>
        )}

        <div className="cai-submit">
          <Button
            type="submit"
            variant="primary"
            icon={<Sparkles />}
            loading={isAnalyzing}
            disabled={!canSubmit || isAnalyzing}
          >
            {isAnalyzing ? t('contractsaipage.analizando') : t('contractsaipage.analizar')}
          </Button>
        </div>
        </form>
      </Card>

      {/* Historial */}
      <div>
      <h3 className="cai-heading">
        {t('contractsai.analisis_recientes')}{initialProjectId ? ` ${t('contractsaipage.este_proyecto')}` : ''}
      </h3>
      {isLoading ? (
        <Spinner />
      ) : contracts.length === 0 ? (
        <EmptyState icon={<FileText />} title={t('contractsai.aun_no_hay_contratos_analizados')} description={t('contractsaipage.vacio_desc')} />
      ) : (
        <div className="u-stack-8">
          {contracts.map((c) => (
            <Card key={c.id}
              onClick={() => abrirAnalisis(c.id)}
              className="cai-item"
            >
              <div className="cai-item__icon" aria-hidden="true"><FileText size={18} /></div>
              <div className="u-flex1-min0">
                <div className="cai-item__name">{c.filename === NOMBRE_TEXTO_PEGADO ? t('contractsaipage.texto_pegado') : (c.filename || t('contractsaipage.sin_nombre'))}</div>
                <div className="u-text3-sm">
                  {c.client_name || '—'} · {fmtDateTime(c.created_at)}
                  {' · '}{c.clauses_count} {t('contractsai.clausulas')}
                  {(c.at_risk_clauses ?? 0) > 0 && (
                    <span className="cai-at-risk">
                      {' · '}{t('contractsaipage.n_en_riesgo', { count: c.at_risk_clauses ?? 0 })}
                    </span>
                  )}
                </div>
              </div>
              {c.risk_level && (
                <span className="cai-risk cai-risk--list" style={riskVar(c.risk_level)}>
                  {nivel(c.risk_level)}
                </span>
              )}
              {c.status === 'analyzing' && (
                <span className="cai-flag cai-flag--accent">{t('contractsaipage.procesando')}</span>
              )}
              {c.status === 'failed' && (
                <span className="cai-flag cai-flag--danger">{t('contractsai.fallo')}</span>
              )}
            </Card>
          ))}
        </div>
      )}
      </div>

      <ContractDetailPanel
        contractId={openContractId}
        onClose={cerrarAnalisis}
      />
      </div>
    </PageShell>
  )
}
