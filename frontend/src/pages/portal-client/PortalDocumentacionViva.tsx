/**
 * Documentación viva (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.1): los documentos de los proyectos
 * del cliente y las actas de sus reuniones, con búsqueda semántica (citas con su página o párrafo), el detalle con
 * sus versiones, la descarga por URL firmada y los comentarios de cliente y equipo.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, BookOpenText, Download, FileSearch, FileText, MessageSquare, Send } from 'lucide-react'
import { AccionesDeFila, Aviso, Buscador, Button, EnlaceBoton, Spinner, StatusBadge, Tabla, Textarea } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtDateTime } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalCard, PortalEmpty, PortalPageHeader, PortalSection } from './PortalUI'
import { CLAVES_PSA, portalServicioAlertasApi } from './portalServicioAlertasApi'
import type { CitaDeDocumentacion, DocumentoVivo } from './portalServicioAlertasApi'

/** Categorías que ya traduce el portal (`doc_cat_*`); las actas y el resto, con las suyas. */
const CATEGORIAS_DEL_PORTAL = new Set(['contract', 'deliverable', 'meeting_notes', 'report', 'other'])
const MIN_BUSQUEDA = 2

function useCategoria() {
  const t = useLang()
  return (c: string) => (c === 'acta' ? t('ps.doc.categoria_acta')
    : CATEGORIAS_DEL_PORTAL.has(c) ? t(`doc_cat_${c}`) : t('ps.doc.categoria_general'))
}

function Detalle({ clave, onVolver }: { clave: string; onVolver: () => void }) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const categoria = useCategoria()
  const [texto, setTexto] = useState('')
  const { data: d, isLoading, isError } = useQuery({ queryKey: CLAVES_PSA.documento(clave), queryFn: () => portalServicioAlertasApi.documento(clave) })
  const comentar = useMutation({
    mutationFn: () => portalServicioAlertasApi.comentar(clave, texto.trim()),
    onSuccess: r => {
      qc.setQueryData(CLAVES_PSA.documento(clave), r)
      qc.invalidateQueries({ queryKey: CLAVES_PSA.documentacion, exact: true })
      setTexto('')
      toast.success(t('ps.doc.comentario_ok'))
    },
    onError: e => toast.error(error(e, t('ps.doc.error'))),
  })
  return (
    <div className="u-stack-16">
      <div><Button variant="ghost" icon={<ArrowLeft />} onClick={onVolver}>{t('ps.doc.volver')}</Button></div>
      {isLoading ? <Spinner /> : isError || !d ? <Aviso tono="peligro">{t('ps.doc.error')}</Aviso> : (
        <>
          <PortalCard>
            <div className="u-stack-10">
              <div className="u-row-between">
                <strong>{d.titulo}</strong>
                <StatusBadge kind="neutral" caps={false}>{categoria(d.categoria)}</StatusBadge>
              </div>
              {d.descripcion && <p className="u-text2-sm">{d.descripcion}</p>}
              {d.url
                ? <AccionesDeFila><EnlaceBoton href={d.url} externo size="sm" icon={<Download />}>{t('ps.doc.descargar')}</EnlaceBoton></AccionesDeFila>
                : <span className="u-text3-xs">{t('ps.doc.sin_fichero')}</span>}
            </div>
          </PortalCard>
          <PortalSection title={t('ps.doc.versiones')}>
            <Tabla etiqueta={t('ps.doc.versiones')} filas={d.versiones} claveDeFila={v => String(v.numero)}
              vacio={{ icono: <FileText />, titulo: t('ps.doc.sin_versiones') }}
              columnas={[
                { key: 'numero', label: t('ps.doc.version'), cabeceraDeFila: true, render: (_v, v) => t('ps.doc.version_n', { n: v.numero }) },
                { key: 'fecha', label: t('ps.doc.fecha'), render: (_v, v) => fmtDateTime(v.fecha) },
                { key: 'fichero', label: t('ps.doc.fichero'), render: (_v, v) => v.fichero || '—' },
                { key: 'nota', label: t('ps.doc.nota'), render: (_v, v) => v.nota || '—' },
              ]} />
          </PortalSection>
          <PortalSection title={t('ps.doc.comentarios')} hint={t('ps.doc.comentarios_ayuda')}>
            <div className="u-stack-12">
              {d.comentarios.length === 0
                ? <PortalEmpty icon={MessageSquare} title={t('ps.doc.sin_comentarios')} description={t('ps.doc.sin_comentarios_ayuda')} />
                : d.comentarios.map(c => (
                  <PortalCard key={c.clave} tamano="compacto">
                    <div className="u-stack-6">
                      <div className="u-row-between u-text3-xs">
                        <span className="u-wrap-8">
                          <strong>{c.mio ? t('ps.doc.tu') : c.autor || t(c.del_equipo ? 'ps.doc.el_equipo' : 'ps.doc.tu_empresa')}</strong>
                          {c.del_equipo && <StatusBadge kind="accent" caps={false}>{t('ps.doc.del_equipo')}</StatusBadge>}
                        </span>
                        <span>{fmtDateTime(c.fecha)}</span>
                      </div>
                      <p className="u-text2-sm">{c.texto}</p>
                    </div>
                  </PortalCard>
                ))}
              <div className="ui-rejilla-campos">
                <Textarea className="ui-rejilla-campos__ancho" label={t('ps.doc.tu_comentario')} maxLength={4000} rows={3}
                  value={texto} onChange={e => setTexto(e.target.value)} />
                <div className="ui-rejilla-campos__accion">
                  <Button icon={<Send />} disabled={!texto.trim()} loading={comentar.isPending} onClick={() => comentar.mutate()}>{t('ps.doc.comentar')}</Button>
                </div>
              </div>
            </div>
          </PortalSection>
        </>
      )}
    </div>
  )
}

function Donde({ c }: { c: CitaDeDocumentacion }) {
  const t = useLang()
  const partes = [
    c.hoja ? t('ps.doc.cita_hoja', { hoja: c.hoja }) : null,
    c.pagina ? t('ps.doc.cita_pagina', { pagina: c.pagina }) : null,
    c.parrafo ? t('ps.doc.cita_parrafo', { parrafo: c.parrafo }) : null,
  ].filter(Boolean)
  return partes.length ? <span className="u-text3-xs">{partes.join(' · ')}</span> : null
}

function Resultados({ q, docs, onAbrir }: { q: string; docs: DocumentoVivo[]; onAbrir: (clave: string) => void }) {
  const t = useLang()
  const { data, isLoading, isError } = useQuery({ queryKey: CLAVES_PSA.buscar(q), queryFn: () => portalServicioAlertasApi.buscar(q) })
  if (isLoading) return <Spinner />
  if (isError || !data) return <Aviso tono="peligro">{t('ps.doc.error')}</Aviso>
  if (data.resultados.length === 0) return <PortalEmpty icon={FileSearch} title={t('ps.doc.sin_resultados')} description={t('ps.doc.sin_resultados_ayuda')} />
  const abribles = new Set(docs.map(d => d.clave))
  return (
    <PortalSection title={t('ps.doc.resultados', { n: data.resultados.length })}>
      <div className="u-stack-10">
        {data.resultados.map(c => (
          <PortalCard key={`${c.n}-${c.fuente}-${c.fuente_id ?? ''}`} tamano="compacto">
            <div className="u-stack-6">
              <div className="u-row-between">
                <strong>[{c.n}] {c.titulo || t('ps.doc.sin_titulo')}</strong>
                <StatusBadge kind="neutral" caps={false}>{t(`ps.doc.fuente_${c.fuente}`)}</StatusBadge>
              </div>
              <Donde c={c} />
              <p className="u-text2-sm">{c.extracto_retenido ? t('ps.doc.extracto_retenido') : c.extracto}</p>
              {c.fuente_id && abribles.has(c.fuente_id) && (
                <AccionesDeFila><Button variant="secondary" size="sm" onClick={() => onAbrir(c.fuente_id as string)}>{t('ps.doc.abrir')}</Button></AccionesDeFila>
              )}
            </div>
          </PortalCard>
        ))}
      </div>
    </PortalSection>
  )
}

export function PortalDocumentacionViva() {
  const t = useLang()
  const categoria = useCategoria()
  const [abierto, setAbierto] = useState<string | null>(null)
  const [busca, setBusca] = useState('')
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PSA.documentacion, queryFn: portalServicioAlertasApi.documentacion })
  if (abierto) return <Detalle clave={abierto} onVolver={() => setAbierto(null)} />
  const q = busca.trim()
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('ps.doc.titulo')} subtitle={t('ps.doc.subtitulo')} icon={BookOpenText} />
      <Buscador value={busca} onChange={setBusca} retardo={400} placeholder={t('ps.doc.buscar')} aria-label={t('ps.doc.buscar')} />
      {q.length >= MIN_BUSQUEDA && <Resultados q={q} docs={data} onAbrir={setAbierto} />}
      <Tabla<DocumentoVivo> etiqueta={t('ps.doc.titulo')} filas={data} cargando={isLoading} claveDeFila={d => d.clave}
        vacio={{ icono: <FileText />, titulo: t('ps.doc.sin_documentos'), descripcion: t('ps.doc.sin_documentos_ayuda') }}
        columnas={[
          { key: 'titulo', label: t('ps.doc.documento'), cabeceraDeFila: true, render: (_v, d) => (
            <span className="u-stack-6"><span>{d.titulo}</span>{d.descripcion && <span className="u-text3-xs">{d.descripcion}</span>}</span>) },
          { key: 'categoria', label: t('ps.doc.categoria'), render: (_v, d) => categoria(d.categoria) },
          { key: 'fecha', label: t('ps.doc.actualizado'), render: (_v, d) => fmtDate(d.fecha) },
          { key: 'versiones', label: t('ps.doc.versiones'), alinear: 'derecha' },
          { key: 'comentarios', label: t('ps.doc.comentarios'), alinear: 'derecha' },
          { key: 'acciones', label: <span className="u-sr-only">{t('ps.doc.acciones')}</span>, alinear: 'derecha', render: (_v, d) => (
            <AccionesDeFila><Button variant="secondary" onClick={() => setAbierto(d.clave)}>{t('ps.doc.abrir')}</Button></AccionesDeFila>) },
        ]} />
    </div>
  )
}
