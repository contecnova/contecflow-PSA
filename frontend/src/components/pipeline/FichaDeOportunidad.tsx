/** Ficha de una oportunidad: datos (con edición), actividades, propuesta (SOW) y conversión a proyecto. */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Briefcase, ChevronRight, ExternalLink, FileText, Pencil, Send } from 'lucide-react'
import { pipelineApi } from '../../services/api'
import type { Oportunidad, OportunidadConvertida, Propuesta } from '../../services/api/tipos-personas'
import { Button, Cargando, Modal, Select, useErroresDeCampo, Aviso } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useConvertToProject, useGenerateProposal, useMarkProposalSent, useUpdateOpportunity } from '../../hooks/usePipeline'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr, fmtCurrency, fmtDate, fmtDateTime, fmtPct } from '../../utils/helpers'
import { ETAPAS_SIN_CONVERSION } from '../../constants/pipelineStages'
import { STALE_ALWAYS } from '../../constants/timings'
import ActividadesDeOportunidad from './ActividadesDeOportunidad'
import CamposDeOportunidad, { cuerpoDe, formDe, type OppForm } from './CamposDeOportunidad'
import InsigniaDePropuesta from './InsigniaDePropuesta'

export default function FichaDeOportunidad({ opp, onClose, stageLabels, onUpdate }: { opp: Oportunidad; onClose: () => void; stageLabels: Record<string, string>; onUpdate: () => void }) {
  const t = useAppT()
  // Las oportunidades no tienen moneda propia: importes en la de la empresa.
  const monedaEmpresa = useFormatoMoneda().moneda
  const toast = useToast()
  const [convertResult, setConvertResult] = useState<OportunidadConvertida | null>(null)
  const [showProposal, setShowProposal] = useState(false)
  const [plantilla, setPlantilla] = useState(opp.proposal_template_id ?? '')
  const { data: plantillas = [] } = useQuery({ queryKey: ['plantillas-propuesta'], queryFn: () => pipelineApi.plantillasDePropuesta().then(r => r.data) })
  const [edicion, setEdicion] = useState<OppForm | null>(null)
  const updateOpportunity = useUpdateOpportunity()
  const camposEdicion = useErroresDeCampo()

  async function guardarEdicion() {
    if (!edicion) return
    if (!edicion.name.trim() || !edicion.client_name.trim()) { toast.error(t('pagina_pipe.nombre_y_cliente_son_obligatorios')); return }
    camposEdicion.limpiar()
    try {
      await updateOpportunity.mutateAsync({ id: opp.id, data: cuerpoDe(edicion) })
      toast.success(t('pagina_pipe.oportunidad_guardada'))
      setEdicion(null)
      onUpdate()
    } catch (e) {
      if (!camposEdicion.recoger(e)) toast.error(extractErr(e, t('pagina_pipe.no_se_pudo_guardar_la_oportunidad')))
    }
  }

  const generateProposal = useGenerateProposal()
  const markProposalSent = useMarkProposalSent()
  const convertToProject = useConvertToProject()

  // Fetch proposal content on demand
  const { data: proposalData, refetch: refetchProposal, isFetching: fetchingProposal } = useQuery<Propuesta>({
    queryKey: ['pipeline-proposal', opp.id],
    queryFn: () => pipelineApi.getProposal(opp.id).then(r => r.data),
    enabled: false,
    staleTime: STALE_ALWAYS,
  })

  async function handleGenerateProposal() {
    try {
      await generateProposal.mutateAsync({ id: opp.id, payload: plantilla ? { template_id: plantilla } : {} })
      toast.success(t('pagina_pipe.propuesta_generada_correctamente'))
      onUpdate()
    } catch (e) {
      toast.error(extractErr(e, t('pagina_pipe.no_se_pudo_generar_la_propuesta')))
    }
  }

  async function handleMarkSent() {
    try {
      await markProposalSent.mutateAsync(opp.id)
      toast.success(t('pagina_pipe.propuesta_marcada_como_enviada_al_cliente'))
      onUpdate()
    } catch (e) {
      toast.error(extractErr(e, t('pagina_pipe.error_al_marcar_como_enviada')))
    }
  }

  function handleConvert() {
    openConfirmGlobal({
      message: t('pagina_pipe.convertir_a_proyecto_se_marcara_la', { name: opp.name }),
      onConfirm: async () => { await doConvert() },
      danger: true,
    })
  }

  async function doConvert() {
    try {
      const res = await convertToProject.mutateAsync(opp.id)
      setConvertResult(res.data)
      toast.success(t('pagina_pipe.proyecto_creado_correctamente', { project_code: res.data.project_code }))
      onUpdate()
    } catch (e) {
      toast.error(extractErr(e, t('pagina_pipe.no_se_pudo_convertir_la_oportunidad')))
    }
  }

  async function handleViewProposal() {
    setShowProposal(true)
    await refetchProposal()
  }

  const proposalStatus = opp.proposal_status || 'none'
  const hasProposal = proposalStatus !== 'none'
  const alreadyConverted = !!opp.project_id

  return (
    <>
      <Modal open onClose={onClose} title={opp.name} size="lg">
        <div className="pipe-pila-secciones">

          {edicion ? (
            <div className="pipe-pila-datos">
              <CamposDeOportunidad form={edicion} setForm={f => setEdicion(c => (c ? f(c) : c))} campos={camposEdicion} />
              <div className="u-actions-8">
                <Button variant="secondary" onClick={() => setEdicion(null)}>{t('pagina_pipe.cancelar')}</Button>
                <Button onClick={guardarEdicion} loading={updateOpportunity.isPending}>{t('pagina_pipe.guardar')}</Button>
              </div>
            </div>
          ) : alreadyConverted ? (
            <p className="u-text2-sm">{t('oportunidad88.convertida_no_se_edita')}</p>
          ) : (
            <div className="u-row-end">
              <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setEdicion(formDe(opp))}>{t('pipeline.editar')}</Button>
            </div>
          )}

          {/* Info */}
          <div className="pipe-rejilla-campos">
            {[
              { label: t('pagina_pipe.cliente'), value: <EnlaceAFicha tipo="cliente" id={opp.client_id} nombre={opp.client_name} /> },
              { label: t('oportunidad88.contacto'), value: opp.contact_name || '—' },
              { label: t('pagina_pipe.codigo'), value: opp.code || '—' },
              { label: t('pagina_pipe.responsable'), value: <EnlaceAFicha tipo="persona" id={opp.owner_id} nombre={opp.owner_name} /> },
              { label: t('pagina_pipe.valor_esperado'), value: fmtCurrency(opp.expected_revenue, monedaEmpresa) },
              { label: t('pagina_pipe.probabilidad'), value: fmtPct(opp.probability) },
              { label: t('pagina_pipe.ponderado'), value: fmtCurrency(opp.weighted_revenue, monedaEmpresa) },
              { label: t('pagina_pipe.etapa'), value: stageLabels[opp.stage || ''] || opp.stage },
              { label: t('pagina_pipe.cierre_estimado'), value: fmtDate(opp.expected_close_date) },
              { label: t('pagina_pipe.tipo_contrato'), value: opp.contract_type ? t(`pipeline.contrato_${opp.contract_type}`) : '—' },
              { label: t('pagina_pipe.tarifa_h'), value: opp.hourly_rate != null ? fmtCurrency(opp.hourly_rate, monedaEmpresa) : '—' },
              { label: t('pagina_pipe.inicio_previsto'), value: fmtDate(opp.expected_start_date || undefined) },
              { label: t('pipeline.duracion_semanas'), value: opp.expected_duration_weeks ?? '—' },
              ...(opp.lost_reason ? [{ label: t('oportunidad88.motivo_perdida'), value: opp.lost_reason }] : []),
            ].map(({ label, value }) => (
              <div key={label}>
                <div className="pipe-rotulo-campo">{label}</div>
                <div className="u-base-600">{value}</div>
              </div>
            ))}
          </div>

          {opp.description ? (
            <div className="pipe-card u-prewrap">
              {opp.description}
            </div>
          ) : null}
          {opp.notes && <p className="u-text2-sm u-prewrap">{opp.notes}</p>}

          <ActividadesDeOportunidad oportunidadId={opp.id} />

          {/* Propuesta SOW */}
          <div className="pipe-caja-borde">
            <div className="pipe-row">
              <div className="u-row-center-10">
                <FileText size={16} className="u-accent" />
                <span className="u-md-700">{t('pagina_pipe.propuesta_sow')}</span>
              </div>
              <InsigniaDePropuesta status={proposalStatus} />
            </div>

            {opp.proposal_generated_at ? (
              <div className="u-text3-sm">
                {t('pagina_pipe.generada')}{' '}{fmtDateTime(opp.proposal_generated_at)}
                {opp.proposal_sent_at ? t('pagina_pipe.enviada', { proposal_sent_at: fmtDateTime(opp.proposal_sent_at) }) : ''}
              </div>
            ) : null}

            {plantillas.length > 0 && (
              <Select label={t('oportunidad88.plantilla')} placeholder={false} value={plantilla} onChange={e => setPlantilla(e.target.value)}>
                <option value="">{t('oportunidad88.plantilla_de_serie')}</option>
                {plantillas.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
              </Select>
            )}
            <div className="u-wrap-10">
              <Button
                onClick={handleGenerateProposal}
                loading={generateProposal.isPending}
                variant={hasProposal ? 'secondary' : 'primary'}
                icon={<FileText />}
              >
                {hasProposal ? t('pagina_pipe.regenerar_propuesta') : t('pagina_pipe.generar_propuesta')}
              </Button>

              {hasProposal && (
                <Button
                  onClick={handleViewProposal}
                  variant="secondary"
                  loading={fetchingProposal}
                  icon={<ExternalLink />}
                >
                  {t('pagina_pipe.ver_propuesta')}
                </Button>
              )}

              {proposalStatus === 'generated' && (
                <Button
                  onClick={handleMarkSent}
                  loading={markProposalSent.isPending}
                  icon={<Send />}
                >
                  {t('pipeline.marcar_como_enviada_al_cliente')}
                </Button>
              )}
            </div>
          </div>

          {/* Conversión a proyecto */}
          <div className="pipe-caja-borde">
            <div className="u-row-center-10">
              <Briefcase size={16} className="u-success" />
              <span className="u-md-700">{t('pipeline.conversion_a_proyecto')}</span>
            </div>

            {alreadyConverted ? (
              <Aviso tono="exito" icono={<Briefcase size={14} aria-hidden="true" />}>
                {t('pipeline.vinculada_al_proyecto')} <strong className="pipe-enlace-proyecto"><EnlaceAFicha tipo="proyecto" id={opp.project_id} nombre={opp.project_label || t('legible.proyecto_no_disponible')} /></strong>
              </Aviso>
            ) : convertResult ? (
              <Aviso tono="exito" titulo={<>{t('pagina_pipe.proyecto_creado')}{' '}<EnlaceAFicha tipo="proyecto" id={convertResult.project_id} codigo={convertResult.project_code} /></>}>
                <div className="u-text2">{convertResult.message}</div>
                {convertResult.rev_contract_id && (
                  <div className="pipe-aviso-contrato">{t('pipeline.contrato_asc_606_creado_automaticamente')}</div>
                )}
              </Aviso>
            ) : ETAPAS_SIN_CONVERSION.includes(String(opp.stage)) ? (
              // Una oportunidad perdida o cancelada no se convierte (revisión 2026-11).
              <div className="pipe-descripcion">
                {t('pipeline.no_se_convierte_perdida')}
              </div>
            ) : (
              <>
                <div className="pipe-descripcion">
                  {t('pipeline.convierte_esta_oportunidad_en_un_proyecto_activo')}
                </div>
                <div>
                  <Button
                    onClick={handleConvert}
                    loading={convertToProject.isPending}
                    icon={<ChevronRight />}
                  >
                    {t('pagina_pipe.convertir_a_proyecto')}
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
      </Modal>

      {/* Proposal preview modal */}
      {showProposal && (
        <Modal open onClose={() => setShowProposal(false)} title={t('pagina_pipe.propuesta_sow')} size="lg">
          {fetchingProposal ? (
            <Cargando />
          ) : (
            <pre className="pipe-bloque-texto">
              {proposalData?.proposal_content || t('pagina_pipe.sin_contenido')}
            </pre>
          )}
        </Modal>
      )}
    </>
  )
}
