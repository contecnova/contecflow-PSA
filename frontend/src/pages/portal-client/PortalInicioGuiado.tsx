/**
 * Inicio guiado del portal (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.7-§1.8), encima de la portada:
 *
 * - Primeros pasos (idioma, avisos, formación, alertas, documentación), marcables uno a uno y terminables; cada uno
 *   lleva a su sección si el portal la tiene.
 * - Lo que espera al usuario (alertas sin leer, formación pendiente, peticiones abiertas, próxima reunión), para que la
 *   portada nunca diga «nada» sin decir qué hacer.
 * - Notificaciones de la PWA: activar o desactivar en este dispositivo (solo si el servidor tiene claves VAPID).
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, BellOff, CalendarClock, Check, ClipboardList, GraduationCap, ShieldAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { AccionesDeFila, Button, StatusBadge } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDateTime } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PORTAL_NAV_GROUPS } from './PortalShell'
import { PortalCard, PortalProgress, PortalSection } from './PortalUI'
import { CLAVES_PS, activarPush, desactivarPush, portalServicioApi, pushActivo, pushSoportado } from './portalServicioApi'
import type { PasoDelPrimerAcceso } from './portalServicioApi'

const SECCIONES: Set<string> = new Set(PORTAL_NAV_GROUPS.flatMap(g => g.items.map(i => i.id as string)))
/** Sección a la que lleva cada paso (solo si el portal la tiene). */
const SECCION_DEL_PASO: Record<PasoDelPrimerAcceso, string | null> = {
  idioma: 'profile', avisos: null, formacion: 'formacion', alertas: 'alertas', documentacion: 'documentacion',
}

/** Activar o desactivar las notificaciones del portal en este dispositivo. Sin claves VAPID, no se pinta. */
export function NotificacionesDelDispositivo({ onActivado }: { onActivado?: () => void }) {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const soportado = pushSoportado()
  const { data: clave } = useQuery({ queryKey: CLAVES_PS.push, queryFn: portalServicioApi.clavePush, enabled: soportado, staleTime: Infinity })
  const [activo, setActivo] = useState<boolean | null>(null)
  useEffect(() => { if (soportado) pushActivo().then(setActivo, () => setActivo(false)) }, [soportado])
  const cambiar = useMutation({
    mutationFn: async () => (activo ? desactivarPush().then(() => 'baja' as const) : activarPush()),
    onSuccess: r => {
      if (r === 'ok') { setActivo(true); toast.success(t('ps.srv.push_activado')); onActivado?.() }
      else if (r === 'baja') { setActivo(false); toast.success(t('ps.srv.push_desactivado')) }
      else toast.error(t(`ps.srv.push_${r}`))
    },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  if (!soportado || !clave?.configurado || activo === null) return null
  return (
    <Button variant={activo ? 'ghost' : 'secondary'} icon={activo ? <BellOff /> : <Bell />} loading={cambiar.isPending} onClick={() => cambiar.mutate()}>
      {t(activo ? 'ps.srv.push_desactivar' : 'ps.srv.push_activar')}
    </Button>
  )
}

function Tarjeta({ icono, texto, cifra, onClick }: { icono: ReactNode; texto: string; cifra?: ReactNode; onClick?: () => void }) {
  return (
    <PortalCard tamano="compacto" onClick={onClick}>
      <div className="u-row-between"><span className="u-wrap-8">{icono}{texto}</span>{cifra != null && <strong>{cifra}</strong>}</div>
    </PortalCard>
  )
}

export function PortalInicioGuiado({ onNavigate }: { onNavigate: (s: string) => void }) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const { data } = useQuery({ queryKey: CLAVES_PS.inicio, queryFn: portalServicioApi.inicio })
  const marcar = useMutation({
    mutationFn: (v: { paso: PasoDelPrimerAcceso | null; terminar?: boolean }) => portalServicioApi.marcarPaso(v.paso, v.terminar),
    onSuccess: r => qc.setQueryData(CLAVES_PS.inicio, data ? { ...data, primer_acceso: r, resumen: r.resumen } : data),
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  if (!data) return null
  const ir = (s: string | null) => (s && SECCIONES.has(s) ? () => onNavigate(s) : undefined)
  const r = data.resumen
  const guia = data.primer_acceso
  const hechos = guia.pasos.filter(p => p.hecho).length
  const tarjetas = [
    r.alertas_sin_leer > 0 && <Tarjeta key="alertas" icono={<ShieldAlert size={16} aria-hidden="true" />} onClick={ir('alertas')}
      texto={r.alertas_criticas > 0 ? t('ps.srv.alertas_criticas', { n: r.alertas_criticas }) : t('ps.srv.alertas_sin_leer')} cifra={r.alertas_sin_leer} />,
    r.formacion_pendiente > 0 && <Tarjeta key="formacion" icono={<GraduationCap size={16} aria-hidden="true" />} onClick={ir('formacion')}
      texto={r.formacion_vencida > 0 ? t('ps.srv.formacion_vencida', { n: r.formacion_vencida }) : t('ps.srv.formacion_pendiente')} cifra={r.formacion_pendiente} />,
    r.peticiones_abiertas > 0 && <Tarjeta key="peticiones" icono={<ClipboardList size={16} aria-hidden="true" />} onClick={ir('autoservicio')}
      texto={t('ps.srv.peticiones_abiertas')} cifra={r.peticiones_abiertas} />,
    r.proxima_reunion && <Tarjeta key="reunion" icono={<CalendarClock size={16} aria-hidden="true" />}
      texto={`${t('ps.srv.proxima_reunion')}: ${r.proxima_reunion.titulo}`} cifra={r.proxima_reunion.fecha ? fmtDateTime(r.proxima_reunion.fecha) : undefined} />,
  ].filter(Boolean)
  return (
    <div className="u-stack-16">
      {guia.mostrar && (
        <PortalSection title={t('ps.srv.primeros_pasos')} hint={t('ps.srv.primeros_pasos_ayuda')}
          action={<Button variant="ghost" loading={marcar.isPending && !!marcar.variables?.terminar} onClick={() => marcar.mutate({ paso: null, terminar: true })}>{t('ps.srv.terminar_guia')}</Button>}>
          <div className="u-stack-12">
            <PortalProgress value={hechos} max={guia.pasos.length} showLabel />
            {guia.pasos.map(p => (
              <PortalCard key={p.clave} tamano="compacto">
                <div className="u-row-between">
                  <span className="u-stack-6">
                    <strong>{t(`ps.srv.paso_${p.clave}`)}</strong>
                    <span className="u-text3-xs">{t(`ps.srv.paso_${p.clave}_ayuda`)}</span>
                  </span>
                  <AccionesDeFila>
                    {p.clave === 'avisos' && <NotificacionesDelDispositivo onActivado={() => marcar.mutate({ paso: 'avisos' })} />}
                    {ir(SECCION_DEL_PASO[p.clave]) && <Button variant="ghost" onClick={ir(SECCION_DEL_PASO[p.clave])}>{t('ps.srv.ir')}</Button>}
                    {p.hecho
                      ? <StatusBadge kind="success" caps={false} dot>{t('ps.srv.hecho')}</StatusBadge>
                      : <Button variant="secondary" icon={<Check />} loading={marcar.isPending && marcar.variables?.paso === p.clave}
                          onClick={() => marcar.mutate({ paso: p.clave })}>{t('ps.srv.marcar_hecho')}</Button>}
                  </AccionesDeFila>
                </div>
              </PortalCard>
            ))}
          </div>
        </PortalSection>
      )}
      {(tarjetas.length > 0 || !guia.mostrar) && (
        <PortalSection title={t('ps.srv.te_espera')} action={guia.mostrar ? undefined : <NotificacionesDelDispositivo />}>
          {tarjetas.length > 0
            ? <div className="ds-grid-cards">{tarjetas}</div>
            : <p className="u-text3-xs">{t('ps.srv.nada_pendiente')}</p>}
        </PortalSection>
      )}
    </div>
  )
}
