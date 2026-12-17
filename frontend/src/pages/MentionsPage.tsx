import { etiquetaDeTipo } from '../lib/legible'
import { useState, useId } from 'react'
import type { CSSProperties } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { mentionsApi, searchApi } from '../services/api'
import type { ComentarioEnHilo, Mencion } from '../services/api/tipos-personas'
import { Button, Checkbox, IconButton, Pulsable, Select, Spinner, EmptyState, Input, Textarea } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AtSign, Bell, Check, FileText, ListChecks, MessageSquare, Ticket, Trash2, type LucideIcon } from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import type { TipoDeFicha } from '../components/fichas/rutas'
import './MentionsPage.css'
import { px } from '../utils/estilos'

type MentionItem = Mencion
type CommentItem = ComentarioEnHilo


const ENTITY_ICONS: Record<string, LucideIcon> = { task: ListChecks, ticket: Ticket, wiki_comment: MessageSquare, wiki_page: FileText, comment: MessageSquare }
const TASK_CODE_RE = /^TSK-\d{4,}$/i
const TICKET_NUMBER_RE = /^(INC|REQ|QST|PRB|CHG)-\d{4,}$/i

/** Qué se abre desde una mención; `null` si su tipo no tiene pantalla. */
function fichaDeMencion(m: MentionItem): { tipo: TipoDeFicha; id: string } | null {
  if (m.page_id) return { tipo: 'wiki', id: m.page_id }
  const tipo = ({ task: 'tarea', ticket: 'ticket', wiki_page: 'wiki', risk: 'riesgo', deliverable: 'entregable', project: 'proyecto', epic: 'epica' } as Record<string, TipoDeFicha>)[m.entity_type]
  return tipo && m.entity_label ? { tipo, id: m.entity_id } : null
}

function MentionCard({ mention, onRead, onVerHilo }: { mention: MentionItem; onRead: (id: string | number) => void; onVerHilo: (tipo: string, codigo: string) => void }) {
  const t = useAppT()
  const ficha = fichaDeMencion(mention)
  const codigo = mention.entity_label?.split(' ')[0] ?? ''
  const conHilo = (mention.entity_type === 'task' && TASK_CODE_RE.test(codigo)) || (mention.entity_type === 'ticket' && TICKET_NUMBER_RE.test(codigo))
  const Icono = ENTITY_ICONS[mention.entity_type] || Bell
  const timeAgo = (iso: string) => {
    const diff = Date.now() - new Date(iso).getTime()
    const m = Math.floor(diff/60000), h = Math.floor(diff/3600000), d = Math.floor(diff/86400000)
    if(d>0) return t('mentions.time_days', { count: d })
    if(h>0) return t('mentions.time_hours', { count: h })
    return t('mentions.time_minutes', { count: m })
  }
  return (
    <div className={`ment-box mentions-sx1 ${mention.is_read ? 'mentions-sx2' : 'mentions-sx3'} mentions-page-e1`} style={{ '--mentions-page-border': `1px solid ${mention.is_read?'var(--surface-4)':'var(--accent-glow)'}` } as CSSProperties}>
      <div className="ment-row">
        <div className="ment-box-2"><Icono size={18} aria-hidden /></div>
        <div className="u-flex1">
          <div className="ment-row-2">
            <span className="ment-label">{etiquetaDeTipo(t, mention.entity_type)}</span>
            <span className="u-text3-xs">{mention.created_at?timeAgo(mention.created_at):''}</span>
            {!mention.is_read&&<span className="ment-card">{t('mentions.new')}</span>}
          </div>
          {mention.context_text&&(
            <div className="ment-card-2">
              &quot;{mention.context_text}&quot;
            </div>
          )}
          <div className="u-text2-sm">
            {ficha
              ? <EnlaceAFicha tipo={ficha.tipo} id={ficha.id} nombre={mention.entity_label} />
              : mention.entity_label || t('legible.elemento_no_disponible')}
            {mention.mentioned_by && <> · <EnlaceAFicha tipo="persona" id={mention.mentioned_by} nombre={mention.mentioned_by_name} /></>}
          </div>
        </div>
        {conHilo && <Button variant="ghost" size="sm" icon={<MessageSquare />} onClick={() => onVerHilo(mention.entity_type, codigo)}>{t('mentions.ver_hilo')}</Button>}
        {!mention.is_read&&(
          <Button variant="secondary" size="sm" onClick={()=>onRead(mention.id)}>
            {t('mentions.mark_read')}
          </Button>
        )}
      </div>
    </div>
  )
}

function ThreadedCommentSection({ entityType, entityId, title }: { entityType: string; entityId: string; title: string }) {
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const [newContent, setNewContent] = useState('')
  const [replyTo,    setReplyTo]    = useState<string | number | null>(null)
  const [replyContent,setReplyContent]=useState('')

  const { data:comments=[], isLoading } = useQuery({
    queryKey:['comments',entityType,entityId],
    queryFn:()=>mentionsApi.comments(entityType, entityId).then(r=>r.data),
    enabled:!!entityId,
  })

  const { mutate:addComment, isPending:adding } = useMutation({
    mutationFn: (d: { content: string; parent_id: string | number | null }) => mentionsApi.createComment(entityType, entityId, d).then(r=>r.data),
    onSuccess: ()=>{ qc.invalidateQueries({ queryKey: ['comments',entityType,entityId] }); setNewContent(''); setReplyTo(null); setReplyContent('') },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const { mutate:resolveComment } = useMutation({
    mutationFn: (id: string | number)=>mentionsApi.resolveComment(id),
    onSuccess: ()=>qc.invalidateQueries({ queryKey: ['comments',entityType,entityId] }),
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const { mutate:deleteComment } = useMutation({
    mutationFn: (id: string | number)=>mentionsApi.deleteComment(id),
    onSuccess: ()=>qc.invalidateQueries({ queryKey: ['comments',entityType,entityId] }),
    onError: _e=>toast.info(t('mentions.cannot_delete_with_replies')),
  })

  const CommentNode = ({ comment, depth=0 }: { comment: CommentItem; depth?: number }) => (
    <div className="ment-box-3 mentions-page-e2" style={{ '--mentions-page-margin-left': px(depth*20) } as CSSProperties}>
      <div className={`ment-box-4 mentions-sx1 ${comment.is_resolved ? 'mentions-sx4' : 'mentions-sx5'} mentions-page-e1`} style={{ '--mentions-page-border': `1px solid ${comment.is_resolved?'var(--surface-4)':'var(--surface-4)'}` } as CSSProperties}>
        <div className="ment-row-3">
          <div className="u-row-center-8">
            <span className="ment-label">{comment.created_by_email || comment.created_by_name || t('pagina_ment.usuario')}</span>
            {comment.is_resolved&&<span className="ment-card-3">{t('mentions.resolved')}</span>}
          </div>
          <div className="u-row-6">
            {!comment.is_resolved&&<Pulsable onClick={()=>setReplyTo(comment.id)} className="ment-btn-2">{t('mentions.reply')}</Pulsable>}
            {!comment.is_resolved&&<Pulsable onClick={()=>resolveComment(comment.id)} className="ment-btn-3"><Check size={12} aria-hidden /> {t('mentions.resolve')}</Pulsable>}
            <IconButton variante="caja" tono="peligro" ariaLabel={t('common.delete')} onClick={()=>{ openConfirmGlobal({ message: t('mentions.confirm_delete'), onConfirm: () => deleteComment(comment.id), danger: true }) }}><Trash2 /></IconButton>
          </div>
        </div>
        <div className="ment-box-5">{comment.content}</div>
        {replyTo===comment.id&&(
          <div className="ment-box-6">
            <Textarea aria-label={t('mentions.reply_placeholder')} value={replyContent} onChange={e=>setReplyContent(e.target.value)}
              placeholder={t('mentions.reply_placeholder')}
              rows={2} inputClassName="mentions-page-e3"/>
            <div className="u-row-6">
              <Button onClick={()=>addComment({content:replyContent,parent_id:comment.id})} disabled={adding||!replyContent.trim()}>
                {adding?t('mentions.sending') : t('mentions.reply_btn')}
              </Button>
              <Button variant="secondary" onClick={()=>{setReplyTo(null);setReplyContent('')}}>{t('mentions.cancel')}</Button>
            </div>
          </div>
        )}
      </div>
      {(comment.replies||[]).map((r) => <CommentNode key={r.id} comment={r} depth={depth+1}/>)}
    </div>
  )

  if(!entityId) return null

  return (
    <div data-export-table="mention-comments-list">
      <div className="ment-box-7"><MessageSquare size={14} aria-hidden /> {t('mentions.comments_title', { title })}</div>
      {isLoading?<Spinner/>:(
        comments.length===0
          ?<EmptyState compacto title={t('mentions.no_comments')} /> :comments.map((c) => <CommentNode key={c.id} comment={c}/>)
      )}
      <div className="ment-box-9">
        <Textarea aria-label={t('mentions.comment_placeholder')} value={newContent} onChange={e=>setNewContent(e.target.value)}
          placeholder={t('mentions.comment_placeholder')}
          rows={2} inputClassName="mentions-page-e3"/>
        <Button onClick={()=>addComment({content:newContent,parent_id:null})} disabled={adding||!newContent.trim()}>
          {adding?t('mentions.sending'):t('mentions.add_comment_btn')}
        </Button>
      </div>
    </div>
  )
}

/** Tareas o tickets que casan con lo escrito: se elige uno sin saberse el código. */
function Sugerencias({ tipo, texto, onElegir }: { tipo: string; texto: string; onElegir: (codigo: string) => void }) {
  const t = useAppT()
  const { data, isFetching } = useQuery({
    queryKey: ['busqueda-global', texto], queryFn: () => searchApi.search({ q: texto }).then(r => r.data), enabled: texto.length >= 2,
  })
  if (texto.length < 2) return null
  const hallados = (data?.grouped[tipo === 'task' ? 'tasks' : 'tickets'] ?? []).filter(x => x.code)
  if (isFetching && !data) return <Spinner />
  if (hallados.length === 0) return <p className="u-text2-sm" role="status">{t('mentions.sin_coincidencias')}</p>
  return (
    <div className="ds-stack-sm" role="group" aria-label={t('mentions.busca_por_codigo_o_titulo')}>
      {hallados.map(x => <Pulsable key={x.id} className="ment-sugerencia" onClick={() => onElegir(x.code ?? '')}><strong>{x.code}</strong> {x.title}</Pulsable>)}
    </div>
  )
}

export default function MentionsPage() {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [tab,        setTab]        = useState<'mentions' | 'comments'>('mentions')
  const [onlyUnread, setOnlyUnread] = useState(true)
  const [demoEntity, setDemoEntity] = useState('')
  const [demoType,   setDemoType]   = useState('task')

  const { data:mentions=[], isLoading } = useQuery({
    queryKey:['mentions',onlyUnread],
    queryFn:()=>mentionsApi.mentions(onlyUnread).then(r=>r.data),
  })

  const { mutate:markRead } = useMutation({
    mutationFn: (id: string | number)=>mentionsApi.markMentionRead(id),
    onSuccess: ()=>qc.invalidateQueries({ queryKey: ['mentions'] }),
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const { mutate:markAll } = useMutation({
    mutationFn: ()=>mentionsApi.markAllMentionsRead(),
    onSuccess: ()=>qc.invalidateQueries({ queryKey: ['mentions'] }),
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const verHilo = (tipo: string, codigo: string) => { setDemoType(tipo); setDemoEntity(codigo); setTab('comments') }
  const normalizedEntityId = demoEntity.trim()
  const hasEntityInput = normalizedEntityId.length > 0
  const hasValidEntityId =
    demoType === 'task'
      ? TASK_CODE_RE.test(normalizedEntityId)
      : TICKET_NUMBER_RE.test(normalizedEntityId)
  const unreadCount = mentions.filter((m) => !m.is_read).length

  return (
    <PageShell>
      <PageHeader
        icon={<AtSign />}
        title={t('mentions.title')}
        subtitle={t('mentions.subtitle')}
        showListExport={tab === 'mentions' ? mentions.length > 0 : Boolean(normalizedEntityId && hasValidEntityId)}
        exportTargetSelector={tab === 'mentions' ? '[data-export-table="mentions-list"]' : '[data-export-table="mention-comments-list"]'}
        exportFilePrefix={tab === 'mentions' ? 'mentions' : 'thread_comments'}
      />

      {/* Tabs */}
      <div className="ment-row-4">
        {([
          ['mentions', t('mentions.tab_mentions')],
          ['comments', t('mentions.tab_comments')],
        ] as const).map(([tabKey, label])=>(
          <Pulsable key={tabKey} onClick={()=>setTab(tabKey)}
            className={`ment-btn-5 ${tab===tabKey ? 'mentions-sx6' : 'mentions-sx7'}`}>
            {label}
          </Pulsable>
        ))}
      </div>

      {/* TAB: Menciones */}
      {tab==='mentions'&&(
        <div data-export-table="mentions-list">
          <div className="u-row-between-mb16">
            <div className="u-row-center-8">
              <Checkbox className="ment-label-2" checked={!!onlyUnread} onChange={setOnlyUnread} label={t('mentions.only_unread')} />
              {unreadCount>0&&<span className="ment-card-4">{unreadCount} {t('mentions.new_plural')}</span>}
            </div>
            {unreadCount>0&&(
              <Button variant="secondary" icon={<Check />} onClick={()=>markAll()}>{t('mentions.mark_all_read')}</Button>
            )}
          </div>

          {isLoading?<Spinner/>:mentions.length===0
            ?<EmptyState icon={<Bell strokeWidth={1.5} aria-hidden />} title={onlyUnread?t('mentions.no_new_mentions'):t('mentions.no_mentions')} description={onlyUnread?t('mentions.no_unread_mentions_desc'):t('mentions.no_mentions_desc')}/>
            :<div className="ds-stack-sm">{mentions.map((m) => <MentionCard key={m.id} mention={m} onRead={(id)=>markRead(id)} onVerHilo={verHilo}/>)}</div>
          }
        </div>
      )}

      {/* TAB: Comentarios threaded */}
      {tab==='comments'&&(
        <div>
          <div className="ds-card mentions-page-e4">
            <div className="ment-box-10">
              {t('mentions.threaded_comments_info')}
            </div>
            <div className="ment-grid">
              <Select label={t('mentions.type_label')} placeholder={false} id={`${idCampo}-1`} value={demoType} onChange={e=>{ setDemoType(e.target.value); setDemoEntity('') }}>
                  <option value="task">{t('mentions.type_task')}</option>
                  <option value="ticket">{t('mentions.type_ticket')}</option>
                </Select>
              <Input label={t('mentions.entity_id_label')} id={`${idCampo}-2`} value={demoEntity} onChange={e=>setDemoEntity(e.target.value)} placeholder={t('mentions.entity_id_placeholder')} hint={t('mentions.busca_por_codigo_o_titulo')} />
            </div>
            {!hasValidEntityId && <Sugerencias tipo={demoType} texto={normalizedEntityId} onElegir={setDemoEntity} />}
          </div>

          {hasEntityInput && hasValidEntityId?(
            <div className="ds-card mentions-page-e11">
              <ThreadedCommentSection entityType={demoType} entityId={normalizedEntityId} title={`${etiquetaDeTipo(t, demoType)} ${normalizedEntityId}`}/>
            </div>
          ):hasEntityInput?null:(
            <div className="ds-card mentions-page-e7">
              <EmptyState compacto icon={<MessageSquare />} title={t('mentions.enter_entity_id')} />
            </div>
          )}

          <div className="ds-card ds-card--compacto mentions-page-e8">
            <div className="ment-box-12">{t('mentions.how_to_use_title')}</div>
            <div className="ment-box-13">
              {t('mentions.how_to_use_desc')}
            </div>
          </div>
        </div>
      )}
    </PageShell>
  )
}
