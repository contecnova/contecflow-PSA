/*
 * 16-11-2026: la cabecera de la página ("Tiempo", como el menú) va arriba y a
 * todo el ancho, con las pestañas debajo. Antes las pestañas salían encima de
 * la cabecera de cada subpágina y "Registrar" quedaba en una columna estrecha
 * centrada. Las subpáginas (ImputarPage, TimerPage, TimesheetsPage) siguen
 * pintando su propia PageHeader; desde el 24-11-2026 (paso 1 de estabilidad de
 * diseño) van dentro de `PaginaIncrustada` (EN_PESTANA): la pestaña las nombra y
 * de su cabecera solo queda la barra de acciones (GUIA §7.1). Antes se ocultaba
 * con CSS en TimePage.css.
 */
import { useState, Suspense, lazy } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Clock, Timer, ListChecks } from 'lucide-react'
import { Tabs, Cargando } from '../components/ui'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import { PaginaIncrustada, EN_PESTANA } from '../components/layout/incrustacion'
import { useAppT } from '../i18n/AppLangContext'
import BotonImportar from '../components/importar/BotonImportar'
import './TimePage.css'

const ImputarPage      = lazy(() => import('./ImputarPage'))
const TimerPageContent = lazy(() => import('./TimerPage'))
const TimesheetsPage   = lazy(() => import('./TimesheetsPage'))

function TabFallback() {
  return (
    <Cargando />
  )
}

export default function TimePage() {
  const t = useAppT()
  const qc = useQueryClient()
  const [tab, setTab] = useState('log')

  const TABS = [
    { id: 'log',   label: t('time_page.tab_log'),   icon: <Clock size={14} /> },
    { id: 'timer', label: t('time_page.tab_timer'), icon: <Timer size={14} /> },
    { id: 'week',  label: t('time_page.tab_week'),  icon: <ListChecks size={14} /> },
  ]

  return (
    <PageShell className="tmp-page">
      <PageHeader
        icon={<Clock />}
        title={t('nav.time')}
        subtitle={t('time_page.subtitle')}
        showListExport={false}
        // PENDIENTE 99: importar mis horas desde Excel (solo propias, como imputar a mano; basta la sesión).
        actions={<BotonImportar tipo="imputaciones" onImportado={() => void qc.invalidateQueries()} />}
      />
      <div className="ds-page">
        <Tabs
          items={TABS}
          active={tab}
          onChange={setTab}
          ariaLabel={t('time_page.aria_label')}
        />

        <div className="tmp-body">
          <PaginaIncrustada.Provider value={EN_PESTANA}>
            <Suspense fallback={<TabFallback />}>
              {tab === 'log'   && <ImputarPage />}
              {tab === 'timer' && <TimerPageContent />}
              {tab === 'week'  && <TimesheetsPage />}
            </Suspense>
          </PaginaIncrustada.Provider>
        </div>
      </div>
    </PageShell>
  )
}
