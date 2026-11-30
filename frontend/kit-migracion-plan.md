# Migración al kit — plan de la fase 2

> Generado por `node scripts/kit_pendientes.mjs` a partir de `kit-pendientes.json`. No se edita a mano:
> al terminar un fichero, se vuelve a ejecutar el script (encoge la lista y rehace este plan).

Cada fichero tiene un cupo de incumplimientos por regla (lo que tenía al crear la lista). ESLint y el test
`kitCssSinRestos` fallan si un fichero supera su cupo o si aparece en un fichero que no está en la lista.
Objetivo: dejar cada fichero a 0 y que salga de la lista. Piezas y cuándo usarlas: `src/components/ui/DESIGN_SYSTEM.md`, «Migración al kit».

## Recuento total

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `contec/boton-de-fila-en-sm` | 1 | 1 |
| `contec/sin-boton-nativo` | 0 | 0 |
| `contec/sin-boton-de-icono-propio` | 0 | 0 |
| `contec/sin-tabla-propia` | 0 | 0 |
| `contec/sin-select-nativo` | 0 | 0 |
| `contec/sin-casilla-suelta` | 0 | 0 |
| `contec/sin-input-nativo` | 0 | 0 |
| `contec/sin-fieldset-propio` | 0 | 0 |
| CSS `mayusculas` | 0 | 0 |
| CSS `monoespaciada` | 0 | 0 |
| CSS `colorLiteral` | 0 | 0 |
| CSS `altoFijoControl` | 0 | 0 |
| CSS `minAltoCampo` | 3 | 2 |
| CSS `selectorDsInput` | 8 | 3 |
| CSS `botonDeIcono` | 0 | 0 |
| **Total** | **12** | **6** |

## Campos con etiqueta del kit (vigilante `campos`)

Un campo con etiqueta se escribe SIEMPRE con la prop del componente del kit (`<Select label=… />`, `<Input label=… />`…); el selector de
contexto de una pantalla (proyecto, cliente, sprint, unidad…) va SIEMPRE en `<SelectorDeContexto>`. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `campoConEtiquetaPropia` | 0 | 0 |
| `selectorDeContextoAMano` | 5 | 5 |

## Avisos de configuración y contadores (vigilante `avisos`)

Desde fuera de Configuración se enlaza SIEMPRE con `AvisoDeConfiguracion` (enlace solo a quien puede abrir la sección); los
contadores de pendientes son `BotonConContador` (barras) o `Contador` (menús y listas). Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `enlaceAConfiguracionAMano` | 0 | 0 |
| `contadorAMano` | 0 | 0 |

## Cabeceras de página (vigilante `cabeceras`)

Toda pantalla es `PageShell` + `PageHeader` (portal: `PortalPageHeader`); dentro de Configuración o de una pestaña la cabecera
se adapta sola con `PaginaIncrustada`. Ningún `<h1>` fuera de la cabecera del kit. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `paginaSinCabecera` | 0 | 0 |
| `h1AMano` | 1 | 1 |

## Diálogos (vigilante `modales`)

Ancho por `size` (Modal y PortalModal `sm` 480 / `md` 620 / `lg` 760, `xl` excepcional; Drawer `sm` 480 / `lg` 640), nunca `width=`.
Pie de botones con `PieDeModal` o la prop `footer`. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `anchoSuelto` |0 | 0 |
| `pieDeModalAMano` |0 | 0 |
| `modalXl` |13 | 12 |
| `dialogoPropio` |0 | 0 |

## Tarjetas y separaciones (vigilante `tarjetas`)

Una tarjeta es SIEMPRE `<Card>` del kit (o `.ds-card` donde no haya componente): mismo fondo, borde y radio; relleno por tamaño
(`tamano` normal/compacto/plano, nunca un `padding` propio) y columna con `--card-gap` entre hijos. Un `gap` va siempre con
`display: flex|grid`. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `tarjetaAMano` | 0 | 0 |
| `rellenoDeTarjeta` | 0 | 0 |
| `gapSinFlex` | 0 | 0 |

## Iconos y botones (vigilante `iconosYBotones`)

Icono en la escala 12 · 14 · 16 · 18 · 20 · 28 · 40 y sin `size` donde el kit lo fija (botones, IconButton caja, vacíos, cabecera,
KPI). Botón sin `size`: lo da la zona (`sm` en cabeceras de sección y filas de tabla, `md` en el resto; `lg` solo en pantallas
sueltas). Nada de clases de botón propias que copien una variante: `Button` o `EnlaceBoton`. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `tamanoDeIconoFueraDeEscala` | 0 | 0 |
| `tamanoDeIconoEnBoton` | 0 | 0 |
| `tamanoDeBotonSuelto` | 4 | 2 |
| `botonQueImitaVariante` | 0 | 0 |

## Valores de diseño (vigilante `valores`)

Radios por `--radius-*`, gap/padding/margin por la escala `--space-*` (1px y negativos permitidos), colores por token del tema,
altos de control por `--alto-control-*` y, en línea, solo variables CSS con valores calculados. Mira todo src (kit incluido).
Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `radioLiteral` | 0 | 0 |
| `espacioLiteral` | 7 | 5 |
| `colorSinToken` | 2 | 1 |
| `altoDeControlAMano` | 8 | 6 |
| `estiloEnLineaNoVariable` | 0 | 0 |

## Pastillas, cargas, vacíos y avisos (vigilante `estados`)

Pastilla de estado = `StatusBadge` (filtro o etiqueta con aspa = `Chip`, contador = `Contador`); carga = `<Cargando />` (o esqueletos);
vacío = `<EmptyState />` (`compacto` dentro de tarjetas y paneles); aviso o error en línea = `<Aviso tono>`. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `pastillaPropia` | 12 | 8 |
| `cargaAMano` | 2 | 2 |
| `vacioAMano` | 7 | 7 |
| `avisoPropio` | 1 | 1 |

## Ritmo de página (vigilante `ritmo`)

La página (`PageShell`, `<Page>`, incrustada) separa sus bloques con un solo hueco (`--space-5`) y anula sus márgenes;
ninguna clase de pantalla vuelve a ponerlos con `!important` o más especificidad. Cupo que solo puede bajar:

| Regla | Incumplimientos | Ficheros |
|---|---:|---:|
| `margenSobreElHueco` | 0 | 0 |

## Reparto

| Bloque | Ficheros | Incumplimientos |
|---|---:|---:|
| A. Operador A–L | 2 | 4 |
| B. Operador M–Z (incluido service desk) | 2 | 2 |
| C. Portal de clientes, componentes compartidos y Ajustes | 2 | 6 |

Columnas: botón = `<button>`, tabla = `<table>`, select = `<select>`, casilla = checkbox/radio suelto,
fieldset = `<fieldset>` propio, MAYÚS = text-transform, mono = letra monoespaciada, color = hex/rgb literal,
alto px = `height` fijo en un control.

## Bloque A. Operador A–L — 2 ficheros, 4 incumplimientos

| Área | Fichero |  | botón | botón icono | tabla | select | casilla | input | fieldset | MAYÚS | mono | color | alto px | min alto campo | .ds-input | botón icono CSS | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| components/alm | `components/alm/almIntegracion.css` |  |  |  |  |  |  |  |  |  |  |  |  |  | 2 |  | 2 |
| pages/Imputar | `pages/ImputarPage.css` |  |  |  |  |  |  |  |  |  |  |  |  | 2 |  |  | 2 |

## Bloque B. Operador M–Z (incluido service desk) — 2 ficheros, 2 incumplimientos

| Área | Fichero |  | botón | botón icono | tabla | select | casilla | input | fieldset | MAYÚS | mono | color | alto px | min alto campo | .ds-input | botón icono CSS | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pages/Profitability | `pages/ProfitabilityPage.css` |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  | 1 |
| pages/Timesheets | `pages/TimesheetsPage.css` |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |

## Bloque C. Portal de clientes, componentes compartidos y Ajustes — 2 ficheros, 6 incumplimientos

| Área | Fichero |  | botón | botón icono | tabla | select | casilla | input | fieldset | MAYÚS | mono | color | alto px | min alto campo | .ds-input | botón icono CSS | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| components/auditorias | `components/auditorias/SinConexion.tsx` | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |
| components/planificador | `components/planificador/planificador.css` |  |  |  |  |  |  |  |  |  |  |  |  |  | 5 |  | 5 |
