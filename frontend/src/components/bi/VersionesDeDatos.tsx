/**
 * Versiones guardadas de lo que sincronizó un conector: crear con su nota, abrir los datos de cada una y comparar las
 * dos últimas viendo qué filas cambian (PENDIENTE 88: antes solo salía el número de versiones).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { GitCompare, History, Save } from 'lucide-react'
import { Aviso, Button, Cargando, EmptyState, Modal, Tabla, TablaSimple } from '../ui'
import { useConfirm } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { biPlatformApi } from '../../services/api'
import type { InstantaneaDeDatasetBi } from '../../services/api/tipos-bi'
import { STALE_PREVIEW_MS } from '../../constants/timings'
import { extractErr, fmtDateTime, fmtNumber } from '../../utils/helpers'

const FILAS_A_LA_VISTA = 100
type Fila = Record<string, unknown>

/** Filas tal como llegaron del conector: las columnas son las de la aplicación de origen. */
function FilasDeDatos({ filas, total }: { filas: Fila[]; total: number }) {
  const t = useAppT()
  if (!filas.length) return <EmptyState compacto title={t('dataplatform.sin_filas')} />
  const vistas = filas.slice(0, FILAS_A_LA_VISTA)
  const columnas = [...new Set(vistas.flatMap(f => Object.keys(f)))]
  const celda = (v: unknown) => {
    if (v == null) return '—'
    return typeof v === 'object' ? JSON.stringify(v) : String(v)
  }
  return (
    <div className="u-stack-8">
      <span className="u-text3-xs">{t('dataplatform.filas_a_la_vista', { n: vistas.length, total })}</span>
      <div className="u-scroll-x">
        <TablaSimple claseTabla="u-table-sm">
          <thead><tr>{columnas.map(c => <th key={c} scope="col">{c}</th>)}</tr></thead>
          <tbody>{vistas.map((f, i) => <tr key={i}>{columnas.map(c => <td key={c}>{celda(f[c])}</td>)}</tr>)}</tbody>
        </TablaSimple>
      </div>
    </div>
  )
}

function DatosDeVersion({ conjunto, version: v, onClose }: { conjunto: string; version: InstantaneaDeDatasetBi; onClose: () => void }) {
  const t = useAppT()
  const { data, isLoading, error } = useQuery({
    queryKey: ['data-platform-snapshot', conjunto, v.version_id], queryFn: () => biPlatformApi.getSnapshot(conjunto, v.version_id).then(r => r.data),
  })
  return (
    <Modal open size="lg" title={t('dataplatform.version_del', { fecha: fmtDateTime(v.created_at) })} subtitle={v.description} onClose={onClose}>
      {isLoading && <Cargando compacto />}
      {error && <Aviso tono="peligro">{extractErr(error)}</Aviso>}
      {data && <FilasDeDatos filas={data.records} total={data.record_count} />}
    </Modal>
  )
}

export default function VersionesDeDatos({ conjunto }: { conjunto: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { pedirTexto } = useConfirm()
  const [abierta, setAbierta] = useState<InstantaneaDeDatasetBi | null>(null)
  const clave = ['data-platform-snapshots', conjunto]
  // Más reciente primero.
  const { data: versiones = [], isLoading } = useQuery({
    queryKey: clave, queryFn: () => biPlatformApi.listSnapshots(conjunto).then(r => r.data?.versions ?? []), enabled: !!conjunto, staleTime: STALE_PREVIEW_MS,
  })
  const crear = useMutation({
    mutationFn: (nota: string) => biPlatformApi.createSnapshot(conjunto, nota),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: clave }); toast.success(t('dataplatform.version_creada')) },
    onError: e => toast.error(extractErr(e, t('dataplatform.error_crear_version'))),
  })
  const comparar = useMutation({
    mutationFn: () => biPlatformApi.diffSnapshots(conjunto, versiones[1].version_id, versiones[0].version_id).then(r => r.data),
    onError: e => toast.error(extractErr(e, t('dataplatform.error_comparar_versiones'))),
  })
  const pedirVersion = async () => {
    const nota = await pedirTexto({ title: t('dataplatform.crear_version'), message: '', label: t('dataplatform.nota') })
    if (nota != null) crear.mutate(nota.trim().slice(0, 500))
  }
  const d = comparar.data

  return (
    <div className="u-stack-10">
      <div className="u-wrap-8">
        <Button size="sm" icon={<Save />} loading={crear.isPending} onClick={() => void pedirVersion()} disabled={!conjunto}>{t('dataplatform.crear_version')}</Button>
        <Button size="sm" variant="secondary" icon={<GitCompare />} loading={comparar.isPending} onClick={() => comparar.mutate()} disabled={versiones.length < 2}
          title={versiones.length < 2 ? t('dataplatform.hacen_falta_dos') : undefined}>{t('dataplatform.diff_ultimos_2')}</Button>
      </div>
      {conjunto && (
        <Tabla<InstantaneaDeDatasetBi> etiqueta={t('dataplatform.versiones')} filas={versiones} cargando={isLoading} claveDeFila={v => v.version_id} onFila={setAbierta}
          vacio={{ icono: <History />, titulo: t('dataplatform.sin_versiones') }}
          columnas={[
            { key: 'created_at', label: t('dataplatform.fecha'), cabeceraDeFila: true, render: (_v, v) => fmtDateTime(v.created_at) },
            { key: 'description', label: t('dataplatform.nota'), render: (_v, v) => v.description || '—' },
            { key: 'record_count', label: t('dataplatform.filas'), alinear: 'derecha', render: (_v, v) => fmtNumber(v.record_count, 0) },
          ]} />
      )}
      {abierta && <DatosDeVersion conjunto={conjunto} version={abierta} onClose={() => setAbierta(null)} />}
      {d && (
        <Modal open size="lg" title={t('dataplatform.diff_ultimos_2')} onClose={() => comparar.reset()}
          subtitle={t('dataplatform.cambios_de_filas', { anadidas: d.added_count, quitadas: d.removed_count })}>
          <div className="u-stack-16">
            <section className="u-stack-8"><h3 className="u-text1-sm-600">{t('dataplatform.filas_anadidas')}</h3><FilasDeDatos filas={d.added} total={d.added_count} /></section>
            <section className="u-stack-8"><h3 className="u-text1-sm-600">{t('dataplatform.filas_quitadas')}</h3><FilasDeDatos filas={d.removed} total={d.removed_count} /></section>
          </div>
        </Modal>
      )}
    </div>
  )
}
