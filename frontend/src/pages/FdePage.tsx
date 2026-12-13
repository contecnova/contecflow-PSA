/**
 * «Mis cuentas» (`/fde`, PENDIENTE 75, docs/FDE.md): el escritorio del FDE (forward deployed engineer).
 *
 * Pestañas por `?pestana=` (cuentas | despliegues | valor | portal (PENDIENTE 76) | campo | activos | datos | agenda | carrera |
 * asignaciones). La cuenta elegida viaja en `?cuenta=` (Valor, Datos del cliente y los parches); la ficha de un
 * despliegue, en `?despliegue=` (ruta de la ficha enlazable `fde_despliegue`). Capacidades: `fde.trabajo` abre la
 * página; «Asignaciones» y las acciones de gestión solo con `fde.gestionar` (el servidor acota igualmente).
 */
import { useSearchParams } from 'react-router-dom'
import { Award, Briefcase, CalendarRange, Database, Globe, Lightbulb, Package, Server, Target, UserCheck } from 'lucide-react'
import { Page, Tabs } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import CuentasFde from '../components/fde/CuentasFde'
import DesplieguesFde from '../components/fde/DesplieguesFde'
import ValorFde from '../components/fde/ValorFde'
import CampoFde from '../components/fde/CampoFde'
import ActivosFde from '../components/fde/ActivosFde'
import DatosFde from '../components/fde/DatosFde'
import AgendaFde from '../components/fde/AgendaFde'
import CarreraFde from '../components/fde/CarreraFde'
import AsignacionesFde from '../components/fde/AsignacionesFde'
import PortalFde from '../components/fde/PortalFde'

const PESTANAS = ['cuentas', 'despliegues', 'valor', 'portal', 'campo', 'activos', 'datos', 'agenda', 'carrera', 'asignaciones'] as const
type Pestana = typeof PESTANAS[number]

const ICONOS: Record<Pestana, JSX.Element> = {
  cuentas: <Briefcase size={14} />, despliegues: <Server size={14} />, valor: <Target size={14} />, portal: <Globe size={14} />, campo: <Lightbulb size={14} />,
  activos: <Package size={14} />, datos: <Database size={14} />, agenda: <CalendarRange size={14} />, carrera: <Award size={14} />,
  asignaciones: <UserCheck size={14} />,
}

export default function FdePage(): JSX.Element {
  const t = useAppT()
  const gestiona = useAuth().puede('fde.gestionar')
  const [params, setParams] = useSearchParams()
  const visibles = PESTANAS.filter(p => p !== 'asignaciones' || gestiona)
  const pedida = params.get('pestana') as Pestana | null
  const pestana: Pestana = pedida && visibles.includes(pedida) ? pedida : 'cuentas'
  const cuenta = params.get('cuenta') ?? ''
  const poner = (cambios: Record<string, string | null>) => {
    const sig = new URLSearchParams(params)
    for (const [k, v] of Object.entries(cambios)) {
      if (v) sig.set(k, v)
      else sig.delete(k)
    }
    setParams(sig, { replace: true })
  }
  const elegirCuenta = (clientId: string) => poner({ cuenta: clientId || null })
  return (
    <Page icon={<Briefcase size={18} />} title={t('nav.fde')} subtitle={t('fde.subtitulo')} showListExport={false}>
      <Tabs ariaLabel={t('nav.fde')} active={pestana} onChange={id => poner({ pestana: id, despliegue: null })}
        items={visibles.map(p => ({ id: p, label: t(`fde.pestana_${p}`), icon: ICONOS[p] }))} />
      <div role="tabpanel" className="fde-panel" aria-label={t(`fde.pestana_${pestana}`)}>
        {pestana === 'cuentas' && <CuentasFde />}
        {pestana === 'despliegues' && <DesplieguesFde />}
        {pestana === 'valor' && <ValorFde cuenta={cuenta} onCuenta={elegirCuenta} />}
        {pestana === 'portal' && <PortalFde cuenta={cuenta} onCuenta={elegirCuenta} />}
        {pestana === 'campo' && <CampoFde cuenta={cuenta} onCuenta={elegirCuenta} />}
        {pestana === 'activos' && <ActivosFde />}
        {pestana === 'datos' && <DatosFde cuenta={cuenta} onCuenta={elegirCuenta} />}
        {pestana === 'agenda' && <AgendaFde />}
        {pestana === 'carrera' && <CarreraFde />}
        {pestana === 'asignaciones' && gestiona && <AsignacionesFde />}
      </div>
    </Page>
  )
}
