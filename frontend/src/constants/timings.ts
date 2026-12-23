/**
 * Timing constants centralizados para evitar magic numbers dispersos en pages.
 * Audit #74.
 *
 * Convención: milisegundos a menos que `_SECONDS` o `_MINUTES`.
 */

// ── Debounce / throttle ──────────────────────────────────────────────────
export const SEARCH_DEBOUNCE_MS = 300
export const INPUT_DEBOUNCE_MS = 150
// ── Desplegables ────────────────────────────────────────────────────────
export const DROPDOWN_DELAY_MS = 150

// ── Polling intervals ───────────────────────────────────────────────────
export const NOTIFICATIONS_POLL_MS = 30_000  // 30s
export const PRESENCE_POLL_MS = 60_000
   // 1 min

// Escalones genéricos de refetchInterval / setInterval de sondeo
export const POLL_JOB_STATUS_MS = 1_500      // estado de un trabajo/agente en cola hasta que termina
export const POLL_RUN_DETAIL_MS = 4_000      // detalle de una ejecución de flujo en curso
export const POLL_FAST_MS = 5_000
/** Con avisos en vivo a ráfagas, cada cuánto se vuelven a pedir como mucho (16-12-2026: 120 peticiones por minuto). */
export const AVISOS_REFRESCO_MIN_MS = 10_000
export const POLL_RUN_LIST_MS = 8_000        // lista de ejecuciones de flujo
export const POLL_LIVE_MS = 15_000
export const POLL_ACTIVE_CHAT_MS = 20_000    // mensajes de la conversación abierta en el panel
export const POLL_FREQUENT_MS = 30_000
export const POLL_DEFAULT_MS = 60_000
export const POLL_SLOW_MS = 5 * 60_000
/** PENDIENTE 139 (22-12-2026): los contadores de la barra superior (avisos, alertas, aprobaciones, menciones, chat)
 *  llegan por WebSocket (`contadores`); solo con el socket caído se sondean, y despacio. Antes, cada minuto siempre. */
export const POLL_CONTADORES_RESPALDO_MS = 2 * 60_000
export const CLOCK_TICK_MS = 1_000           // relojes / cronómetros / cuentas atrás de 1s

// Refresco único diferido tras lanzar una operación asíncrona en el backend
export const DELAYED_REFETCH_SHORT_MS = 15_000
export const DELAYED_REFETCH_MS = 30_000

// ── React Query staleTime defaults ──────────────────────────────────────
export const STALE_ALWAYS = 0                       // siempre obsoleto: refetch en cada montaje
export const STALE_VERY_SHORT_MS = 5_000
export const STALE_LIVE_MS = 10_000
export const STALE_NEAR_LIVE_MS = 15_000
export const STALE_PREVIEW_MS = 20_000
export const STALE_SHORT_MS = 30_000
export const STALE_DEFAULT_MS = 60_000
export const STALE_REFERENCE_DATA_MS = 2 * 60_000   // listas para selectores
export const STALE_5_MIN_MS = 5 * 60_000
export const STALE_10_MIN_MS = 10 * 60_000
export const STALE_AI_NARRATIVE_MS = 55 * 60_000    // narrativa IA: justo por debajo de 1h
export const STALE_1_HOUR_MS = 60 * 60_000

// ── React Query gcTime ──────────────────────────────────────────────────
// PENDIENTE 78 (13-12-2026): 5 → 15 min. Volver a una pantalla visitada hace unos minutos la pinta al instante desde
// la caché (y la refresca detrás si ha caducado) en vez de arrancar en blanco.
export const GC_DEFAULT_MS = 15 * 60_000
// PENDIENTE 101 (22-12-2026): espera antes de reintentar una consulta fallida si el servidor no manda `Retry-After`
// (la misma escala que react-query: 1 s, 2 s, 4 s… hasta 30 s). Con `Retry-After` (503 `servidor_ocupado`), la suya.
export const REINTENTO_BASE_MS = 1_000
export const REINTENTO_MAX_MS = 30_000

// ── Sesión ──────────────────────────────────────────────────────────────
// PENDIENTE 70: fuera IDLE_WARNING_MS/IDLE_LOGOUT_MS, TOAST_DEFAULT_MS, STALE_15_MIN_MS y
// RETRY_*_DELAY_MS: sin ningún uso (solo un test que comprobaba su orden).
export const SESSION_EXPIRED_NOTICE_MS = 4_000

// ── Page sizes (movidos a ./pagination; re-exportados por compatibilidad) ─
export { DEFAULT_PAGE_SIZE, SMALL_PAGE_SIZE, LARGE_PAGE_SIZE, MAX_PAGE_SIZE } from './pagination'

// ── Feedback de UI (mensajes "guardado"/"copiado", redirecciones) ───────
export const UI_FEEDBACK_MS = 2_000
export const UI_FEEDBACK_SAVED_MS = 2_500
export const UI_FEEDBACK_LONG_MS = 3_000
export const SUCCESS_MESSAGE_MS = 5_000
export const SUCCESS_MESSAGE_LONG_MS = 6_000
export const REDIRECT_AFTER_SUCCESS_MS = 1_400
export const NOTIFICATION_BEEP_MS = 120

// ── Debounces específicos ───────────────────────────────────────────────
export const PREFERENCES_SAVE_DEBOUNCE_MS = 500
export const SLOW_INPUT_DEBOUNCE_MS = 400     // vistas previas / sugerencias pedidas al servidor
export const LIVE_VALIDATION_DEBOUNCE_MS = 600

// ── Chat: indicador "escribiendo" ───────────────────────────────────────
export const TYPING_IDLE_MS = 4_000           // deja de emitir "escribiendo" tras 4s sin teclear
export const TYPING_SWEEP_MS = 2_000          // barrido de usuarios que escriben (página de chat)
export const TYPING_SWEEP_PANEL_MS = 1_500    // barrido en el panel lateral de chat
// PENDIENTE 90: el borrador de una conversación se guarda tras este rato sin teclear (no una llamada por tecla).
export const CHAT_DRAFT_SAVE_MS = 1_500

// ── WebSocket ───────────────────────────────────────────────────────────
export const WS_RECONNECT_INITIAL_MS = 1000
export const WS_RECONNECT_MAX_MS = 30_000
export const WS_HEARTBEAT_MS = 25_000
export const WS_RECONNECT_DELAY_MS = 5_000    // reconexión fija (sin backoff)
export const WS_STREAM_RECONNECT_MS = 2_000   // reconexión del stream en vivo de la plataforma de datos
export const WS_PING_INTERVAL_MS = 30_000
export const ANIMATION_NORMAL_MS = 200
export const PROGRESS_BAR_DONE_MS = 600
export const PROGRESS_BAR_RESET_MS = 950
export const FIT_VIEW_DELAY_MS = 100          // esperar al render antes de encuadrar el lienzo
export const FOCUS_DEFER_MS = 10              // esperar al render antes de devolver el foco

// ── Service worker (PENDIENTE 55 [A5], docs/auditoria/55_SERVICE_WORKER.md) ──
// Van a `public/sw.js` en la URL del registro (`src/pwa/serviceWorker.ts`). Se pueden cambiar al construir con
// VITE_SW_ESPERA_NAVEGACION_MS y VITE_SW_MAX_ESTATICOS (frontend/.env.example); 0 = sin tope.
const ajusteVite = (valor: unknown, defecto: number): number => {
  const n = Number(valor)
  return valor !== undefined && valor !== '' && Number.isFinite(n) && n >= 0 ? n : defecto
}
/** Espera a la red en una navegación antes de servir la copia guardada del index (si la hay). */
export const SW_ESPERA_NAVEGACION_MS = ajusteVite(import.meta.env.VITE_SW_ESPERA_NAVEGACION_MS, 8_000)
/** Entradas como máximo en la caché de estáticos del SW (las más antiguas salen primero). Una compilación trae ~730
 * ficheros en `assets/` (medido 09-12-2026): caben dos versiones; la caché ya no crece sin límite entre despliegues. */
export const SW_MAX_ESTATICOS = ajusteVite(import.meta.env.VITE_SW_MAX_ESTATICOS, 1_500)
/** PENDIENTE 72: tope de espera de lo accesorio del marco (contadores, avisos, cronómetro, sockets) cuando la pantalla
 * no termina su primera carga antes (`src/lib/marcoDiferido.ts`). */
export const MARCO_DIFERIDO_TOPE_MS = ajusteVite(import.meta.env.VITE_MARCO_DIFERIDO_TOPE_MS, 2_500)
