/**
 * Versiones de un documento con sus estados (borrador → en aprobación → vigente → obsoleto) y la aprobación.
 *
 * - Con flujo del motor de aprobaciones (`approval_request` pendiente): se decide el paso actual con la API de
 *   siempre; el motor aplica la segregación de funciones (quien subió la versión es el solicitante).
 * - Sin flujo: «Enviar a aprobación» (editor) y «Aprobar»/«Rechazar» (administrador del documento), nunca
 *   quien subió la versión (SoD: el botón se desactiva y el servidor responde 403 `sod_no_puedes_aprobar_lo_tuyo`).
 * - «Retirar» deja la vigente obsoleta sin sustituta. Subir versión: editor y sin reserva de otro.
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Check, Eye, Send, Undo2, Upload, X } from 'lucide-react'
import { AccionesDeFila, Aviso, Button, Card, IconButton, Input, Tabla } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { documentosApi, type DocumentoGestor, type VersionGestor } from '../../services/api/documentosGestor'
import { fmtBytes, PastillaDeEstado, SelectorDeFichero } from './comun'

export default function PestanaVersiones({ doc, versiones, miId, puedeEditar, esAdmin, reservadoPorOtro, onVer, onCambio }: {
  doc: DocumentoGestor
  versiones: VersionGestor[]
  miId: string | null
  puedeEditar: boolean
  esAdmin: boolean
  reservadoPorOtro: boolean
  onVer: (versionId: string) => void
  onCambio: () => void
}) {
  const { t } = useAppLang()
  const toast = useToast()
  const [fichero, setFichero] = useState<File | null>(null)
  const [nota, setNota] = useState('')
  const flujo = doc.approval_request && doc.approval_request.status === 'pending' ? doc.approval_request : null

  const subir = useMutation({
    mutationFn: () => {
      const fd = new FormData()
      fd.append('file', fichero as File)
      if (nota.trim()) fd.append('change_note', nota.trim())
      return documentosApi.subirVersion(doc.id, fd)
    },
    onSuccess: () => { setFichero(null); setNota(''); onCambio(); toast.success(t('documentos.version_subida')) },
    onError: e => toast.error(extractErr(e)),
  })
  const accion = useMutation({
    mutationFn: ({ tipo, v, nota: n }: { tipo: 'enviar' | 'aprobar' | 'rechazar' | 'retirar' | 'paso_si' | 'paso_no'; v?: VersionGestor; nota?: string }) => {
      switch (tipo) {
        case 'enviar': return documentosApi.enviarVersion(doc.id, v!.id)
        case 'aprobar': return documentosApi.decidirVersion(doc.id, v!.id, 'approved', n)
        case 'rechazar': return documentosApi.decidirVersion(doc.id, v!.id, 'rejected', n)
        case 'retirar': return documentosApi.retirarVersion(doc.id, v!.id)
        case 'paso_si': return documentosApi.decidirPaso(doc.id, 'approved', n)
        default: return documentosApi.decidirPaso(doc.id, 'rejected', n)
      }
    },
    onSuccess: (_r, { tipo }) => { onCambio(); toast.success(t(`documentos.hecho_${tipo}`)) },
    onError: e => toast.error(extractErr(e)),
  })

  const esMia = (v: VersionGestor) => !!miId && v.uploader_id === miId
  const decidir = async (tipo: 'aprobar' | 'rechazar' | 'paso_si' | 'paso_no', v?: VersionGestor) => {
    const ok = await confirmar({ message: t(`documentos.confirmar_${tipo}`, { n: v?.version_num ?? '' }), danger: tipo === 'rechazar' || tipo === 'paso_no' })
    if (ok) accion.mutate({ tipo, v })
  }

  return (
    <div className="u-stack-12">
      {flujo && (
        <Aviso tono="info" titulo={t('documentos.flujo_pendiente', { flujo: flujo.workflow_name || '—' })}
          accion={esAdmin || flujo.current_approver_user_id === miId ? (
            <div className="u-row-6">
              <Button variant="secondary" icon={<X />} onClick={() => void decidir('paso_no')} disabled={accion.isPending}>{t('documentos.rechazar')}</Button>
              <Button icon={<Check />} onClick={() => void decidir('paso_si')} disabled={accion.isPending}>{t('documentos.aprobar_paso')}</Button>
            </div>
          ) : undefined}>
          {t('documentos.flujo_paso', { actual: flujo.current_step ?? 1, total: flujo.total_steps, quien: flujo.current_approver_name || flujo.current_step_name || '—' })}
          {' '}{t('documentos.sod_flujo')}
        </Aviso>
      )}
      <Tabla<VersionGestor>
        etiqueta={t('documentos.pestana_versiones')}
        filas={versiones}
        densidad="compacta"
        vacio={{ icono: <Upload />, titulo: t('documentos.sin_versiones') }}
        columnas={[
          { key: 'version_num', label: t('documentos.version'), cabeceraDeFila: true, render: (_v, v) => `v${v.version_num}` },
          { key: 'estado', label: t('documentos.estado'), render: (_v, v) => <PastillaDeEstado estado={v.estado} /> },
          { key: 'file_name', label: t('documentos.fichero'), render: (_v, v) => (
            <span className="doc-pila">
              <span>{v.file_name} <span className="doc-ayuda">{fmtBytes(v.file_size)}</span></span>
              {v.change_note && <span className="doc-ayuda">{v.change_note}</span>}
            </span>
          ) },
          { key: 'uploader_name', label: t('documentos.subida_por'), render: (_v, v) => (
            <span className="doc-pila"><span>{v.uploader_name}</span><span className="doc-ayuda">{fmtDateTime(v.created_at)}</span></span>
          ) },
          { key: 'huella', label: t('documentos.huella'), render: (_v, v) => (v.huella ? <span className="doc-huella" title={v.huella}>{v.huella.slice(0, 12)}</span> : '—') },
          { key: 'acciones', label: <span className="u-sr-only">{t('documentos.acciones')}</span>, sortable: false, render: (_v, v) => (
            <AccionesDeFila>
              <IconButton variante="caja" ariaLabel={t('documentos.ver_version', { n: v.version_num })} onClick={() => onVer(v.id)}><Eye /></IconButton>
              {v.estado === 'borrador' && puedeEditar && !flujo && (
                <IconButton variante="caja" tono="acento" ariaLabel={t('documentos.enviar_a_aprobacion', { n: v.version_num })}
                  disabled={accion.isPending} onClick={() => accion.mutate({ tipo: 'enviar', v })}><Send /></IconButton>
              )}
              {v.estado === 'en_aprobacion' && esAdmin && !flujo && (
                <>
                  <IconButton variante="caja" tono="acento" disabled={esMia(v) || accion.isPending}
                    ariaLabel={esMia(v) ? t('documentos.sod_no_puedes', { n: v.version_num }) : t('documentos.aprobar_version', { n: v.version_num })}
                    onClick={() => void decidir('aprobar', v)}><Check /></IconButton>
                  <IconButton variante="caja" tono="peligro" disabled={esMia(v) || accion.isPending}
                    ariaLabel={esMia(v) ? t('documentos.sod_no_puedes', { n: v.version_num }) : t('documentos.rechazar_version', { n: v.version_num })}
                    onClick={() => void decidir('rechazar', v)}><X /></IconButton>
                </>
              )}
              {v.estado === 'vigente' && esAdmin && (
                <IconButton variante="caja" tono="peligro" ariaLabel={t('documentos.retirar_version', { n: v.version_num })} disabled={accion.isPending}
                  onClick={async () => { if (await confirmar({ message: t('documentos.retirar_confirmar', { n: v.version_num }), danger: true })) accion.mutate({ tipo: 'retirar', v }) }}>
                  <Undo2 />
                </IconButton>
              )}
            </AccionesDeFila>
          ) },
        ]}
      />
      {versiones.some(v => v.estado === 'en_aprobacion' && esMia(v)) && !flujo && (
        <Aviso tono="info">{t('documentos.sod_explicacion')}</Aviso>
      )}
      {puedeEditar && (
        <Card tamano="compacto">
          <div className="u-stack-8">
            <h3 className="doc-subtitulo">{t('documentos.subir_version')}</h3>
            {reservadoPorOtro ? <Aviso tono="aviso">{t('documentos.reservado_no_subir')}</Aviso> : (
              <>
                <SelectorDeFichero fichero={fichero} onFichero={setFichero} etiqueta={t('documentos.elegir_fichero')} />
                <Input label={t('documentos.nota_del_cambio')} value={nota} maxLength={500} onChange={e => setNota(e.target.value)} />
                <p className="doc-ayuda">{t('documentos.subir_version_ayuda')}</p>
                <div>
                  <Button icon={<Upload />} onClick={() => subir.mutate()} disabled={!fichero} loading={subir.isPending}>{t('documentos.subir')}</Button>
                </div>
              </>
            )}
          </div>
        </Card>
      )}
    </div>
  )
}
