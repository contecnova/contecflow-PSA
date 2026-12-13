/**
 * «Formación del portal» (`/formacion-portal`, PENDIENTE 76 bloque 5; docs/portal/PORTAL_SERVICIO.md §1): la
 * formación que el equipo ofrece a los clientes en su portal. Capacidad `formacion.gestionar`.
 *
 * Pestañas por `?pestana=` (catalogo | asignaciones | reglas | informe). `?curso=<código o id>` abre la ficha del curso
 * (enlace de la campana y de la ficha enlazable).
 */
import { useSearchParams } from 'react-router-dom'
import { BarChart2, BookOpen, UserCheck, Zap } from 'lucide-react'
import { Page, Tabs } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import CatalogoFormacion from '../components/portal-servicio/CatalogoFormacion'
import { AsignacionesFormacion, ReglasFormacion } from '../components/portal-servicio/AsignacionesFormacion'
import InformeFormacion from '../components/portal-servicio/InformeFormacion'

const PESTANAS = ['catalogo', 'asignaciones', 'reglas', 'informe'] as const
type Pestana = typeof PESTANAS[number]

const ICONOS: Record<Pestana, JSX.Element> = {
  catalogo: <BookOpen size={14} />, asignaciones: <UserCheck size={14} />, reglas: <Zap size={14} />, informe: <BarChart2 size={14} />,
}

export default function FormacionPortalPage(): JSX.Element {
  const t = useAppT()
  const [params, setParams] = useSearchParams()
  const curso = params.get('curso')
  const pedida = params.get('pestana') as Pestana | null
  const pestana: Pestana = curso ? 'catalogo' : pedida && PESTANAS.includes(pedida) ? pedida : 'catalogo'
  const poner = (cambios: Record<string, string | null>) => {
    const sig = new URLSearchParams(params)
    for (const [k, v] of Object.entries(cambios)) {
      if (v) sig.set(k, v)
      else sig.delete(k)
    }
    setParams(sig, { replace: true })
  }
  return (
    <Page icon={<BookOpen size={18} />} title={t('nav.formacion_portal')} subtitle={t('portalServicio.formacion_subtitulo')} showListExport={false}>
      <Tabs ariaLabel={t('nav.formacion_portal')} active={pestana} onChange={id => poner({ pestana: id === 'catalogo' ? null : id, curso: null })}
        items={PESTANAS.map(p => ({ id: p, label: t(`portalServicio.pestana_${p}`), icon: ICONOS[p] }))} />
      <div role="tabpanel" className="u-stack-16" aria-label={t(`portalServicio.pestana_${pestana}`)}>
        {pestana === 'catalogo' && <CatalogoFormacion abierto={curso} onAbrir={codigo => poner({ curso: codigo })} />}
        {pestana === 'asignaciones' && <AsignacionesFormacion />}
        {pestana === 'reglas' && <ReglasFormacion />}
        {pestana === 'informe' && <InformeFormacion />}
      </div>
    </Page>
  )
}
