/**
 * Puntos de corte (PENDIENTE 143, 22-12-2026; docs/GUIA_DE_DISENO.md §5.6): la ÚNICA escala de anchos a los que
 * cambia la maquetación. Antes había 19 valores distintos en `@media`, `matchMedia` e `innerWidth` (480, 520, 560,
 * 600, 640, 700, 720, 760, 768, 769, 820, 860, 880, 900, 960, 1000, 1024, 1200 y 1280).
 *
 * `@media` no admite `var()` y el proyecto no usa PostCSS custom media, así que en las hojas de estilo se escribe
 * el número, siempre uno de esta escala y siempre en sintaxis de rango (`@media (width <= 900px)`), y en el código
 * se usan estas constantes (`hasta('tableta')`, `PUNTOS_DE_CORTE.portatil`). El vigilante
 * `src/__tests__/puntosDeCorte143.test.ts` falla si aparece un ancho fuera de la escala en un `.css`, `.ts` o `.tsx`.
 *
 * Cada nombre es el ancho MÁXIMO (incluido) de su tramo; «desde» un tramo es `> anterior` (`(768px < width)`).
 */
export const PUNTOS_DE_CORTE = {
  /** Teléfono (360–480). */
  movil: 480,
  /** Teléfono grande o apaisado. */
  movilGrande: 640,
  /** Tableta vertical. */
  tableta: 768,
  /** Tableta apaisada: aquí las columnas laterales pasan debajo. */
  tabletaAncha: 900,
  /** Portátil pequeño: aquí el menú lateral pasa a superpuesto. */
  portatil: 1024,
  /** Escritorio: por debajo, el menú lateral se pliega a iconos. */
  escritorio: 1280,
} as const

export type PuntoDeCorte = keyof typeof PUNTOS_DE_CORTE

/** Los anchos de la escala, de menor a mayor (lo que admite el vigilante). */
export const ANCHOS_DE_CORTE: readonly number[] = Object.values(PUNTOS_DE_CORTE)

/** Consulta para `useMediaQuery`/`matchMedia`: hasta ese ancho, incluido. */
export const hasta = (punto: PuntoDeCorte): string => `(width <= ${PUNTOS_DE_CORTE[punto]}px)`

/** Consulta para `useMediaQuery`/`matchMedia`: por encima de ese ancho. */
export const desde = (punto: PuntoDeCorte): string => `(width > ${PUNTOS_DE_CORTE[punto]}px)`

/** ¿La ventana mide como mucho ese ancho? (sin ventana, como en las pruebas de servidor: no). */
export const ventanaHasta = (punto: PuntoDeCorte): boolean =>
  typeof window !== 'undefined' && window.innerWidth <= PUNTOS_DE_CORTE[punto]
