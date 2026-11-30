/**
 * «Capa semántica» (`/metricas/catalogo`; F3 del motor analítico, 29-11-2026; docs/MOTOR_ANALITICO.md §3 y §12).
 *
 * Lo que el motor sabe de los datos de la empresa: entidades y columnas (con su sensibilidad), relaciones
 * n:1, glosario, el panel de frescura del almacén por entidad con los botones de carga y (30-11-2026) el banco
 * de ejemplos validados del motor (pestaña «Ejemplos», `EjemplosValidados`: lista, ver, retirar y activar). Capacidad
 * `analitica.catalogo` (desclasificar una columna, además, `analitica.certificar`). `?tab=` abre la pestaña.
 */
import { BookOpen, BookText, Database, Gauge, GitFork, Lightbulb, Table2 } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import PageShell from '../../components/layout/PageShell'
import PageHeader from '../../components/layout/PageHeader'
import { Button, Tabs } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import {
  EntidadesSemanticas, FrescuraDelAlmacen, GlosarioSemantico, RelacionesSemanticas,
} from '../../components/analitica/CapaSemantica'
import EjemplosValidados from '../../components/analitica/EjemplosValidados'

const PESTANAS = ['entidades', 'relaciones', 'glosario', 'almacen', 'ejemplos'] as const
type Pestana = typeof PESTANAS[number]
const ICONOS: Record<Pestana, JSX.Element> = {
  entidades: <Table2 size={14} />, relaciones: <GitFork size={14} />, glosario: <BookText size={14} />, almacen: <Database size={14} />,
  ejemplos: <Lightbulb size={14} />,
}

export default function CatalogoSemanticoPage(): JSX.Element {
  const t = useAppT()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const pedida = params.get('tab') as Pestana | null
  const tab: Pestana = pedida && PESTANAS.includes(pedida) ? pedida : 'entidades'
  const cambiar = (id: string) => {
    const sig = new URLSearchParams(params)
    if (id === 'entidades') sig.delete('tab')
    else sig.set('tab', id)
    setParams(sig, { replace: true })
  }
  return (
    <PageShell>
      <PageHeader
        icon={<BookOpen />}
        title={t('nav.metricas_catalogo')}
        subtitle={t('analitica.catalogo_subtitulo')}
        showListExport={tab !== 'almacen' && tab !== 'ejemplos'}
        actions={<Button variant="secondary" icon={<Gauge />} onClick={() => navigate('/metricas')}>{t('nav.metricas')}</Button>}
      />
      <div className="u-stack-12">
        <Tabs ariaLabel={t('nav.metricas_catalogo')} active={tab} onChange={cambiar}
          items={PESTANAS.map(p => ({ id: p, label: t(`analitica.tab_${p}`), icon: ICONOS[p] }))} />
        {tab === 'entidades' && <EntidadesSemanticas />}
        {tab === 'relaciones' && <RelacionesSemanticas />}
        {tab === 'glosario' && <GlosarioSemantico />}
        {tab === 'almacen' && <FrescuraDelAlmacen />}
        {tab === 'ejemplos' && <EjemplosValidados />}
      </div>
    </PageShell>
  )
}
