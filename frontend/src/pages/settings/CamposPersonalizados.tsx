/**
 * Configuración → Proyectos y trabajo → Campos personalizados (18-11-2026).
 *
 * Dos alcances de UN solo sistema de campos (`custom_fields`; D-03, 30-11-2026,
 * migración 229, que fundió en ella `project_custom_fields`): «Por proyecto»
 * (`/custom-fields`, campos de las tareas de cada proyecto, que también enseña
 * —de solo lectura— los campos de tarea de la empresa) y «Globales» (Ajustes,
 * campos de la empresa por entidad, escritura solo admin: el backend
 * `/advanced-config/custom-fields` exige `org.administrar`).
 */
import { lazy, Suspense, useState } from 'react'
import { Spinner, Tabs } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useAppLang } from '../../i18n/AppLangContext'
import type { PropsDeSeccion } from './catalogoDeAjustes'
import { PaginaIncrustada, EN_PESTANA } from '../../components/layout/incrustacion'

const PorProyecto = lazy(() => import('../CustomFieldsPage'))
const Globales = lazy(() => import('../SettingsPageSections').then(m => ({ default: m.CustomFieldsSection })))

export default function CamposPersonalizados({ subInicial }: PropsDeSeccion) {
  const { t } = useAppLang()
  const { puede } = useAuth()
  const pestanas = [
    { id: 'proyecto', label: t('ajustes.campos_por_proyecto') },
    ...(puede('org.administrar') ? [{ id: 'globales', label: t('ajustes.campos_globales') }] : []),
  ]
  const [activa, setActiva] = useState(pestanas.some(p => p.id === subInicial) ? String(subInicial) : 'proyecto')
  return (
    <div className="u-stack-14">
      {pestanas.length > 1 && <Tabs items={pestanas} active={activa} onChange={setActiva} ariaLabel={t('ajustes.s_custom_fields')} />}
      <Suspense fallback={<Spinner />}>
        {/* 24-11-2026 (GUIA §7.1): con pestañas, la de campos por proyecto solo deja su barra de acciones;
            sin pestañas, su cabecera es la de la sección (título del catálogo). */}
        {activa === 'globales' ? <Globales />
          : pestanas.length > 1 ? <PaginaIncrustada.Provider value={EN_PESTANA}><PorProyecto /></PaginaIncrustada.Provider>
          : <PorProyecto />}
      </Suspense>
    </div>
  )
}
