/**
 * Documentos publicados en el portal para un proyecto (PENDIENTE 88: antes solo se creaban). Se abren, se corrigen y se
 * retiran (o se vuelven a publicar). El que el cliente firmó es evidencia: ni se cambia ni se retira.
 */
import { useId, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BarChart3, Check, Download, Eye, EyeOff, FileSignature, FileText, Hourglass, NotebookPen, Package, Pencil, Plus } from 'lucide-react'
import { portalApi } from '../../services/api'
import type { PortalDocumento } from '../../services/api/tipos-alm'
import { Button, Checkbox, EmptyState, EnlaceBoton, Input, Modal, PieDeModal, Pulsable, Select, Spinner, Textarea, useErroresDeCampo } from '../ui'
import { DatosDeFicha } from '../ui/FichaLateral'
import MarcoDeFicha from '../fichas/MarcoDeFicha'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { isSafeUrl, sanitizeUrl } from '../../utils/security'
import { colorVar, type FormDocumento } from '../../pages/ClientPortalComun'
import '../../pages/ClientPortalPage.css'

const CATEGORIAS: Record<string, { icono: ReactNode; color: string }> = {
  contract: { icono: <FileSignature size={16} />, color: 'var(--purple)' },
  deliverable: { icono: <Package size={16} />, color: 'var(--success)' },
  meeting_notes: { icono: <NotebookPen size={16} />, color: 'var(--accent)' },
  report: { icono: <BarChart3 size={16} />, color: 'var(--warning)' },
  other: { icono: <FileText size={16} />, color: 'var(--text-2)' },
}
const categoriaDe = (c: string) => (CATEGORIAS[c] ? c : 'other')
const VACIO: FormDocumento = { title: '', description: '', category: 'deliverable', file_url: '', file_name: '', requires_signature: false }

function FormularioDeDocumento({ projectId, documento, onClose }: { projectId: string; documento?: PortalDocumento; onClose: () => void }) {
  const id = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [form, setForm] = useState<FormDocumento>(documento ? {
    title: documento.title, description: documento.description ?? '', category: categoriaDe(documento.category),
    file_url: documento.file_url ?? '', file_name: documento.file_name ?? '', requires_signature: documento.requires_signature,
  } : VACIO)
  const poner = (k: keyof FormDocumento) => (e: { target: { value: string } }) => { campos.limpiar(k); setForm(f => ({ ...f, [k]: e.target.value })) }
  const guardar = useMutation({
    mutationFn: () => {
      const cuerpo = { ...form, description: form.description || null, file_url: form.file_url || null, file_name: form.file_name || null }
      return documento ? portalApi.updateDocument(documento.id, cuerpo) : portalApi.createDocument(projectId, cuerpo)
    },
    onMutate: () => campos.limpiar(),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['portal-docs', projectId] }); toast.success(t('portaleq.doc_guardado')); onClose() },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, t('ai.generic_error'))) },
  })
  return (
    <Modal open title={t(documento ? 'portaleq.doc_editar' : 'client_portal.docs_modal_title')} onClose={onClose} size="sm">
      <div className="u-stack-14">
        <Input label={`${t('client_portal.docs_label_title')} *`} id={`${id}-1`} value={form.title} onChange={poner('title')} error={campos.de('title')} />
        <Textarea label={t('common.description')} id={`${id}-5`} rows={3} value={form.description} onChange={poner('description')} error={campos.de('description')} />
        <Select label={t('client_portal.docs_label_category')} placeholder={false} id={`${id}-2`} value={form.category} onChange={poner('category')}>
          {Object.keys(CATEGORIAS).map(c => <option key={c} value={c}>{t(`client_portal.docs_${c}`)}</option>)}
        </Select>
        <Input label={t('client_portal.docs_label_file_url')} id={`${id}-3`} type="url" value={form.file_url} onChange={poner('file_url')} error={campos.de('file_url')} placeholder="https://..." />
        <Input label={t('client_portal.docs_label_file_name')} id={`${id}-4`} value={form.file_name} onChange={poner('file_name')} error={campos.de('file_name')} placeholder={t('client_portal.docs_placeholder_file_name')} />
        <Checkbox label={t('client_portal.docs_requires_signature')} checked={form.requires_signature} onChange={marcado => setForm(f => ({ ...f, requires_signature: marcado }))} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={guardar.isPending || form.title.trim().length < 4}>
            {t(documento ? 'common.save' : 'client_portal.docs_share')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function FichaDeDocumento({ doc, onClose, onEditar }: { doc: PortalDocumento; onClose: () => void; onEditar: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const publicar = useMutation({
    mutationFn: (visible: boolean) => portalApi.updateDocument(doc.id, { is_visible_to_client: visible }),
    onSuccess: (_r, visible) => { void qc.invalidateQueries({ queryKey: ['portal-docs'] }); toast.success(t(visible ? 'portaleq.doc_publicado' : 'portaleq.doc_retirado')) },
    onError: e => toast.error(extractErr(e, t('ai.generic_error'))),
  })
  const edita = puede('clientes.gestionar') && !doc.signed_by_client
  return (
    <MarcoDeFicha titulo={doc.title} onClose={onClose} acciones={<>
      {doc.file_url && isSafeUrl(doc.file_url) && <EnlaceBoton href={sanitizeUrl(doc.file_url)} externo icon={<Download aria-hidden="true" />}>{t('client_portal.docs_download')}</EnlaceBoton>}
      {edita && <Button variant="secondary" icon={<Pencil />} onClick={onEditar}>{t('common.edit')}</Button>}
      {edita && <Button variant="secondary" icon={doc.is_visible_to_client ? <EyeOff /> : <Eye />} loading={publicar.isPending} onClick={() => publicar.mutate(!doc.is_visible_to_client)}>
        {t(doc.is_visible_to_client ? 'portaleq.doc_retirar' : 'portaleq.doc_publicar')}
      </Button>}
    </>}>
      <DatosDeFicha datos={[
        { clave: 'categoria', etiqueta: t('client_portal.docs_label_category'), valor: t(`client_portal.docs_${categoriaDe(doc.category)}`) },
        { clave: 'visible', etiqueta: t('portaleq.doc_visibilidad'), valor: t(doc.is_visible_to_client ? 'portaleq.doc_visible' : 'portaleq.doc_oculto') },
        { clave: 'fichero', etiqueta: t('client_portal.docs_label_file_name'), valor: doc.file_name },
        { clave: 'tamano', etiqueta: t('portaleq.doc_tamano'), valor: doc.file_size_kb && `${doc.file_size_kb} KB` },
        { clave: 'alta', etiqueta: t('portaleq.doc_compartido_el'), valor: doc.created_at && fmtDate(doc.created_at) },
        { clave: 'firma', etiqueta: t('client_portal.docs_requires_signature'), valor: t(doc.requires_signature ? 'common.yes' : 'common.no') },
        { clave: 'firmado', etiqueta: t('client_portal.docs_signed'), valor: doc.signed_at && fmtDate(doc.signed_at) },
      ].filter(d => d.valor)} />
      <p className="u-prewrap">{doc.description || t('portaleq.sin_descripcion')}</p>
      {doc.signed_by_client && <p className="u-text3-sm">{t('portaleq.doc_firmado_no_se_edita')}</p>}
    </MarcoDeFicha>
  )
}

export default function DocumentosDelPortal({ projectId }: { projectId: string }) {
  const t = useAppT()
  const { puede } = useAuth()
  const [abierto, setAbierto] = useState<string | null>(null)
  const [formulario, setFormulario] = useState<'nuevo' | PortalDocumento | null>(null)
  const { data: docs = [], isLoading } = useQuery({
    queryKey: ['portal-docs', projectId],
    queryFn: () => portalApi.documents({ project_id: projectId }).then(r => r.data),
    enabled: !!projectId,
  })
  const doc = docs.find(d => d.id === abierto)
  return (
    <div>
      <div className="cpp-tab-head">
        <div className="u-text2-base">{docs.length} {t('client_portal.docs_count')}</div>
        {puede('clientes.gestionar') && <Button onClick={() => setFormulario('nuevo')} icon={<Plus />}>{t('client_portal.docs_add')}</Button>}
      </div>
      {isLoading ? <Spinner /> : docs.length === 0 ? (
        <EmptyState svgIcon={<FileText />} title={t('client_portal.docs_empty_title')} description={t('client_portal.docs_empty_desc')} />
      ) : (
        <div className="ds-card ds-card--plano">
          {docs.map(d => {
            const categoria = categoriaDe(d.category)
            return (
              <div key={d.id} className="cpp-row">
                <span className="cpp-doc__icon" aria-hidden="true">{CATEGORIAS[categoria].icono}</span>
                <div className="u-flex1">
                  <Pulsable className="ficha-enlace u-base-700" onClick={() => setAbierto(d.id)}>{d.title}</Pulsable>
                  <div className="u-text2-xs">
                    <span className="cpp-doc__cat" style={colorVar(CATEGORIAS[categoria].color)}>{t(`client_portal.docs_${categoria}`)}</span>
                    {d.file_name && ` · ${d.file_name}`}
                    {d.created_at && ` · ${fmtDate(d.created_at)}`}
                    {!d.is_visible_to_client && ` · ${t('portaleq.doc_oculto')}`}
                  </div>
                </div>
                {d.requires_signature && (
                  <span className={`cpp-sign cpp-con-icono${d.signed_by_client ? ' is-signed' : ''}`}>
                    {d.signed_by_client ? <Check size={12} aria-hidden="true" /> : <Hourglass size={12} aria-hidden="true" />}
                    {t(d.signed_by_client ? 'client_portal.docs_signed' : 'client_portal.docs_pending_signature')}
                  </span>
                )}
                {d.file_url && isSafeUrl(d.file_url) && (
                  <EnlaceBoton href={sanitizeUrl(d.file_url)} externo size="sm" icon={<Download aria-hidden="true" />}>{t('client_portal.docs_download')}</EnlaceBoton>
                )}
              </div>
            )
          })}
        </div>
      )}
      {doc && !formulario && <FichaDeDocumento doc={doc} onClose={() => setAbierto(null)} onEditar={() => setFormulario(doc)} />}
      {formulario && <FormularioDeDocumento projectId={projectId} documento={formulario === 'nuevo' ? undefined : formulario} onClose={() => setFormulario(null)} />}
    </div>
  )
}
