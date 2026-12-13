/**
 * Banner de alertas del shell del portal (PENDIENTE 76, bloque 6; docs/portal/PORTAL_SERVICIO.md): las alertas
 * críticas vigentes sin leer, con «Marcar como leída» (la quita) y el paso a la sección «Alertas». Vive aparte de
 * PortalAlertas para que el shell no dependa de PortalUI (que reexporta el shell).
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCheck } from 'lucide-react'
import { Aviso, Button } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { STALE_SHORT_MS } from '../../constants/timings'
import { useClientAuth, useErrorDelPortal, useLang } from './portalClientContext'
import { CLAVES_PSA, portalServicioAlertasApi } from './portalServicioAlertasApi'
import type { AcuseIn } from './portalServicioAlertasApi'

/** Acuse de una alerta: refresca la lista y el banner. */
export function useAcuse() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  return useMutation({
    mutationFn: ({ codigo, ...d }: AcuseIn & { codigo: string }) => portalServicioAlertasApi.acuse(codigo, d),
    onSuccess: (_r, v) => {
      toast.success(t(v.accion === 'aplicada' ? 'ps.al.aplicada_ok' : 'ps.al.leida_ok'))
      qc.invalidateQueries({ queryKey: CLAVES_PSA.alertas })
    },
    onError: e => toast.error(error(e, t('ps.al.error'))),
  })
}

/** Banner del shell: alertas críticas vigentes sin leer. Se va al marcarlas como leídas; lleva a la sección. */
export function BannerDeAlertas({ section, onSection }: { section: string; onSection: (s: string) => void }) {
  const t = useLang()
  const sesion = useClientAuth() as { client?: unknown } | null
  const acuse = useAcuse()
  const { data = [] } = useQuery({
    queryKey: CLAVES_PSA.banner, queryFn: portalServicioAlertasApi.banner,
    enabled: !!sesion?.client, staleTime: STALE_SHORT_MS, refetchOnWindowFocus: false,
  })
  if (data.length === 0 || section === 'alertas') return null
  return (
    <Aviso tono="peligro" className="u-mb-16" titulo={t('ps.al.banner_titulo', { n: data.length })}
      accion={<Button variant="secondary" size="sm" onClick={() => onSection('alertas')}>{t('ps.al.ver_alertas')}</Button>}>
      <ul className="u-stack-6">
        {data.slice(0, 3).map(a => (
          <li key={a.codigo} className="u-row-between">
            <span>{a.codigo} · {a.titulo}</span>
            <Button variant="ghost" size="sm" icon={<CheckCheck />} loading={acuse.isPending && acuse.variables?.codigo === a.codigo}
              onClick={() => acuse.mutate({ codigo: a.codigo, accion: 'leida' })}>{t('ps.al.marcar_leida')}</Button>
          </li>
        ))}
      </ul>
    </Aviso>
  )
}
