/**
 * Problemas, errores conocidos y base de conocimiento del service desk.
 *
 * 16-11-2026 (pasada de diseño): fuera los emojis (📚🔍📖📋✏🗑👍👁🏷▶↩⏸❓⚠✓🕰⇄▲▼)
 * en favor de iconos lucide; botones con <Button>/<IconButton> del kit (antes
 * botones teñidos a mano, uno con --info); estados con <StatusBadge>; selector
 * Artículos/Calidad con <Tabs>; campos con `ds-input`; vacíos con <EmptyState>
 * e icono (antes texto gris suelto); textos sin anglicismos («solución
 * temporal», «error conocido»). Sin estilos en línea con valores fijos.
 */
import SeguimientoDeHueco from '../../components/servicedesk/SeguimientoDeHueco'
import { useFichaEnUrl } from '../../hooks/useFichaEnUrl'
import LecturaDeArticulo from '../../components/servicedesk/LecturaDeArticulo'
import { ArticuloKb, ListaDeTickets } from '../../components/servicedesk/EnlacesDeTicket'
import '../../components/fichas/EnlaceAFicha.css'
import { useEffect, useId, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useAppLang, useAppT as useAppTSimple } from '../../i18n/AppLangContext'
import type { ChangeEvent } from 'react'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle, ArrowLeftRight, BookOpen, CheckCircle2, ChevronDown, ChevronUp, Clock, Eye, HelpCircle,
  ListChecks, Pause, Pencil, Play, Plus, RefreshCw, Search, Send, ShieldCheck, Tag, ThumbsUp, Trash2, Undo2, Wrench,
} from 'lucide-react'
import RcaWizardModal from '../../components/servicedesk/RcaWizardModal'
import GestionDelProblema from '../../components/servicedesk/GestionDelProblema'
import PlantillasRca from '../../components/servicedesk/PlantillasRca'
import VersionesKbPanel from '../../components/traduccion/VersionesKbPanel'

import { extractErr, fmtDateTime } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { sdKbApi, problemsApi } from '../../services/api'
import type { SdArticuloKb, SdCalidadKb, SdErrorConocido, SdTicketDeErrorConocido } from '../../services/api/tipos-sd'
import { Aviso, Buscador, Button, Checkbox, Spinner, EmptyState, Modal, PieDeModal, Select, StatusBadge, Tabs, IconButton, Pulsable, useErroresDeCampo, Input, Textarea, Cargando } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui/StatusBadge'
import { etiquetaSd, PBadge, PRIORITY_LABEL } from './sdUtils'
import { DELAYED_REFETCH_MS, STALE_SHORT_MS } from '../../constants/timings'
import './ITSMKnowledgeTab.css'

type Priority = 'p1_critical' | 'p2_high' | 'p3_medium' | 'p4_low' | string
type ProblemStatus = 'open' | 'investigating' | 'known_error' | 'resolved' | 'closed' | string
type KbStatus = 'draft' | 'published' | 'archived' | string

/** Lo comun a un problema (SdProblema) y a un error conocido (SdErrorConocido) en los formularios. */
type ProblemRecord = {
  id: string | number
  /** Solo en el error conocido: el problema del que sale (lo que se edita). */
  problem_id?: string
  number?: string
  title: string
  description?: string | null
  root_cause?: string | null
  workaround?: string | null
  fix_description?: string | null
  priority?: Priority
  status?: ProblemStatus
  related_ticket_count?: number
  affected_tickets?: number
  ci?: string | null
}

type KbArticle = SdArticuloKb

type LinkedTicket = SdTicketDeErrorConocido

const PRIORIDADES = ['p1_critical', 'p2_high', 'p3_medium', 'p4_low']

const KIND_PROBLEMA: Record<string, StatusBadgeKind> = {
  open: 'danger', investigating: 'warning', known_error: 'orange', resolved: 'success', closed: 'neutral',
}
const KIND_KB: Record<string, StatusBadgeKind> = { published: 'success', draft: 'warning', in_review: 'accent', archived: 'neutral' }

function KELinkedTickets({ kedbId }: { kedbId: string | number }) {
  const { t } = useAppLang()
  const { data: tickets, isLoading } = useQuery<LinkedTicket[]>({
    queryKey: ['sd-ke-tickets', kedbId],
    queryFn: () => sdKbApi.knownErrorTickets(kedbId).then(r => r.data),
    staleTime: STALE_SHORT_MS,
  })
  if (isLoading) return <Cargando compacto />
  if (!tickets?.length) return (
    <div className="itk-linked-empty">
      {t('itsmknowledge.no_hay_tickets_vinculados_a_este_error')}
    </div>
  )
  return (
    <div className="itk-linked">
      <div className="itk-linked__title">{t('itsmknowledge.tickets_vinculados')}</div>
      <ListaDeTickets tickets={tickets} />
    </div>
  )
}

function KnownErrors() {
  const { t } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  const [showNew, setShowNew] = useState(false)
  const [editing, setEditing] = useState<ProblemRecord | null>(null)
  const [expandedKE, setExpandedKE] = useState<string | number | null>(null)

  const { data: kedb = [], isLoading } = useQuery<SdErrorConocido[]>({
    queryKey: ['sd-kedb'],
    queryFn: () => sdKbApi.knownErrors().then(r => r.data),
  })
  const { mutate: updateProblem } = useMutation({
    mutationFn: ({ id, ...data }: { id: string | number } & Partial<ProblemRecord>) => problemsApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-kedb'] }); setEditing(null); toast.success(t('itsmknowledge.ke_actualizado')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  // Un error conocido es un problema: lo escribe quien administra el Service Desk, como exige el servidor.
  const { puede } = useAuth()
  const gestiona = puede('sd.administrar')
  const nuevo = gestiona ? <Button icon={<Plus />} onClick={() => { setEditing(null); setShowNew(true) }}>{t('itsmknowledge.nuevo_error_conocido')}</Button> : undefined

  return (
    <div>
      <div className="itk-toolbar">
        <div className="u-text2-sm">
          {t('itsmknowledge.base_de_errores_conocidos_problemas_con_causa')}
        </div>
        {nuevo}
      </div>
      {isLoading ? <Spinner /> :
       kedb.length === 0 ? <EmptyState icon={<ShieldCheck />} title={t('itsmknowledge.sin_errores_conocidos')} description={t('itsmknowledge.sin_errores_desc')} action={nuevo} /> :
      <div className="u-stack-12">
        {kedb.map((ke) => (
          <div key={ke.id} className="ds-card itk-card">
            <div className="itk-card__head">
              <div className="itk-card__titlebox">
                <span className="itk-number itk-number--spaced">{ke.number}</span>
                <span className="itk-card__title">{ke.title}</span>
              </div>
              <div className="itk-card__actions">
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setExpandedKE(expandedKE === ke.id ? null : ke.id)}
                  icon={expandedKE === ke.id ? <ChevronUp /> : <ChevronDown />}
                >
                  {t('itsmknowledge.n_tickets', { n: ke.affected_tickets || 0 })}
                </Button>
                {gestiona && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setEditing({ ...ke, number: ke.number ?? undefined, priority: ke.priority ?? undefined })}>{t('itsmknowledge.editar')}</Button>}
              </div>
            </div>
            {ke.ci && <div className="itk-ci">{t('itsmknowledge.ci_afectado', { ci: ke.ci })}</div>}
            {ke.root_cause && (
              <div className="u-mb-10">
                <div className="itk-ke-heading">{t('itsmknowledge.causa_raiz')}</div>
                <div className="u-text2-base">{ke.root_cause}</div>
              </div>
            )}
            {ke.workaround ? (
              <div>
                <div className="itk-ke-heading itk-ke-heading--ok">{t('itsmknowledge.workaround')}</div>
                <div className="itk-workaround">
                  {ke.workaround}
                </div>
              </div>
            ) : null}
            {/* Linked tickets */}
            {expandedKE === ke.id && (
              <KELinkedTickets kedbId={ke.id} />
            )}
          </div>
        ))}
      </div>}

      {(showNew || editing) && (
        <KEDBModal
          item={editing}
          onClose={() => { setShowNew(false); setEditing(null) }}
          onSaved={(data: Partial<ProblemRecord>) => {
            if (editing) {
              // El id del Known Error no es el del problema: se edita el problema.
              updateProblem({ id: editing.problem_id ?? editing.id, ...data })
            } else {
              problemsApi.create(data).then(() => {
                qc.invalidateQueries({ queryKey: ['sd-kedb'] })
                setShowNew(false)
                toast.success(t('itsmknowledge.ke_creado'))
              }).catch(e => toast.error(extractErr(e, t('itsmknowledge.error'))))
            }
          }}
        />
      )}
    </div>
  )
}

type KEDBModalProps = {
  item: ProblemRecord | null
  onClose: () => void
  onSaved: (data: Partial<ProblemRecord>) => void
}

function KEDBModal({ item, onClose, onSaved }: KEDBModalProps) {
  const { t } = useAppLang()
  const idPrefix = useId()
  const isEdit = !!item
  const [form, setForm] = useState({
    title: item?.title || '',
    description: item?.description || '',
    root_cause: item?.root_cause || '',
    workaround: item?.workaround || '',
    fix_description: item?.fix_description || '',
    priority: item?.priority || 'p3_medium',
    status: item?.status || 'known_error',
  })
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }))

  return (
    <Modal open title={isEdit ? t('itsmknowledge.editar_ke') : t('itsmknowledge.nuevo_ke')} onClose={onClose} size="lg">
      <div className="u-stack-14">
        <Input label={t('itsmknowledge.titulo_req')} id={`${idPrefix}-title`} value={form.title} onChange={set('title')} placeholder={t('itsmknowledge.titulo_del_error_conocido')} />
        <Textarea label={t('itsmknowledge.descripcion')} id={`${idPrefix}-description`} value={form.description} onChange={set('description')} rows={3} placeholder={t('itsmknowledge.describe_el_error_conocido')} />
        <Textarea label={t('itsmknowledge.causa_raiz')} id={`${idPrefix}-root-cause`} value={form.root_cause} onChange={set('root_cause')} rows={3} placeholder={t('itsmknowledge.causa_raiz_identificada')} />
        <Textarea label={t('itsmknowledge.workaround_solucion_temporal')} id={`${idPrefix}-workaround`} value={form.workaround} onChange={set('workaround')} rows={3} placeholder={t('itsmknowledge.solucion_temporal_disponible')} />
        <Textarea label={t('itsmknowledge.solucion_definitiva_2')} id={`${idPrefix}-fix-description`} value={form.fix_description} onChange={set('fix_description')} rows={2} placeholder={t('itsmknowledge.solucion_definitiva_aplicada')} />
        <div className="ui-rejilla-campos">
          <Select label={t('itsmknowledge.prioridad')} placeholder={false} id={`${idPrefix}-priority`} value={form.priority} onChange={set('priority')}>{PRIORIDADES.map(p => <option key={p} value={p}>{PRIORITY_LABEL[p]}</option>)}</Select>
          <Select label={t('itsmknowledge.estado')} placeholder={false} id={`${idPrefix}-status`} value={form.status} onChange={set('status')}>{['open', 'investigating', 'known_error', 'resolved'].filter(v => isEdit || v === 'known_error').map(v => <option key={v} value={v}>{etiquetaSd('prb_st', v)}</option>)}</Select>
        </div>
        {form.status === 'known_error' && !form.workaround.trim() && <p className="u-hint">{t('soporte88.ke_sin_solucion')}</p>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('itsmknowledge.cancelar')}</Button>
          <Button onClick={() => onSaved(form)} disabled={!form.title.trim() || !form.description.trim() || (form.status === 'known_error' && !form.workaround.trim())}>{isEdit ? t('itsmknowledge.guardar_cambios') : t('itsmknowledge.crear_ke')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Problems() {
  const { t } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  const [showModal, setShowModal] = useState(false)
  const [editing, setEditing] = useState<ProblemRecord | null>(null)
  const [rcaWizardProblem, setRcaWizardProblem] = useState<ProblemRecord | null>(null)
  // Mejoras de mercado 16-11-2026: el ciclo completo del problema y las plantillas RCA.
  // PENDIENTE 88: el problema abierto vive en la dirección (`?problema=`).
  const [abierto, abrirProblema, cerrarProblema] = useFichaEnUrl('problema')
  const [verPlantillas, setVerPlantillas] = useState(false)
  const { puede } = useAuth()
  // Crear, editar, investigar, promover y borrar: la misma capacidad que exige el servidor (16-12-2026).
  const gestiona = puede('sd.administrar')
  const ts = useAppTSimple()

  const { data: problems = [], isLoading } = useQuery<ProblemRecord[]>({
    queryKey: ['sd-problems'],
    queryFn: () => problemsApi.list().then(r => r.data),
  })
  const gestionando = problems.find(p => String(p.id) === abierto)
  const { mutate: createProblem, isPending: creating } = useMutation({
    mutationFn: (data: Partial<ProblemRecord>) => problemsApi.create(data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-problems'] }); setShowModal(false); toast.success(t('itsmknowledge.problema_creado')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: updateProblem, isPending: updating } = useMutation({
    mutationFn: ({ id, ...data }: { id: string | number } & Partial<ProblemRecord>) => problemsApi.update(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-problems'] }); setEditing(null); toast.success(t('itsmknowledge.problema_actualizado')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: deleteProblem } = useMutation({
    mutationFn: (id: string | number) => problemsApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-problems'] }); toast.success(t('itsmknowledge.problema_eliminado')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: promoteToKE, variables: promotingId } = useMutation({
    mutationFn: (id: string | number) => problemsApi.promoteKnownError(id),
    onSuccess: () => {
      toast.success(t('itsmknowledge.problema_promovido'))
      qc.invalidateQueries({ queryKey: ['sd-problems'] })
      qc.invalidateQueries({ queryKey: ['sd-kedb'] })
    },
    onError: e => toast.error(extractErr(e, t('itsmknowledge.error_promover'))),
  })

  const nuevo = gestiona ? <Button icon={<Plus />} onClick={() => { setEditing(null); setShowModal(true) }}>{t('itsmknowledge.nuevo_problema')}</Button> : undefined

  return (
    <div>
      <div className="itk-toolbar">
        <div className="u-text2-sm">
          {t('itsmknowledge.registro_de_problemas_causas_raiz_de_incidentes')}
        </div>
        <div className="u-actions-8">
          {gestiona && <Button variant="secondary" icon={<ListChecks />} onClick={() => setVerPlantillas(true)}>{ts('sd_mercado.plantillas_rca')}</Button>}
          {nuevo}
        </div>
      </div>

      {isLoading ? <Spinner /> :
       problems.length === 0
        ? <EmptyState icon={<Search />} title={t('itsmknowledge.sin_problemas_registrados')} description={t('itsmknowledge.sin_problemas_desc')} action={nuevo} />
        : <div className="u-stack-10">
            {problems.map((p) => (
                <div key={p.id} className="ds-card itk-card itk-card--problem">
                  <div className="itk-card__head itk-card__head--tight">
                    <div className="itk-card__titlebox">
                      <div className="itk-card__meta">
                        <span className="itk-number">{p.number}</span>
                        <StatusBadge kind={KIND_PROBLEMA[p.status ?? ''] ?? 'neutral'} caps={false}>{etiquetaSd('prb_st', p.status)}</StatusBadge>
                        <PBadge v={p.priority} />
                        {(p.related_ticket_count ?? 0) > 0 && (
                          <Pulsable className="ficha-enlace" onClick={() => abrirProblema(String(p.id))}>{t('itsmknowledge.n_tickets', { n: p.related_ticket_count ?? 0 })}</Pulsable>
                        )}
                      </div>
                      <Pulsable className="itk-card__title ficha-enlace" onClick={() => abrirProblema(String(p.id))}>{p.title}</Pulsable>
                    </div>
                    <div className="itk-card__actions">
                      <Button size="sm" variant="secondary" icon={<Wrench />} onClick={() => abrirProblema(String(p.id))}>{gestiona ? ts('sd_mercado.gestionar') : ts('sd_mercado.ver_ficha')}</Button>
                      {gestiona && <>
                      <Button size="sm" variant="secondary" icon={<Search />} onClick={() => setRcaWizardProblem(p)}>{t('itsmknowledge.rca')}</Button>
                      {p.status !== 'known_error' && (
                        <Button
                          size="sm"
                          variant="secondary"
                          icon={<ShieldCheck />}
                          onClick={() => openConfirmGlobal({ message: t('itsmknowledge.confirmar_promover', { title: p.title }), onConfirm: () => promoteToKE(p.id), danger: false })}
                          disabled={promotingId === p.id}
                        >
                          {t('itsmknowledge.promover_ke')}
                        </Button>
                      )}
                      <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => { setEditing(p); setShowModal(true) }}>{t('itsmknowledge.editar')}</Button>
                      <IconButton variante="caja" tono="peligro" ariaLabel={t('itsmknowledge.eliminar_x', { title: p.title })} onClick={() => { openConfirmGlobal({ message: t('itsmknowledge.confirmar_eliminar_problema', { title: p.title }), onConfirm: () => deleteProblem(p.id), danger: true }) }}><Trash2 aria-hidden /></IconButton>
                      </>}
                    </div>
                  </div>
                  {p.root_cause && (
                    <div className="itk-bloque-margen-inferior">
                      <span className="itk-inline-heading">{t('itsmknowledge.causa_raiz')}</span>
                      <span className="u-text2-sm">{p.root_cause}</span>
                    </div>
                  )}
                  {p.workaround && (
                    <div className="itk-workaround itk-workaround--inline">
                      <span className="itk-inline-heading itk-inline-heading--ok">{t('itsmknowledge.workaround')}</span>
                      <span className="u-text1 u-sm">{p.workaround}</span>
                    </div>
                  )}
                </div>
            ))}
          </div>
      }

      {showModal && (
        <ProblemModal
          item={editing}
          onClose={() => { setShowModal(false); setEditing(null) }}
          onSaved={(data: Partial<ProblemRecord>) => editing
            ? updateProblem({ id: editing.id, ...data })
            : createProblem(data)
          }
          isPending={creating || updating}
        />
      )}
      {rcaWizardProblem && (
        <RcaWizardModal
          problem={rcaWizardProblem}
          onClose={() => setRcaWizardProblem(null)}
          onCompleted={() => qc.invalidateQueries({ queryKey: ['sd-problems'] })}
        />
      )}
      {abierto && !isLoading && !gestionando && <Aviso tono="aviso">{t('soporte88.problema_no_visible')}</Aviso>}
      {gestionando && <GestionDelProblema problema={gestionando} onClose={() => { cerrarProblema(); qc.invalidateQueries({ queryKey: ['sd-problems'] }) }} />}
      {verPlantillas && <PlantillasRca onClose={() => setVerPlantillas(false)} />}
    </div>
  )
}

type ProblemModalProps = {
  item: ProblemRecord | null
  onClose: () => void
  onSaved: (data: Partial<ProblemRecord>) => void
  isPending: boolean
}

function ProblemModal({ item, onClose, onSaved, isPending }: ProblemModalProps) {
  const { t } = useAppLang()
  const idPrefix = useId()
  const isEdit = !!item
  const [form, setForm] = useState({
    title: item?.title || '',
    description: item?.description || '',
    root_cause: item?.root_cause || '',
    workaround: item?.workaround || '',
    fix_description: item?.fix_description || '',
    priority: item?.priority || 'p3_medium',
    status: item?.status || 'open',
  })
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }))
  return (
    <Modal open title={isEdit ? t('itsmknowledge.editar_problema_titulo', { number: item.number ?? '' }) : t('itsmknowledge.nuevo_problema_titulo')} onClose={onClose} size="lg">
      <div className="u-stack-14">
        <Input label={t('itsmknowledge.titulo_req')} id={`${idPrefix}-title`} value={form.title} onChange={set('title')} placeholder={t('itsmknowledge.titulo_del_problema')} />
        <Textarea label={t('itsmknowledge.descripcion')} id={`${idPrefix}-description`} value={form.description} onChange={set('description')} rows={3} placeholder={t('itsmknowledge.describe_el_problema')} />
        <Textarea label={t('itsmknowledge.causa_raiz')} id={`${idPrefix}-root-cause`} value={form.root_cause} onChange={set('root_cause')} rows={3} placeholder={t('itsmknowledge.causa_raiz_identificada')} />
        <Textarea label={t('itsmknowledge.workaround_solucion_temporal')} id={`${idPrefix}-workaround`} value={form.workaround} onChange={set('workaround')} rows={3} placeholder={t('itsmknowledge.solucion_temporal')} />
        <Textarea label={t('itsmknowledge.solucion_definitiva_opcional')} id={`${idPrefix}-fix-description`} value={form.fix_description} onChange={set('fix_description')} rows={2} placeholder={t('itsmknowledge.solucion_definitiva_2')} />
        <div className="ui-rejilla-campos">
          <Select label={t('itsmknowledge.prioridad')} placeholder={false} id={`${idPrefix}-priority`} value={form.priority} onChange={set('priority')}>{PRIORIDADES.map(v => <option key={v} value={v}>{PRIORITY_LABEL[v]}</option>)}</Select>
          <Select label={t('itsmknowledge.estado')} placeholder={false} id={`${idPrefix}-status`} value={form.status} onChange={set('status')}>{['open', 'investigating', 'known_error', 'resolved', 'closed'].map(v => <option key={v} value={v}>{etiquetaSd('prb_st', v)}</option>)}</Select>
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('itsmknowledge.cancelar')}</Button>
          <Button onClick={() => onSaved(form)} disabled={isPending || !form.title.trim()} loading={isPending}>{isEdit ? t('itsmknowledge.guardar_cambios') : t('itsmknowledge.crear_problema')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function KB() {
  const { t } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  // Escribir en la base: la capacidad que pide el servidor.
  const escribe = useAuth().puede('sd.completo')
  const [search, setSearch] = useState('')
  const [showNew, setShowNew] = useState(false)
  const [editing, setEditing] = useState<KbArticle | null>(null)
  const ts = useAppTSimple()
  // Revisión 2026-11: un artículo sólo se podía abrir editándolo.
  // `?kb=<id>` abre ese artículo (citas del índice de conocimiento, F4 del gestor documental).
  const [params] = useSearchParams()
  const kbPedido = params.get('kb')
  const [leyendo, setLeyendo] = useState<string | number | null>(kbPedido)
  useEffect(() => { if (kbPedido) setLeyendo(kbPedido) }, [kbPedido])
  const [devolviendo, setDevolviendo] = useState<KbArticle | null>(null)
  const [nota, setNota] = useState('')
  const [vista, setVista] = useState<'articulos' | 'calidad'>('articulos')
  const refrescarKb = () => qc.invalidateQueries({ queryKey: ['sd-kb'] })
  const { mutate: enviarARevision } = useMutation({
    mutationFn: (id: string | number) => sdKbApi.submit(id),
    onSuccess: refrescarKb, onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: revisar } = useMutation({
    mutationFn: ({ id, publish, comment }: { id: string | number; publish: boolean; comment?: string }) => sdKbApi.review(id, { publish, comment }),
    onSuccess: () => { refrescarKb(); setDevolviendo(null); setNota('') },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const { data: articles = [], isLoading } = useQuery<KbArticle[]>({
    queryKey: ['sd-kb', search],
    queryFn: () => sdKbApi.list({ search: search || undefined }).then(r => r.data),
    staleTime: STALE_SHORT_MS,
  })
  const { mutate: deleteArticle } = useMutation({
    mutationFn: (id: string | number) => sdKbApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-kb'] }); toast.success(t('itsmknowledge.articulo_eliminado')) },
    onError: () => toast.error(t('itsmknowledge.error_eliminar')),
  })
  const { mutate: toggleStatus } = useMutation({
    mutationFn: ({ id, status }: { id: string | number; status: KbStatus }) => sdKbApi.update(id, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['sd-kb'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  if (vista === 'calidad') return <div className="u-stack-16"><SelectorDeVista vista={vista} setVista={setVista} /><CalidadKB /></div>

  const nuevo = escribe ? <Button icon={<Plus />} onClick={() => { setEditing(null); setShowNew(true) }}>{t('itsmknowledge.nuevo_articulo')}</Button> : undefined

  return (
    <div className="u-stack-16">
      <SelectorDeVista vista={vista} setVista={setVista} />
      <div className="itk-search-row">
        <Buscador placeholder={t('itsmknowledge.buscar_articulos')} aria-label={t('itsmknowledge.buscar_articulos')} value={search} onChange={setSearch} className="itk-input--search" />
        {nuevo}
      </div>
      {isLoading ? <Spinner /> :
      articles.length === 0 ? <EmptyState icon={<BookOpen />} title={t('itsmknowledge.sin_articulos')} description={t(search ? 'itsmknowledge.sin_articulos_busqueda' : 'itsmknowledge.sin_articulos_desc')} action={search ? undefined : nuevo} /> :
      <div className="itk-grid">
        {articles.map((a) => (
          <div key={a.id} className="ds-card">
            <div className="itk-article__head">
              <Pulsable className="itk-article__title ficha-enlace" onClick={() => setLeyendo(a.id)}>{a.title}</Pulsable>
              {a.status && <StatusBadge kind={KIND_KB[a.status] ?? 'neutral'} caps={false} className="itk-nowrap">{ts(`sd_cfg.kb_status_${a.status}`)}</StatusBadge>}
            </div>
            {a.summary && <div className="itk-article__summary">{a.summary}</div>}
            {a.review_comment && a.status === 'draft' && <div className="itk-article__note">{ts('sd_cfg.kb_review_note', { note: a.review_comment })}</div>}
            <div className="itk-article__stats">
              <span className="itk-stat" title={t('itsmknowledge.utiles')}><ThumbsUp size={12} aria-hidden /> {a.helpful_count || 0}</span>
              <span className="itk-stat" title={t('itsmknowledge.vistas_n')}><Eye size={12} aria-hidden /> {a.view_count || 0}</span>
              {(a.deflection_count ?? 0) > 0 && <span>{ts('sd_cfg.kb_deflections', { n: a.deflection_count ?? 0 })}</span>}
              {a.tags && <span className="itk-stat"><Tag size={12} aria-hidden /> {a.tags}</span>}
            </div>
            <div className="itk-article__actions">
              <Button size="sm" variant="secondary" icon={<BookOpen />} onClick={() => setLeyendo(a.id)}>{ts('itsmknowledge.leer')}</Button>
              {escribe && <>
              <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => { setEditing(a); setShowNew(true) }}>{t('itsmknowledge.editar')}</Button>
              {a.status === 'in_review' ? <>
                {a.puede_publicar && <Button size="sm" variant="secondary" icon={<Play />} onClick={() => revisar({ id: a.id, publish: true })}>{ts('sd_cfg.kb_publish')}</Button>}
                {a.puede_revisar && <Button size="sm" variant="secondary" icon={<Undo2 />} onClick={() => setDevolviendo(a)}>{ts('sd_cfg.kb_return')}</Button>}
              </> : <>
                {(a.status === 'published' || a.puede_publicar) && <Button size="sm" variant="secondary" icon={a.status === 'published' ? <Pause /> : <Play />} onClick={() => toggleStatus({ id: a.id, status: a.status === 'published' ? 'draft' : 'published' })}>{a.status === 'published' ? ts('sd_cfg.kb_unpublish') : ts('sd_cfg.kb_publish')}</Button>}
                {a.status === 'draft' && <Button size="sm" variant="secondary" icon={<Send />} onClick={() => enviarARevision(a.id)}>{ts('sd_cfg.kb_submit')}</Button>}
              </>}
              <IconButton variante="caja" tono="peligro" ariaLabel={t('itsmknowledge.eliminar_x', { title: a.title })} onClick={() => { openConfirmGlobal({ message: t('itsmknowledge.confirmar_eliminar_articulo'), onConfirm: () => deleteArticle(a.id), danger: true }) }}><Trash2 aria-hidden /></IconButton>
              </>}
            </div>
          </div>
        ))}
      </div>}

      {devolviendo && (
        <Modal open title={`${ts('sd_cfg.kb_return')} · ${devolviendo.title}`} onClose={() => setDevolviendo(null)}>
          <div className="u-stack-10">
            <Textarea aria-label={ts('sd_cfg.kb_return_note')} placeholder={ts('sd_cfg.kb_return_note')} rows={4} value={nota} onChange={e => setNota(e.target.value)} inputClassName="itk-textarea" />
            <PieDeModal>
              <Button variant="secondary" onClick={() => setDevolviendo(null)}>{ts('common.cancel')}</Button>
              <Button disabled={!nota.trim()} onClick={() => revisar({ id: devolviendo.id, publish: false, comment: nota.trim() })}>{ts('sd_cfg.kb_return')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
      {leyendo !== null && <LecturaDeArticulo id={leyendo} publico={articles.find(x => x.id === leyendo)?.is_public} onClose={() => setLeyendo(null)} />}
      {showNew && <KBArticleModal article={editing} onClose={() => { setShowNew(false); setEditing(null) }} onSaved={() => { qc.invalidateQueries({ queryKey: ['sd-kb'] }); setShowNew(false); setEditing(null) }} />}
    </div>
  )
}

type KBArticleModalProps = {
  article: KbArticle | null
  onClose: () => void
  /** 23-11-2026: con el id del artículo creado (para enlazarlo a una pregunta sin respuesta). */
  onSaved: (creadoId?: string) => void
  /** Para un alta: lo que ya se sabe (p. ej. el título desde una pregunta sin respuesta). */
  inicial?: { title?: string }
}

function KBArticleModal({ article, onClose, onSaved, inicial }: KBArticleModalProps) {
  const idCampo = useId()
  const { t } = useAppLang()
  const idPrefix = useId()
  const toast = useToast()
  const isEdit = !!article
  // Publicar solo se ofrece a quien el servidor deja: lo dice la propia lista de artículos.
  const { data: muestra = [] } = useQuery({
    queryKey: ['sd-kb', 'permiso-de-publicar'],
    queryFn: () => sdKbApi.list({ page_size: 1 }).then(r => r.data),
    enabled: !isEdit,
  })
  const publica = article ? !!article.puede_publicar : !!muestra[0]?.puede_revisar
  const estados = ['draft', ...(publica || article?.status === 'published' ? ['published'] : []),
    ...(article?.status === 'in_review' ? ['in_review'] : []), 'archived']
  const [form, setForm] = useState({
    title: article?.title || inicial?.title || '',
    summary: article?.summary || '',
    body: article?.body || '',
    tags: article?.tags || '',
    status: article?.status || 'draft',
    is_public: article?.is_public ?? true,
  })
  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (data: typeof form): Promise<unknown> => isEdit && article ? sdKbApi.update(article.id, data) : sdKbApi.create(data),
    onSuccess: (r: unknown) => { toast.success(isEdit ? t('itsmknowledge.articulo_actualizado') : t('itsmknowledge.articulo_creado')); onSaved((r as { data?: { id?: string } } | undefined)?.data?.id) },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: e.target.type === 'checkbox' ? (e.target as HTMLInputElement).checked : e.target.value }))

  return (
    <Modal open title={isEdit ? t('itsmknowledge.editar_articulo') : t('itsmknowledge.nuevo_articulo_titulo')} onClose={onClose} size="lg">
      <div className="u-stack-14">
        <div><Input label={t('itsmknowledge.titulo_req')} id={`${idCampo}-1`} value={form.title} onChange={set('title')} />{msg('title')}</div>
        <div><Input label={t('itsmknowledge.resumen')} id={`${idPrefix}-summary`} value={form.summary} onChange={set('summary')} placeholder={t('itsmknowledge.resumen_del_articulo')} />{msg('summary')}</div>
        <div><Textarea label={t('itsmknowledge.contenido_req')} id={`${idPrefix}-body`} value={form.body} onChange={set('body')} rows={8} placeholder={t('itsmknowledge.contenido_del_articulo')} />{msg('body')}</div>
        <div className="ui-rejilla-campos">
          <Input error={campos.de('tags')} label={t('itsmknowledge.etiquetas_separadas_por_coma')} id={`${idPrefix}-tags`} value={form.tags} onChange={set('tags')} placeholder={t('itsmknowledge.ph_tags')} />
          <Select error={campos.de('status')} label={t('itsmknowledge.estado')} placeholder={false} id={`${idPrefix}-status`} value={form.status} onChange={set('status')}>{estados.map(v => <option key={v} value={v}>{t(`sd_cfg.kb_status_${v}`)}</option>)}</Select>
        </div>
        <Checkbox className="itk-check" aria-label={t('itsmknowledge.visible_en_el_portal_cliente')} checked={!!form.is_public} onChange={v => { campos.limpiar('is_public'); setForm(f => ({ ...f, is_public: v })) }} label={t('itsmknowledge.visible_en_el_portal_cliente')} />
        <div className="u-actions-10">
          <Button variant="secondary" onClick={onClose}>{t('itsmknowledge.cancelar')}</Button>
          <Button onClick={() => mutate(form)} disabled={isPending || !form.title || !form.body} loading={isPending}>{isEdit ? t('itsmknowledge.guardar_cambios') : t('itsmknowledge.crear_articulo')}</Button>
        </div>
        {/* Traducción en tiempo real (16-11-2026): el artículo en otros idiomas. */}
        {isEdit && article && <VersionesKbPanel articleId={String(article.id)} />}
      </div>
    </Modal>
  )
}

// ── Calidad de la base (revisión 2026-11) ───────────────────────────────────

type Calidad = SdCalidadKb
type Hueco = Calidad['gaps'][number]

function useCalidad() {
  return useQuery<Calidad>({ queryKey: ['sd-kb-quality'], queryFn: () => sdKbApi.quality().then(r => r.data), staleTime: STALE_SHORT_MS })
}

function SelectorDeVista({ vista, setVista }: { vista: string; setVista: (v: 'articulos' | 'calidad') => void }) {
  const { t } = useAppLang()
  const { data } = useCalidad()
  const pendientes = (data?.counts.gaps ?? 0) + (data?.counts.findings ?? 0)
  return (
    <Tabs
      ariaLabel={t('itsmknowledge.vistas')}
      active={vista}
      onChange={id => setVista(id as 'articulos' | 'calidad')}
      items={[
        { id: 'articulos', label: t('itsmknowledge.vista_articulos'), icon: <BookOpen size={14} /> },
        { id: 'calidad', label: t('itsmknowledge.vista_calidad'), icon: <CheckCircle2 size={14} />, count: pendientes > 0 ? pendientes : undefined },
      ]}
    />
  )
}

function CalidadKB() {
  const { t } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  const { data, isLoading } = useCalidad()
  const { puede } = useAuth()
  const esAdmin = puede('sd.administrar')
  const [respondiendo, setRespondiendo] = useState<Hueco | null>(null)
  const [respuesta, setRespuesta] = useState('')
  const [publica, setPublica] = useState(true)
  const [articuloDe, setArticuloDe] = useState<Hueco | null>(null)
  const [corrigiendo, setCorrigiendo] = useState<Calidad['corrections'][number] | null>(null)
  const [pregunta, setPregunta] = useState('')
  const refrescar = () => qc.invalidateQueries({ queryKey: ['sd-kb-quality'] })
  const alFallar = (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
  const { mutate: responder, isPending } = useMutation({
    mutationFn: (h: Hueco) => sdKbApi.createCorrection({ question: h.question, answer: respuesta.trim(), is_public: publica, gap_id: h.id }),
    onSuccess: () => { refrescar(); setRespondiendo(null); setRespuesta(''); toast.success(t('itsmknowledge.correccion_guardada')) },
    onError: alFallar,
  })
  const { mutate: corregir, isPending: corrigiendose } = useMutation({
    mutationFn: (id: string) => sdKbApi.updateCorrection(id, { question: pregunta.trim(), answer: respuesta.trim(), is_public: publica }),
    onSuccess: () => { refrescar(); setCorrigiendo(null); setRespuesta(''); toast.success(t('itsmknowledge.correccion_guardada')) },
    onError: alFallar,
  })
  const { mutate: estado } = useMutation({
    mutationFn: ({ tipo, id, status }: { tipo: 'gap' | 'finding' | 'correction'; id: string; status: string }) =>
      tipo === 'gap' ? sdKbApi.setGapStatus(id, status) : tipo === 'finding' ? sdKbApi.setFindingStatus(id, status) : sdKbApi.setCorrectionStatus(id, status),
    onSuccess: refrescar, onError: alFallar,
  })
  const { mutate: pasar, isPending: pasando } = useMutation({
    mutationFn: () => sdKbApi.runQuality(),
    // Con cola la revision va al worker (202 `{status: 'queued'}`): aviso y refresco diferido.
    onSuccess: r => {
      if (r.data.status === 'queued') {
        toast.success(t('itsmknowledge.revision_en_curso'))
        setTimeout(refrescar, DELAYED_REFETCH_MS)
        return
      }
      refrescar()
    },
    onError: alFallar,
  })
  if (isLoading || !data) return <Spinner />
  return (
    <div>
      <div className="itk-toolbar">
        <div className="u-text2-sm">{t('itsmknowledge.calidad_intro')}</div>
        {esAdmin && <Button variant="secondary" icon={<RefreshCw />} loading={pasando} disabled={pasando} onClick={() => pasar()}>{t('itsmknowledge.revisar_ahora')}</Button>}
      </div>

      <h3 className="itk-q-title"><HelpCircle size={16} aria-hidden className="itk-q-title__icon" />{t('itsmknowledge.sin_respuesta')} ({data.gaps.length})</h3>
      {data.gaps.length === 0 ? <EmptyState icon={<HelpCircle />} title={t('itsmknowledge.sin_respuesta_titulo')} description={t('itsmknowledge.sin_respuesta_vacio')} /> : (
        <div className="u-stack-8">
          {data.gaps.map(h => (
            <div key={h.id} className="ds-card ds-card--compacto itk-q-card">
              <div className="u-flex1-min0">
                <div className="itk-q-text">{h.question}</div>
                <div className="itk-q-meta">
                  {t('itsmknowledge.veces', { n: h.times_asked })} · {t('itsmknowledge.origen_' + h.source)}{h.last_asked_at ? ` · ${fmtDateTime(h.last_asked_at)}` : ''}
                </div>
                {/* 23-11-2026: responsable, plazo, seguimiento, tarea y artículo que la responde. */}
                <SeguimientoDeHueco h={h} onCambio={refrescar} />
              </div>
              <div className="itk-q-actions">
                <Button size="sm" onClick={() => { setRespondiendo(h); setRespuesta('') }}>{t('itsmknowledge.responder')}</Button>
                <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setArticuloDe(h)}>{t('itsmknowledge.crear_articulo')}</Button>
                <Button size="sm" variant="ghost" onClick={() => estado({ tipo: 'gap', id: h.id, status: 'dismissed' })}>{t('itsmknowledge.descartar')}</Button>
              </div>
            </div>
          ))}
        </div>
      )}

      <h3 className="itk-q-title"><AlertTriangle size={16} aria-hidden className="itk-q-title__icon" />{t('itsmknowledge.avisos')} ({data.findings.length})</h3>
      {data.findings.length === 0 ? <EmptyState icon={<AlertTriangle />} title={t('itsmknowledge.avisos_titulo')} description={t('itsmknowledge.avisos_vacio')} /> : (
        <div className="u-stack-8">
          {data.findings.map(f => (
            <div key={f.id} className="ds-card ds-card--compacto itk-q-card">
              <div className="u-flex1-min0">
                <div className="itk-q-text itk-q-text--icon">
                  {f.kind === 'stale'
                    ? <><Clock size={14} aria-hidden className="itk-q-title__icon" />{t('itsmknowledge.caducado', { kb: f.article_number ?? '' })}</>
                    : <><ArrowLeftRight size={14} aria-hidden className="itk-q-title__icon" />{t('itsmknowledge.contradiccion', { a: f.article_number ?? '', b: f.other_article_number ?? '' })}</>}
                </div>
                <div className="u-wrap-8">
                  {f.article_id && <ArticuloKb id={f.article_id} titulo={t('soporte88.leer_articulo', { n: f.article_number ?? '' })} />}
                  {f.other_article_id && <ArticuloKb id={f.other_article_id} titulo={t('soporte88.leer_articulo', { n: f.other_article_number ?? '' })} />}
                </div>
                {f.detail && <div className="itk-q-detail">{f.detail}</div>}
              </div>
              <div className="itk-q-actions">
                <Button size="sm" variant="secondary" icon={<CheckCircle2 />} onClick={() => estado({ tipo: 'finding', id: f.id, status: 'resolved' })}>{t('itsmknowledge.resuelto')}</Button>
                <Button size="sm" variant="ghost" onClick={() => estado({ tipo: 'finding', id: f.id, status: 'dismissed' })}>{t('itsmknowledge.descartar')}</Button>
              </div>
            </div>
          ))}
        </div>
      )}

      <h3 className="itk-q-title"><CheckCircle2 size={16} aria-hidden className="itk-q-title__icon" />{t('itsmknowledge.correcciones')} ({data.corrections.length})</h3>
      {data.corrections.length === 0 ? <EmptyState icon={<CheckCircle2 />} title={t('itsmknowledge.correcciones_titulo')} description={t('itsmknowledge.correcciones_vacio')} /> : (
        <div className="u-stack-8">
          {data.corrections.map(c => (
            <div key={c.id} className="ds-card ds-card--compacto itk-q-card">
              <div className="u-flex1-min0">
                <div className="u-text2-sm">{c.question}</div>
                <div className="itk-q-text itk-q-text--answer">{c.answer}</div>
                <div className="itk-q-meta">
                  {c.is_public ? t('itsmknowledge.tambien_clientes') : t('itsmknowledge.solo_interna')} · {t('itsmknowledge.usada', { n: c.usage_count })}
                </div>
              </div>
              <div className="itk-q-actions">
                <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => { setCorrigiendo(c); setPregunta(c.question); setRespuesta(c.answer); setPublica(c.is_public) }}>{t('itsmknowledge.editar')}</Button>
                <Button size="sm" variant="ghost" onClick={() => estado({ tipo: 'correction', id: c.id, status: 'archived' })}>{t('itsmknowledge.archivar')}</Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {respondiendo && (
        <Modal open title={t('itsmknowledge.responder')} onClose={() => setRespondiendo(null)}>
          <div className="u-stack-10">
            <div className="u-text2-sm">{respondiendo.question}</div>
            <Textarea aria-label={t('itsmknowledge.respuesta')} placeholder={t('itsmknowledge.respuesta')} rows={6} value={respuesta} onChange={e => setRespuesta(e.target.value)} inputClassName="itk-textarea" />
            <Checkbox className="itk-check-sm" aria-label={t('itsmknowledge.tambien_clientes')} checked={!!publica} onChange={setPublica} label={t('itsmknowledge.tambien_clientes')} />
            <div className="u-text2-xs">{t('itsmknowledge.responder_ayuda')}</div>
            <PieDeModal>
              <Button variant="secondary" onClick={() => setRespondiendo(null)}>{t('common.cancel')}</Button>
              <Button disabled={isPending || !respuesta.trim()} loading={isPending} onClick={() => responder(respondiendo)}>{t('itsmknowledge.guardar_respuesta')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
      {corrigiendo && (
        <Modal open title={t('soporte88.editar_respuesta')} onClose={() => setCorrigiendo(null)}>
          <div className="u-stack-10">
            <Textarea label={t('soporte88.pregunta')} rows={3} value={pregunta} onChange={e => setPregunta(e.target.value)} />
            <Textarea label={t('itsmknowledge.respuesta')} rows={8} value={respuesta} onChange={e => setRespuesta(e.target.value)} />
            <Checkbox className="itk-check-sm" checked={publica} onChange={setPublica} label={t('itsmknowledge.tambien_clientes')} />
            <PieDeModal>
              <Button variant="secondary" onClick={() => setCorrigiendo(null)}>{t('common.cancel')}</Button>
              <Button loading={corrigiendose} disabled={pregunta.trim().length < 3 || respuesta.trim().length < 3} onClick={() => corregir(corrigiendo.id)}>{t('itsmknowledge.guardar_respuesta')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
      {articuloDe && (
        <KBArticleModal article={null} inicial={{ title: articuloDe.question }} onClose={() => setArticuloDe(null)}
          onSaved={creadoId => {
            // 23-11-2026: se enlaza; si se creó publicado la cierra ya, si no al publicarlo.
            const gap = articuloDe.id
            if (creadoId) sdKbApi.gapArticle(gap, creadoId).then(refrescar).catch(alFallar)
            else estado({ tipo: 'gap', id: gap, status: 'answered' })
            qc.invalidateQueries({ queryKey: ['sd-kb'] }); setArticuloDe(null)
          }} />
      )}
    </div>
  )
}

export default function ITSMKnowledgeTab({ mode }: { mode: 'problems' | 'kedb' | 'kb' | string }) {
  if (mode === 'problems') return <Problems />
  if (mode === 'kedb') return <KnownErrors />
  return <KB />
}
