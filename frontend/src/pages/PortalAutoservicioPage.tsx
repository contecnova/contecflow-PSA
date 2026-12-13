/**
 * «Autoservicio del portal» (`/portal-autoservicio`, PENDIENTE 76 bloque 7; docs/portal/PORTAL_SERVICIO.md §3-§5):
 * lo que los clientes piden desde su portal y llega al equipo. Capacidad `clientes.gestionar`.
 *
 * Pestañas por `?pestana=` (peticiones | agenda | comentarios | demo). `?peticion=<código>` abre la petición para
 * resolverla (enlace de la campana); `?pestana=agenda` abre las reservas.
 */
import { useSearchParams } from 'react-router-dom'
import { CalendarRange, Inbox, MessageSquare, MonitorPlay } from 'lucide-react'
import { Page, Tabs } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import { ComentariosPortal, DemoPortal, PeticionesPortal, ReservasPortal } from '../components/portal-servicio/AutoservicioPortal'

const PESTANAS = ['peticiones', 'agenda', 'comentarios', 'demo'] as const
type Pestana = typeof PESTANAS[number]

const ICONOS: Record<Pestana, JSX.Element> = {
  peticiones: <Inbox size={14} />, agenda: <CalendarRange size={14} />, comentarios: <MessageSquare size={14} />, demo: <MonitorPlay size={14} />,
}

export default function PortalAutoservicioPage(): JSX.Element {
  const t = useAppT()
  const [params, setParams] = useSearchParams()
  const peticion = params.get('peticion')
  const pedida = params.get('pestana') as Pestana | null
  const pestana: Pestana = peticion ? 'peticiones' : pedida && PESTANAS.includes(pedida) ? pedida : 'peticiones'
  const poner = (cambios: Record<string, string | null>) => {
    const sig = new URLSearchParams(params)
    for (const [k, v] of Object.entries(cambios)) {
      if (v) sig.set(k, v)
      else sig.delete(k)
    }
    setParams(sig, { replace: true })
  }
  return (
    <Page icon={<Inbox size={18} />} title={t('nav.portal_autoservicio')} subtitle={t('portalServicio.autoservicio_subtitulo')} showListExport={false}>
      <Tabs ariaLabel={t('nav.portal_autoservicio')} active={pestana} onChange={id => poner({ pestana: id === 'peticiones' ? null : id, peticion: null })}
        items={PESTANAS.map(p => ({ id: p, label: t(`portalServicio.pestana_${p}`), icon: ICONOS[p] }))} />
      <div role="tabpanel" className="u-stack-16" aria-label={t(`portalServicio.pestana_${pestana}`)}>
        {pestana === 'peticiones' && <PeticionesPortal abierta={peticion} onAbrir={codigo => poner({ peticion: codigo })} />}
        {pestana === 'agenda' && <ReservasPortal />}
        {pestana === 'comentarios' && <ComentariosPortal />}
        {pestana === 'demo' && <DemoPortal />}
      </div>
    </Page>
  )
}
