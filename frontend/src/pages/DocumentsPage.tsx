/**
 * Documentos (`/documents`, capacidad `documentos.ver`): el gestor documental (F3, 30-11-2026;
 * manual de uso README §18.5, manual técnico docs/DOCUMENTOS.md §25).
 *
 * Pestañas: Explorador (árbol de carpetas, lista con filtros, búsqueda en el título y en el contenido,
 * acciones de carpeta y masivas, ficha del documento), Papelera (mía y de la empresa) y Preguntar a los
 * documentos (con cita; capacidad `conocimiento.preguntar`). PENDIENTE 40 (09-12-2026): Favoritos (los míos). Las citas (`?doc=…&pagina=…&parrafo=…`,
 * las que arma el índice de F2) abren el documento en la página citada. F5: `?segundo=N` (cita de un vídeo o
 * un audio transcrito) abre el reproductor en ese segundo.
 */
import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Files, FolderTree, MessageSquareText, Star, Trash2, Upload } from 'lucide-react'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import { Button, Tabs } from '../components/ui'
import { useAppLang } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import ExploradorDeDocumentos, { type DocumentoAbierto } from '../components/documentos/ExploradorDeDocumentos'
import PapeleraDeDocumentos from '../components/documentos/PapeleraDeDocumentos'
import FavoritosDeDocumentos from '../components/documentos/FavoritosDeDocumentos'
import PreguntarALosDocumentos from '../components/documentos/PreguntarALosDocumentos'

const VISTAS = ['explorador', 'favoritos', 'papelera', 'preguntar'] as const
type Vista = typeof VISTAS[number]

const entero = (v: string | null) => (v && /^\d+$/.test(v) ? Number(v) : null)

export default function DocumentsPage() {
  const { t } = useAppLang()
  const { puede } = useAuth()
  const [params, setParams] = useSearchParams()
  const [subiendo, setSubiendo] = useState(false)
  const puedePreguntar = puede('conocimiento.preguntar')
  const pedida = params.get('vista') as Vista | null
  const vista: Vista = pedida && VISTAS.includes(pedida) && (pedida !== 'preguntar' || puedePreguntar) ? pedida : 'explorador'

  const docId = params.get('doc')
  const abierto = useMemo<DocumentoAbierto | null>(() => (docId
    ? { id: docId, cita: { pagina: entero(params.get('pagina')), parrafo: entero(params.get('parrafo')), segundo: entero(params.get('segundo')) } }
    : null), [docId, params])

  const cambiar = (cambios: Record<string, string | number | null | undefined>) => {
    const n = new URLSearchParams(params)
    for (const [k, v] of Object.entries(cambios)) {
      if (v === null || v === undefined || v === '') n.delete(k)
      else n.set(k, String(v))
    }
    setParams(n, { replace: true })
  }
  const abrir = (d: DocumentoAbierto | null) => cambiar({
    vista: d ? null : params.get('vista'), doc: d?.id ?? null, pagina: d?.cita?.pagina ?? null, parrafo: d?.cita?.parrafo ?? null,
    segundo: d?.cita?.segundo ?? null,
  })

  const pestanas = [
    { id: 'explorador', label: t('documentos.pestana_explorador'), icon: <FolderTree /> },
    { id: 'favoritos', label: t('documentos.pestana_favoritos'), icon: <Star /> },
    { id: 'papelera', label: t('documentos.papelera'), icon: <Trash2 /> },
    ...(puedePreguntar ? [{ id: 'preguntar', label: t('documentos.pestana_preguntar'), icon: <MessageSquareText /> }] : []),
  ]

  return (
    <PageShell maxWidth="full">
      <PageHeader
        icon={<Files />}
        title={t('nav.documents')}
        subtitle={t('documentos.subtitulo')}
        actions={vista === 'explorador' ? <Button icon={<Upload />} onClick={() => setSubiendo(true)}>{t('documentos.subir')}</Button> : undefined}
      />
      <div className="ds-page">
        <Tabs items={pestanas} active={vista} onChange={id => cambiar({ vista: id === 'explorador' ? null : id })} ariaLabel={t('nav.documents')} />
        {vista === 'explorador' && (
          <ExploradorDeDocumentos abierto={abierto} onAbrir={abrir} subiendo={subiendo} onSubiendo={setSubiendo} />
        )}
        {vista === 'favoritos' && <FavoritosDeDocumentos onAbrir={id => abrir({ id, cita: {} })} />}
        {vista === 'papelera' && <PapeleraDeDocumentos />}
        {vista === 'preguntar' && (
          <PreguntarALosDocumentos onAbrirCita={(id, cita) => cambiar({
            vista: null, doc: id, pagina: cita.pagina ?? null, parrafo: cita.parrafo ?? null, segundo: cita.segundo ?? null,
          })} />
        )}
      </div>
    </PageShell>
  )
}
