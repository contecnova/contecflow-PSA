/**
 * Favoritos de documentos (PENDIENTE 40, 09-12-2026; docs/DOCUMENTOS.md §9.1).
 *
 * - `BotonFavorito`: en la ficha del documento, marca o quita el favorito (`PUT`/`DELETE /documents/{id}/favorito`).
 * - `FavoritosDeDocumentos`: pestaña «Favoritos» de /documents con mis favoritos que aún puedo leer; abrir uno lleva
 *   a su ficha y se puede quitar desde la lista. Es una preferencia personal: nadie más la ve.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Star, StarOff } from 'lucide-react'
import { AccionesDeFila, Button, IconButton, Tabla } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_DOCUMENTOS, documentosApi, type DocumentoFavorito } from '../../services/api/documentosGestor'

function useFavoritos() {
  return useQuery({ queryKey: CLAVES_DOCUMENTOS.favoritos, queryFn: documentosApi.favoritos })
}

function useCambiarFavorito() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, marcar }: { id: string; marcar: boolean }) => (marcar ? documentosApi.marcarFavorito(id) : documentosApi.quitarFavorito(id)),
    onSuccess: (_r, { marcar }) => {
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.favoritos })
      toast.success(marcar ? t('documentos.favorito_marcado') : t('documentos.favorito_quitado'))
    },
    onError: e => toast.error(extractErr(e)),
  })
}

export function BotonFavorito({ documentoId }: { documentoId: string }) {
  const { t } = useAppLang()
  const { data = [] } = useFavoritos()
  const cambiar = useCambiarFavorito()
  const es = data.some(f => f.id === documentoId)
  return (
    <Button variant="secondary" icon={es ? <StarOff /> : <Star />} loading={cambiar.isPending} aria-pressed={es}
      onClick={() => cambiar.mutate({ id: documentoId, marcar: !es })}>
      {es ? t('documentos.quitar_favorito') : t('documentos.marcar_favorito')}
    </Button>
  )
}

export default function FavoritosDeDocumentos({ onAbrir }: { onAbrir: (id: string) => void }) {
  const { t } = useAppLang()
  const { data = [], isLoading } = useFavoritos()
  const cambiar = useCambiarFavorito()
  return (
    <Tabla<DocumentoFavorito>
      etiqueta={t('documentos.favoritos')}
      filas={data}
      cargando={isLoading}
      ordenable
      vacio={{ icono: <Star />, titulo: t('documentos.sin_favoritos'), descripcion: t('documentos.sin_favoritos_ayuda') }}
      columnas={[
        { key: 'title', label: t('documentos.titulo'), cabeceraDeFila: true, render: (_v, f) => (
          <Button variant="ghost" size="sm" onClick={() => onAbrir(f.id)}>{f.title}</Button>) },
        { key: 'marcado_en', label: t('documentos.favorito_desde'), render: (_v, f) => fmtDateTime(f.marcado_en) },
        { key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false, render: (_v, f) => (
          <AccionesDeFila>
            <IconButton variante="caja" ariaLabel={t('documentos.quitar_favorito')} onClick={() => cambiar.mutate({ id: f.id, marcar: false })}>
              <StarOff /></IconButton>
          </AccionesDeFila>) },
      ]}
    />
  )
}
