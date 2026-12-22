/**
 * UserProfilePanel — Panel lateral de perfil de usuario
 * Se abre al hacer clic en el nombre/avatar en el footer del sidebar.
 * 
 * Secciones:
 * 1. Mi perfil (editar nombre, teléfono, cargo, avatar)
 * 2. Apariencia (tema: freight/dark/light/midnight/slate/high-contrast, acento, densidad)
 * 3. Idioma
 * 4. Seguridad (cambio de contraseña, MFA)
 */
import { PRODUCT_NAME } from '../../constants/brand'
import { useNavigate } from 'react-router-dom'
import React, { type CSSProperties, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { usersApi, authApi, preferenciasDeAvisosApi } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import useUserPreferences from '../../hooks/useUserPreferences'
import { useAppLang } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { Bell, Check, Languages, Palette, ShieldCheck, SlidersHorizontal, UserRound, X } from 'lucide-react'
import { Avatar, Button, Checkbox, IconButton, Pulsable, useErroresDeCampo, Input, cambiosGuardados, rutaDeConfiguracion } from '../ui'
import { EVENTO_PERSONALIZAR_MENU } from './menuLateral'
import { Drawer } from '../ui/Drawer'
import { useTabListKeys } from '../ui/Tabs'
import PasskeysSection from '../security/PasskeysSection'
import VinculoTeamsSection from '../security/VinculoTeamsSection'
import MisDatosRgpdSection from '../security/MisDatosRgpdSection'
import { AVAILABLE_LANGUAGES } from '../../i18n/appTranslations'
import { applyAccent as applyAccentToDom } from '../../utils/appearance'
import { extractErr, localeActivo } from '../../utils/helpers'
import { ACENTO_POR_DEFECTO, PALETA_DE_ACENTO } from '../../constants/theme'
import './UserProfilePanel.css'

// ── Temas disponibles ─────────────────────────────────────────────────────────
// Nombre y descripción: userprofilepanel.tema_<clave> y tema_<clave>_desc.
const THEMES = [
  { id: 'freight',       clave: 'freight',       icon: '🚚' },
  { id: 'dark',          clave: 'dark',          icon: '🌙' },
  { id: 'midnight',      clave: 'midnight',      icon: '🌌' },
  { id: 'slate',         clave: 'slate',         icon: '⬛' },
  { id: 'light',         clave: 'light',         icon: '☀️' },
  { id: 'high-contrast', clave: 'high_contrast', icon: '◑' },
  { id: 'system',        clave: 'system',        icon: '💻' },
]

// 23-11-2026 (M14): la paleta de acentos vive en constants/theme.ts (datos hex).
const ACCENT_PRESETS = PALETA_DE_ACENTO

// Auditoría 2026-08 (hallazgo 16): aquí había una lista de idiomas escrita a
// mano, distinta del registro de src/i18n. Dos fuentes de verdad para lo mismo:
// este panel ofrecía siete idiomas mientras el registro marcaba dos como
// ocultos, así que un usuario podía elegir uno que la aplicación no soportaba.
// Ahora sale del registro único.
const LANGUAGES = AVAILABLE_LANGUAGES


interface ProfileForm {
  email: string
  first_name: string
  last_name: string
  phone: string
  job_title: string
  avatar_url: string
}

interface PasswordForm {
  current: string
  new: string
  confirm: string
}

interface Props {
  onClose: () => void
}

export default function UserProfilePanel({ onClose }: Props) {
  // 23-11-2026 (M7 del 04): sin recarga y directo a la ruta final (antes /mfa → /settings/mfa).
  const navigate = useNavigate()
  const idCampo = React.useId()
  const { t: traducir } = useAppLang()
  const { user, setUser } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const { prefs, save: savePrefs } = useUserPreferences()
  const { lang: activeLang, setLang } = useAppLang()

  const [tab, setTab] = useState<string>('profile')

  // ── Idioma (local pending antes de guardar) ─────────────────────────────────
  const [pendingLang, setPendingLang] = useState<string>(activeLang)

  // ── Perfil ──────────────────────────────────────────────────────────────────
  // PENDIENTE 94 (E): la vista previa del avatar que no carga se quita por estado (antes, `style.display` desde JS).
  const [avatarFallido, setAvatarFallido] = useState('')
  const [profileForm, setProfileForm] = useState<ProfileForm>({
    email:      (user?.email      as string) || '',
    first_name: (user?.first_name as string) || '',
    last_name:  (user?.last_name  as string) || '',
    phone:      (user?.phone      as string) || '',
    job_title:  (user?.job_title  as string) || '',
    avatar_url: (user?.avatar_url as string) || '',
  })

  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const { mutate: saveProfile, isPending: savingProfile } = useMutation({
    mutationFn: (data: ProfileForm) => usersApi.updateMe(data),
    onMutate: () => campos.limpiar(),
    onSuccess: (res: { data: unknown }) => {
      const datos = res.data as import('../../context/AuthContext').User & { correo_pendiente?: string | null }
      setUser(datos)
      qc.invalidateQueries({ queryKey: ['auth-me'] })
      // PENDIENTE 55: el correo nuevo no se aplica hasta confirmar el enlace que llega a ese buzón.
      if (datos.correo_pendiente) {
        setProfileForm(f => ({ ...f, email: (datos.email as string) || '' }))
        toast.info(traducir('userprofilepanel.correo_pendiente', { correo: datos.correo_pendiente }))
      } else toast.success(traducir('userprofilepanel.perfil_actualizado'))
      // Guardado sin cerrar el panel: ya no hay cambios que avisar (kit, 23-11-2026).
      cambiosGuardados()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, traducir('userprofilepanel.error_guardar'))) },
  })

  // ── Apariencia ──────────────────────────────────────────────────────────────
  const [localTheme,   setLocalTheme]   = useState<string>(prefs?.theme_mode  || 'freight')
  // null: el acento del tema (cada tema trae el suyo)
  const [localAccent,  setLocalAccent]  = useState<string | null>(
    (prefs?.accent_color && /^#[0-9a-fA-F]{6}$/.test(prefs.accent_color)) ? prefs.accent_color : null
  )
  const [localDensity, setLocalDensity] = useState<string>(prefs?.ui_density  || 'normal')

  const applyTheme = (themeId: string) => {
    setLocalTheme(themeId)
    if (themeId === 'system') {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      document.documentElement.setAttribute('data-theme', prefersDark ? 'dark' : 'light')
    } else {
      document.documentElement.setAttribute('data-theme', themeId)
    }
  }

  const applyAccent = (color: string | null) => {
    setLocalAccent(color)
    applyAccentToDom(color)
  }

  const saveAppearance = () => {
    savePrefs({ theme_mode: localTheme, accent_color: localAccent, ui_density: localDensity })
    toast.success(traducir('userprofilepanel.apariencia_guardada'))
    cambiosGuardados()
  }

  // ── Contraseña ──────────────────────────────────────────────────────────────
  const [pwForm, setPwForm] = useState<PasswordForm>({ current: '', new: '', confirm: '' })
  const camposPw = useErroresDeCampo()
  const msgPw = (k: string) => camposPw.de(k) ? <div className="u-field-error">{camposPw.de(k)}</div> : null
  const { mutate: changePassword, isPending: changingPw } = useMutation({
    mutationFn: (data: { current_password: string; new_password: string }) => authApi.changePassword(data),
    onMutate: () => camposPw.limpiar(),
    onSuccess: () => { toast.success(traducir('userprofilepanel.contrasena_actualizada')); setPwForm({ current:'', new:'', confirm:'' }); cambiosGuardados() },
    onError: (e: unknown) => { if (!camposPw.recoger(e)) toast.error(extractErr(e, traducir('userprofilepanel.error_contrasena'))) },
  })

  // Cinco pestañas en 380 px: columnas iguales con el icono encima, para que
  // ninguna se salga del panel (antes «Avisos» quedaba fuera del borde).
  const TABS = [
    { id: 'profile',       label: traducir('perfilpanel.tab_perfil'),     Icono: UserRound },
    { id: 'appearance',    label: traducir('perfilpanel.tab_apariencia'), Icono: Palette },
    { id: 'language',      label: traducir('perfilpanel.tab_idioma'),     Icono: Languages },
    { id: 'security',      label: traducir('perfilpanel.tab_seguridad'),  Icono: ShieldCheck },
    { id: 'notifications', label: traducir('perfilpanel.tab_avisos'),     Icono: Bell },
  ]

  const teclasTabs = useTabListKeys(TABS.map(x => x.id), tab, setTab)

  return (
    <>
      {/* Auditoria 2026-11 (#41): overlay y panel hechos a mano, sin trampa de
          foco ni Esc -> Drawer del kit, anclado abajo a la izquierda como antes. */}
      <Drawer onClose={onClose} ariaLabel={traducir('perfilpanel.tab_perfil')}
        backdrop="var(--overlay-scrim)"
        className="user-profile-panel-cajon">

        {/* Header del panel */}
        <div className="usprpa-envoltorio">
          <Avatar name={user?.full_name ?? undefined} size={44} url={undefined} />
          <div className="u-flex1-min0">
            <div className="usprpa-titulo-panel">
              {user?.full_name}
            </div>
            <div className="usprpa-rotulo-pequeno">
              {etiquetaCodigo(traducir, 'rol_usuario', user?.role)} · {user?.department || traducir('userprofilepanel.sin_departamento')}
            </div>
          </div>
          <IconButton ariaLabel={traducir('common.close')} onClick={onClose} data-cierra-dialogo=""><X size={16} aria-hidden="true" /></IconButton>
        </div>

        {/* Tabs */}
        <div className="usprpa-rejilla-opciones user-profile-panel-rejilla-dinamica" role="tablist" ref={teclasTabs.listRef} onKeyDown={teclasTabs.onKeyDown} aria-label={traducir('perfilpanel.tab_perfil')} style={{ '--user-profile-panel-grid-template-columns': `repeat(${TABS.length}, minmax(0, 1fr))` } as CSSProperties}>
          {TABS.map(({ id, label, Icono }) => (
            <IconButton ariaLabel={label} className={`usprpa-opcion-vertical user-profile-panel-redondeado user-profile-panel-pestana${tab === id ? ' user-profile-panel-pestana--activa' : ''}`} key={id} role="tab" data-tab-id={id} aria-selected={tab === id} tabIndex={teclasTabs.focusId === id ? 0 : -1} onClick={() => setTab(id)} title={label}>
              <Icono size={16} aria-hidden />
              <span className="usprpa-etiqueta-truncada">{label}</span>
            </IconButton>
          ))}
        </div>

        {/* Contenido */}
        <div className="usprpa-cuerpo-panel">

          {/* ── PERFIL ───────────────────────────────────────────────────────── */}
          {tab === 'profile' && (
            <div className="u-stack-14">
              {/* Info general */}
              <div className="usprpa-caja-gris">
                <div>👤 {traducir('userprofilepanel.usuario')} <strong className="u-text1">{user?.username}</strong></div>
                <div className="usprpa-margen-superior-pequeno">📧 {traducir('userprofilepanel.email_dos_puntos')} <strong className="u-text1">{profileForm.email || user?.email}</strong></div>
                <div className="u-text3-xs-mt2">
                  {traducir('userprofile.los_cambios_se_aplican_al_mismo_recurso')}
                </div>
              </div>

              <div>
                <Input label={traducir('userprofilepanel.email')} id={`${idCampo}-1`} value={profileForm.email} onChange={e => setProfileForm(f => ({ ...f, email: e.target.value }))} type="email" placeholder={traducir('userprofilepanel.ph_email')} />{msg('email')}
              </div>

              {/* Nombre */}
              <div className="ui-rejilla-campos">
                <Input error={campos.de('first_name')} label={traducir('userprofilepanel.nombre')} id={`${idCampo}-2`} value={profileForm.first_name} onChange={e => setProfileForm(f => ({ ...f, first_name: e.target.value }))} placeholder={traducir('userprofilepanel.ph_nombre')} />
                <Input error={campos.de('last_name')} label={traducir('userprofilepanel.apellidos')} id={`${idCampo}-3`} value={profileForm.last_name} onChange={e => setProfileForm(f => ({ ...f, last_name: e.target.value }))} placeholder={traducir('userprofilepanel.ph_apellidos')} />
              </div>

              <div>
                <Input label={traducir('userprofilepanel.cargo')} id={`${idCampo}-4`} value={profileForm.job_title} onChange={e => setProfileForm(f => ({ ...f, job_title: e.target.value }))} placeholder={traducir('userprofilepanel.ph_cargo')} />{msg('job_title')}
              </div>

              <div>
                <Input label={traducir('userprofile.telefono')} id={`${idCampo}-5`} value={profileForm.phone} onChange={e => setProfileForm(f => ({ ...f, phone: e.target.value }))} placeholder="+34 600 000 000" type="tel" />{msg('phone')}
              </div>

              <div>
                <Input label={traducir('userprofile.url_de_avatar_opcional')} id={`${idCampo}-6`} value={profileForm.avatar_url} onChange={e => setProfileForm(f => ({ ...f, avatar_url: e.target.value }))} placeholder="https://..." />{msg('avatar_url')}
                {profileForm.avatar_url && profileForm.avatar_url !== avatarFallido && (
                  <img src={profileForm.avatar_url} alt="preview"
                    loading="lazy" decoding="async"
                    className="usprpa-avatar"
                    onError={() => setAvatarFallido(profileForm.avatar_url)} />
                )}
              </div>

              <Button icon={<Check />} onClick={() => saveProfile(profileForm)} loading={savingProfile}>
                {savingProfile ? traducir('userprofilepanel.guardando') : traducir('userprofilepanel.guardar_perfil')}
              </Button>
            </div>
          )}

          {tab === 'notifications' && <PreferenciasDeAviso />}

          {/* ── APARIENCIA ───────────────────────────────────────────────────── */}
          {tab === 'appearance' && (
            <div className="u-stack-20">

              {/* Tema */}
              <div>
                <div className="usprpa-rotulo-grupo">
                  {traducir('userprofile.tema_de_color')}
                </div>
                <div className="u-stack-6">
                  {THEMES.map(t => (
                    <Pulsable aria-pressed={localTheme === t.id} className={`usprpa-fila-tema user-profile-panel-redondeado user-profile-panel-opcion${localTheme === t.id ? ' user-profile-panel-opcion--activa' : ''}`} key={t.id} onClick={() => applyTheme(t.id)}>
                      <span className="usprpa-icono-tema">{t.icon}</span>
                      <div className="u-flex1-min0">
                        <div className={`usprpa-nombre-tema ${localTheme === t.id ? 'user-profile-panel-valor-acento' : 'user-profile-panel-valor-normal'}`}>
                          {traducir(`userprofilepanel.tema_${t.clave}`)}
                        </div>
                        <div className="usprpa-descripcion-tema">
                          {traducir(`userprofilepanel.tema_${t.clave}_desc`, { producto: PRODUCT_NAME })}
                        </div>
                      </div>
                      {localTheme === t.id && (
                        <span className="usprpa-marca-seleccion">✓</span>
                      )}
                    </Pulsable>
                  ))}
                </div>
              </div>

              {/* Color de acento */}
              <div>
                <div className="usprpa-rotulo-grupo">
                  {traducir('userprofile.color_de_acento')}
                </div>
                <Pulsable className={`usprpa-boton-acento-automatico ${localAccent === null ? 'user-profile-panel-pestana-activa' : 'user-profile-panel-opcion-seleccionada'}`} onClick={() => applyAccent(null)} aria-pressed={localAccent === null}>
                  {localAccent === null ? '✓ ' : ''}{traducir('userprofile.acento_del_tema')}
                </Pulsable>
                <div className="usprpa-rejilla-colores">
                  {ACCENT_PRESETS.map(p => (
                    <Pulsable aria-pressed={localAccent === p.hex} className={`usprpa-muestra-color user-profile-panel-avatar-seleccionado ${localAccent === p.hex ? 'user-profile-panel-muestra-ampliada' : 'user-profile-panel-muestra-normal'}`} aria-label={traducir(`userprofilepanel.acento_${p.clave}`)} key={p.hex} onClick={() => applyAccent(p.hex)}
                      title={traducir(`userprofilepanel.acento_${p.clave}`)}
                      style={{ '--user-profile-panel-background': p.hex, '--user-profile-panel-outline': localAccent === p.hex ? `3px solid ${p.hex}` : 'none' } as CSSProperties}>{null}</Pulsable>
                  ))}
                </div>
                <div className="u-row-center-10">
                  <input type="color" value={localAccent ?? ACENTO_POR_DEFECTO} aria-label={traducir('userprofile.color_personalizado')}
                    onChange={e => applyAccent(e.target.value)}
                    className="usprpa-selector-color" />
                  <div>
                    <div className="ds-codigo usprpa-codigo-numerico">
                      {localAccent ?? traducir('userprofile.acento_del_tema')}
                    </div>
                    <div className="u-text3-2xs">{traducir('userprofile.color_personalizado')}</div>
                  </div>
                  {/* Preview */}
                  <div className="usprpa-acciones-derecha">
                    <div className="usprpa-muestra-clara" />
                    <div className="usprpa-muestra-oscura" />
                  </div>
                </div>
              </div>

              {/* Densidad */}
              <div>
                <div className="usprpa-rotulo-grupo">
                  {traducir('userprofile.densidad_de_la_interfaz')}
                </div>
                <div className="u-row-8">
                  {([
                    ['compact',     '▤ Compacta'],
                    ['normal',      '▥ Normal'],
                    ['comfortable', '▦ Confortable'],
                  ] as Array<[string, string]>).map(([val, label]) => (
                    <Pulsable className={`usprpa-boton-segmento user-profile-panel-redondeado user-profile-panel-densidad${localDensity === val ? ' user-profile-panel-densidad--activa' : ''}`} key={val} onClick={() => setLocalDensity(val)}>
                      {label}
                    </Pulsable>
                  ))}
                </div>
              </div>

              {/* Menú lateral personalizable (23-11-2026): abre el modo «Personalizar menú» del propio menú. */}
              <div>
                <div className="usprpa-rotulo-grupo">{traducir('menu_personal.perfil_titulo')}</div>
                <div className="u-hint">{traducir('menu_personal.perfil_texto')}</div>
                <Button variant="secondary" size="sm" icon={<SlidersHorizontal />}
                  onClick={() => { window.dispatchEvent(new CustomEvent(EVENTO_PERSONALIZAR_MENU)); onClose() }}>
                  {traducir('menu_personal.personalizar')}
                </Button>
              </div>

              <Button icon={<Check />} onClick={saveAppearance}>
                {traducir('userprofilepanel.guardar_apariencia')}
              </Button>
            </div>
          )}

          {/* ── IDIOMA ───────────────────────────────────────────────────────── */}
          {tab === 'language' && (
            <div className="u-stack-8">
              <div className="usprpa-aviso-informativo">
                <span className="usprpa-texto-acento-negrita">{traducir('userprofilepanel.idioma_activo')} </span>
                {LANGUAGES.find(l => l.code === activeLang)?.label}
                <div className="u-hint">
                  {traducir('userprofile.la_navegacion_cambia_al_instante_el_contenido')}
                </div>
              </div>
              {LANGUAGES.map(lang => {
                const isPending = pendingLang === lang.code
                return (
                  <Pulsable aria-pressed={isPending} className={`usprpa-fila-idioma user-profile-panel-redondeado user-profile-panel-opcion${isPending ? ' user-profile-panel-opcion--activa' : ''}`} key={lang.code} onClick={() => setPendingLang(lang.code)}>
                    <span className="usprpa-codigo-idioma">{lang.code.toUpperCase()}</span>
                    <span className={`usprpa-etiqueta-estado ${isPending ? 'user-profile-panel-valor-acento' : 'user-profile-panel-valor-normal'}`}>
                      {lang.label}
                    </span>
                    {isPending && <span className="usprpa-marca-seleccion-negrita">✓</span>}
                  </Pulsable>
                )
              })}
              <Button icon={<Check />} onClick={() => {
                  setLang(pendingLang)  // lo guarda en el servidor (Layout)
                  const label = LANGUAGES.find(l => l.code === pendingLang)?.label
                  toast.success(traducir('userprofilepanel.idioma_cambiado', { idioma: label ?? pendingLang }))
                }} disabled={pendingLang === activeLang}>
                {traducir('userprofilepanel.guardar_idioma')}
              </Button>
            </div>
          )}

          {/* ── SEGURIDAD ────────────────────────────────────────────────────── */}
          {tab === 'security' && (
            <div className="u-stack-16">
              {/* Info sesión */}
              <div className="usprpa-caja-sesion">
                <div className="usprpa-texto-sesion">{traducir('userprofile.sesion_actual')}</div>
                <div className="u-text1">
                  {traducir('userprofile.ultimo_acceso')} {user?.last_login
                    ? new Date(user.last_login as string).toLocaleDateString(localeActivo(), {
                        day:'2-digit', month:'short', year:'numeric',
                        hour:'2-digit', minute:'2-digit' })
                    : traducir('userprofile.no_disponible')}
                </div>
                <div className="usprpa-texto-sesion-secundario">
                  MFA: {user?.mfa_enabled ? '✅ Activado' : '⚠️ Desactivado'}
                </div>
              </div>

              {/* Cambio de contraseña */}
              {!user?.sso_provider && (
                <div className="u-stack-8">
                  <div className="usprpa-rotulo-seccion">
                    {traducir('userprofile.cambiar_contrasena')}
                  </div>
                  {([
                    ['current', traducir('userprofilepanel.pwd_actual'), traducir('userprofilepanel.ph_pwd_actual')],
                    ['new',     traducir('userprofilepanel.pwd_nueva'),  traducir('userprofilepanel.ph_pwd_nueva')],
                    ['confirm', traducir('userprofilepanel.pwd_confirmar'),   traducir('userprofilepanel.ph_pwd_confirmar')],
                  ] as Array<[keyof PasswordForm, string, string]>).map(([key, label, ph]) => (
                    <div key={key}>
                      <Input label={label} id={`${idCampo}-pw-${key}`} type="password" value={pwForm[key]} onChange={e => { camposPw.limpiar(); setPwForm(f => ({ ...f, [key]: e.target.value })) }} placeholder={ph} />
                      {msgPw(key === 'current' ? 'current_password' : key === 'new' ? 'new_password' : key)}
                    </div>
                  ))}
                  {pwForm.new && pwForm.confirm && pwForm.new !== pwForm.confirm && (
                    <div className="usprpa-texto-error">
                      {traducir('userprofile.las_contrasenas_no_coinciden')}
                    </div>
                  )}
                </div>
              )}

              {Boolean(user?.sso_provider) && (
                <div className="usprpa-caja-gris">
                  {traducir('userprofilepanel.cuenta_sso', { proveedor: String(user?.sso_provider) })}{traducir('userprofile.la_contrasena_se_gestiona_desde_tu_proveedor')}
                </div>
              )}

              {/* MFA */}
              <div className="usprpa-caja-gris-notificaciones">
                <div className="usprpa-titulo-caja">
                  {traducir('userprofile.autenticacion_de_dos_factores_mfa')}
                </div>
                <div className="usprpa-descripcion-caja">
                  {user?.mfa_enabled
                    ? traducir('userprofilepanel.mfa_activado')
                    : traducir('userprofilepanel.mfa_desactivado')}
                </div>
                <Pulsable className={`usprpa-boton-mfa ${user?.mfa_enabled ? 'user-profile-panel-boton-secundario' : 'user-profile-panel-boton-primario'}`} onClick={() => { navigate(rutaDeConfiguracion('mfa')); onClose() }}>
                  {user?.mfa_enabled ? traducir('userprofilepanel.gestionar_mfa') : `🛡 ${traducir('userprofilepanel.activar_mfa')}`}
                </Pulsable>
              </div>

              <PasskeysSection />

              {/* 29-11-2026 (multitenant §6.2): el bot de Teams solo reconoce por este vínculo. */}
              <VinculoTeamsSection />

              {/* 04-12-2026: autoservicio RGPD — pedir mis derechos y ver su estado. */}
              <MisDatosRgpdSection />

              {!user?.sso_provider && (
                <Button icon={<Check />} loading={changingPw} disabled={!pwForm.current || !pwForm.new ||
                    pwForm.new !== pwForm.confirm || pwForm.new.length < 8} onClick={() => changePassword({
                    current_password: pwForm.current,
                    new_password: pwForm.new,
                  })}>
                  {changingPw ? traducir('userprofilepanel.guardando') : traducir('userprofilepanel.guardar_seguridad')}
                </Button>
              )}
            </div>
          )}
        </div>
      </Drawer>
    </>
  )
}


// Revisión 2026-11: qué avisos quiere cada uno y por qué canal.
// Nombre de cada tipo: userprofilepanel.aviso_<tipo>; si el servidor manda uno nuevo, se ve su código.
const TIPOS_DE_AVISO = new Set(["task_assigned","task_mentioned","task_due_soon","task_overdue","sprint_started","sprint_ending","expense_approved","expense_rejected","milestone_approved","milestone_rejected","ticket_assigned","ticket_replied","ticket_resolved","ticket_created","ticket_updated","ticket_sla_warning","ticket_sla_breached","ticket_escalated","approval_requested","project_risk_high","timesheet_reminder","timesheet_approved","budget_warning","mention","automation","system"])

function PreferenciasDeAviso() {
  const toast = useToast()
  const { t: traducir } = useAppLang()
  const qc = useQueryClient()
  const { data } = useQuery<{ types: { type: string; channels: string[] }[]; preferences: Record<string, Record<string, boolean>>; digest?: boolean }>({
    queryKey: ['notification-preferences'],
    queryFn: () => preferenciasDeAvisosApi.leer<{ types: { type: string; channels: string[] }[]; preferences: Record<string, Record<string, boolean>>; digest?: boolean }>().then(r => r.data),
  })
  const [prefs, setPrefs] = useState<Record<string, Record<string, boolean>> | null>(null)
  const [resumen, setResumen] = useState<boolean | null>(null)
  const actuales = prefs ?? data?.preferences ?? {}
  const resumenActual = resumen ?? !!data?.digest
  const { mutate: guardar, isPending } = useMutation({
    mutationFn: () => preferenciasDeAvisosApi.guardar({ preferences: actuales, digest: resumenActual }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['notification-preferences'] }); setPrefs(null); setResumen(null); cambiosGuardados(); toast.success(traducir('userprofilepanel.guardado')) },
    onError: () => toast.error(traducir('userprofilepanel.no_se_pudo_guardar')),
  })
  const nombreDelAviso = (tipo: string) => TIPOS_DE_AVISO.has(tipo) ? traducir(`userprofilepanel.aviso_${tipo}`) : tipo
  const cambiar = (tipo: string, canal: string, v: boolean) =>
    setPrefs({ ...actuales, [tipo]: { ...(actuales[tipo] || {}), [canal]: v } })
  return (
    <div className="u-stack-6">
      <div className="usprpa-cabecera-rejilla-notificaciones">
        <span>{traducir('userprofilepanel.col_aviso')}</span><span className="usprpa-texto-centrado">{traducir('userprofilepanel.col_app')}</span><span className="usprpa-texto-centrado">{traducir('userprofilepanel.col_correo')}</span>
      </div>
      {(data?.types || []).map(t => (
        <div key={t.type} className="usprpa-fila-rejilla-notificaciones">
          <span>{nombreDelAviso(t.type)}</span>
          {['app', 'email'].map(c => (
            <span key={c} className="usprpa-texto-centrado">
              {t.channels.includes(c) ? (
                <Checkbox aria-label={traducir(c === 'app' ? 'userprofilepanel.aviso_por_app' : 'userprofilepanel.aviso_por_correo', { aviso: nombreDelAviso(t.type) })}
                  checked={actuales[t.type]?.[c] ?? true} onChange={m => cambiar(t.type, c, m)} />
              ) : <span className="usprpa-texto-apagado">—</span>}
            </span>
          ))}
        </div>
      ))}
      <Checkbox className="usprpa-casilla-fila" label={traducir('userprofile.resumen_diario')} checked={resumenActual} onChange={m => setResumen(m)} />
      <div className="usprpa-margen-superior-medio">
        <Button loading={isPending} disabled={prefs === null && resumen === null} onClick={() => guardar()}>
          {isPending ? traducir('userprofilepanel.guardando') : traducir('common.save')}
        </Button>
      </div>
    </div>
  )
}
