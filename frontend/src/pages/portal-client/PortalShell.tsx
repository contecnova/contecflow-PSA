// Marco del portal de cliente (navegacion lateral, cabecera y avisos). 23-11-2026: troceado de PortalUI sin cambio de comportamiento.
import { useEffect, useState } from 'react'
import type { CSSProperties, ComponentType, ReactNode } from 'react'
import { LayoutDashboard, FlaskConical, Lightbulb, Map, BookOpen, FileText, Receipt, Headphones, MessageSquare, Settings, LogOut, Bell, Menu, Plus, Sparkles, PanelLeftClose, ClipboardCheck, Trophy, FileSignature, ThumbsUp, Activity, Bot, GanttChart, UserCog, Plug, ShieldCheck, CircleHelp } from 'lucide-react'
import { useClientAuth, useLang } from './portalClientContext'
import PortalQuickCreateMenu from './PortalQuickCreateMenu'
import CampanaDelPortal from './CampanaDelPortal'
// PENDIENTE 91: el asistente único del portal (icono en la barra superior, como NexusAssist en el backoffice).
import { PortalAsistente } from './PortalAsistente'
// PENDIENTE 76, bloques 5-7: alertas (y su banner), mi formación, documentación viva y reuniones.
import { BookOpenText, CalendarClock, GraduationCap, ShieldAlert } from 'lucide-react'
import { BannerDeAlertas } from './BannerDeAlertas'
import { Buscador, Contador, EnlaceBoton, IconButton, Pulsable } from '../../components/ui'
import { paginaDelPortal } from '../../manual/indice'

// ── Section configuration (grouped like the backoffice) ──────────────────────
export const PORTAL_NAV_GROUPS = [
  {
    label: 'Resumen', labelKey: 'group_overview',
    items: [
      { id: 'dashboard', icon: LayoutDashboard, labelKey: 'nav_dashboard', fallback: 'Inicio' },
      // PENDIENTE 76 (portal de valor, docs/portal/PORTAL_DE_VALOR.md).
      { id: 'valor', icon: Trophy, labelKey: 'pv.nav_valor', fallback: 'Lo conseguido' },
    ],
  },
  {
    label: 'Entrega', labelKey: 'group_delivery',
    items: [
      { id: 'roadmap',  icon: Map,          labelKey: 'nav_roadmap',  fallback: 'Hoja de ruta' },
      { id: 'uat',      icon: FlaskConical, labelKey: 'nav_uat',      fallback: 'Pruebas de aceptación' },
      { id: 'requests', icon: Lightbulb,    labelKey: 'nav_requests', fallback: 'Solicitudes' },
      { id: 'proyecto', icon: GanttChart, labelKey: 'pv.nav_proyecto', fallback: 'Proyecto en vivo' },
      { id: 'aprobaciones', icon: FileSignature, labelKey: 'pv.nav_aprobaciones', fallback: 'Aprobaciones' },
      { id: 'votaciones', icon: ThumbsUp, labelKey: 'pv.nav_votaciones', fallback: 'Votaciones' },
    ],
  },
  {
    label: 'Soporte', labelKey: 'group_support',
    items: [
      { id: 'support',  icon: Headphones,     labelKey: 'nav_support',  fallback: 'Soporte' },
      { id: 'messages', icon: MessageSquare,  labelKey: 'nav_messages', fallback: 'Mensajes' },
      { id: 'estado', icon: Activity, labelKey: 'pv.nav_estado', fallback: 'Estado del servicio' },
      { id: 'alertas', icon: ShieldAlert, labelKey: 'ps.al.nav', fallback: 'Alertas' },
      { id: 'reuniones', icon: CalendarClock, labelKey: 'ps.ag.nav', fallback: 'Reuniones' },
    ],
  },
  {
    label: 'Documentación', labelKey: 'group_docs',
    items: [
      { id: 'documents', icon: FileText, labelKey: 'nav_documents', fallback: 'Documentos' },
      { id: 'wiki',      icon: BookOpen, labelKey: 'nav_wiki',      fallback: 'Wiki' },
      { id: 'documentacion', icon: BookOpenText, labelKey: 'ps.doc.nav', fallback: 'Documentación viva' },
      { id: 'formacion', icon: GraduationCap, labelKey: 'ps.fo.nav', fallback: 'Mi formación' },
      { id: 'invoices',  icon: Receipt,  labelKey: 'invoices_title', fallback: 'Facturas' },
    ],
  },
  {
    label: 'Cuenta', labelKey: 'group_account',
    items: [
      { id: 'notifications', icon: Bell, labelKey: 'nav.notifications', fallback: 'Notificaciones' },
      { id: 'surveys', icon: Sparkles, labelKey: 'nav_surveys', fallback: 'Encuestas' },
      // Auditorías F5 (docs/AUDITORIAS.md §14): autoevaluaciones que la empresa asigna al cliente.
      { id: 'autoevaluaciones', icon: ClipboardCheck, labelKey: 'nav_autoevaluaciones', fallback: 'Autoevaluaciones' },
      // PENDIENTE 76, bloque 5 (docs/portal/PORTAL_SERVICIO.md): autoservicio, integraciones y cumplimiento.
      { id: 'autoservicio', icon: UserCog, labelKey: 'ps.srv.nav_autoservicio', fallback: 'Mi empresa' },
      { id: 'integraciones', icon: Plug, labelKey: 'ps.srv.nav_integraciones', fallback: 'Integraciones' },
      { id: 'cumplimiento', icon: ShieldCheck, labelKey: 'ps.srv.nav_cumplimiento', fallback: 'Cumplimiento' },
      { id: 'profile', icon: Settings, labelKey: 'profile_title', fallback: 'Mi perfil' },
    ],
  },
]

type NavItem = (typeof PORTAL_NAV_GROUPS)[number]['items'][number]

type SectionCfg = NavItem & { group: string; groupKey: string }

/** Icono de lucide (o compatible) que se pinta con un tamaño. */
export type PortalIcon = ComponentType<{ size?: number | string }>

const SECTION_INDEX: Record<string, SectionCfg> = (() => {
  const out: Record<string, SectionCfg> = {}
  for (const g of PORTAL_NAV_GROUPS) for (const it of g.items) out[it.id] = { ...it, group: g.label, groupKey: g.labelKey }
  return out
})()

// ── Shell ────────────────────────────────────────────────────────────────────
export interface PortalBranding {
  logo_url?: string | null
  brand_name?: string | null
  primary_color?: string | null
}

/** Contadores por sección (id de sección → pendientes). */
export type PortalBadges = Record<string, number | undefined>

interface PortalShellProps {
  section: string
  onSection: (section: string) => void
  branding?: PortalBranding | null
  badges?: PortalBadges
  /** El WebSocket del portal está abierto: la campana no sondea. */
  avisosEnVivo?: boolean
  children?: ReactNode
}

export function PortalShell({ section, onSection, branding, badges, avisosEnVivo = false, children }: PortalShellProps) {
  const traducir = useLang()
  const sesion = useClientAuth()
  const client = sesion?.client ?? null
  const logout = sesion?.logout
  const t = useLang()
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem('portal_sidebar_collapsed') === '1' } catch { /* accesorio: sin almacenamiento (23-11-2026) */ return false } })
  const [mobileOpen, setMobileOpen] = useState(false)
  const [filter, setFilter] = useState('')
  const [quickOpen, setQuickOpen] = useState(false)
  const [asistenteAbierto, setAsistenteAbierto] = useState(false)

  useEffect(() => { try { localStorage.setItem('portal_sidebar_collapsed', collapsed ? '1' : '0') } catch { /* accesorio: sin almacenamiento, no se recuerda el menú plegado */ } }, [collapsed])

  // Atajo de teclado: ⌘+Shift+N / Ctrl+Shift+N abre el menú quick-create (igual que backoffice)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.shiftKey && (e.key === 'n' || e.key === 'N')) {
        e.preventDefault()
        setQuickOpen(o => !o)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const projectsCount = (client?.projects?.length || client?.project_ids?.length || 0)
  const sectionCfg = SECTION_INDEX[section] || SECTION_INDEX.dashboard

  const tr = (key: string, fallback: string) => {
    const v = t(key)
    return (v && v !== key) ? v : fallback
  }

  return (
    <div className="portui-row-1">
      {/* ── Sidebar ─────────────────────────────────────────────────────── */}
      <aside
        className={`${mobileOpen ? 'portal-sidebar portal-sidebar--open' : 'portal-sidebar'} portal-ui-barra-lateral ${collapsed ? 'portal-ui-barra-lateral-estrecha' : 'portal-ui-barra-lateral-ancha'}`}
      >
        {/* Brand */}
        <div className={`portui-row-22 ${collapsed ? 'portal-ui-cabecera-estrecha' : 'portal-ui-cabecera-ancha'}`}>
          {branding?.logo_url ? (
            <img src={branding.logo_url} alt={branding.brand_name || 'Portal'} loading="lazy" decoding="async" className="portui-box-1" />
          ) : (
            <div className="portui-row-23 portal-ui-fondo-dinamico" style={{ '--portal-ui-background': `linear-gradient(135deg, ${branding?.primary_color || 'var(--accent)'}, var(--purple))` } as CSSProperties}>◈</div>
          )}
          {!collapsed && (
            <div className="u-flex1-min0">
              <div className="portui-box-2">
                {branding?.brand_name || tr('portal', 'Portal cliente')}
              </div>
              <div className="portui-box-3">
                {client?.organization_name || client?.company || ''}
              </div>
            </div>
          )}
          <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: cromo de navegación del portal (plegar menú) */ className={`portui-box-25 ${collapsed ? 'portal-ui-boton-oculto' : 'portal-ui-boton-visible'}`}
            onClick={() => setCollapsed(c => !c)}
            aria-label={collapsed ? traducir('portalui.expandir_menu') : tr('sidebar_collapse', 'Contraer menú')}
            title={tr('sidebar_collapse', 'Contraer menú')}
          ><PanelLeftClose size={14} /></Pulsable>
        </div>

        {/* Filter */}
        {!collapsed && (
          <div className="portui-sp-1">
            <Buscador className="portui-box-4" value={filter} onChange={setFilter} placeholder={traducir('portalui.buscar')} aria-label={traducir('portalui.filtrar_menu')} />
          </div>
        )}

        {/* Nav */}
        <nav className="portui-box-6">
          {PORTAL_NAV_GROUPS.map(group => {
            const items = group.items.filter(it => {
              if (!filter) return true
              const label = tr(it.labelKey, it.fallback).toLowerCase()
              return label.includes(filter.toLowerCase())
            })
            if (items.length === 0) return null
            return (
              <div key={group.label} className="u-mb-14">
                {!collapsed && (
                  <div className="portui-box-7">
                    {tr(group.labelKey, group.label)}
                  </div>
                )}
                {items.map(it => {
                  const Icon = it.icon
                  const active = section === it.id
                  const badge = badges?.[it.id]
                  return (
                    <Pulsable className={`portui-row-24 ${collapsed ? 'portal-ui-enlace-centrado' : 'portal-ui-enlace-a-la-izquierda'} ${active ? 'portal-ui-enlace-activo' : 'portal-ui-enlace-inactivo'}`}
                      key={it.id}
                      onClick={() => { onSection(it.id); setMobileOpen(false) }}
                      title={collapsed ? tr(it.labelKey, it.fallback) : undefined}
                      aria-current={active ? 'page' : undefined}
                    >
                      <Icon size={16} aria-hidden="true" className="portal-ui-icono-fijo" />
                      {!collapsed && <span className="portui-box-8">{tr(it.labelKey, it.fallback)}</span>}
                      {/* 24-11-2026: el contador del kit (mismo que el menú del operador). */}
                      {!collapsed && <Contador n={badge ?? 0} tono="aviso" />}
                      {collapsed && <Contador n={badge ?? 0} tono="aviso" punto className="portui-box-35" />}
                    </Pulsable>
                  )
                })}
              </div>
            )
          })}
        </nav>

        {/* User block */}
        <div className="portui-box-9">
          {!collapsed ? (
            <>
              <div className="portui-row-2">
                <div className="portui-row-30">{client?.full_name?.charAt(0)?.toUpperCase() || '?'}</div>
                <div className="portui-box-10">
                  <div className="portui-box-11">{client?.full_name || client?.email}</div>
                  <div className="portui-box-12">{(projectsCount === 1 ? tr('sidebar_projects_one', '{{n}} proyecto') : tr('sidebar_projects_other', '{{n}} proyectos')).replace('{{n}}', String(projectsCount))}</div>
                </div>
              </div>
              <Pulsable
                onClick={logout}
                className="portui-row-3"
              ><LogOut size={14} /> {tr('logout', 'Cerrar sesión')}</Pulsable>
            </>
          ) : (
            <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: cromo de navegación del portal (desplegar menú) */ onClick={() => setCollapsed(false)}
              aria-label={traducir('portalui.expandir_menu')}
              className="portui-row-4"><Menu size={14} /></Pulsable>
          )}
        </div>
      </aside>

      {/* ── Main column ─────────────────────────────────────────────────── */}
      <main className="portui-stack-1">
        {/* Topbar */}
        <header className="portui-row-5">
          <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: cromo de navegación del portal (menú móvil) */ onClick={() => setMobileOpen(true)}
            className="portal-mobile-toggle portui-box-13"
            aria-label={traducir('portalui.abrir_menu')}
            ><Menu size={18} /></Pulsable>

          <div className="u-flex1-min0">
            <div className="portui-txt-1">
              {tr(sectionCfg.groupKey, sectionCfg.group)}
            </div>
            <div className="portui-box-14">
              {tr(sectionCfg.labelKey, sectionCfg.fallback)}
            </div>
          </div>

          <div className="u-row-center-10">
            <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: cromo de navegación del portal (crear) */
              onClick={() => setQuickOpen(true)}
              title={traducir('portalui.crear_nuevo')}
              aria-label={traducir('portalui.crear_nuevo_2')}
              className="portui-row-6"
            >
              <Plus size={16} />
            </Pulsable>
            {/* PENDIENTE 91: el asistente único (cuenta, proyectos, soporte y base de conocimiento). */}
            <IconButton variante="caja" tono={asistenteAbierto ? 'acento' : 'neutro'} ariaLabel={t('asis.abrir')}
              aria-pressed={asistenteAbierto} aria-haspopup="dialog" onClick={() => setAsistenteAbierto(a => !a)}>
              <Bot />
            </IconButton>
            <EnlaceBoton variant="secondary" icon={<CircleHelp />} externo href={`/portal/ayuda/${paginaDelPortal(section) ?? ''}`} title={t('ayuda.abrir_titulo')}>{t('ayuda.abrir')}</EnlaceBoton>
            {/* Campana de avisos del cliente (16-11-2026): contador y panel. */}
            <CampanaDelPortal onSection={onSection} enVivo={avisosEnVivo} />
            <div className="portui-row-32">{client?.full_name?.charAt(0)?.toUpperCase() || '?'}</div>
          </div>
        </header>

        {/* Content */}
        <div className="page-content portui-box-15">
          <BannerDeAlertas section={section} onSection={onSection} />
          {children}
        </div>
      </main>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div role="presentation" onClick={() => setMobileOpen(false)} className="portal-ui-velo-movil" />
      )}

      {/* Asistente único: montado siempre para que la conversación siga al cambiar de sección. */}
      <PortalAsistente open={asistenteAbierto} onClose={() => setAsistenteAbierto(false)} onSection={onSection} />

      {/* Quick create floating panel (réplica del backoffice) */}
      {quickOpen && (
        <PortalQuickCreateMenu
          onClose={() => setQuickOpen(false)}
          onAction={(target) => onSection(target)}
          badges={badges}
        />
      )}

      <style>{`
        @media (max-width: 880px) {
          .portal-sidebar {
            position: fixed !important;
            top: 0; left: 0;
            transform: translateX(-100%);
            transition: transform 0.2s ease, width 0.18s ease !important;
          }
          .portal-sidebar--open {
            transform: translateX(0) !important;
          }
          .portal-mobile-toggle {
            display: inline-flex !important;
          }
        }
      `}</style>
    </div>
  )
}
