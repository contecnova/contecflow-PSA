/**
 * Papelera del gestor documental (F3; carpetas y destino al restaurar, F4): la mía (lo que administro) y,
 * con `documentos.administrar`, la de la empresa; de documentos o de carpetas.
 *
 * - Documentos: restaurar devuelve lo del mismo lote a su carpeta. Si su carpeta sigue en la papelera, el
 *   servidor responde 409 `documento_carpeta_en_papelera` y se pregunta: restaurar también la carpeta o
 *   dejarlo en la raíz (se reintenta con `destino`). Purgar borra del todo (no lo que está bajo bloqueo
 *   legal: 409 `documento_bajo_bloqueo_legal`). La purga diaria borra lo que lleva más de
 *   `DOCUMENTOS_PAPELERA_DIAS` (docs/DOCUMENTOS.md §6).
 * - Carpetas: restaurar una devuelve con ella lo que se tiró en su lote. Si su padre también está en la
 *   papelera, primero ese (409 `carpeta_padre_en_papelera`).
 */
import { useMemo, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Folder, FolderOpen, RotateCcw, Trash2 } from 'lucide-react'
import { AccionesDeFila, Aviso, BarraDeFiltros, Button, IconButton, Modal, PieDeModal, Segmentado, StatusBadge, Tabla } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import {
  CLAVES_DOCUMENTOS, codigoDelError, documentosApi,
  type CarpetaEnPapelera, type DestinoAlRestaurar, type EnPapelera,
} from '../../services/api/documentosGestor'
import { rutasLegibles, useCarpetas } from './comun'

type QueSeVe = 'documentos' | 'carpetas'

export default function PapeleraDeDocumentos() {
  const { t } = useAppLang()
  const { puede } = useAuth()
  const administra = puede('documentos.administrar')
  const [vista, setVista] = useState<'mia' | 'empresa'>('mia')
  const [que, setQue] = useState<QueSeVe>('documentos')
  const deLaEmpresa = administra && vista === 'empresa'

  const selector = (
    <>
      <Segmentado aria-label={t('documentos.papelera_que_se_ve')} valor={que} onChange={v => setQue(v as QueSeVe)}
        opciones={[
          { valor: 'documentos', etiqueta: t('documentos.documentos'), icon: <FileText /> },
          { valor: 'carpetas', etiqueta: t('documentos.carpetas'), icon: <Folder /> },
        ]} />
      {administra && (
        <Segmentado aria-label={t('documentos.que_papelera')} valor={vista} onChange={v => setVista(v as 'mia' | 'empresa')}
          opciones={[{ valor: 'mia', etiqueta: t('documentos.papelera_mia') }, { valor: 'empresa', etiqueta: t('documentos.papelera_empresa') }]} />
      )}
    </>
  )

  return (
    <div className="u-stack-12">
      {que === 'documentos'
        ? <DocumentosEnPapelera deLaEmpresa={deLaEmpresa} administra={administra} selector={selector} />
        : <CarpetasEnPapelera deLaEmpresa={deLaEmpresa} selector={selector} />}
    </div>
  )
}

function DocumentosEnPapelera({ deLaEmpresa, administra, selector }: { deLaEmpresa: boolean; administra: boolean; selector: ReactNode }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data = [], isLoading, isError, error } = useQuery({
    queryKey: CLAVES_DOCUMENTOS.papelera(deLaEmpresa),
    queryFn: () => (deLaEmpresa ? documentosApi.papeleraDeLaEmpresa() : documentosApi.papelera()),
  })
  const { data: carpetas = [] } = useCarpetas()
  const rutas = useMemo(() => rutasLegibles(carpetas), [carpetas])
  // Documento cuya carpeta está en la papelera: se pregunta a dónde vuelve.
  const [preguntando, setPreguntando] = useState<{ doc: EnPapelera; carpeta: string } | null>(null)
  const refrescar = () => void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.todo })
  const restaurar = useMutation({
    mutationFn: ({ d, destino }: { d: EnPapelera; destino?: DestinoAlRestaurar }) => documentosApi.restaurar(d.id, destino),
    onSuccess: () => { refrescar(); setPreguntando(null); toast.success(t('documentos.restaurado')) },
    onError: (e, { d, destino }) => {
      const { codigo, params } = codigoDelError(e)
      if (!destino && codigo === 'documento_carpeta_en_papelera') {
        setPreguntando({ doc: d, carpeta: typeof params.carpeta === 'string' ? params.carpeta : '—' })
        return
      }
      toast.error(extractErr(e))
    },
  })
  const purgar = useMutation({
    mutationFn: (d: EnPapelera) => documentosApi.purgar(d.id),
    onSuccess: () => { refrescar(); toast.success(t('documentos.purgado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const vaciar = useMutation({
    mutationFn: () => documentosApi.vaciar(),
    onSuccess: r => {
      refrescar()
      const retenidos = Array.isArray(r?.retenidos_por_bloqueo) ? r.retenidos_por_bloqueo.length : 0
      toast.success(t('documentos.vaciada', { n: r?.purgados ?? 0, retenidos }))
    },
    onError: e => toast.error(extractErr(e)),
  })

  return (
    <>
      <BarraDeFiltros aria-label={t('documentos.papelera')} acciones={deLaEmpresa && data.length > 0 ? (
        <Button variant="danger" icon={<Trash2 />} loading={vaciar.isPending}
          onClick={async () => { if (await confirmar({ message: t('documentos.vaciar_confirmar', { n: data.length }), danger: true })) vaciar.mutate() }}>
          {t('documentos.vaciar_papelera')}
        </Button>
      ) : undefined}>
        {selector}
      </BarraDeFiltros>
      <p className="doc-ayuda">{t('documentos.papelera_ayuda')}</p>
      {isError ? <Aviso tono="peligro">{extractErr(error)}</Aviso> : (
        <Tabla<EnPapelera>
          etiqueta={t('documentos.papelera')}
          filas={data}
          cargando={isLoading}
          ordenable
          ordenInicial={{ col: 'eliminado_en', dir: 'desc' }}
          vacio={{ icono: <Trash2 />, titulo: t('documentos.papelera_vacia'), descripcion: t('documentos.papelera_vacia_desc') }}
          columnas={[
            { key: 'title', label: t('documentos.documento'), cabeceraDeFila: true },
            { key: 'carpeta_id', label: t('documentos.carpeta'), render: (_v, d) => (d.carpeta_id ? rutas.get(d.carpeta_id) ?? t('documentos.carpeta_en_papelera') : '—'),
              valorOrden: d => (d.carpeta_id ? rutas.get(d.carpeta_id) ?? '' : '') },
            { key: 'eliminado_en', label: t('documentos.eliminado_el'), render: (_v, d) => fmtDateTime(d.eliminado_en) },
            { key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false, render: (_v, d) => (
              <AccionesDeFila>
                <IconButton variante="caja" tono="acento" ariaLabel={t('documentos.restaurar_x', { titulo: d.title })} disabled={restaurar.isPending}
                  onClick={() => restaurar.mutate({ d })}><RotateCcw /></IconButton>
                {administra && (
                  <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.purgar_x', { titulo: d.title })} disabled={purgar.isPending}
                    onClick={async () => { if (await confirmar({ message: t('documentos.purgar_confirmar', { titulo: d.title }), danger: true })) purgar.mutate(d) }}>
                    <Trash2 />
                  </IconButton>
                )}
              </AccionesDeFila>
            ) },
          ]}
        />
      )}
      {preguntando && (
        <Modal open onClose={() => setPreguntando(null)} size="sm" avisarSinGuardar={false}
          title={t('documentos.restaurar_destino_titulo', { titulo: preguntando.doc.title })}>
          <div className="u-stack-12">
            <p>{t('documentos.restaurar_destino_texto', { carpeta: preguntando.carpeta })}</p>
            <p className="doc-ayuda">{t('documentos.restaurar_destino_ayuda')}</p>
            <PieDeModal>
              <Button variant="secondary" onClick={() => setPreguntando(null)}>{t('documentos.cancelar')}</Button>
              <Button variant="secondary" disabled={restaurar.isPending}
                onClick={() => restaurar.mutate({ d: preguntando.doc, destino: 'raiz' })}>{t('documentos.restaurar_en_raiz')}</Button>
              <Button icon={<FolderOpen />} loading={restaurar.isPending && restaurar.variables?.destino === 'carpeta'} disabled={restaurar.isPending}
                onClick={() => restaurar.mutate({ d: preguntando.doc, destino: 'carpeta' })}>{t('documentos.restaurar_con_carpeta')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
    </>
  )
}

function CarpetasEnPapelera({ deLaEmpresa, selector }: { deLaEmpresa: boolean; selector: ReactNode }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { data = [], isLoading, isError, error } = useQuery({
    queryKey: CLAVES_DOCUMENTOS.papeleraDeCarpetas(deLaEmpresa),
    queryFn: () => documentosApi.papeleraDeCarpetas(deLaEmpresa),
  })
  const restaurar = useMutation({
    mutationFn: (c: CarpetaEnPapelera) => documentosApi.restaurarCarpeta(c.id),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.todo }); toast.success(t('documentos.carpeta_restaurada')) },
    onError: e => toast.error(extractErr(e)),
  })

  return (
    <>
      <BarraDeFiltros aria-label={t('documentos.papelera')}>{selector}</BarraDeFiltros>
      <p className="doc-ayuda">{t('documentos.papelera_carpetas_ayuda')}</p>
      {isError ? <Aviso tono="peligro">{extractErr(error)}</Aviso> : (
        <Tabla<CarpetaEnPapelera>
          etiqueta={t('documentos.papelera_de_carpetas')}
          filas={data}
          cargando={isLoading}
          ordenable
          ordenInicial={{ col: 'eliminado_en', dir: 'desc' }}
          vacio={{ icono: <Folder />, titulo: t('documentos.papelera_carpetas_vacia'), descripcion: t('documentos.papelera_carpetas_vacia_desc') }}
          columnas={[
            { key: 'nombre', label: t('documentos.carpeta'), cabeceraDeFila: true, render: (_v, c) => (
              <span className="u-wrap-6">
                <span>{c.nombre}</span>
                {c.padre_en_papelera && <StatusBadge kind="neutral" caps={false}>{t('documentos.dentro_de_otra_en_papelera')}</StatusBadge>}
              </span>
            ) },
            { key: 'contenido', label: t('documentos.contenido'), sortable: false,
              render: (_v, c) => t('documentos.carpetas_y_documentos', { carpetas: c.carpetas, documentos: c.documentos }) },
            { key: 'eliminado_en', label: t('documentos.eliminado_el'), render: (_v, c) => fmtDateTime(c.eliminado_en) },
            { key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false, render: (_v, c) => (
              <AccionesDeFila>
                <IconButton variante="caja" tono="acento" disabled={restaurar.isPending || c.padre_en_papelera}
                  ariaLabel={t('documentos.restaurar_x', { titulo: c.nombre })}
                  title={c.padre_en_papelera ? t('documentos.restaura_antes_el_padre') : undefined}
                  onClick={() => restaurar.mutate(c)}><RotateCcw /></IconButton>
              </AccionesDeFila>
            ) },
          ]}
        />
      )}
    </>
  )
}
