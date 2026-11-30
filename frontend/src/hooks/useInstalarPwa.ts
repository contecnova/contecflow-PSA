/**
 * Instalar la aplicación como PWA (F4 de Auditorías, D7; docs/AUDITORIAS.md §13.6).
 *
 * Usa el `manifest.json` y el service worker de siempre (`public/sw.js`, registrado en `main.tsx`). Chrome, Edge y
 * Android disparan `beforeinstallprompt`: se guarda y se ofrece un botón. En iOS/Safari no existe: la persona la
 * instala con «Compartir → Añadir a pantalla de inicio» (se le explica con un texto). Si ya está instalada
 * (`display-mode: standalone`), no se ofrece nada.
 */
import { useCallback, useEffect, useState } from 'react'

interface EventoDeInstalacion extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export interface InstalarPwa {
  instalada: boolean
  /** Hay aviso del navegador: se puede instalar con un botón. */
  puedeInstalar: boolean
  /** iOS/Safari: hay que hacerlo a mano desde el menú Compartir. */
  manual: boolean
  instalar: () => Promise<boolean>
}

const esStandalone = () => typeof window !== 'undefined' && (window.matchMedia?.('(display-mode: standalone)').matches
  || (navigator as unknown as { standalone?: boolean }).standalone === true)

export function useInstalarPwa(): InstalarPwa {
  const [aviso, setAviso] = useState<EventoDeInstalacion | null>(null)
  const [instalada, setInstalada] = useState<boolean>(esStandalone)
  useEffect(() => {
    const alAvisar = (e: Event) => { e.preventDefault(); setAviso(e as EventoDeInstalacion) }
    const alInstalar = () => { setInstalada(true); setAviso(null) }
    window.addEventListener('beforeinstallprompt', alAvisar)
    window.addEventListener('appinstalled', alInstalar)
    return () => {
      window.removeEventListener('beforeinstallprompt', alAvisar)
      window.removeEventListener('appinstalled', alInstalar)
    }
  }, [])
  const instalar = useCallback(async () => {
    if (!aviso) return false
    await aviso.prompt()
    const { outcome } = await aviso.userChoice
    setAviso(null)
    return outcome === 'accepted'
  }, [aviso])
  const ios = typeof navigator !== 'undefined' && /iPhone|iPad|iPod/i.test(navigator.userAgent)
  return { instalada, puedeInstalar: !instalada && !!aviso, manual: !instalada && !aviso && ios, instalar }
}
