/**
 * Lectura de un artículo de la base de conocimiento en el portal (revisión 2026-11).
 *
 * Las dos listas del portal (Wiki → Base de conocimiento y Soporte → Base de
 * conocimiento) enseñaban el artículo y no se podía abrir. El detalle ya existía
 * (`GET /sd/kb/{id}`, que cuenta la visita) y el voto también
 * (`POST /sd/kb/{id}/helpful`).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, BookOpen, Tag, ThumbsUp, ThumbsDown } from 'lucide-react'
import { CLIENT_API, useIdiomaDelPortal, useLang } from './portalClientContext'
import { PortalButton, PortalCard, PortalPageHeader } from './PortalUI'
import MarkdownText from '../../components/ui/MarkdownText'
import './PortalKbArticulo.css'
import { Cargando } from '../../components/ui'

type Articulo = { id: string; number?: string; title: string; body?: string; summary?: string; tags?: string; view_count?: number; helpful_count?: number }

export default function PortalKbArticulo({ id, onVolver, migas }: { id: string; onVolver: () => void; migas: string }) {
  const t = useLang()
  const qc = useQueryClient()
  const [votado, setVotado] = useState<boolean | null>(null)
  const idioma = useIdiomaDelPortal()
  const { data, isLoading, isError } = useQuery<Articulo>({
    queryKey: ['portal-kb-articulo', id, idioma],
    queryFn: () => CLIENT_API.get(`/sd/kb/${id}`, { params: { lang: idioma } }).then(r => r.data as Articulo),
  })
  const votar = useMutation({
    mutationFn: (util: boolean) => CLIENT_API.post(`/sd/kb/${id}/helpful`, null, { params: { helpful: util } }),
    onSuccess: (_r, util) => { setVotado(util); qc.invalidateQueries({ queryKey: ['portal-kb'] }); qc.invalidateQueries({ queryKey: ['portal-wiki-kb'] }) },
  })
  const volver = <PortalButton variant="secondary" size="sm" icon={<ArrowLeft />} onClick={onVolver}>{t('portalkb.volver')}</PortalButton>
  if (isLoading) return <Cargando />
  if (isError || !data) return <div>{volver}<p className="u-text2">{t('portalkb.no_disponible')}</p></div>
  return (
    <div>
      <PortalPageHeader title={data.title} icon={BookOpen}
        breadcrumb={[{ label: migas, onClick: onVolver }, { label: data.title }]} actions={volver} />
      <PortalCard>
        {data.number && <div className="pokbar-numero-articulo">{data.number}</div>}
        <MarkdownText text={data.body || data.summary || ''} className="portal-kb-articulo-texto-markdown" />
        {data.tags && <div className="pokbar-etiquetas-articulo pokbar-etiquetas"><Tag size={12} aria-hidden="true" />{data.tags}</div>}
      </PortalCard>
      <div role="status" className="pokbar-fila-estado">
        {votado === null ? (
          <>
            {t('portalkb.util_pregunta')}
            <PortalButton size="sm" variant="secondary" onClick={() => votar.mutate(true)} loading={votar.isPending} icon={<ThumbsUp />}>{t('portalkb.si')}</PortalButton>
            <PortalButton size="sm" variant="secondary" onClick={() => votar.mutate(false)} loading={votar.isPending} icon={<ThumbsDown />}>{t('portalkb.no')}</PortalButton>
          </>
        ) : t(votado ? 'portalkb.gracias_si' : 'portalkb.gracias_no')}
      </div>
    </div>
  )
}
