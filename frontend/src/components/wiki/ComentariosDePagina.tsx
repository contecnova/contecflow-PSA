/** Comentarios de una página de la wiki: leer, responder y dar por resueltos (PENDIENTE 88). */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, MessageSquare, Reply } from 'lucide-react'
import { wikiApi } from '../../services/api'
import type { WikiComentario } from '../../services/api/tipos-alm'
import { Button, Cargando, EmptyState, StatusBadge, Textarea } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'

export default function ComentariosDePagina({ paginaId }: { paginaId: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const puede = useAuth().puede('proyectos.usar')
  const [texto, setTexto] = useState('')
  const [respondeA, setRespondeA] = useState<string | null>(null)
  const clave = ['wiki-comentarios', paginaId]
  const { data: comentarios = [], isLoading, error } = useQuery({ queryKey: clave, queryFn: () => wikiApi.comments(paginaId).then(r => r.data) })
  const alFallar = (e: unknown) => { toast.error(extractErr(e)) }
  const enviar = useMutation({
    mutationFn: () => wikiApi.addComment(paginaId, { content: texto.trim(), parent_id: respondeA }),
    onSuccess: () => { setTexto(''); setRespondeA(null); qc.invalidateQueries({ queryKey: clave }) },
    onError: alFallar,
  })
  const resolver = useMutation({
    mutationFn: (id: string) => wikiApi.resolveComment(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: clave }),
    onError: alFallar,
  })

  const cuerpo = (c: WikiComentario) => (
    <>
      <div className="u-text2-xs">
        <EnlaceAFicha tipo="persona" id={c.created_by} nombre={c.created_by_name ?? t('legible.persona_no_disponible')} /> · {fmtDateTime(c.created_at)}
        {c.is_resolved && <> <StatusBadge kind="success">{t('wiki.comentario_resuelto')}</StatusBadge></>}
      </div>
      <p className="ds-ficha__texto">{c.content}</p>
    </>
  )
  const editor = (
    <div className="u-stack-8">
      <Textarea label={t(respondeA ? 'wiki.responder' : 'wiki.nuevo_comentario')} rows={2} value={texto} onChange={e => setTexto(e.target.value)} />
      <div className="u-row-8">
        <Button size="sm" icon={<MessageSquare />} disabled={!texto.trim()} loading={enviar.isPending} onClick={() => enviar.mutate()}>{t('wiki.comentar')}</Button>
        {respondeA && <Button size="sm" variant="secondary" onClick={() => { setRespondeA(null); setTexto('') }}>{t('wiki.cancelar')}</Button>}
      </div>
    </div>
  )

  return (
    <section className="wk-comentarios" aria-label={t('wiki.comentarios')}>
      <h3 className="wk-comentarios__titulo">{t('wiki.comentarios')}</h3>
      {isLoading && <Cargando compacto />}
      {error && <p role="alert" className="u-danger">{extractErr(error)}</p>}
      {!isLoading && !error && comentarios.length === 0 && <EmptyState compacto title={t('wiki.sin_comentarios')} />}
      {comentarios.map(c => (
        <div key={c.id} className="wk-comentario">
          {cuerpo(c)}
          {c.replies.map(r => <div key={r.id} className="wk-comentario wk-comentario--respuesta">{cuerpo(r)}</div>)}
          {puede && respondeA !== c.id && (
            <div className="u-row-8">
              <Button size="sm" variant="ghost" icon={<Reply />} onClick={() => { setRespondeA(c.id); setTexto('') }}>{t('wiki.responder')}</Button>
              {!c.is_resolved && <Button size="sm" variant="ghost" icon={<CheckCircle2 />} disabled={resolver.isPending} onClick={() => resolver.mutate(c.id)}>{t('wiki.resolver_comentario')}</Button>}
            </div>
          )}
          {respondeA === c.id && editor}
        </div>
      ))}
      {puede && !respondeA && editor}
    </section>
  )
}
