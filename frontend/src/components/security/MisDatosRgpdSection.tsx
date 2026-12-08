/**
 * «Mis datos personales (RGPD)» (04-12-2026): la persona pide por sí misma sus derechos
 * (acceso, portabilidad, rectificación, supresión, limitación) y ve el estado de cada
 * solicitud. La tramita el administrador; aquí no se aprueba nada.
 * Servidor: `/mis-datos-rgpd/solicitudes` (el sujeto sale de la sesión).
 */
import { useId, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from '../../services/api'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, extractErr, fmtDate } from '../../utils/helpers'
import { Aviso, Badge, Button, EmptyState, Select, Textarea } from '../ui'
import {
  DERECHOS_RGPD, LARGO_MAXIMO_NOTAS, LARGO_MINIMO_RECTIFICACION, TONO_DE_ESTADO_RGPD,
  type MiSolicitudRgpd,
} from './misDatosRgpd'

const CLAVE = ['mis-solicitudes-rgpd']

export default function MisDatosRgpdSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const idCampo = useId()
  const [tipo, setTipo] = useState<string>(DERECHOS_RGPD[0])
  const [notas, setNotas] = useState('')

  const { data: solicitudes = [] } = useQuery({
    queryKey: CLAVE,
    queryFn: () => api.get('/mis-datos-rgpd/solicitudes').then(r => (Array.isArray(r.data) ? r.data : []) as MiSolicitudRgpd[]),
  })
  const { mutate: pedir, isPending } = useMutation({
    mutationFn: () => api.post('/mis-datos-rgpd/solicitudes', { request_type: tipo, notes: notas.trim() || null }),
    onSuccess: () => { setNotas(''); qc.invalidateQueries({ queryKey: CLAVE }); toast.success(t('mis_datos_rgpd.enviada')) },
    onError: (e: unknown) => toast.error(extractErr(e, t('mis_datos_rgpd.error_pedir'))),
  })
  const descargar = async (s: MiSolicitudRgpd) => {
    try { downloadBlob((await api.get(`/mis-datos-rgpd/solicitudes/${s.id}/copia`, { responseType: 'blob' })).data as Blob, 'mis-datos.json') }
    catch (e) { toast.error(extractErr(e, t('mis_datos_rgpd.error_descarga'))) }
  }

  const rectifica = tipo === 'rectification'
  const falta = rectifica && notas.trim().length < LARGO_MINIMO_RECTIFICACION
  return (
    <div className="u-stack-8">
      <div className="u-text1-sm-600">{t('mis_datos_rgpd.titulo')}</div>
      <div className="u-text2-sm">{t('mis_datos_rgpd.intro')}</div>
      <Select label={t('mis_datos_rgpd.derecho')} placeholder={false} id={`${idCampo}-tipo`} value={tipo} onChange={e => setTipo(e.target.value)}>
        {DERECHOS_RGPD.map(d => <option key={d} value={d}>{t(`mis_datos_rgpd.tipo_${d}`)}</option>)}
      </Select>
      <Textarea label={t(rectifica ? 'mis_datos_rgpd.notas_rectificacion' : 'mis_datos_rgpd.notas')} id={`${idCampo}-notas`}
        value={notas} onChange={e => setNotas(e.target.value)} rows={3} maxLength={LARGO_MAXIMO_NOTAS} />
      <Aviso>{t('mis_datos_rgpd.aviso')}</Aviso>
      <div>
        <Button onClick={() => pedir()} disabled={isPending || falta}>{t('mis_datos_rgpd.pedir')}</Button>
      </div>
      <div className="u-text1-sm-600">{t('mis_datos_rgpd.mis_solicitudes')}</div>
      {solicitudes.length === 0 && <EmptyState compacto title={t('mis_datos_rgpd.vacia')} />}
      <ul className="u-stack-6">
        {solicitudes.map(s => (
          <li key={s.id} className="u-stack-6">
            <div className="u-row-8">
              <span className="u-flex1">{t(`mis_datos_rgpd.tipo_${s.request_type}`)}</span>
              <Badge tono={TONO_DE_ESTADO_RGPD[s.status]}>{t(`mis_datos_rgpd.estado_${s.status}`)}</Badge>
            </div>
            <div className="u-text2-sm">
              {t('mis_datos_rgpd.pedida_el', { fecha: fmtDate(s.created_at) })}
              {' · '}
              {s.completed_at ? t('mis_datos_rgpd.cerrada_el', { fecha: fmtDate(s.completed_at) }) : t('mis_datos_rgpd.plazo', { fecha: fmtDate(s.deadline) })}
            </div>
            {s.has_export && <div><Button variant="secondary" size="sm" onClick={() => descargar(s)}>{t('mis_datos_rgpd.descargar')}</Button></div>}
          </li>
        ))}
      </ul>
    </div>
  )
}
