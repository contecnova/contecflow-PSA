/// <reference types="vite/client" />
import './silenciarAvisoDeDevTools'
import './fuentes'  // tipografías locales (@fontsource, 23-11-2026: sin Google, RGPD)
// Patch HTMLCanvasElement.getContext so Plotly 3D charts don't trigger the
// "willReadFrequently" browser warning on repeated getImageData calls.
// Audit #C9: getContext is a heavily overloaded method (2d / webgl / bitmaprenderer
// / webgl2). Re-typing the patched signature would require replicating every
// overload, so we cast through `any` once at the install site instead.
;(function patchCanvasGetContext() {
  const _orig = HTMLCanvasElement.prototype.getContext
  ;(HTMLCanvasElement.prototype as unknown as { getContext: unknown }).getContext = function (this: HTMLCanvasElement, type: string, attrs?: unknown) {
    if (type === '2d') {
      attrs = { willReadFrequently: true, ...(attrs as object | undefined) }
    }
    return (_orig as unknown as (type: string, attrs?: unknown) => unknown).call(this, type, attrs)
  }
})()

import React from 'react'
import { registrarClienteDeConsultas } from './services/api/refrescoTrasEscritura'
import type { ReactNode } from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'
import { reportMutationError, reportQueryError } from './lib/queryErrorBus'
import App from './App'
import { Button } from './components/ui'
import AppProviders from './AppProviders'
import { useAppLang } from './i18n/AppLangContext'
import { initOfflineSync } from './services/offlineQueue'
import api from './services/api'
import './index.css'
import { GC_DEFAULT_MS, STALE_SHORT_MS } from './constants/timings'
import { registrarServiceWorker } from './pwa/serviceWorker'
import './main.estilos.css'
import { arrancarSesionTemprana } from './context/AuthContext'
import { vigilarPrimeraCarga } from './lib/marcoDiferido'

// PENDIENTE 72: `/auth/me` sale ya, en paralelo con el diccionario y el primer render (ver AuthContext).
arrancarSesionTemprana()

// Initialize offline sync — auto-syncs queued imputations when the browser comes back online
const _bootOfflineSync = () => {
  initOfflineSync(api, ({ synced, failed }: { synced: number; failed: number }) => {
    // Las abandonadas las avisa AuthContext (evento `offline:imputaciones-abandonadas`).
    if (synced > 0) console.warn(`[Contecflow] Offline sync: ${synced} imputations uploaded${failed ? `, ${failed} failed` : ''}`)
  })
}

if (typeof window !== 'undefined' && 'requestIdleCallback' in window) {
  ;(window as Window & { requestIdleCallback: (cb: () => void, opts?: { timeout: number }) => void }).requestIdleCallback(
    _bootOfflineSync,
    { timeout: 1500 },
  )
} else {
  setTimeout(_bootOfflineSync, 0)
}

// ── Error Boundary — captura errores de render Y de lazy loading ──────────────
interface RootErrorBoundaryProps {
  children?: ReactNode
  // i18n translator (`useAppLang().t`)
  t: (key: string, vars?: Record<string, unknown>) => string
}
interface RootErrorBoundaryState {
  error: Error | null
  errorInfo: React.ErrorInfo | null
}
class ErrorBoundary extends React.Component<RootErrorBoundaryProps, RootErrorBoundaryState> {
  constructor(props: RootErrorBoundaryProps) {
    super(props)
    this.state = { error: null, errorInfo: null }
  }

  static getDerivedStateFromError(error: Error): Partial<RootErrorBoundaryState> {
    return { error }
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error('[Contecflow] Error capturado:', error)
    console.error('[Contecflow] Componente:', errorInfo?.componentStack)
    this.setState({ errorInfo })
  }

  render() {
    if (this.state.error) {
      const err = this.state.error
      const isChunkError = err?.message?.includes('Failed to fetch dynamically imported module')
        || err?.message?.includes('Loading chunk')
        || err?.message?.includes('Importing a module')

      return (
        <div className="main-e1">
          <div className="main-e2">⚠</div>
          <h2 className="main-e3">
            {isChunkError ? this.props.t('app_errors.app_load_outdated') : this.props.t('app_errors.app_load_failed')}
          </h2>
          {isChunkError ? (
            <p className="main-e4">
              {this.props.t('app_errors.app_outdated_desc')}
            </p>
          ) : (
            import.meta.env.DEV ? (
              <pre className="ds-card main-e5">
                {err?.message}{'\n\n'}{err?.stack?.split('\n').slice(0, 6).join('\n')}
              </pre>
            ) : (
              <p className="main-e4">
                {this.props.t('app_errors.app_unexpected_desc')}
              </p>
            )
          )}
          <Button size="lg"
            onClick={() => {
              // Limpiar caché y recargar
              if ('caches' in window) {
                caches.keys().then(keys => Promise.all(keys.map(k => caches.delete(k))))
              }
              window.location.reload()
            }}
          >
            {this.props.t('app_errors.app_reload')}
          </Button>
        </div>
      )
    }
    return this.props.children
  }
}

function RootBoundary({ children }: { children?: ReactNode }) {
  // 23-11-2026: un solo traductor de operador (`useAppLang`); fuera `hooks/useAppT`, que traducía aparte.
  const { t } = useAppLang()
  const translate = (key: string, vars?: Record<string, unknown>) => t(key, vars)
  return <ErrorBoundary t={translate}>{children}</ErrorBoundary>
}

// ── QueryClient ───────────────────────────────────────────────────────────────
// Segunda auditoría 2026-11: sin `onError` global una query fallida se veía
// como una lista vacía. El error viaja a ToastProvider por `queryErrorBus`.
const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error, query) => reportQueryError(error, query.meta),
  }),
  // Auditoría 22-11-2026 (M1 del 04b): una mutación sin `onError` propio fallaba
  // en silencio. Ahora avisa con el texto traducido (extractErr vía mensajeDeError).
  mutationCache: new MutationCache({
    onError: (error, _vars, _ctx, mutation) => {
      if (mutation.options.onError) return
      reportMutationError(error, mutation.meta)
    },
  }),
  defaultOptions: {
    queries: {
      staleTime:            STALE_SHORT_MS,      // 30s — datos siempre frescos
      gcTime:               GC_DEFAULT_MS,  // 5min cache
      refetchOnWindowFocus: true,            // refrescar al volver a la ventana
      retry:                1,
    },
    mutations: {
      retry: false,   // las mutaciones no deben reintentarse automáticamente
    },
  },
})
// Tras cualquier escritura con éxito se refrescan las pantallas (refrescoTrasEscritura.ts).
registrarClienteDeConsultas(queryClient)
// PENDIENTE 72: lo accesorio del marco (contadores, avisos, sockets) sale cuando la pantalla tiene sus datos.
vigilarPrimeraCarga(queryClient)
// Auditoría 22-11-2026 (H3 del 05): al cerrar sesión o caducar se vacía la caché;
// en un puesto compartido el siguiente usuario no ve datos del anterior.
window.addEventListener('auth:session-cleared', () => queryClient.clear())

// ── Render ────────────────────────────────────────────────────────────────────
const rootEl = document.getElementById('root')
if (!rootEl) throw new Error('Root element #root not found in index.html')
// Auditoria 2026-09: el `BrowserRouter` llevaba
// `future={{ v7_startTransition: true, v7_relativeSplatPath: true }}`. Esas dos
// banderas servian para adoptar por adelantado el comportamiento de
// react-router 7 estando en la 6; con la 7 instalada **son el comportamiento
// por defecto** y la prop ya no existe, asi que dejarla puesta es un error de
// tipos. Que el proyecto las tuviera activadas es la razon de que la migracion
// 6 -> 7 no haya cambiado nada mas: el codigo ya corria con la semantica nueva.
ReactDOM.createRoot(rootEl).render(
  <BrowserRouter>
    <AppProviders queryClient={queryClient}>
      <RootBoundary>
        <App />
      </RootBoundary>
    </AppProviders>
  </BrowserRouter>
)

// Register service worker for offline support in production builds.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    registrarServiceWorker().catch((err: unknown) => {
      console.warn('[Contecflow] Service worker registration failed:', err)
    })
  })
}
