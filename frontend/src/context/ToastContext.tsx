/**
 * ToastContext — Sistema global de notificaciones no bloqueantes
 * Reemplaza todos los alert() del sistema
 * Uso: const toast = useToast(); toast.success('Guardado'); toast.error('Error')
 */
import { createContext, useContext, useState, useCallback, useRef, useEffect, useMemo } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { X } from 'lucide-react'
import IconButton from '../components/ui/IconButton'
import { useTextosUiGlobales } from '../components/ui/useTextoUi'
import { subscribeQueryErrors } from '../lib/queryErrorBus'
import { mensajeDeError } from '../utils/mensajeDeError'
import './ToastContext.estilos.css'

export type ToastType = 'success' | 'error' | 'warning' | 'info'

export interface ToastItem {
  id: number
  type: ToastType
  message: string
}

export type ToastMessage = string | number | null | undefined | unknown[] | Record<string, unknown>

export interface ToastApi {
  success: (msg: ToastMessage, duration?: number) => number
  error: (msg: ToastMessage, duration?: number) => number
  warning: (msg: ToastMessage, duration?: number) => number
  info: (msg: ToastMessage, duration?: number) => number
}

const ToastContext = createContext<ToastApi | null>(null)

const ICONS: Record<ToastType, string> = {
  success: '✓',
  error:   '✕',
  warning: '⚠',
  info:    'ℹ',
}

// Tokens -bg y -border del tema: nada de pegar opacidad a un var(), que da
// CSS inválido y el navegador descarta el fondo y el borde.
interface ToastColor {
  fg: string
  bg: string
  border: string
}

const COLORS: Record<ToastType, ToastColor> = {
  success: { fg: 'var(--success)', bg: 'var(--success-bg)',   border: 'var(--success-border)' },
  error:   { fg: 'var(--danger)',  bg: 'var(--danger-bg)',    border: 'var(--danger-border)' },
  warning: { fg: 'var(--warning)', bg: 'var(--warning-bg)',   border: 'var(--warning-border)' },
  info:    { fg: 'var(--accent)',  bg: 'var(--accent-muted)', border: 'var(--accent-border)' },
}

let _id = 0

// Varias queries que fallan a la vez (p. ej. el backend caído) darían un aviso
// cada una: el mismo texto dentro de esta ventana se muestra una sola vez.
const QUERY_ERROR_DEDUPE_MS = 3000

interface ToastProviderProps {
  children?: ReactNode
}

export function ToastProvider({ children }: ToastProviderProps) {
  // 16-11-2026: en el portal de clientes, los textos del aviso (y los errores
  // con código del servidor) salen en el idioma del portal, no en el del operador.
  const { t, errorDelServidor } = useTextosUiGlobales()
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const timers = useRef<Record<number, ReturnType<typeof setTimeout>>>({})

  const dismiss = useCallback((id: number) => {
    clearTimeout(timers.current[id])
    setToasts(curr => curr.filter(x => x.id !== id))
  }, [])

  const add = useCallback((type: ToastType, message: ToastMessage, duration = 4000): number => {
    const id = ++_id
    // Normalise message to string — Pydantic 422 detail is an array of objects
    let msg: unknown = message
    if (Array.isArray(msg)) msg = msg.map((d: unknown) => (d as { msg?: string })?.msg || String(d)).filter(Boolean).join(' · ')
    else if (msg !== null && typeof msg === 'object') msg = String(msg)
    else if (msg == null) msg = t('toast.unexpected_error')
    setToasts(curr => [...curr.slice(-4), { id, type, message: String(msg) }])
    timers.current[id] = setTimeout(() => dismiss(id), duration)
    return id
  }, [dismiss, t])

  // Errores de queries (QueryCache.onError en main.tsx) → aviso de error.
  const lastQueryError = useRef<{ msg: string; at: number } | null>(null)
  useEffect(() => subscribeQueryErrors((error, tipo) => {
    const msg = mensajeDeError(error, errorDelServidor, tipo === 'escritura' ? t('toast.write_error') : t('toast.load_error'))
    const now = Date.now()
    const last = lastQueryError.current
    if (last && last.msg === msg && now - last.at < QUERY_ERROR_DEDUPE_MS) return
    lastQueryError.current = { msg, at: now }
    add('error', msg, 6000)
  }), [add, t, errorDelServidor])

  // Identidad estable: quien tenga `toast` en las dependencias de un efecto no
  // debe volver a ejecutarlo porque se pinte un aviso (eso hacía bucles: error →
  // aviso → nuevo `toast` → efecto otra vez → error…).
  const toast: ToastApi = useMemo(() => ({
    success: (msg, d) => add('success', msg, d),
    error:   (msg, d) => add('error',   msg, d || 6000),
    warning: (msg, d) => add('warning', msg, d),
    info:    (msg, d) => add('info',    msg, d),
  }), [add])


  return (
    <ToastContext.Provider value={toast}>
      {children}
      {/* Toast container: región viva para que el lector de pantalla los lea;
          los errores, con role="alert", interrumpen */}
      <div role="status" aria-live="polite" className="toast-context-contenedor">
        {toasts.map(item => {
          const c = COLORS[item.type]
          return (
            <div key={item.id} role={item.type === 'error' ? 'alert' : undefined} className="toast-context-aviso" style={{ '--toast-context-border': `1px solid ${c.border}`, '--toast-context-border-left': `4px solid ${c.fg}` } as CSSProperties}>
              <div className="toast-context-icono" style={{ '--toast-context-background': c.bg, '--toast-context-border': `1px solid ${c.border}`, '--toast-context-color': c.fg } as CSSProperties} aria-hidden="true">{ICONS[item.type]}</div>
              <div className="toast-context-mensaje">
                {item.message}
              </div>
              <IconButton onClick={() => dismiss(item.id)} ariaLabel={t('toast.close')} className="toast-context-boton-cerrar"><X size={14} aria-hidden /></IconButton>
            </div>
          )
        })}
      </div>
      <style>{`
        @keyframes toast-in {
          from { opacity: 0; transform: translateX(40px) scale(0.95); }
          to   { opacity: 1; transform: translateX(0) scale(1); }
        }
      `}</style>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be inside ToastProvider')
  return ctx
}

export default ToastContext
