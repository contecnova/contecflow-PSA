/**
 * Importar desde Excel (PENDIENTE 98 y 99, docs/IMPORTAR_DESDE_EXCEL.md): asistente común para clientes y contactos,
 * personas, proyectos y tareas, activos de la CMDB, imputaciones y gastos (estos dos, de quien importa). Se abre
 * desde la lista de cada ficha («Importar») y desde Ajustes › Importar datos (`pages/ImportPage.tsx`).
 *
 * 1. Fichero: descargar la plantilla (cabeceras en el idioma de quien la pide) y elegir el Excel relleno.
 * 2. Revisión: vista previa sin guardar, fila a fila: nueva, repetida (ya existe: no se duplica) o con errores
 *    (columna y motivo traducidos). Con errores no se puede importar: se corrige el Excel y se vuelve a subir.
 * 3. Hecho: resumen de lo dado de alta. O entran todas las filas nuevas o ninguna.
 *
 * Nunca se ven identificadores: solo lo que trae el fichero (códigos, nombres, correos).
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Download, Upload } from 'lucide-react'
import { Aviso, Button, Modal, PieDeModal, SelectorDeFichero, StatusBadge, Tabla, type ColumnaTabla, type StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { downloadBlob, extractErr } from '../../utils/helpers'
import {
  importarApi, type ErrorDeFila, type EstadoDeFila, type FilaDeVistaPrevia, type ResultadoDeImportacion,
  type TipoDeImportacion, type VistaPreviaDeImportacion,
} from '../../services/api/importar'

type Traductor = ReturnType<typeof useAppT>

const TONO_DE_ESTADO: Record<EstadoDeFila, StatusBadgeKind> = { nueva: 'success', repetida: 'neutral', error: 'danger' }

/** Aviso propio del tipo (PENDIENTE 99): imputaciones y gastos se importan a nombre de quien importa. */
const AVISO_DEL_TIPO: Partial<Record<TipoDeImportacion, string>> = {
  imputaciones: 'importar.propias_imputaciones',
  gastos: 'importar.propios_gastos',
}

/** Cuántas columnas con dato se enseñan como resumen de la fila. */
const COLUMNAS_DE_RESUMEN = 3

/** «Fila 7: …» cuando el servidor dice qué fila falló al confirmar; si no, el mensaje traducido tal cual. */
export function mensajeDeConfirmacion(e: unknown, t: Traductor): string {
  const mensaje = extractErr(e)
  const fila = (e as { response?: { data?: { params?: { fila?: unknown } } } } | null)?.response?.data?.params?.fila
  return typeof fila === 'number' ? t('importar.error_en_fila', { fila, mensaje }) : mensaje
}

function textoDeError(err: ErrorDeFila, vista: VistaPreviaDeImportacion, t: Traductor): string {
  const columna = vista.columnas.find(c => c.clave === err.columna)?.titulo
  const motivo = t(`err_srv.${err.code}`, err.params)
  return columna ? `${columna}: ${motivo}` : motivo
}

function resumenDeFila(fila: FilaDeVistaPrevia, vista: VistaPreviaDeImportacion): string {
  return vista.columnas.map(c => fila.valores[c.clave]).filter(Boolean).slice(0, COLUMNAS_DE_RESUMEN).join(' · ')
}

function columnasDeRevision(vista: VistaPreviaDeImportacion, t: Traductor): ColumnaTabla<FilaDeVistaPrevia>[] {
  return [
    { key: 'fila', label: t('importar.col_fila'), alinear: 'derecha', ancho: '64px', sinSalto: true },
    {
      key: 'estado', label: t('importar.col_estado'), sinSalto: true,
      render: (_v, f) => <StatusBadge kind={TONO_DE_ESTADO[f.estado]}>{t(`importar.estado_${f.estado}`)}</StatusBadge>,
    },
    { key: 'datos', label: t('importar.col_datos'), render: (_v, f) => resumenDeFila(f, vista) },
    {
      key: 'detalle', label: t('importar.col_detalle'),
      render: (_v, f) => f.errores.length
        ? f.errores.map(e => textoDeError(e, vista, t)).join(' · ')
        : f.acciones.map(a => t(`importar.accion_${a}`)).join(' · ') || t('importar.ya_existe'),
    },
  ]
}

function PasoFichero({ tipo, fichero, onFichero }: {
  tipo: TipoDeImportacion; fichero: File | null; onFichero: (f: File | null) => void
}) {
  const t = useAppT()
  const plantilla = useMutation({
    mutationFn: () => importarApi.plantilla(tipo),
    onSuccess: blob => downloadBlob(blob, `${t(`importar.fichero_${tipo}`)}.xlsx`),
  })
  return (
    <div className="u-stack-12">
      <Aviso tono="info">{t('importar.todo_o_nada')}</Aviso>
      <Aviso tono="aviso">{t(tipo === 'personas' ? 'importar.rgpd_personas' : 'importar.no_se_guarda')}</Aviso>
      {AVISO_DEL_TIPO[tipo] && <Aviso tono="info">{t(AVISO_DEL_TIPO[tipo] as string)}</Aviso>}
      <div className="ds-row">
        <Button variant="secondary" icon={<Download />} loading={plantilla.isPending} onClick={() => plantilla.mutate()}>
          {t('importar.descargar_plantilla')}
        </Button>
        <SelectorDeFichero fichero={fichero} onFichero={onFichero} etiqueta={t('importar.elegir_fichero')} accept=".xlsx" />
      </div>
      {plantilla.isError && <Aviso tono="peligro">{extractErr(plantilla.error)}</Aviso>}
    </div>
  )
}

function PasoRevision({ vista }: { vista: VistaPreviaDeImportacion }) {
  const t = useAppT()
  const { nuevas, repetidas, con_errores } = vista.totales
  return (
    <div className="u-stack-12">
      <div className="ds-row">
        <StatusBadge kind="success">{t('importar.n_nuevas', { n: nuevas })}</StatusBadge>
        <StatusBadge kind="neutral">{t('importar.n_repetidas', { n: repetidas })}</StatusBadge>
        <StatusBadge kind="danger">{t('importar.n_con_errores', { n: con_errores })}</StatusBadge>
      </div>
      {con_errores > 0 && <Aviso tono="peligro">{t('importar.corrige_y_vuelve')}</Aviso>}
      {con_errores === 0 && nuevas === 0 && <Aviso tono="info">{t('importar.nada_nuevo')}</Aviso>}
      <Tabla etiqueta={t('importar.revision')} columnas={columnasDeRevision(vista, t)} filas={vista.filas}
        claveDeFila={f => f.fila} densidad="compacta" cabeceraFija />
    </div>
  )
}

function PasoHecho({ resultado }: { resultado: ResultadoDeImportacion }) {
  const t = useAppT()
  const partes = Object.entries(resultado.creados).map(([que, n]) => t(`importar.creados_${que}`, { n }))
  return (
    <div className="u-stack-12">
      <Aviso tono="exito" titulo={t('importar.hecho')}>{partes.join(' · ')}</Aviso>
      {resultado.totales.repetidas > 0 && (
        <Aviso tono="info">{t('importar.repetidas_sin_tocar', { n: resultado.totales.repetidas })}</Aviso>
      )}
    </div>
  )
}

export default function AsistenteDeImportacion({ tipo, onClose, onImportado }: {
  tipo: TipoDeImportacion
  onClose: () => void
  onImportado?: (resultado: ResultadoDeImportacion) => void
}) {
  const t = useAppT()
  const qc = useQueryClient()
  const [fichero, setFichero] = useState<File | null>(null)
  const [vista, setVista] = useState<VistaPreviaDeImportacion | null>(null)
  const [resultado, setResultado] = useState<ResultadoDeImportacion | null>(null)

  const revisar = useMutation({
    mutationFn: (f: File) => importarApi.vistaPrevia(tipo, f),
    onSuccess: setVista,
  })
  const importar = useMutation({
    mutationFn: (f: File) => importarApi.confirmar(tipo, f),
    onSuccess: r => {
      setResultado(r)
      void qc.invalidateQueries()
      onImportado?.(r)
    },
  })

  const elegir = (f: File | null) => { setFichero(f); setVista(null); revisar.reset(); importar.reset() }
  const sePuedeImportar = !!vista && vista.totales.con_errores === 0 && vista.totales.nuevas > 0

  return (
    <Modal open onClose={onClose} size="lg" cambiosSinGuardar={!!fichero && !resultado}
      title={t(`importar.titulo_${tipo}`)} subtitle={t('importar.subtitulo')}>
      <div className="u-stack-12">
        {resultado ? <PasoHecho resultado={resultado} />
          : vista ? <PasoRevision vista={vista} />
            : <PasoFichero tipo={tipo} fichero={fichero} onFichero={elegir} />}
        {revisar.isError && <Aviso tono="peligro">{extractErr(revisar.error)}</Aviso>}
        {importar.isError && <Aviso tono="peligro">{mensajeDeConfirmacion(importar.error, t)}</Aviso>}
        <PieDeModal>
          {resultado ? <Button onClick={onClose}>{t('importar.cerrar')}</Button> : (
            <>
              <Button variant="secondary" onClick={vista ? () => elegir(null) : onClose}>
                {vista ? t('importar.otro_fichero') : t('importar.cancelar')}
              </Button>
              {vista ? (
                <Button icon={<Upload />} loading={importar.isPending} disabled={!sePuedeImportar}
                  onClick={() => fichero && importar.mutate(fichero)}>
                  {t('importar.importar_n', { n: vista.totales.nuevas })}
                </Button>
              ) : (
                <Button loading={revisar.isPending} disabled={!fichero} onClick={() => fichero && revisar.mutate(fichero)}>
                  {t('importar.revisar')}
                </Button>
              )}
            </>
          )}
        </PieDeModal>
      </div>
    </Modal>
  )
}
