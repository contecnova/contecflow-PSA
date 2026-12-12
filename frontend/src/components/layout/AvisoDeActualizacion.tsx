/**
 * Aviso de versión nueva de la plataforma (PENDIENTE 53, docs/DECISIONES.md §4 «Avisos»).
 *
 * Solo para quien puede actualizar (`plataforma.actualizaciones`, superadmin de plataforma). Con versión nueva,
 * aviso informativo que se puede cerrar en esta pestaña; si la instalación queda fuera de N-1 (más de una versión
 * mayor por detrás), aviso de obligatoriedad que no se cierra. Lleva a Configuración → Actualizaciones.
 * La consulta al origen la cachea el servidor (`ACTUALIZACIONES_CONSULTA_CADA_S`) y queda en la auditoría.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Aviso, AvisoDeConfiguracion, Button } from '../ui'
import { useAuth } from '../../context/AuthContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { actualizacionesApi } from '../../services/api/actualizaciones'
import { useMarcoAbierto } from '../../lib/marcoDiferido'
import './AvisoDeActualizacion.css'

const CLAVE_CERRADO = 'contecflow.aviso-actualizacion-cerrado'
const UNA_HORA_MS = 60 * 60 * 1000

function leerCerrado(): string | null {
  try { return sessionStorage.getItem(CLAVE_CERRADO) } catch { return null }
}

export default function AvisoDeActualizacion() {
  const { puede } = useAuth()
  const { t } = useAppLang()
  const permitido = puede('plataforma.actualizaciones')
  // PENDIENTE 72: espera a que la pantalla tenga sus datos (src/lib/marcoDiferido.ts).
  const marco = useMarcoAbierto()
  const [cerrado, setCerrado] = useState<string | null>(leerCerrado)
  const q = useQuery({ queryKey: ['plataforma-actualizaciones-aviso'], queryFn: actualizacionesApi.aviso,
    enabled: permitido && marco, staleTime: UNA_HORA_MS, retry: false })
  const a = q.data
  if (!permitido || !a?.hay_nueva) return null
  if (!a.obligatoria && cerrado === a.ultima) return null
  const cerrar = () => {
    try { sessionStorage.setItem(CLAVE_CERRADO, a.ultima ?? '') } catch { /* sin almacenamiento: se cierra solo en memoria */ }
    setCerrado(a.ultima)
  }
  return (
    <Aviso tono={a.obligatoria ? 'peligro' : 'info'} className="aviso-actualizacion"
      accion={(
        <span className="aviso-actualizacion__acciones">
          <AvisoDeConfiguracion seccion="actualizaciones" variante="boton" texto={t('actualizaciones.banner_ir')} />
          {!a.obligatoria && <Button onClick={cerrar} size="sm" variant="ghost">{t('actualizaciones.cerrar')}</Button>}
        </span>
      )}>
      {a.obligatoria
        ? t('actualizaciones.banner_obligatoria', { instalada: a.instalada, ultima: a.ultima ?? '—', recomendada: a.recomendada ?? '—' })
        : t('actualizaciones.banner_nueva', { instalada: a.instalada, ultima: a.ultima ?? '—' })}
    </Aviso>
  )
}
