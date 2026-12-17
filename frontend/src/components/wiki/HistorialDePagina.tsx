/** Historial de una página de la wiki: cada versión se lee entera antes de restaurarla (PENDIENTE 88). */
import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Eye, History, RotateCcw } from 'lucide-react'
import { wikiApi } from '../../services/api'
import type { WikiBloque, WikiPagina, WikiVersion } from '../../services/api/tipos-alm'
import { Button, Cargando, EmptyState, Modal, PieDeModal, StatusBadge } from '../ui'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'

interface Props {
  pagina: WikiPagina
  puedeRestaurar: boolean
  restaurando: boolean
  onRestaurar: (version: number) => void
  onClose: () => void
  pintar: (bloques: WikiBloque[]) => ReactNode
}

export default function HistorialDePagina({ pagina, puedeRestaurar, restaurando, onRestaurar, onClose, pintar }: Props) {
  const t = useAppT()
  const [abierta, setAbierta] = useState<number | null>(null)
  const { data: versiones = [], isLoading } = useQuery({
    queryKey: ['wiki-versions', pagina.id], queryFn: () => wikiApi.versions(pagina.id).then(r => r.data),
  })
  const version = useQuery({
    queryKey: ['wiki-versions', pagina.id, abierta], queryFn: () => wikiApi.version(pagina.id, abierta!).then(r => r.data), enabled: abierta !== null,
  })
  const actual = versiones[0]?.version_num
  const restaurar = (n: number) => openConfirmGlobal({ message: t('wiki.confirmar_restaurar', { version: n }), onConfirm: () => onRestaurar(n), danger: true })
  const botonRestaurar = (n: number) => puedeRestaurar && n !== actual && (
    <Button size="sm" variant="secondary" icon={<RotateCcw />} loading={restaurando} onClick={() => restaurar(n)}>{t('wiki.restaurar')}</Button>
  )
  const fila = (v: WikiVersion) => (
    <div key={v.id} className="wk-version">
      <div className={`wk-version-badge${v.version_num === actual ? ' wk-version-badge--current' : ''}`}>v{v.version_num}</div>
      <div className="u-flex1">
        <div className="wk-version-title">{v.title}</div>
        <div className="u-text2-xs-mt2">{v.change_note || t('wiki.actualizacion')} · {fmtDateTime(v.created_at)}</div>
      </div>
      {v.version_num === actual && <StatusBadge kind="accent" caps={false}>{t('wiki.actual')}</StatusBadge>}
      <Button size="sm" variant="ghost" icon={<Eye />} onClick={() => setAbierta(v.version_num)}>{t('wiki.leer_version')}</Button>
      {botonRestaurar(v.version_num)}
    </div>
  )

  return (
    <Modal open onClose={onClose} title={abierta === null ? t('wiki.historial_de', { titulo: pagina.title }) : t('wiki.version_de', { version: abierta, titulo: pagina.title })}>
      <div className="wk-history">
        {abierta === null ? (
          <>
            <div className="wk-history-intro">{t('wiki.cada_vez_que_guardas_una_pagina_se')}</div>
            {isLoading ? <Cargando compacto /> : versiones.length === 0
              ? <EmptyState icon={<History />} title={t('wiki.sin_versiones_registradas')} description={t('wiki.sin_versiones_desc')} />
              : versiones.map(fila)}
          </>
        ) : version.isLoading ? <Cargando compacto /> : version.isError ? <p role="alert">{extractErr(version.error)}</p> : (
          <div className="wk-page-body">
            <h2 className="wk-page-title">{version.data?.title}</h2>
            {version.data?.content.length ? pintar(version.data.content) : <EmptyState compacto title={t('wiki.pagina_sin_contenido')} />}
          </div>
        )}
        <PieDeModal>
          {abierta !== null && <Button variant="secondary" icon={<ArrowLeft />} onClick={() => setAbierta(null)}>{t('wiki.volver_al_historial')}</Button>}
          {abierta !== null && botonRestaurar(abierta)}
          <Button variant="secondary" onClick={onClose}>{t('wiki.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
