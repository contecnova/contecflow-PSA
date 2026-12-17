/**
 * Lectura de un artículo de la base de conocimiento sin entrar en el formulario y, para el equipo, sus versiones:
 * leerlas y recuperar una (PENDIENTE 88). `publico` viene de la lista: el detalle no trae `is_public`.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Eye, History, Tag, ThumbsUp, Undo2 } from 'lucide-react'
import { sdKbApi } from '../../services/api'
import type { SdArticuloKbDetalle } from '../../services/api/tipos-sd'
import { Button, EmptyState, Modal, Pulsable, Spinner, StatusBadge } from '../ui'
import MarkdownText from '../ui/MarkdownText'
import { useAuth } from '../../context/AuthContext'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import '../../pages/service-desk/ITSMKnowledgeTab.css'
import './sdMercado.css'

export default function LecturaDeArticulo({ id, publico, onClose }: { id: string | number; publico?: boolean; onClose: () => void }) {
  const t = useAppT()
  const { puede } = useAuth()
  const [versiones, setVersiones] = useState(false)
  const { data, error } = useQuery<SdArticuloKbDetalle>({
    queryKey: ['sd-kb-articulo', id], queryFn: () => sdKbApi.get(id).then(r => r.data), retry: false,
  })
  return (
    <Modal open onClose={onClose} title={data?.title || '…'} size="lg">
      {error ? <p className="u-text2-sm">{extractErr(error, GENERIC_ERROR_FALLBACK)}</p> : !data ? <Spinner /> : (
        <div className="u-stack-12">
          <MarkdownText text={data.body || data.summary || ''} className="itk-read-body" />
          <div className="itk-read-stats">
            <span className="itk-stat">{data.number}</span>
            <span className="itk-stat" title={t('itsmknowledge.utiles')}><ThumbsUp size={12} aria-hidden /> {data.helpful_count || 0}</span>
            <span className="itk-stat" title={t('itsmknowledge.vistas_n')}><Eye size={12} aria-hidden /> {data.view_count || 0}</span>
            {data.tags && <span className="itk-stat"><Tag size={12} aria-hidden /> {data.tags}</span>}
            {publico !== undefined && <span>{publico ? t('itsmknowledge.publico') : t('itsmknowledge.interno')}</span>}
          </div>
          {puede('sd.completo') && (
            <div>
              <Button size="sm" variant="secondary" icon={<History />} aria-expanded={versiones} onClick={() => setVersiones(v => !v)}>{t('soporte88.versiones')}</Button>
            </div>
          )}
          {versiones && <Versiones id={String(id)} />}
        </div>
      )}
    </Modal>
  )
}

function Versiones({ id }: { id: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [abierta, setAbierta] = useState<string | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: ['sd-kb-articulo', id, 'versiones'], queryFn: () => sdKbApi.versions(id).then(r => r.data) })
  const recuperar = useMutation({
    mutationFn: (version: number) => sdKbApi.rollback(id, version),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['sd-kb-articulo'] })
      qc.invalidateQueries({ queryKey: ['sd-kb'] })
      toast.success(t('soporte88.version_recuperada'))
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const pedir = async (version: number) => {
    if (await confirmar({ message: t('soporte88.recuperar_confirmar', { n: version }) })) recuperar.mutate(version)
  }
  if (isLoading) return <Spinner />
  if (data.length === 0) return <EmptyState compacto title={t('soporte88.sin_versiones')} />
  return (
    <ul className="sdm-list">
      {data.map((v, i) => (
        <li key={v.id} className="sdm-list__item">
          <div className="u-flex1-min0 u-stack-6">
            <div className="u-wrap-6">
              <Pulsable className="ficha-enlace" aria-expanded={abierta === v.id} onClick={() => setAbierta(a => (a === v.id ? null : v.id))}>
                {t('soporte88.version_n', { n: v.version })} · {v.title}
              </Pulsable>
              <StatusBadge caps={false}>{t(`sd_cfg.kb_status_${v.status}`)}</StatusBadge>
              <span className="u-text3-xs">{[v.created_at && fmtDateTime(v.created_at), v.changed_by_name].filter(Boolean).join(' · ')}</span>
            </div>
            {abierta === v.id && <MarkdownText text={v.body || v.summary || ''} className="itk-read-body" />}
          </div>
          {i > 0 && <Button size="sm" variant="secondary" icon={<Undo2 />} disabled={recuperar.isPending} onClick={() => { void pedir(v.version) }}>{t('soporte88.recuperar')}</Button>}
        </li>
      ))}
    </ul>
  )
}
