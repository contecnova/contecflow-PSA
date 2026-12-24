import { useAppName, useLogotipo } from '../../hooks/useAppName'
import React, { type CSSProperties, lazy, Suspense, useState, useEffect, useRef, useMemo, useCallback } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { createPortal } from 'react-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useAuth } from '../../context/AuthContext'
import { Avatar, BotonConContador, Button, Contador, IconButton, Modal, Pulsable, type TonoDeContador } from '../ui'
import { armazonApi, imputationsApi, projectsApi, tasksApi } from '../../services/api'
import SelectorDeEmpresa from './SelectorDeEmpresa'
import CampanaDeAvisos from './CampanaDeAvisos'
import AvisoDeActualizacion from './AvisoDeActualizacion'
import FichasGlobales from '../fichas/FichasGlobales'
import useAvisosEnVivo, { type MensajeDeAvisos } from '../../hooks/useAvisosEnVivo'
import { useMarcoAbierto } from '../../lib/marcoDiferido'
import Breadcrumbs from './Breadcrumbs'
import { ATAJOS_IR, crearSecuenciaIr, esCampoDeTexto } from './atajosDeTeclado'
import useUserPreferences from '../../hooks/useUserPreferences'
import useNotificationBadges from '../../hooks/useNotificationBadges'
import useConfirmarCorreo from '../../hooks/useConfirmarCorreo'
import { useChatRealtime } from '../../context/ChatRealtimeContext'
import OfflineIndicator from '../OfflineIndicator'
import { useSwipeGesture } from '../../hooks/useSwipeGesture'
import { useAppLang, EVENTO_IDIOMA_ELEGIDO } from '../../i18n/AppLangContext'
import {
  Calendar, MessageSquare, Brain, Search, LogOut, ChevronRight, ChevronLeft, Menu, X,
  Timer, CircleHelp, Keyboard, Plus, Inbox, Mic, SlidersHorizontal, RotateCcw, NotebookPen, MoreHorizontal,
} from 'lucide-react'
import { CLOCK_TICK_MS, DROPDOWN_DELAY_MS, POLL_DEFAULT_MS, STALE_5_MIN_MS, STALE_LIVE_MS } from '../../constants/timings'
import './Layout.css'
// 23-11-2026 (menú personalizable): categorías y pestañas en `menuLateral.tsx`;
// orden y ocultas de cada persona en `permisos/menuPersonal.ts`.
import {
  NAV_GROUPS, PANEL_DE_CATEGORIA, EVENTO_PERSONALIZAR_MENU, PATH_NAV_KEY, getGroupLabel, getNavLabel,
  type NavGroupConfig, type NavItemConfig, type TFn,
} from './menuLateral'
import useMenuPersonal from '../../hooks/useMenuPersonal'
import { aplicarMenu } from '../../permisos/menuPersonal'
// PENDIENTE 144 (22-12-2026): «Lo esencial» del rol arriba, sus categorías y el resto en «Más».
import { esRutaEsencial, primerNivel, rutaEnMas } from '../../permisos/menuPorRol'
import { PUNTOS_DE_CORTE } from '../ui/puntosDeCorte'
import { puedeAbrir } from '../../permisos/navegacion'
import { paginaDeLaRuta } from '../../manual/indice'
import { px } from '../../utils/estilos'
import { registrarYNulo } from '../../utils/registrarFallo'
// «Mi cuaderno» (migración 202): panel de notas rápidas; el editor se carga al abrirlo.
const PanelRapido = lazy(() => import('../cuaderno/PanelRapido'))
// PENDIENTE 72 (docs/auditoria/72_CHUNK_INDEX.md, propuesta B): los paneles solo se pintan al abrirse; fuera del JS
// que se ejecuta antes de pintar (~114 KiB). Se precargan cuando el marco queda libre (`precargarPaneles`).
const cargarPaneles = {
  GlobalSearch: () => import('./GlobalSearch'),
  QuickCreateMenu: () => import('./QuickCreateMenu'),
  NexusAssistPanel: () => import('./NexusAssistPanel'),
  GlobalChatPanel: () => import('./GlobalChatPanel'),
  VoiceCommandModal: () => import('./VoiceCommandModal'),
  UserProfilePanel: () => import('./UserProfilePanel'),
  AlertsDrawer: () => import('./AlertsDrawer'),
  EditorDeMenu: () => import('./EditorDeMenu'),
}
const GlobalSearch = lazy(cargarPaneles.GlobalSearch)
const QuickCreateMenu = lazy(cargarPaneles.QuickCreateMenu)
const NexusAssistPanel = lazy(cargarPaneles.NexusAssistPanel)
const GlobalChatPanel = lazy(cargarPaneles.GlobalChatPanel)
const VoiceCommandModal = lazy(cargarPaneles.VoiceCommandModal)
const UserProfilePanel = lazy(cargarPaneles.UserProfilePanel)
const AlertsDrawer = lazy(cargarPaneles.AlertsDrawer)
const EditorDeMenu = lazy(cargarPaneles.EditorDeMenu)
let panelesPrecargados = false
/** Tras la primera carga, con el navegador libre: así el primer clic en un panel no espera a la red. */
function precargarPaneles(): void {
  if (panelesPrecargados) return
  panelesPrecargados = true
  for (const cargar of Object.values(cargarPaneles)) void cargar().catch(() => { panelesPrecargados = false })
}

// Auditoría 22-11-2026 (M2 y B1 del 04): fuera `ROUTE_LABELS` (≈20 rutas retiradas y
// literales en inglés) y `ROUTE_SECTION` en inglés/castellano. Las rutas que no están
// en el menú dicen aquí a qué grupo pertenecen y la miga sale traducida (`nav.group_*`).
const GRUPO_DE_RUTA_FUERA_DEL_MENU: Record<string, string> = {
  '/calendar': 'group_work', '/timer': 'group_work', '/timesheets': 'group_work', '/imputar': 'group_work',
  '/chat': 'group_work', '/search': 'group_work', '/inbox': 'group_work', '/pir': 'group_work',
  '/contracts-ai': 'group_business',
}

const NAV_WORKSPACE_KEY = 'contecflow_nav_workspace'
const WORKSPACE_GROUPS: Record<string, string[]> = {
  all: ['trabajo', 'proyectos', 'equipo', 'negocio', 'soporte', 'analisis', 'ia', 'configuracion'],
  work: ['trabajo'],
  projects: ['proyectos'],
  team: ['equipo'],
  business: ['negocio'],
  support: ['soporte'],
  analytics: ['analisis'],
  ai: ['ia'],
  settings: ['configuracion'],
}

// Textos del armazón: diccionarios, módulo `layout_texto` (es/en/zh).
const CLAVES_LAYOUT = ["shortcut_global_search", "shortcut_ai_assist", "shortcut_view_shortcuts", "shortcut_close_modal", "shortcut_toggle_sidebar", "shortcut_go_tasks", "shortcut_go_projects", "shortcut_go_log_hours", "shortcut_go_service_desk", "shortcuts", "keyboard_shortcuts", "shortcuts_hint", "shortcuts_hint_suffix", "close", "recent", "workspace", "workspace_all", "workspace_work", "workspace_projects", "workspace_team", "workspace_business", "workspace_support", "workspace_analytics", "workspace_ai", "workspace_settings", "global_search_title", "open_global_search", "search_placeholder", "ai_title", "open_ai", "ai_short", "active_alerts_title", "pending_approvals_title", "skip_to_content", "main_navigation", "side_menu", "expand_sidebar", "collapse_sidebar", "main_content", "open_menu"] as const

function formatTimerDisplay(seconds: number): string {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = seconds % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

interface TimerState {
  started_at: string
  paused_at?: string | null
  paused_duration_secs?: number
  total_elapsed_seconds?: number | null
  [key: string]: unknown
}

function computeTimerElapsed(timer: TimerState | null | undefined): number {
  if (!timer) return 0
  if (timer.paused_at && timer.total_elapsed_seconds != null) return timer.total_elapsed_seconds
  const startStr = timer.started_at.endsWith('Z') || timer.started_at.includes('+')
    ? timer.started_at : timer.started_at + 'Z'
  const paused = timer.paused_duration_secs || 0
  if (timer.paused_at) {
    const pausedStr = timer.paused_at.endsWith('Z') || timer.paused_at.includes('+')
      ? timer.paused_at : timer.paused_at + 'Z'
    return Math.max(0, Math.floor((new Date(pausedStr).getTime() - new Date(startStr).getTime()) / 1000) - paused)
  }
  return Math.max(0, Math.floor((Date.now() - new Date(startStr).getTime()) / 1000) - paused)
}

// Rutas del menú que son padre de otra entrada (p. ej. /settings y
// /settings/policies): se marcan solo en coincidencia exacta, para que no
// queden dos entradas activas a la vez.
const RUTAS_DEL_MENU = NAV_GROUPS.flatMap(g => g.items.map(i => i.to || '')).filter(Boolean)
const RUTAS_PADRE_DEL_MENU = new Set(RUTAS_DEL_MENU.filter(r => RUTAS_DEL_MENU.some(o => o !== r && o.startsWith(r + '/'))))

/** ⌘ solo en Mac; en Windows y Linux la tecla es Ctrl (19-11-2026). */
const ES_MAC = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent)
const SHORTCUTS = [
  { keys: ['⌘', 'K'], labelKey: 'shortcut_global_search' },
  { keys: ['Ctrl', 'I'], labelKey: 'shortcut_ai_assist' },
  { keys: ['?'], labelKey: 'shortcut_view_shortcuts' },
  { keys: ['Esc'], labelKey: 'shortcut_close_modal' },
  { keys: ['⌘', 'B'], labelKey: 'shortcut_toggle_sidebar' },
  // 23-11-2026: «G + letra» se anunciaban y no los atendía nadie; ahora sí
  // (atajosDeTeclado.ts) y solo se muestran los que el usuario puede abrir.
  { keys: ['G', 'T'], labelKey: 'shortcut_go_tasks', ruta: ATAJOS_IR.t },
  { keys: ['G', 'P'], labelKey: 'shortcut_go_projects', ruta: ATAJOS_IR.p },
  { keys: ['G', 'I'], labelKey: 'shortcut_go_log_hours', ruta: ATAJOS_IR.i },
  { keys: ['G', 'S'], labelKey: 'shortcut_go_service_desk', ruta: ATAJOS_IR.s },
] as Array<{ keys: string[]; labelKey: string; ruta?: string }>

function getSectionLabel(path: string, t: TFn | null | undefined): string | null {
  const group = NAV_GROUPS.find(g => (g.items || []).some(
    i => !i.divider && (path === i.to || path.startsWith(i.to + '/'))
  ))
  if (!group) return null
  const translated = (t && group.groupKey) ? t('nav', group.groupKey) : null
  if (translated && translated !== group.groupKey) return translated
  return group.label
}

/** Atajos de teclado. D-36 (duplicados, 30-11-2026): `Modal` del kit (foco, Esc, fondo y X
 *  los pone él); antes un `role="dialog"` propio con su trampa de foco. */
function ShortcutsModal({ onClose, text, puedeIr }: { onClose: () => void; text: Record<string, string>; puedeIr: (ruta: string) => boolean }) {
  return (
    <Modal open onClose={onClose} size="sm" title={text.keyboard_shortcuts} avisarSinGuardar={false}>
      <div className="shortcuts-grid">
        {SHORTCUTS.filter(s => !s.ruta || puedeIr(s.ruta)).map((s, i) => (
          <div key={i} className="shortcut-row">
            <span className="u-text2-sm">{text[s.labelKey]}</span>
            <div className="layo-envoltorio">
              {s.keys.map((k, j) => <span key={j} className="kbd">{k === '⌘' && !ES_MAC ? 'Ctrl' : k}</span>)}
            </div>
          </div>
        ))}
      </div>
      <div className="layo-pie-menu">
        {text.shortcuts_hint} <span className="kbd">?</span> {text.shortcuts_hint_suffix}
      </div>
    </Modal>
  )
}

interface NavItemProps {
  item: NavItemConfig
  collapsed?: boolean
  alertCount?: number
  approvalCount?: number
  t?: TFn | null
}

// 16-11-2026: fuera la estrella de favoritos. Guardaba la ruta, pero la sección
// de favoritos solo se pintaba dentro de un grupo `single` que ya no existe:
// marcar no tenía ningún efecto visible. El buscador global (⌘K) cubre el acceso
// rápido.
function NavItem({ item, collapsed, alertCount, approvalCount, t }: NavItemProps) {
  const { unread: chatUnread } = useChatRealtime()
  const badge = (item.to === '/alerts' ? alertCount
              : item.to === '/approvals' ? approvalCount
              : item.to === '/chat' ? chatUnread
              : 0) ?? 0
  // 24-11-2026: el contador del kit (mismos tonos que la barra superior).
  const tonoBadge: TonoDeContador = item.to === '/approvals' ? 'aviso'
                   : item.to === '/chat' ? 'acento'
                   : 'peligro'
  const displayLabel = getNavLabel(item.to || '', item.label, t)
  return (
    <div className="layo-contenedor-relativo">
      {/* Verificación 16-11-2026: el nombre se cortaba («Flujos de estado de
          proyecto») y /settings seguía marcado en /settings/*. Ahora el nombre
          pasa a dos líneas si no cabe (nunca se corta, en ningún idioma) y una
          ruta que es padre de otra entrada del menú solo se marca exacta. */}
      <NavLink to={item.to || '#'} title={displayLabel} aria-label={displayLabel}
        end={RUTAS_PADRE_DEL_MENU.has(item.to || '')}
        className={({ isActive }) => [
          'nav-enlace',
          collapsed ? 'nav-enlace--plegado' : '',
          isActive ? 'nav-enlace--activo' : '',
        ].filter(Boolean).join(' ')}
      >
        <span className="layo-icono-fijo">
          {item.icon}
          {collapsed && <Contador n={badge} tono={tonoBadge} punto className="layo-marca-punto" />}
        </span>
        {!collapsed && <span className="layo-etiqueta-elemento">{displayLabel}</span>}
        {!collapsed && <Contador n={badge} tono={tonoBadge} />}
      </NavLink>
    </div>
  )
}

interface NavGroupProps {
  group: NavGroupConfig
  collapsed?: boolean
  alertCount?: number
  approvalCount?: number
  t?: TFn | null
  /** Panel de la categoría, si la persona puede abrirlo (`PANEL_DE_CATEGORIA`). */
  panel?: string
  /** Acordeón: solo un grupo abierto a la vez (lo decide `Layout`). */
  open: boolean
  onToggle: () => void
  onActive: () => void
}

// 23-11-2026 (menú personalizable): con panel, el icono y el nombre de la
// categoría llevan a su panel y la flecha despliega; sin panel, como antes (el
// nombre despliega). Plegado: un icono por categoría (al panel, o abre el
// desplegable si no tiene) y el desplegable sale al pasar el ratón o con el
// foco; con el teclado, → o ↓ entran en él, ↑/↓ recorren, Esc/←/Tab vuelven.
function NavGroup({ group, collapsed, alertCount, approvalCount, t, panel, open, onToggle, onActive }: NavGroupProps) {
  const location = useLocation()
  const { t: traducir } = useAppLang()
  const isAnyChildActive = group.items.filter(i => !i.divider).some(
    i => location.pathname === i.to || location.pathname.startsWith(i.to + '/')
  )
  const enPanel = !!panel && (location.pathname === panel || location.pathname.startsWith(panel + '/'))
  const [hoverOpen, setHoverOpen] = useState<boolean>(false)
  const [hoverTop, setHoverTop] = useState<number>(0)
  const groupRef = useRef<HTMLDivElement | null>(null)
  const flyoutRef = useRef<HTMLDivElement | null>(null)
  const hoverTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Al navegar a una pantalla de este grupo, se abre (y se cierran los demás).
  useEffect(() => { if (isAnyChildActive || enPanel) onActive() }, [isAnyChildActive, enPanel]) // eslint-disable-line react-hooks/exhaustive-deps -- `onActive` es una función nueva en cada render del padre; solo cuenta entrar en el grupo
  useEffect(() => () => { if (hoverTimer.current) clearTimeout(hoverTimer.current) }, [])

  // Ya filtrados por permiso y por el menú de la persona en `Layout`.
  const visibleItems = group.items
  const realVisible = visibleItems.filter(i => !i.divider)
  if (realVisible.length === 0) return null

  const groupLabel = getGroupLabel(group, t)
  const idDesplegable = `nav-flyout-${group.id}`

  const abrir = () => {
    if (!collapsed) return
    if (hoverTimer.current) clearTimeout(hoverTimer.current)
    const rect = groupRef.current?.getBoundingClientRect()
    if (rect) setHoverTop(rect.top)
    setHoverOpen(true)
  }
  const cerrarLuego = () => {
    if (!collapsed) return
    hoverTimer.current = setTimeout(() => setHoverOpen(false), DROPDOWN_DELAY_MS)
  }
  const dentro = (n: EventTarget | null) =>
    n instanceof Node && (!!groupRef.current?.contains(n) || !!flyoutRef.current?.contains(n))
  const enlaces = () => Array.from(flyoutRef.current?.querySelectorAll<HTMLElement>('a[href]') ?? [])
  const disparador = () => groupRef.current?.querySelector<HTMLElement>('[data-disparador]')
  const entrar = () => { abrir(); requestAnimationFrame(() => enlaces()[0]?.focus()) }
  const alTeclado = (e: React.KeyboardEvent) => {
    if (!collapsed) return
    const lista = enlaces()
    const i = lista.indexOf(document.activeElement as HTMLElement)
    if (e.key === 'Escape' && hoverOpen) { setHoverOpen(false); disparador()?.focus(); return }
    if (i === -1 && (e.key === 'ArrowRight' || e.key === 'ArrowDown')) { e.preventDefault(); entrar(); return }
    if (i >= 0 && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      e.preventDefault()
      lista[(i + (e.key === 'ArrowDown' ? 1 : -1) + lista.length) % lista.length]?.focus()
      return
    }
    if (i >= 0 && (e.key === 'ArrowLeft' || e.key === 'Tab')) { e.preventDefault(); setHoverOpen(false); disparador()?.focus() }
  }
  const alSalirElFoco = (e: React.FocusEvent) => { if (!dentro(e.relatedTarget)) setHoverOpen(false) }

  if (collapsed) {
    const conAviso = realVisible.some(i => (i.to === '/alerts' && (alertCount ?? 0) > 0) || (i.to === '/approvals' && (approvalCount ?? 0) > 0))
    const claseIcono = ['nav-enlace', 'nav-enlace--plegado', 'nav-cat-plegada__icono',
      (isAnyChildActive || enPanel) ? 'nav-enlace--activo' : ''].filter(Boolean).join(' ')
    const icono = (
      <span className="layo-icono-fijo">
        {group.icon}
        <Contador n={conAviso ? 1 : 0} tono="peligro" punto className="layo-marca-punto" />
      </span>
    )
    return (
      <div ref={groupRef} className="layo-grupo-plegado nav-cat-plegada"
        onPointerEnter={abrir} onPointerLeave={cerrarLuego}>
        {panel ? (
          <NavLink to={panel} data-disparador="" className={claseIcono} title={groupLabel}
            aria-label={traducir('menu_personal.ir_al_panel', { nombre: groupLabel })}
            aria-haspopup="true" aria-expanded={hoverOpen} aria-controls={hoverOpen ? idDesplegable : undefined}
            onKeyDown={alTeclado} onFocus={abrir} onBlur={alSalirElFoco}>
            {icono}
          </NavLink>
        ) : (
          <IconButton data-disparador="" ariaLabel={groupLabel} className={claseIcono}
            aria-haspopup="true" aria-expanded={hoverOpen} aria-controls={hoverOpen ? idDesplegable : undefined}
            onClick={entrar} onKeyDown={alTeclado} onFocus={abrir} onBlur={alSalirElFoco}>
            {icono}
          </IconButton>
        )}
        {/* 19-11-2026: en un portal al <body>. Dentro de la barra lateral quedaba en su
            capa y lo tapaban columnas de las páginas (p. ej. la del chat). */}
        {hoverOpen && createPortal(
          <div ref={flyoutRef} id={idDesplegable} role="group" aria-label={groupLabel}
            className="nav-hover-preview layo-vista-previa-menu layout-posicion-superior" style={{ '--layout-top': px(hoverTop - 4) } as CSSProperties}
            onPointerEnter={abrir} onPointerLeave={cerrarLuego}
          >
            <div className="nav-hover-title">{groupLabel}</div>
            {realVisible.map(item => {
              const itemLabel = getNavLabel(item.to || '', item.label, t)
              return (
              <NavLink key={item.to} to={item.to || '#'} onClick={() => setHoverOpen(false)} onKeyDown={alTeclado} onBlur={alSalirElFoco}
                className={({ isActive }) => `nav-hover-item${isActive ? ' nav-hover-item--activo' : ''}`}
              >
                <span className="layo-icono-elemento">{item.icon}</span>
                <span>{itemLabel}</span>
              </NavLink>
              )
            })}
          </div>,
          document.body,
        )}
      </div>
    )
  }

  const lista = (
    <div className={`layo-grupo-desplegable ${open ? 'layout-grupo-desplegado' : 'layout-grupo-plegado'}`} id={`nav-group-${group.id}`}>
      <div className="layo-contenido-plegable">
        <div className="layo-lista-elementos">
          {visibleItems.map((item, idx) =>
            item.divider
              ? <div key={'div-' + idx} className="layo-separador-menu" />
              : <NavItem key={item.to} item={item} collapsed={false} alertCount={alertCount} approvalCount={approvalCount} t={t} />
          )}
        </div>
      </div>
    </div>
  )

  if (!panel) {
    return (
      <div className="layo-elemento-con-margen">
        <IconButton ariaLabel={String(groupLabel)} title={String(groupLabel)} className={`layo-boton-grupo ${isAnyChildActive ? 'layout-icono-activo' : 'layout-icono-apagado'}`} onClick={onToggle} aria-expanded={open} aria-controls={`nav-group-${group.id}`}
        >
          <span className="layo-icono-grupo">{group.icon}</span>
          <span className="u-flex1">{groupLabel}</span>
          {!open && realVisible.length > 0 && (
            <span className="layo-contador">{realVisible.length}</span>
          )}
          <ChevronRight size={12} className={`layout-chevron-grupo ${open ? 'layout-chevron-abierto' : 'layout-chevron-cerrado'}`} />
        </IconButton>
        {lista}
      </div>
    )
  }

  return (
    <div className="layo-elemento-con-margen">
      <div className={`nav-cat ${isAnyChildActive || enPanel ? 'nav-cat--activa' : ''}`}>
        {/* 24-11-2026: el nombre del grupo pliega y despliega igual que la flecha.
            Desplegado: pliega sin navegar. Plegado: despliega y abre su panel
            (que además sigue en la lista como «Panel de …»). */}
        <NavLink to={panel} end className="nav-cat__enlace" title={traducir('menu_personal.ir_al_panel', { nombre: groupLabel })}
          aria-expanded={open} aria-controls={`nav-group-${group.id}`}
          onClick={e => { if (open) e.preventDefault(); onToggle() }}>
          <span className="layo-icono-grupo">{group.icon}</span>
          <span className="u-flex1">{groupLabel}</span>
        </NavLink>
        {!open && <span className="layo-contador">{realVisible.length}</span>}
        <IconButton ariaLabel={traducir(open ? 'menu_personal.plegar' : 'menu_personal.desplegar', { nombre: groupLabel })}
          aria-expanded={open} aria-controls={`nav-group-${group.id}`} className="nav-cat__flecha" onClick={onToggle}>
          <ChevronRight size={12} className={`layout-chevron-grupo ${open ? 'layout-chevron-abierto' : 'layout-chevron-cerrado'}`} />
        </IconButton>
      </div>
      {lista}
    </div>
  )
}

interface ActiveTimer {
  project_id?: string | number
  task_id?: string | number
  project_name?: string
  task_name?: string
  started_at?: string
  paused_at?: string | null
  paused_duration_secs?: number
  total_elapsed_seconds?: number | null
  [key: string]: unknown
}

interface AuthUser {
  id?: string | number
  full_name?: string
  email?: string
  role?: string
  avatar_url?: string
  [key: string]: unknown
}

interface TopAppBarProps {
  onSearchOpen: () => void
  onAiToggle: () => void
  aiOpen: boolean
  onChatToggle: () => void
  chatOpen: boolean
  chatUnread: number
  user: AuthUser | null | undefined
  onProfileOpen: () => void
  onLogout: () => void
  alertCount?: number
  approvalCount?: number
  t?: TFn | null
  allNavItems: NavItemConfig[]
  text: Record<string, string>
  activeTimer: ActiveTimer | null | undefined
  timerElapsed: number
  onAlertsOpen: () => void
  onQuickCreate: () => void
  onVoiceOpen: () => void
  onNotebookToggle: () => void
  notebookOpen: boolean
  /** 13-12-2026: botón del menú (solo ≤1024 px), primero de la barra; antes flotaba fijo y tapaba la barra y la banda del MFA. */
  botonMenu?: React.ReactNode
}

function TopAppBar({ onSearchOpen, onAiToggle, aiOpen, onChatToggle, chatOpen, chatUnread, user, onProfileOpen, onLogout, alertCount, approvalCount, t, allNavItems, text, activeTimer, timerElapsed, onAlertsOpen: _onAlertsOpen, onQuickCreate, onVoiceOpen, onNotebookToggle, notebookOpen, botonMenu }: TopAppBarProps) {
  const { puede } = useAuth()
  const { t: traducir } = useAppLang()
  const location = useLocation()
  const grupoFuera = GRUPO_DE_RUTA_FUERA_DEL_MENU[location.pathname]
  const section = getSectionLabel(location.pathname, t) || (grupoFuera && t ? t('nav', grupoFuera) : null)
  const currentNavItem = allNavItems
    .filter(i => location.pathname === i.to || location.pathname.startsWith((i.to || '') + '/'))
    .sort((a, b) => (b.to || '').length - (a.to || '').length)[0]

  // Resolve project name for /projects/:id breadcrumb
  const projectIdMatch = location.pathname.match(/^\/projects\/([^/]+)$/)
  const projectId = projectIdMatch?.[1]
  const { data: breadcrumbProject } = useQuery({
    queryKey: ['breadcrumb-project', projectId],
    queryFn: () => projectsApi.get(projectId as string).then(r => r.data),
    enabled: !!projectId,
    staleTime: STALE_5_MIN_MS,
  })

  const { data: timerProject } = useQuery({
    queryKey: ['topbar-timer-project', activeTimer?.project_id],
    queryFn: () => projectsApi.get(activeTimer?.project_id as string).then(r => r.data),
    enabled: !!activeTimer?.project_id && !activeTimer?.project_name,
    staleTime: STALE_5_MIN_MS,
  })

  const { data: timerTask } = useQuery({
    queryKey: ['topbar-timer-task', activeTimer?.task_id],
    queryFn: () => tasksApi.get(activeTimer?.task_id as string).then(r => r.data),
    enabled: !!activeTimer?.task_id && !activeTimer?.task_name,
    staleTime: STALE_5_MIN_MS,
  })

  const topbarProjectLabel = activeTimer?.project_name || timerProject?.name || (activeTimer?.project_id && t ? t('layout_texto', 'proyecto') : null)
  const topbarTaskLabel = activeTimer?.task_name || timerTask?.title || (activeTimer?.task_id && t ? t('layout_texto', 'tarea') : null)
  const topbarTimerSubtitle = topbarTaskLabel ? `${topbarProjectLabel} · ${topbarTaskLabel}` : topbarProjectLabel

  const breadcrumbs = useMemo(() => {
    const items: { label: string; to: string | null }[] = []
    const pathname = location.pathname || '/'
    const segments = pathname.split('/').filter(Boolean)

    if (section) {
      items.push({ label: section, to: null })
    }

    if (currentNavItem) {
      const baseLabel = getNavLabel(currentNavItem.to || '', currentNavItem.label, t)
      const isExactBase = pathname === currentNavItem.to
      // 13-12-2026: si la sección y la pantalla se llaman igual («Configuración › Configuración › Divisas»), una sola.
      if (section && baseLabel === section) items.pop()
      items.push({ label: baseLabel, to: isExactBase ? null : (currentNavItem.to ?? null) })

      if (!isExactBase) {
        const baseSegments = (currentNavItem.to || '').split('/').filter(Boolean)
        const extraSegments = segments.slice(baseSegments.length)
        let accPath = currentNavItem.to || ''

        extraSegments.forEach((seg, idx) => {
          accPath += `/${seg}`
          const isLast = idx === extraSegments.length - 1
          const isIdLike = /^\d+$/.test(seg) || /^[0-9a-fA-F-]{8,}$/.test(seg)
          let label = isIdLike ? (t ? t('layout_texto', 'detalle') : seg) : decodeURIComponent(seg).replace(/-/g, ' ')
          // Use real project name when on /projects/:id
          // 18-11-2026: /settings/<seccion> → nombre de la sección del catálogo de Configuración.
          if (t && currentNavItem?.to === '/settings' && idx === 0) label = t('ajustes', `s_${seg.replace(/-/g, '_')}`)
          if (isIdLike && currentNavItem?.to === '/projects' && breadcrumbProject?.name) {
            label = breadcrumbProject.name
          }
          items.push({ label, to: isLast ? null : accPath })
        })
      }

      return items
    }

    // El manual: su página ya se llama como el título; la miga no repite el trozo de la dirección.
    if (t && segments[0] === 'ayuda') return [{ label: t('ayuda', 'titulo'), to: segments.length > 1 ? '/ayuda' : null }]

    if (!segments.length) {
      items.push({ label: t ? t('layout_texto', 'inicio') : '/', to: null })
      return items
    }

    let accPath = ''
    segments.forEach((seg, idx) => {
      accPath += `/${seg}`
      const isLast = idx === segments.length - 1
      const isIdLike = /^\d+$/.test(seg) || /^[0-9a-fA-F-]{8,}$/.test(seg)
      // 13-12-2026: una ruta fuera del menú con nombre propio (p. ej. /imputar → «Registrar horas») se nombra por
      // su clave de navegación; antes salía el trozo de la URL («imputar»).
      const label = isIdLike ? (t ? t('layout_texto', 'detalle') : seg)
        : PATH_NAV_KEY[accPath] ? getNavLabel(accPath, decodeURIComponent(seg).replace(/-/g, ' '), t)
        : decodeURIComponent(seg).replace(/-/g, ' ')
      items.push({ label, to: isLast ? null : accPath })
    })
    return items
  }, [location.pathname, section, currentNavItem, t, breadcrumbProject])

  const paginaDeAyuda = paginaDeLaRuta(location.pathname, p => !p.capacidad || puede(p.capacidad))

  return (
    <div className="app-topbar" role="banner">
      {botonMenu}
      <Breadcrumbs items={breadcrumbs.map(({ label, to }) => ({ label, to: to ?? undefined }))} />
      <div className="app-topbar-center">
        <Pulsable onClick={onSearchOpen} title={text.global_search_title} aria-label={text.open_global_search} className="layo-buscador-barra">
          <Search size={12} />
          <span className="app-topbar-texto u-flex1">{text.search_placeholder}</span>
          <span className="app-topbar-texto layo-atajo-teclado">⌘K</span>
        </Pulsable>
      </div>
      <div className="app-topbar-right">
        <IconButton onClick={onQuickCreate} variante="caja"
          title={traducir('layout.crear_nuevo')}
          ariaLabel={traducir('layout.crear_nuevo_2')}
          className="layo-boton-crear"
        >
          <Plus />
        </IconButton>
        <Pulsable className={`layo-boton-accion-menu layout-boton-redondeado layout-boton-ia${aiOpen ? ' layout-boton-ia--activo' : ''}`} onClick={onAiToggle} title={text.ai_title} aria-label={text.open_ai} aria-pressed={aiOpen}>
          <Brain size={14} />
          <span className="app-topbar-texto">{text.ai_short}</span>
        </Pulsable>
        {/* I25: Voice command modal — accesible desde cualquier página */}
        <IconButton
          onClick={onVoiceOpen}
          title={traducir('layout.comando_de_voz_imputar_crear_ticket_tarea')}
          ariaLabel={traducir('layout.abrir_comando_de_voz')}
          variante="caja"
          className="layo-boton-voz"
        >
          <Mic />
        </IconButton>
        {/* 24-11-2026: contadores de la barra con el componente del kit (color del tono y número al lado). */}
        <BotonConContador icono={<MessageSquare aria-hidden />} contador={chatUnread} tono="acento" activo={chatOpen}
          onClick={onChatToggle} aria-pressed={chatOpen}
          ariaLabel={chatUnread > 0 ? traducir('layoutshell.abrir_chat_sin_leer', { n: chatUnread }) : traducir('layoutshell.abrir_chat')} />
        {/* PENDIENTE 82: el manual por la página de la pantalla actual; en otra pestaña, para seguir los pasos al lado. */}
        {user && (
          <NavLink to={`/ayuda/${paginaDeAyuda ?? ''}`} target="_blank" rel="noreferrer" title={traducir('ayuda.abrir_titulo')} aria-label={traducir('ayuda.abrir_titulo')}
            className="layo-elemento-menu layout-boton-redondeado layout-borde-dinamico layout-enlace-inactivo">
            <CircleHelp size={14} aria-hidden />
          </NavLink>
        )}
        {/* Campana de avisos sin leer (16-11-2026): contador y panel con los últimos. */}
        {user && <CampanaDeAvisos />}
        {/* 19-11-2026: Calendario y Chat salen del menú lateral y quedan como iconos
            de la barra superior (como la campana), visibles desde cualquier pantalla. */}
        {user && puedeAbrir('/calendar', puede) && (
          <NavLink to="/calendar" title={traducir('layoutshell.abrir_calendario')} aria-label={traducir('layoutshell.abrir_calendario')}
            className={({ isActive }) => `layo-elemento-menu layout-boton-redondeado layout-borde-dinamico ${isActive ? 'layout-enlace-activo' : 'layout-enlace-inactivo'}`}>
            <Calendar size={14} aria-hidden />
          </NavLink>
        )}
        {/* «Mi cuaderno» (migración 202): notas rápidas desde cualquier pantalla. */}
        {user && puede('cuaderno.usar') && (
          <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: conmutador del cuaderno en el cromo de la barra superior */ className={`layo-elemento-menu layout-boton-redondeado layout-borde-dinamico ${notebookOpen ? 'layout-enlace-activo' : 'layout-enlace-inactivo'}`} onClick={onNotebookToggle}
            title={traducir('layoutshell.abrir_cuaderno')} aria-label={traducir('layoutshell.abrir_cuaderno')} aria-pressed={notebookOpen}>
            <NotebookPen size={14} aria-hidden />
          </Pulsable>
        )}
        {activeTimer && !activeTimer.paused_at && (
          <NavLink to="/timer"
            title={topbarTimerSubtitle ? traducir('layoutshell.cronometro_activo', { detalle: topbarTimerSubtitle }) : traducir('layoutshell.cronometro_activo_gestionar')} className="layout-enlace-menu"
          >
            <span className="layo-punto-conexion" />
            <Timer size={12} />
            <span className="u-mono">{formatTimerDisplay(timerElapsed)}</span>
            {topbarTimerSubtitle && (
              <span className="layo-nombre-usuario-truncado">
                {topbarTimerSubtitle}
              </span>
            )}
          </NavLink>
        )}
        {/* Pendientes de la bandeja (alertas + aprobaciones). Icono de bandeja:
            la campana es la de avisos sin leer, justo antes. */}
        {(() => {
          const total = (alertCount || 0) + (approvalCount || 0)
          if (total === 0) return null
          return (
            <BotonConContador to="/inbox" icono={<Inbox aria-hidden />} contador={total}
              tono={(alertCount || 0) > 0 ? 'peligro' : 'aviso'}
              ariaLabel={traducir('layoutshell.bandeja_pendientes', { n: total })} />
          )
        })()}
        {user && <SelectorDeEmpresa />}
        {user && (
          <div className="layo-perfil-barra app-topbar-perfil"
          >
            <Pulsable onClick={onProfileOpen} title={user.full_name} className="layo-boton-perfil">
              <Avatar name={user.full_name} size={24} url={undefined} />
              <span className="app-topbar-texto layo-texto-barra-superior">
                {user.full_name}
              </span>
            </Pulsable>
            {/* 30-11-2026 (punto 11 de diseño): la caja de acciones del kit, igual que los botones de la barra (antes
                una caja propia con borde alrededor del perfil y un botón con color al pasar escrito a mano). */}
            <IconButton variante="caja" onClick={onLogout} ariaLabel={t ? t('nav', 'logout') : ''}>
              <LogOut />
            </IconButton>
          </div>
        )}
      </div>
    </div>
  )
}

export default function Layout({ children }: { children?: React.ReactNode }) {
  const appName = useAppName()
  const logotipoSubido = useLogotipo()   // PENDIENTE 96: el subido en Ajustes › Marca (misma consulta que el nombre)
  // PENDIENTE 166: si el fichero no está en el almacén, el icono del producto en vez de una imagen rota.
  const [logotipoRoto, setLogotipoRoto] = useState<string | null>(null)
  const logotipo = logotipoSubido === logotipoRoto ? undefined : logotipoSubido
  const { user, logout, puede, canOpen = () => true } = useAuth()
  const navigate = useNavigate()
  const { prefs, save } = useUserPreferences()
  const { t, setCustomTranslations } = useAppLang()
  useConfirmarCorreo()   // PENDIENTE 55: enlace de confirmación del correo nuevo

  // Revisión 2026-11: el idioma elegido se guarda en el servidor (antes no se
  // guardaba nunca), y las traducciones que personaliza el administrador se
  // leen de la empresa (antes solo existían en su navegador).
  useEffect(() => {
    const guardar = (e: Event) => {
      const code = (e as CustomEvent<{ lang?: string }>).detail?.lang
      if (code) save({ language: code })
    }
    window.addEventListener(EVENTO_IDIOMA_ELEGIDO, guardar)
    return () => window.removeEventListener(EVENTO_IDIOMA_ELEGIDO, guardar)
  }, [save])
  const { data: traduccionesDeLaEmpresa } = useQuery({
    queryKey: ['app-translations'],
    queryFn: () => armazonApi.traduccionesDeLaApp().then(r => r.data),
    enabled: !!user, staleTime: STALE_5_MIN_MS, retry: false,
  })
  useEffect(() => {
    if (traduccionesDeLaEmpresa) setCustomTranslations(traduccionesDeLaEmpresa as Record<string, Record<string, unknown>>)
  }, [traduccionesDeLaEmpresa, setCustomTranslations])
  const text = useMemo<Record<string, string>>(
    () => Object.fromEntries(CLAVES_LAYOUT.map(k => [k, t(`layout_texto.${k}`)])),
    [t],
  )
  const { alertCount, approvalCount } = useNotificationBadges()
  const { unread: chatUnread } = useChatRealtime()

  // La densidad la aplica useUserPreferences (applyDensity), un solo sitio.

  const location = useLocation()
  // Auditoría 2026-11: acordeón. Abrir un grupo del menú cierra los demás.
  const [openGroup, setOpenGroup] = useState<string | null>(null)

  // Auditoría 2026-11: los módulos que cierra el rol desaparecen del menú.
  // 19-11-2026 (matriz de permisos): un elemento se ve si su ruta está permitida
  // en `permisos/navegacion.ts`, la misma declaración que protege la ruta.
  const navGroups = useMemo(() => NAV_GROUPS.map(g => ({
    ...g, items: (g.items || []).filter(i => i.divider || !i.to || (canOpen(i.to) && puedeAbrir(i.to, puede))),
  })), [canOpen, puede])
  const allNavItems = useMemo(() => navGroups.flatMap(g => g.items || []).filter(i => !i.divider), [navGroups])

  const [collapsed, setCollapsed] = useState<boolean>(false)
  const [mobileOpen, setMobileOpen] = useState<boolean>(false)
  // Menú personalizable (23-11-2026): orden y pestañas ocultas de la persona (o de su rol).
  // Se aplica DESPUÉS del filtro por permisos: ocultar no quita ni da permisos, y las
  // migas, la búsqueda ⌘K y las rutas siguen usando el menú completo permitido.
  const menuPersonal = useMenuPersonal()
  const [personalizando, setPersonalizando] = useState<boolean>(false)
  const gruposDelMenu = useMemo(() => aplicarMenu(navGroups, menuPersonal.efectivo), [navGroups, menuPersonal.efectivo])
  // PENDIENTE 144: con «Todo» y la barra ancha, a primer nivel solo «Lo esencial» del rol, sus categorías y «Más».
  const niveles = useMemo(() => primerNivel(gruposDelMenu, user?.role), [gruposDelMenu, user?.role])
  const enEsencial = esRutaEsencial(location.pathname, niveles.esenciales)
  const enMas = !enEsencial && rutaEnMas(location.pathname, niveles.mas)
  const [masAbierto, setMasAbierto] = useState<boolean>(false)
  useEffect(() => { if (enMas) setMasAbierto(true) }, [enMas])
  const panelDe = (id?: string): string | undefined => {
    const p = id ? PANEL_DE_CATEGORIA[id] : undefined
    return p && canOpen(p) && puedeAbrir(p, puede) ? p : undefined
  }
  useEffect(() => {
    const abrir = () => {
      setPersonalizando(true); setCollapsed(false)
      if (window.innerWidth <= PUNTOS_DE_CORTE.portatil) setMobileOpen(true)
    }
    window.addEventListener(EVENTO_PERSONALIZAR_MENU, abrir)
    return () => window.removeEventListener(EVENTO_PERSONALIZAR_MENU, abrir)
  }, [])
  const swipeHandlers = useSwipeGesture({
    onSwipeRight: () => setMobileOpen(true),
    onSwipeLeft:  () => setMobileOpen(false),
  })
  // Auditoría 2026-11: un solo panel de la barra abierto a la vez. Abrir uno
  // (búsqueda, IA, chat, perfil, atajos, alertas, crear, voz) cierra el resto.
  const [panel, setPanel] = useState<string | null>(null)
  const setters = useMemo(() => {
    const de = (id: string) => (v: boolean | ((actual: boolean) => boolean)) =>
      setPanel(p => {
        const actual = p === id
        const nuevo = typeof v === 'function' ? v(actual) : v
        return nuevo ? id : (actual ? null : p)
      })
    return { search: de('search'), ai: de('ai'), chat: de('chat'), profile: de('profile'),
      shortcuts: de('shortcuts'), alerts: de('alerts'), quick: de('quick'), voice: de('voice'), notebook: de('notebook') }
  }, [])
  const searchOpen = panel === 'search', setSearchOpen = setters.search
  const aiOpen = panel === 'ai', setAiOpen = setters.ai
  const chatOpen = panel === 'chat', setChatOpen = setters.chat
  const profileOpen = panel === 'profile', setProfileOpen = setters.profile
  const shortcutsOpen = panel === 'shortcuts', setShortcutsOpen = setters.shortcuts
  const alertsDrawerOpen = panel === 'alerts', setAlertsDrawerOpen = setters.alerts
  const quickCreateOpen = panel === 'quick', setQuickCreateOpen = setters.quick
  const voiceOpen = panel === 'voice', setVoiceOpen = setters.voice
  const notebookOpen = panel === 'notebook', setNotebookOpen = setters.notebook
  const [workspace, setWorkspace] = useState<string>(() => { try { return localStorage.getItem(NAV_WORKSPACE_KEY) || 'all' } catch { return 'all' } })
  const [timerElapsed, setTimerElapsed] = useState<number>(0)

  // PENDIENTE 15 (06-12-2026): el cronómetro ya no se sondea cada 5 s desde todas las pantallas. El servidor avisa
  // por el WebSocket de avisos (`type: 'timer'`) al empezar, pausar, reanudar, parar o descartar (desde cualquier
  // pestaña, dispositivo o el MCP); solo si el socket no está abierto se pregunta cada minuto.
  const qc = useQueryClient()
  const alAvisoDeCronometro = useCallback((m: MensajeDeAvisos) => {
    if (m.type === 'timer') void qc.invalidateQueries({ queryKey: ['timer-current'] })
  }, [qc])
  const cronometroEnVivo = useAvisosEnVivo(!!user, alAvisoDeCronometro)
  // PENDIENTE 72: el cronómetro de la barra espera a que la pantalla tenga sus datos (src/lib/marcoDiferido.ts).
  const marcoAbierto = useMarcoAbierto()
  const { data: activeTimer } = useQuery<ActiveTimer | null>({
    queryKey: ['timer-current'],
    enabled: marcoAbierto,
    // Accesorio: sin cronómetro legible la barra no lo pinta; el fallo queda en la consola (una vez: se sondea).
    queryFn: () => imputationsApi.timerCurrent().then(r => r.data as unknown as ActiveTimer | null).catch(registrarYNulo('barra: cronómetro', { unaVez: true })),
    refetchInterval: cronometroEnVivo ? false : POLL_DEFAULT_MS,
    retry: false,
    staleTime: STALE_LIVE_MS,
  })
  // PENDIENTE 72: con la pantalla ya pintada, los paneles se bajan en segundo plano.
  useEffect(() => {
    if (!marcoAbierto || !user) return
    const id = setTimeout(precargarPaneles, 0)
    return () => clearTimeout(id)
  }, [marcoAbierto, user])

  useEffect(() => {
    if (!activeTimer || activeTimer.paused_at) {
      setTimerElapsed(activeTimer?.total_elapsed_seconds ?? 0)
      return undefined
    }
    const tick = () => setTimerElapsed(computeTimerElapsed(activeTimer as TimerState))
    tick()
    const id = setInterval(tick, CLOCK_TICK_MS)
    return () => clearInterval(id)
  }, [activeTimer])
  const [isOverlayNav, setIsOverlayNav] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false
    return window.innerWidth <= PUNTOS_DE_CORTE.portatil
  })

  useEffect(() => {
    try { localStorage.setItem(NAV_WORKSPACE_KEY, workspace) } catch { /* accesorio: almacenamiento bloqueado */ }
    // Un workspace concreto abre su grupo; en «Todo» manda el acordeón (uno a
    // la vez: el de la pantalla actual, o el que abra el usuario).
    if (workspace !== 'all') setOpenGroup(WORKSPACE_GROUPS[workspace]?.[0] ?? null)
  }, [workspace])

  useEffect(() => {
    const handleResize = () => {
      const width = window.innerWidth
      setCollapsed(width < PUNTOS_DE_CORTE.escritorio)
      setIsOverlayNav(width <= PUNTOS_DE_CORTE.portatil)
      if (width > PUNTOS_DE_CORTE.portatil) setMobileOpen(false)
    }
    handleResize()
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [])

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname])

  useEffect(() => {
    if (!isOverlayNav) return undefined
    // PENDIENTE 94 (E): el bloqueo del desplazamiento con el menú móvil abierto es una clase en <body>, no un estilo desde JS.
    document.body.classList.toggle('layout-sin-desplazamiento', mobileOpen)
    return () => {
      document.body.classList.remove('layout-sin-desplazamiento')
    }
  }, [isOverlayNav, mobileOpen])

  const secuenciaIr = useRef(crearSecuenciaIr())
  const puedeIrA = (ruta: string) => canOpen(ruta) && puedeAbrir(ruta, puede)
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const isInput = esCampoDeTexto(e.target)
      const tecla = (e.key || '').toLowerCase()
      if ((e.metaKey || e.ctrlKey) && tecla === 'k') { e.preventDefault(); setSearchOpen(o => !o); return }
      if ((e.metaKey || e.ctrlKey) && tecla === 'i') { e.preventDefault(); setAiOpen(o => !o); return }
      if ((e.metaKey || e.ctrlKey) && tecla === 'b') { e.preventDefault(); setCollapsed(c => !c); return }
      if (e.key === 'Escape') { setPersonalizando(false); setSearchOpen(false); setAiOpen(false); setShortcutsOpen(false); setProfileOpen(false); setMobileOpen(false); return }
      if (!isInput && e.key === '?') { e.preventDefault(); setShortcutsOpen(o => !o); return }
      // «G + letra» (23-11-2026): fuera de campos de texto, sin modificadores y
      // solo hacia lo que el usuario puede abrir (mismas reglas que el menú).
      if (!isInput && !e.metaKey && !e.ctrlKey && !e.altKey) {
        const r = secuenciaIr.current(tecla)
        if (r?.tipo === 'ir' && canOpen(r.ruta) && puedeAbrir(r.ruta, puede)) {
          e.preventDefault()
          setShortcutsOpen(false)
          navigate(r.ruta)
        }
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [setSearchOpen, setAiOpen, setShortcutsOpen, setProfileOpen, navigate, canOpen, puede])

  const _currentDensity = prefs?.ui_density || 'normal'
  const _setDensity = (d: string) => save({ ui_density: d })

  // «Entrar como» (soporte de plataforma): aviso permanente y salida. La cookie de
  // refresco sigue siendo la del superadmin, así que refrescar le devuelve su sesión.
  const suplantadoPor = typeof user?.impersonated_by === 'string' ? user.impersonated_by : null
  async function salirDeSuplantacion() {
    try { await armazonApi.renovarSesion() } finally { window.location.href = '/settings/organizations' /* recarga completa a propósito: cambia la sesión */ }
  }

  return (
    <div className="layo-estructura-pagina">
      <a href="#main-content" className="skip-nav">{text.skip_to_content}</a>
      {suplantadoPor && (
        <div role="alert" className="layo-banner-fijo">
          <span>{t('layoutshell.suplantando', { nombre: user?.full_name ?? user?.email ?? '', soporte: suplantadoPor })}</span>
          <Pulsable onClick={() => { void salirDeSuplantacion() }} className="layo-boton-contraste">
            {t('layoutshell.salir')}
          </Pulsable>
        </div>
      )}

      <aside aria-label={text.main_navigation} role="navigation"
        id="mobile-primary-nav"
        className={`${mobileOpen ? 'mobile-open' : ''} layout-barra-lateral ${collapsed && !isOverlayNav ? 'layout-barra-lateral-estrecha' : 'layout-barra-lateral-ancha'} ${isOverlayNav ? 'layout-nav-superpuesta' : 'layout-nav-fija'}`}
      >
        {/* Logo row */}
        <div className={`layo-cabecera-menu ${collapsed ? 'layout-cabecera-estrecha' : 'layout-cabecera-ancha'}`}>
          {logotipo ? (
            <div className="layo-logotipo layout-logotipo-propio">
              <img src={logotipo} alt={appName} className="layout-logotipo-img" decoding="async"
                onError={() => setLogotipoRoto(logotipo)} />
            </div>
          ) : (
          <div className="layo-logotipo">
            <svg viewBox="0 0 16 16" width="16" height="16" fill="none">
              <path d="M12 4C10.8 2.9 9.5 2.5 8 2.5C5 2.5 2.5 5 2.5 8C2.5 11 5 13.5 8 13.5C9.5 13.5 10.8 13.1 12 12"
                stroke="white" strokeWidth="1.6" strokeLinecap="round" />
              <rect x="7" y="6.5" width="7" height="1.2" rx="0.6" fill="white" opacity="0.95" />
              <rect x="7" y="9" width="5.5" height="1.2" rx="0.6" fill="white" opacity="0.65" />
            </svg>
          </div>
          )}
          {!collapsed && (
            <span className="layo-nombre-aplicacion">{appName}</span>
          )}
          {isOverlayNav && mobileOpen && (
            <IconButton
              onClick={() => setMobileOpen(false)}
              ariaLabel={t('layout_texto.close_menu')}
              className="layout-accion-colapsar"
            >
              <X size={16} />
            </IconButton>
          )}
        </div>

        {/* Nav */}
        <nav className={`layo-navegacion ${collapsed ? 'layout-nav-estrecha' : 'layout-nav-estrecha'}`} aria-label={text.side_menu}>
          {personalizando && !collapsed ? (
            <div className="nav-personalizar">
              <div className="nav-personalizar__cabecera">
                <span className="nav-personalizar__titulo">{t('menu_personal.personalizar')}</span>
                <Button size="sm" onClick={() => setPersonalizando(false)}>{t('menu_personal.hecho')}</Button>
              </div>
              <Suspense fallback={null}>
                <EditorDeMenu grupos={navGroups} valor={menuPersonal.efectivo} onChange={menuPersonal.guardar} idBase="menu-personal" />
              </Suspense>
              <div className="nav-personalizar__pie">
                <span>{t(menuPersonal.personalizado ? 'menu_personal.estado_propio' : 'menu_personal.estado_rol')}</span>
                <Button size="sm" variant="ghost" icon={<RotateCcw />} disabled={!menuPersonal.personalizado}
                  onClick={menuPersonal.restablecer}>{t('menu_personal.restablecer')}</Button>
              </div>
            </div>
          ) : (
            <>
            {!collapsed && (
              <div className="layo-cabecera-grupo">
                <div className="layo-lema-aplicacion">
                  {text.workspace}
                </div>
                <div className="layo-fila-etiquetas">
                  {[
                    ['all', text.workspace_all],
                    ['work', text.workspace_work],
                    ['projects', text.workspace_projects],
                    ['team', text.workspace_team],
                    ['business', text.workspace_business],
                    ['support', text.workspace_support],
                    ['analytics', text.workspace_analytics],
                    ['ai', text.workspace_ai],
                    ['settings', text.workspace_settings],
                  ].map(([key, label]) => (
                    <Pulsable className={`layo-boton-espacio-trabajo ${workspace === key ? 'layout-boton-pie-activo' : 'layout-boton-pie-inactivo'}`} key={key} onClick={() => setWorkspace(key)}>
                      {label}
                    </Pulsable>
                  ))}
                </div>
              </div>
            )}

            {(() => {
              const pintarGrupo = (group: NavGroupConfig) => (
                <NavGroup key={group.id} group={group} collapsed={collapsed} panel={panelDe(group.id)}
                  alertCount={alertCount} approvalCount={approvalCount} t={t}
                  open={openGroup === group.id}
                  onToggle={() => setOpenGroup(g => (g === group.id ? null : (group.id ?? null)))}
                  // PENDIENTE 144: una pantalla de «Lo esencial» no despliega además su categoría.
                  onActive={() => { if (!enEsencial || workspace !== 'all' || collapsed) setOpenGroup(group.id ?? null) }} />
              )
              // Barra plegada (iconos) o un espacio de trabajo concreto: todas sus categorías, como antes.
              if (collapsed || workspace !== 'all') {
                return gruposDelMenu
                  .filter(g => g.items.some(i => !i.divider))
                  .filter(g => workspace === 'all' || WORKSPACE_GROUPS[workspace]?.includes(g.id || ''))
                  .map(pintarGrupo)
              }
              return (
                <>
                  {niveles.esenciales.length > 0 && (
                    <div className="nav-esencial" role="group" aria-label={t('menu_personal.esencial')}>
                      <div className="layo-lema-aplicacion nav-esencial__titulo">{t('menu_personal.esencial')}</div>
                      <div className="layo-lista-elementos">
                        {niveles.esenciales.map(item => (
                          <NavItem key={item.to} item={item} collapsed={false} alertCount={alertCount} approvalCount={approvalCount} t={t} />
                        ))}
                      </div>
                    </div>
                  )}
                  {niveles.principales.map(pintarGrupo)}
                  {niveles.mas.length > 0 && (
                    <div className="layo-elemento-con-margen">
                      <IconButton ariaLabel={t('menu_personal.mas_ayuda', { n: niveles.mas.length })}
                        title={t('menu_personal.mas_ayuda', { n: niveles.mas.length })}
                        className={`layo-boton-grupo ${enMas ? 'layout-icono-activo' : 'layout-icono-apagado'}`}
                        onClick={() => setMasAbierto(a => !a)} aria-expanded={masAbierto} aria-controls="nav-mas">
                        <span className="layo-icono-grupo"><MoreHorizontal size={12} /></span>
                        <span className="u-flex1">{t('menu_personal.mas')}</span>
                        {!masAbierto && <span className="layo-contador">{niveles.mas.length}</span>}
                        <ChevronRight size={12} className={`layout-chevron-grupo ${masAbierto ? 'layout-chevron-abierto' : 'layout-chevron-cerrado'}`} />
                      </IconButton>
                      {masAbierto && <div id="nav-mas" className="nav-mas">{niveles.mas.map(pintarGrupo)}</div>}
                    </div>
                  )}
                </>
              )
            })()}
            </>
          )}
        </nav>

        {/* Footer */}
        <div className={`layo-pie-navegacion ${collapsed ? 'layout-pie-estrecho' : 'layout-pie-ancho'}`}>
          <IconButton onClick={() => setCollapsed(c => !c)}
            ariaLabel={collapsed ? text.expand_sidebar : text.collapse_sidebar}
            className="layout-accion-cabecera-grupo"
          >
            {collapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
          </IconButton>

          {!collapsed && (
            <IconButton ariaLabel={`${text.keyboard_shortcuts} (?)`} onClick={() => setShortcutsOpen(true)} title={`${text.keyboard_shortcuts} (?)`}
              className="layo-boton-atajos layout-boton-atajos"
            >
              <Keyboard size={12} />
              <span>{text.shortcuts}</span>
              <span className="kbd layo-tecla-atajo">?</span>
            </IconButton>
          )}
          {/* 23-11-2026: modo «Personalizar menú» (también desde el perfil). */}
          <IconButton ariaLabel={t('menu_personal.personalizar')} title={t('menu_personal.personalizar')}
            aria-pressed={personalizando && !collapsed} className="layo-boton-atajos nav-personalizar__abrir"
            onClick={() => { if (collapsed) { setCollapsed(false); setPersonalizando(true) } else setPersonalizando(p => !p) }}
          >
            <SlidersHorizontal size={12} />
            {!collapsed && <span>{t('menu_personal.personalizar')}</span>}
          </IconButton>
        </div>
      </aside>

      {isOverlayNav && mobileOpen && (
        <div role="presentation" onMouseDown={() => setMobileOpen(false)} className="mobile-overlay layout-velo-movil" />
      )}

      <main id="main-content" aria-label={text.main_content} role="main"
        className="app-main-shell layout-contenido-principal"
        {...swipeHandlers}>
        <TopAppBar
          botonMenu={!mobileOpen && (
            <IconButton variante="caja" className="mobile-hamburger" onClick={() => { setCollapsed(false); setMobileOpen(true) }}
              ariaLabel={text.open_menu}
              aria-expanded={mobileOpen}
              aria-controls="mobile-primary-nav"
            >
              <Menu />
            </IconButton>
          )}
          onSearchOpen={() => setSearchOpen(true)}
          onAiToggle={() => setAiOpen(o => !o)}
          aiOpen={aiOpen}
          onChatToggle={() => setChatOpen(o => !o)}
          chatOpen={chatOpen}
          chatUnread={chatUnread}
          user={user as AuthUser | null}
          onProfileOpen={() => setProfileOpen(true)}
          onLogout={logout}
          alertCount={alertCount}
          approvalCount={approvalCount}
          t={t}
          allNavItems={allNavItems}
          text={text}
          activeTimer={activeTimer}
          timerElapsed={timerElapsed}
          onAlertsOpen={() => setAlertsDrawerOpen(true)}
          onQuickCreate={() => setQuickCreateOpen(o => !o)}
          onVoiceOpen={() => setVoiceOpen(true)}
          onNotebookToggle={() => setNotebookOpen(o => !o)}
          notebookOpen={notebookOpen}
        />
        {/* PENDIENTE 53: versión nueva u obligatoria (solo quien puede actualizar la plataforma). */}
        {user && <AvisoDeActualizacion />}
        {children}
      </main>

      <Suspense fallback={null}>
      {searchOpen && <GlobalSearch onClose={() => setSearchOpen(false)} />}
      {aiOpen && <NexusAssistPanel open={aiOpen} onClose={() => setAiOpen(false)} context={{ page: location.pathname, search: location.search }} />}
      {chatOpen && (
        <GlobalChatPanel
          open={chatOpen}
          unread={chatUnread}
          onClose={() => setChatOpen(false)}
          onOpenFull={() => {
            navigate('/chat')
            setChatOpen(false)
          }}
        />
      )}
      {profileOpen && <UserProfilePanel onClose={() => setProfileOpen(false)} />}
      {shortcutsOpen && <ShortcutsModal onClose={() => setShortcutsOpen(false)} text={text} puedeIr={puedeIrA} />}
      <FichasGlobales />
      {alertsDrawerOpen && <AlertsDrawer onClose={() => setAlertsDrawerOpen(false)} />}
      {quickCreateOpen && <QuickCreateMenu onClose={() => setQuickCreateOpen(false)} />}
      {voiceOpen && <VoiceCommandModal open={voiceOpen} onClose={() => setVoiceOpen(false)} />}
      {notebookOpen && <PanelRapido onClose={() => setNotebookOpen(false)} />}
      </Suspense>
      <OfflineIndicator />
    </div>
  )
}
