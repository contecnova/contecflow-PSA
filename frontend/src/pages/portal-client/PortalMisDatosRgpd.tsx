/**
 * «Mis datos personales (RGPD)» del portal de clientes (04-12-2026): el contacto pide por sí
 * mismo sus derechos y ve el estado de cada solicitud. El servidor lo identifica por su sesión
 * (su correo es el `subject_email`); la tramita la empresa. Textos: `portal_rgpd.*` (8 idiomas).
 */
import { useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, ShieldCheck } from 'lucide-react'
import { CLIENT_API, useErrorDelPortal, useLang } from './portalClientContext'
import {
  PortalBadge, PortalBanner, PortalButton, PortalCard, PortalEmpty, PortalField, PortalSection, PortalSelect, PortalTextarea,
} from './PortalUI'
import { downloadBlob, fmtDate } from '../../utils/helpers'
import { useToast } from '../../context/ToastContext'
import {
  DERECHOS_RGPD, LARGO_MAXIMO_NOTAS, LARGO_MINIMO_RECTIFICACION, TONO_DE_ESTADO_RGPD,
  type MiSolicitudRgpd,
} from '../../components/security/misDatosRgpd'

import { PieDeModal } from '../../components/ui'
const CLAVE = ['portal-mis-solicitudes-rgpd']

export function PortalMisDatosRgpd() {
  const traducir = useLang()
  const errorDe = useErrorDelPortal()
  const toast = useToast()
  const qc = useQueryClient()
  const [tipo, setTipo] = useState<string>(DERECHOS_RGPD[0])
  const [notas, setNotas] = useState('')

  const { data: solicitudes = [] } = useQuery({
    queryKey: CLAVE,
    queryFn: () => CLIENT_API.get('/portal/mis-datos-rgpd/solicitudes').then(r => (Array.isArray(r.data) ? r.data : []) as MiSolicitudRgpd[]),
  })
  const { mutate: pedir, isPending } = useMutation({
    mutationFn: () => CLIENT_API.post('/portal/mis-datos-rgpd/solicitudes', { request_type: tipo, notes: notas.trim() || null }),
    onSuccess: () => { setNotas(''); qc.invalidateQueries({ queryKey: CLAVE }); toast.success(traducir('portal_rgpd.enviada')) },
    onError: (e: unknown) => toast.error(errorDe(e, traducir('portal_rgpd.error_pedir'))),
  })
  const descargar = async (s: MiSolicitudRgpd) => {
    try { downloadBlob((await CLIENT_API.get(`/portal/mis-datos-rgpd/solicitudes/${s.id}/copia`, { responseType: 'blob' })).data as Blob, 'mis-datos.json') }
    catch (e) { toast.error(errorDe(e, traducir('portal_rgpd.error_descarga'))) }
  }

  const rectifica = tipo === 'rectification'
  const falta = rectifica && notas.trim().length < LARGO_MINIMO_RECTIFICACION
  return (
    <div className="u-stack-12">
      <PortalCard>
        <PortalSection title={traducir('portal_rgpd.titulo')} hint={traducir('portal_rgpd.intro')}>
          <div className="u-stack-12">
            <PortalField label={traducir('portal_rgpd.derecho')}>
              <PortalSelect value={tipo} onChange={(e: ChangeEvent<HTMLSelectElement>) => setTipo(e.target.value)}>
                {DERECHOS_RGPD.map(d => <option key={d} value={d}>{traducir(`portal_rgpd.tipo_${d}`)}</option>)}
              </PortalSelect>
            </PortalField>
            <PortalField label={traducir(rectifica ? 'portal_rgpd.notas_rectificacion' : 'portal_rgpd.notas')} required={rectifica}>
              <PortalTextarea value={notas} rows={3} maxLength={LARGO_MAXIMO_NOTAS}
                onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setNotas(e.target.value)} />
            </PortalField>
            <PortalBanner tone="info" title={traducir('portal_rgpd.aviso')} />
          </div>
          <PieDeModal enLinea>
            <PortalButton icon={<ShieldCheck />} loading={isPending} disabled={falta} onClick={() => pedir()}>
              {traducir('portal_rgpd.pedir')}
            </PortalButton>
          </PieDeModal>
        </PortalSection>
      </PortalCard>

      <PortalCard>
        <PortalSection title={traducir('portal_rgpd.mis_solicitudes')}>
          {solicitudes.length === 0 ? (
            <PortalEmpty icon={ShieldCheck} title={traducir('portal_rgpd.vacia')} />
          ) : (
            <ul className="u-stack-12">
              {solicitudes.map(s => (
                <li key={s.id} className="u-stack-6">
                  <div className="u-row-8">
                    <span className="u-flex1">{traducir(`portal_rgpd.tipo_${s.request_type}`)}</span>
                    <PortalBadge tone={TONO_DE_ESTADO_RGPD[s.status] ?? 'default'}>{traducir(`portal_rgpd.estado_${s.status}`)}</PortalBadge>
                  </div>
                  <div className="u-text2-sm">
                    {traducir('portal_rgpd.pedida_el', { fecha: fmtDate(s.created_at) })}
                    {' · '}
                    {s.completed_at ? traducir('portal_rgpd.cerrada_el', { fecha: fmtDate(s.completed_at) }) : traducir('portal_rgpd.plazo', { fecha: fmtDate(s.deadline) })}
                  </div>
                  {s.has_export && (
                    <PieDeModal enLinea>
                      <PortalButton variant="secondary" icon={<Download />} onClick={() => descargar(s)}>{traducir('portal_rgpd.descargar')}</PortalButton>
                    </PieDeModal>
                  )}
                </li>
              ))}
            </ul>
          )}
        </PortalSection>
      </PortalCard>
    </div>
  )
}
