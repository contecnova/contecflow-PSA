# Guía de diseño de contecflow

Esta guía describe el sistema visual de contecflow tal como está en el código,
para poder construir otras soluciones de la casa con el mismo aspecto y el
mismo comportamiento.

- **Fuente:** el propio código. `frontend/src/index.css` (tokens y temas),
  `frontend/src/constants/theme.ts` (colores para gráficas), `frontend/src/components/ui/`
  (componentes) y `frontend/eslint.config.js` (reglas).
- **Fecha de la medición:** 02-11-2026. Todas las cifras de uso, contraste y
  tamaño salen de ejecutar algo contra el repositorio ese día. Cuando el código
  cambie, se vuelven a medir; no se copian de aquí.
- **Cómo leerla:** cada apartado dice qué hay y cómo usarlo. El apartado 15
  reúne los defectos que tenía contecflow, los que ya están arreglados (con la
  medida nueva) y los que quedan y **no se deben copiar**.
- **La guía corta** de los componentes sigue en
  `frontend/src/components/ui/DESIGN_SYSTEM.md`. Esta la amplía y la corrige
  donde no coincide con el código.

---

## 1. Principios

La cabecera de `index.css` los resume en cinco: **calma visual, densidad de
información elegante, precisión, velocidad percibida y sin fricción**. En la
práctica se traducen en ocho reglas:

1. **Oscuro por defecto y denso.** Es una herramienta de trabajo de jornada
   completa: superficies oscuras de poco contraste entre sí, texto base de
   13 px y mucha información por pantalla.
2. **El color significa algo.** El acento marca la acción principal y lo
   activo. Verde, ámbar, rojo y azul se reservan para estados (bien, aviso,
   error, información). El violeta marca IA y funciones premium.
3. **Nada a mano.** Ni un color, ni un tamaño de letra, ni un radio escrito
   como literal: todo sale de un token. Lo vigila ESLint (apartado 14).
4. **Lo mismo se ve igual.** Dos pantallas que muestran el mismo tipo de
   registro lo colocan igual. Si el registro es el mismo, es la misma pantalla.
5. **Tres estados siempre.** Toda lista o panel que carga datos tiene
   *cargando*, *vacío* y *error*, y los tres están diseñados.
6. **Toda acción responde.** Guardar avisa; borrar pide confirmación; un botón
   que espera no se puede volver a pulsar.
7. **Ningún texto en el código.** Todo pasa por las traducciones (es, en, zh).
8. **Todo se abre, se edita y se enlaza (17-12-2026, PENDIENTE 88).** Toda fila
   o tarjeta se abre; lo que el servidor deja editar se edita en su pantalla;
   nada que parezca pulsable está muerto; lo relacionado son enlaces con código
   y nombre; los indicadores filtran. Cómo hacerlo, en el apartado 8.6.

---

## 2. Color

### 2.1 Superficies

Cinco escalones, del fondo hacia el primer plano. Valores del tema base
(`:root`, que la aplicación llama *Oscuro clásico* o `dark`):

| Token | Valor | Uso |
|---|---|---|
| `--surface-0` | `#080c14` | Fondo de la aplicación (`--bg` es su alias) |
| `--surface-1` | `#0d1220` | Barra lateral, paneles, fondo de los avisos |
| `--surface-2` | `#111827` | Tarjetas y modales |
| `--surface-3` | `#172133` | Tarjeta elevada, hover, **fondo de los campos** |
| `--surface-4` | `#1e2d45` | Bordes y separadores |
| `--surface-5` | `#253550` | Borde en hover |

La jerarquía se construye con el escalón, no con sombras: una tarjeta
(`surface-2`) sobre el fondo (`surface-0`) con borde `surface-4`. Las sombras
se reservan para lo que flota (modales, menús, avisos).

### 2.2 Texto

| Token | Valor | Uso | Contraste sobre `surface-2` |
|---|---|---|---|
| `--text-1` | `#f0f4ff` | Títulos, valores, texto principal | 16,1:1 |
| `--text-2` | `#a8b8d4` | Etiquetas, descripciones | 8,8:1 |
| `--text-3` | `#7689a8` | Secundario, pistas, fechas | 5,0:1 |
| `--text-4` | `#4a5a78` | **Decorativo**: líneas, deshabilitado. Nunca texto que haya que leer | — |

### 2.3 Acento

| Token | Valor (base) | Uso |
|---|---|---|
| `--accent` | `#4f8ef7` | Botón principal, enlaces, elemento activo |
| `--accent-dim` | `#2d5fd4` | Variante oscura (hover, degradados) |
| `--accent-muted` | `rgba(79,142,247,.08)` | Fondo de lo seleccionado, botón `subtle` |
| `--accent-glow` | `rgba(79,142,247,.15)` | Halo |
| `--accent-border-soft` / `--accent-border` / `--accent-border-strong` | 20 % / 30 % / 40 % | Bordes con acento |
| `--on-accent` | `var(--surface-0)` en los temas oscuros, `#ffffff` en el claro | **Texto sobre el acento**: botón principal, contador de la pestaña activa, `.ds-segmented` activo. Nunca `#fff` a mano |

Cada usuario puede cambiar el acento en su perfil. `applyAccent()`
(`src/utils/appearance.ts`) sobreescribe `--accent`, `--accent-muted`,
`--accent-glow` y `--on-accent` en `<html>`; para `--on-accent` elige, entre
blanco y negro (`--on-accent-light` / `--on-accent-dark`), el que más contrasta
con el color elegido, y con esos dos extremos el peor caso posible es 4,58:1.
Por eso **todo lo que use el acento tiene que leer la variable**, nunca su
valor.

### 2.4 Semánticos

Cada color semántico tiene tres tokens: el color, un fondo al 8 % (`-bg`) y un
borde al 20 % (`-border`).

| Familia | Color base | Significado |
|---|---|---|
| `--success` | `#34d399` | Hecho, en plazo, operativo |
| `--warning` | `#f59e0b` | En riesgo, pendiente, atención |
| `--danger` | `#f87171` | Error, incumplido, destructivo |
| `--info` | `#60a5fa` | Información neutra |
| `--purple` | `#a78bfa` | IA y funciones premium |
| `--orange` | `#fb923c` | Severidad alta (P2), distinta del aviso |
| `--coral` | `#f43f5e` | Sólo para el selector de color |

El tema claro oscurece éxito (`#15803d`), aviso (`#b45309`) y naranja
(`#c2410c`) para que se lean como texto sobre blanco (5,0:1 o más).

**El patrón de una etiqueta de estado:** texto en el color, fondo `-bg` y
borde `-border`. Es lo que hacen `StatusBadge` y `.ds-pill--*`. Si hace falta
otra opacidad, `alpha(color, '20')` de `constants/theme`, que da
`color-mix(in srgb, var(--x) 13%, transparent)`: pegar `'20'` a un `var()` da
CSS inválido y el navegador descarta la propiedad entera.

### 2.5 Colores en JavaScript

Las gráficas (Recharts, SVG, canvas) no pueden leer variables CSS directamente.
Para ellas existen:

- `getCSSVar('--accent')` y `getAccent()`, que leen el valor **del tema activo**;
- el hook `useChartTheme()` (en `src/charts/`), que da los tokens resueltos y se
  actualiza al cambiar `data-theme`;
- `CHART_COLORS`, la paleta de series en orden fijo: acento, verde, ámbar,
  violeta, turquesa, rojo, naranja, rosa, lima, cielo. `CHART_COLORS_EXTENDED`
  la alarga a 12.

`COLOR.*` (en `theme.ts`) valen `var(--token)`: siguen al tema activo y al
acento del perfil, y sirven en `style` y en `fill`/`stroke` de SVG. En canvas,
donde `var()` no se resuelve, `getCSSVar()`.

### 2.6 Ningún color escrito a mano (24-11-2026, paso 5 de estabilidad de diseño)

Fuera de las definiciones de tokens (`src/index.css`), ninguna hoja escribe un
color: ni `#hex`, ni `rgb()`/`hsl()` con números, ni `white`/`black`. Se usa el
token del tema, que cambia con claro/oscuro y con el acento del perfil:

| Lo que se quería | Token |
|---|---|
| Texto sobre un relleno de color (acento, éxito, aviso, peligro) | `--on-accent` (era `color: white`) |
| Fondo / borde de un estado | `--success-bg` / `--success-border` (y `-bg-strong`, `-border-strong`) |
| Otra opacidad de un token | `color-mix(in srgb, var(--x) N%, transparent)` |
| Reflejo o borde claro sobre cristal | `color-mix(in srgb, var(--text-1) N%, transparent)` |
| Sombra | `--shadow-sm|md|lg|menu|dialog…` |
| Velo de un modal | `--overlay*` |

**Excepciones (documentadas):**
- **Gráficas y SVG** con colores de datos: la paleta `CHART_COLORS` /
  `useChartTheme()` (§2.5, §12), nunca hex sueltos.
- **Chat de llamada**: `.call-side` redefine tokens para su fondo oscuro fijo;
  son definiciones y no cuentan.
- Los degradados de marca del portal (`branding.primary_color`) llegan en
  ejecución como variable CSS.

Vigilante: `colorSinToken` (sección `valores` de `kit-pendientes.json`, todo
`src`, kit incluido) y `colorLiteral` (comprobarCss, fuera del kit). stylelint
los marca como aviso (`color-named`, `color-no-hex`, `function-disallowed-list`).
Quedan 2 con cupo: dos sombras compuestas de `index.css` (`.sticky-top--shadow`,
barra lateral en móvil) sin token equivalente. Los otros 5 (`docs-btn-15/16/17`,
`.btn-primary::after`, `.btn-danger:hover`) se fueron con el paso 4: eran botones
propios que ya no usaba nadie y se borraron (con todo el bloque `.btn-*` de `index.css`).

---

## 3. Temas

El tema se fija con `data-theme` en `<html>`. Hay seis, más `system`:

| `data-theme` | Nombre en pantalla | Carácter | Acento |
|---|---|---|---|
| `freight` | Freight Pro | **Por defecto** (servidor y cliente). ERP industrial, grises cálidos, fuente Geist | `#caa34c` (dorado) |
| `dark` | Oscuro clásico | El de `:root`: azul pizarra. No tiene selector propio; cae en `:root` | `#4f8ef7` |
| `midnight` | Midnight | Casi negro | `#5b9cf6` |
| `slate` | Slate | Gris neutro estilo GitHub | `#4493f8` |
| `light` | Claro | Fondo blanco | `#2563eb` |
| `high-contrast` | Alto contraste | Negro puro, bordes forzados | `#60a5fa` |
| `system` | Sistema | Escribe `dark` o `light` según el sistema operativo | — |

Un tema nuevo sólo redefine tokens: superficies, texto, acento, semánticos,
`--bg` y `color-scheme`. Ningún componente pregunta en qué tema está.

### 3.1 Contraste medido por tema

Medido el 02-11-2026 con la fórmula WCAG 2.x sobre `--surface-2` (tarjetas),
leyendo los valores de `index.css`. AA pide 4,5:1 para texto normal.

| Tema | text-1 | text-2 | text-3 | accent | success | warning | danger | orange | `--on-accent` sobre el acento |
|---|---|---|---|---|---|---|---|---|---|
| dark (`:root`) | 16,13 | 8,85 | 5,00 | 5,53 | 9,23 | 8,26 | 6,41 | 7,84 | 6,10 (`#080c14`) |
| freight | 14,24 | 9,40 | 5,41 | 6,72 | 7,09 | 6,99 | 6,40 | 7,04 | 8,29 (`#0a0b0f`) |
| light | 17,85 | 7,58 | 5,02 | 5,17 | 5,02 | 5,02 | 5,79 | 5,18 | 5,17 (`#ffffff`) |
| high-contrast | 18,88 | 14,99 | 8,13 | 7,43 | 10,84 | 11,31 | 6,83 | 8,34 | 8,26 (`#000000`) |
| midnight | 16,71 | 5,95 | 5,39 | 6,86 | 9,95 | 8,91 | 6,92 | 8,46 | 7,35 (`#02040a`) |
| slate | 13,70 | 6,64 | 5,26 | 5,22 | 8,42 | 7,54 | 5,85 | 7,15 | 6,11 (`#0d1117`) |

`system` escribe `dark` o `light`, así que hereda sus filas. Todo pasa AA sobre
las tarjetas. El script recorrió 246 pares (10 colores × 4 superficies × 6
temas, más el texto del botón en cada tema). Mirando el peor fondo de los
cuatro (`surface-0` a `surface-3`) quedaban dos por debajo: `--danger` en
freight sobre `surface-3` (4,36) y en el claro sobre `surface-1` (4,41). Y el
botón de peligro, que pone el rojo sobre su propio fondo teñido
(`--danger-bg`), bajaba a 3,80 y 3,89. Arreglado el 03-11-2026: freight
`#e68b8b` y claro `#c62020`, con sus `-bg` y `-border`; el peor caso de
texto y de botón, en los seis temas, es ahora 4,65.

**`--text-4` no es un color de texto (PENDIENTE 111, 22-12-2026).** El contador del menú (`.layo-contador`) pintaba
`--text-4` sobre `--surface-4`: 1,00:1 en slate, 1,17 en midnight, 1,20 en el claro. Medido en los 6 temas sobre
`--surface-4` (fondo de pastillas y contadores): `--text-3` tampoco llega en 4 de 6 (3,58 freight, 3,90 oscuro, 4,07
claro, 4,14 slate); `--text-2` pasa en todos (mínimo 5,06 en midnight), así que el contador usa `--text-2`. Los otros 8
usos de `--text-4` como texto (separadores de las migas, pie de la entrada y de la de restablecer contraseña, textos
apagados de GRC y del perfil, separador de migas del portal) y 3 colores de estado en línea pasan a `--text-3`, que
pasa AA sobre `surface-0` a `surface-3` en los 6 temas (mínimo 4,54). `--text-4` queda para lo decorativo: líneas de
grafos, puntos de estado. Vigilante: `src/__tests__/contrasteDeTemas111.test.ts`, que lee los tokens de `index.css` de
cada tema y exige AA en `text-1`/`text-2` sobre `surface-0..4` y `text-3` sobre `surface-0..3`, y prohíbe
`color: var(--text-4)` en cualquier CSS o estilo de componente.

**Con un acento elegido en el perfil**, el texto del botón sale de
`applyAccent()`: Índigo `#4f8ef7` 6,54 · Violeta 7,72 · Teal 6,20 · Azul 8,26 ·
Rosa 5,72 · Ámbar 9,78 · Verde 10,92 · Coral 9,28. Antes, en blanco, iban de 1,92
a 3,67.

**Sin elegir, manda el acento del tema** (opción *Acento del tema* del perfil).
Hasta la migración 112 el perfil nacía con `#4f8ef7` y el servidor lo devolvía
cuando faltaba, así que tapaba siempre el acento del tema: con sesión iniciada
nadie veía el dorado de `freight`. En una solución nueva, el acento del usuario
es opcional y vacío por defecto.

---

## 4. Tipografía

### 4.1 Familias

- **Texto:** `--font-sans` = Geist y la del sistema, en todos los temas (09-12-2026, PENDIENTE 56: fuera DM Sans,
  que solo usaban los temas distintos del de por defecto `freight`).
- **Monoespaciada:** `--font-mono` = Geist Mono y la monoespaciada del sistema. Para
  números de registro, código, horas y claves.
- Se sirven desde el propio host con `@fontsource` (`src/fuentes.ts`): Geist 400–800 y Geist Mono 400–500.
  Vigilante: `src/__tests__/guiaLoQueQuedaACero.test.ts`.

### 4.2 Escala

La escala tiene muchos escalones (con medios píxeles), pero el uso real se
concentra en estos:

| Token | Tamaño | Uso |
|---|---|---|
| `--text-2xs` | 10 px | Micro: contadores, etiquetas de bloque en mayúsculas |
| `--text-xs` | 11 px | **Etiquetas de campo** (mayúsculas), pies, pistas |
| `--text-sm` | 12 px | Texto secundario, descripciones, campos `.ds-input` |
| `--text-base` | 13 px | **Texto de trabajo por defecto**, botones, campos de los formularios |
| `--text-md` | 14 px | Título de tarjeta o de grupo |
| `--text-lg` | 16 px | Título de modal y de sección (h2) |
| `--text-xl` | 20 px | Título de página (h1) |
| `--text-2xl` | 24 px | Valor de KPI |
| `--text-3xl` | 28 px | Número destacado |

El `body` está a 14 px con `line-height: 1.5`, pero los componentes fijan
13 px (`--text-base`). Una solución nueva debería poner el `body` también a
13 px y ahorrarse la diferencia.

**Pesos:** 400 en el cuerpo; 600 (`--font-semibold`) en etiquetas, botones y
títulos de tarjeta; 700 en títulos de modal y de página; 800 sólo en cifras.

### 4.3 La etiqueta de campo

Es el patrón tipográfico más repetido de la aplicación:

```css
font-size: var(--text-xs); font-weight: 600; color: var(--text-2);
text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 5px;
```

`.ds-eyebrow` es la misma idea para encabezar bloques.

En código, la etiqueta de un campo es la prop `label` del control del kit; cuando junto a la etiqueta va algo más (el
enlace «¿Has olvidado la contraseña?», un botón de sugerencia), la etiqueta a mano lleva la clase del kit
`uiinde-estiloetiqueta` (o `ds-field__label`), nunca una propia. PENDIENTE 55 (09-12-2026): había 16 etiquetas así con
clase propia (11 sin mayúsculas, peso 600 o 700 y la del login en `--text-3`); el vigilante `campoConEtiquetaPropia`
(`scripts/kit/comprobarCampos.mjs`) caza ahora también la `<label htmlFor>` que apunta al `id` de un control del kit
aunque no sean hermanos.

---

## 5. Espacio, radios, sombras y capas

**Espaciado (escala de 4):** `--space-0-5` 2 · `--space-1` 4 · `--space-1-5` 6 ·
`--space-2` 8 · `--space-3` 12 · `--space-4` 16 · `--space-5` 20 ·
`--space-6` 24 · `--space-8` 32 · `--space-10` 40 · `--space-12` 48. No hay
`--space-7`.

**Regla (24-11-2026, paso 5):** todo `gap`, `row-gap`, `column-gap`,
`padding*` y `margin*` va por la escala; nunca un número en px. Permitidos: `0`,
`1px` (ajuste óptico junto a un borde) y los negativos (compensan un relleno).
Un valor fuera de la escala se redondea al escalón más cercano y, **en empate,
al de arriba** (10 → 12, 14 → 16, 18 → 20, 3 → 4, 5 → 6, 7 → 8, 28 → 32).
Escalones añadidos con esta regla: `--space-0-5` (2) y `--space-1-5` (6), los
únicos medios escalones, porque por debajo de 8 px un salto de 4 dobla o parte
el valor (relleno de chips, icono junto a texto); medidos: 327 usos de 2 px y
836 de 6 px. Más de 48 px no es espaciado sino maquetación (cargas de 60 px,
sangrías de 160–180 px de un diagrama): quedan con cupo hasta el paso 6.

Separaciones habituales: 8 entre controles de una fila, 12 entre campos de
un formulario, 16–20 entre bloques de un panel, 20 de relleno de tarjeta
(`--card-pad`; compacta `--card-pad-compacto`, ver §8.5) y 28
de relleno de modal.

**Página:** `--page-pad-x` y `--page-pad-y` (32 px) y `--page-max-w` (1400 px).
Los aplica `PageShell`.

**Densidad del perfil:** `applyDensity()` escribe `data-density` en `<html>`
(un solo sitio) y `index.css` mueve los tokens:

| Densidad | `--text-xs` | `--text-sm` | `--text-base` | `--text-md` | Relleno de página |
|---|---|---|---|---|---|
| `compact` | 10 | 11 | 12 | 13 | 24 |
| `normal` | 11 | 12 | 13 | 14 | 32 |
| `comfortable` | 12 | 13 | 14 | 15 | 40 |

Cambia todo lo que lee esos tokens (unos 4.500 usos de `--text-xs/sm/base/md`).
Un `fontSize` escrito como número en un estilo en línea no se entera.

**Radios:** `--radius-xs` 4 (marcas pequeñas: barras de progreso, `kbd`,
casillas, muestras de color; añadido el 24-11-2026) · `--radius-sm` 6 (chips,
botón pequeño) · `--radius-md` 10 (botón y campo) · `--radius-lg` 14 (tarjeta) ·
`--radius-xl` 18 (modal) · `--radius-full` (píldora, punto). Círculo: `50%`.
`border-radius` va siempre por token; un valor en px se redondea al más cercano
y, en empate, al de arriba (8 → `md`, 12 → `lg`, 16 → `xl`; 2–4 → `xs`;
25 px o más → `full`). `--radius-xs` se añadió porque 6 px ya vuelve píldora una
barra de 4 px de alto (medidos: 108 usos de 4 px, 27 de 3 px y 15 de 2 px).

**Alto de los controles:** `--alto-control-xs` 26 · `--alto-control-sm` 32 ·
`--alto-control` 38 · `--alto-control-lg` 44. Un campo, botón o interruptor
nunca fija `height`/`min-height` en px (redondeo al más cercano; empate, arriba).
No son controles, y quedan fuera de la regla, las cajas de tamaño fijo que no se
pulsan ni se escriben: avatares, cajas de icono, números de paso, filas de
lista.

**Estilos en línea:** en `style={…}` solo van **variables CSS con un valor
calculado en ejecución** (`style={{ '--x': `${pct}%` } as CSSProperties}`) y la
hoja las lee (`width: var(--x)`). Nada de propiedades CSS (`{ top: … }`,
`{ gridColumn: … }`) ni de variables con un valor fijo (`'--x': COLOR.danger`):
lo fijo va en una clase (con modificador si depende de un estado, p. ej.
`nav-hover-item--activo`). Medido el 24-11-2026: 413 `style={{` en 151 ficheros,
casi todos ya con variables; 11 no cumplían (7 variables con valor fijo y 4 con
propiedades CSS) y se pasaron a clases o a variables.

**Vigilante** de todo lo anterior: sección `valores` de
`scripts/kit_pendientes.mjs` (`scripts/kit/comprobarValores.mjs`, todo `src`,
kit incluido): `radioLiteral`, `espacioLiteral`, `colorSinToken`,
`altoDeControlAMano`, `estiloEnLineaNoVariable` y `estiloCambiadoPorJs`, con cupo por fichero que solo
baja. Tras el paso 4 (24-11-2026), que pasó a tokens las reglas de botones (`btn`, `button`, `boton` en el selector,
kit incluido: `Button`, `IconButton.css`, `Controles.css`, `BotonConContador.css`): `radioLiteral` 33 → **0**,
`espacioLiteral` 257 → **18** (rellenos grandes de estados de carga y sangrías de rejilla, fuera de la escala),
`colorSinToken` 7 → **2**, `altoDeControlAMano` 19 → **8** (interruptores, la muestra de color de informes, la barra
superior en móvil a 34 px y la fila de la rejilla persona × día). Redondeo igual que el paso 5 (al escalón más
cercano, empate hacia arriba): el `Button` del kit pasa de 14/18/24 px de relleno lateral a 16/20/24. stylelint (`stylelint.config.mjs`) marca radios, espacios y colores como
aviso al escribir.

**Nada de estilo cambiado desde JS (PENDIENTE 94, parte E, 21-12-2026).** El
paso del ratón, el foco o el estado no se pintan tocando `el.style` en
`onMouseEnter`/`onMouseLeave`/`onFocus`/`onBlur` (ni con `cssText`,
`Object.assign(el.style, …)`, `setProperty` con valor fijo o
`setAttribute('style', …)`): van en la hoja con `:hover`, `:focus` /
`:focus-visible` o una clase modificadora; un elemento creado con
`document.createElement` recibe `className`. Solo valen desde JS: (1) la
geometría calculada (`left`, `top`, `right`, `bottom`, `inset`, `width`,
`height`, `min/max-*`, `transform`, `translate` con un valor medido o que sigue
al puntero: fantasmas de arrastre, capas junto al cursor, listas virtuales) y
(2) `setProperty('--x', valorCalculado)` (color de un dato, acento del usuario);
`removeProperty` no cuenta. El foco de `Input`/`Textarea` del kit es
`.uiinde-box-18.ui-campo-borde:focus` (borde acento al 50 % y anillo de 3 px);
una pantalla que quiera otro borde con foco añade su clase con
`inputClassName` (p. ej. `.uiinde-box-18.ui-campo-borde.rpw-campo-foco:focus`).
Vigilante: `estiloCambiadoPorJs` en la sección `valores` (todos los `.ts`/`.tsx`
de `src` sin tests). Medido el 21-12-2026: 51 cambios en 12 ficheros que no
eran geometría ni variables calculadas → **0**.

**Sombras:** `--shadow-sm` · `--shadow-md` · `--shadow-lg` · `--shadow-accent`.
No hay `--shadow-xl`. El modal usa `0 24px 64px rgba(0,0,0,.7)`.

**Capas (`z-index`):** orden estricto, siempre por token:

| Token | Valor | Para |
|---|---|---|
| `--z-sticky` | 50 | Cabeceras de tabla y barras fijas |
| `--z-sidebar` | 90 | Barra lateral en móvil |
| `--z-mobile-nav` | 100 | Hamburguesa y botones flotantes |
| `--z-dropdown` | 200 | Desplegables |
| `--z-popover` | 400 | Menús contextuales |
| `--z-drawer` | 800 | Paneles laterales |
| `--z-modal` | 1000 | Modales |
| `--z-drag` | 9999 | Lo que se arrastra |
| `--z-tour*` | 99990–99992 | Recorrido guiado |
| `--z-search` | 99998 | Búsqueda global (Cmd+K) |
| `--z-banner` / `--z-toast` | 99999 | Avisos de sistema y emergentes |

### 5.6 Puntos de corte (PENDIENTE 143, 22-12-2026)

Una sola escala de anchos de pantalla, en `frontend/src/components/ui/puntosDeCorte.ts` (exportada por el kit). Antes
había 19 valores distintos (480, 520, 560, 600, 640, 700, 720, 760, 768, 769, 820, 860, 880, 900, 960, 1000, 1024,
1200, 1280); ahora 6:

| Nombre | Hasta (incluido) | Para qué |
|---|---|---|
| `movil` | 480 px | Teléfono (360–480) |
| `movilGrande` | 640 px | Teléfono grande o apaisado: formularios a una columna |
| `tableta` | 768 px | Tableta vertical |
| `tabletaAncha` | 900 px | Las columnas laterales pasan debajo |
| `portatil` | 1024 px | El menú lateral pasa a superpuesto |
| `escritorio` | 1280 px | Por debajo, el menú lateral se pliega a iconos |

- **En CSS** (`@media` no admite `var()` y el proyecto no usa PostCSS custom media): el número de la escala y siempre
  en sintaxis de rango, `@media (width <= 900px)`; un tramo entre dos, `@media (768px < width <= 1024px)`. Nunca
  `max-width:`.
- **En código:** `useMediaQuery(hasta('tabletaAncha'))`, `desde('tableta')`, `ventanaHasta('tabletaAncha')` o
  `PUNTOS_DE_CORTE.portatil`; nunca una consulta escrita a mano.
- Las consultas de contenedor (`@container`) miden la pieza, no la pantalla: no van por esta escala.
- **Cómo se pasaron los 19 a la escala:** cada uno al punto más cercano que no cambia nada en los anchos típicos
  (360, 768, 1024, 1280 y 1440): 520 → 480; 560, 600, 700, 720 y 760 → 640 (720 y 760 no pueden ir a 768 sin cambiar
  la tableta vertical); 820 → 768; 860 y 880 → 900; 960 y 1000 → 900 (1000 no puede ir a 1024); 1200 → 1024 (no puede
  ir a 1280); 769–1024 → `768px < width <= 1024px`. Solo cambian los anchos intermedios no típicos (p. ej. 700 px).
- **Vigilante:** `frontend/src/__tests__/puntosDeCorte143.test.ts` falla con un ancho fuera de la escala en `@media`
  (CSS o estilos en plantilla de un `.tsx`), con `max-width:`/`min-width:` en `@media`, `useMediaQuery` o `matchMedia`,
  o con un `innerWidth <= N` fuera de la escala.
- **Prueba en teléfono:** `python scripts/e2e.py --movil` pasa los flujos extremo a extremo en 360×740 táctil.

---

## 6. Movimiento

- Curva por defecto en todo: `--easing`, `cubic-bezier(0.4, 0, 0.2, 1)`.
- Duraciones: 0,15 s para hover y bordes; 0,2 s para la entrada del modal
  (`fadeUp`); 0,25 s para avisos y para la barra lateral móvil.
- Pulsar un botón lo escala a 0,97.
- Animaciones disponibles: `fadeUp`, `fadeIn`, `slideIn`, `spin`, `shimmer`
  (esqueletos), `pulse-dot` y `progress-indeterminate`.
- Con `prefers-reduced-motion: reduce` todas las animaciones y transiciones
  pasan a 0,01 ms. Se respeta sin excepciones.

---

## 7. Estructura de la aplicación

- **Barra lateral** de 222 px, que se pliega a 46 px. A 1024 px o menos pasa a
  ser un panel superpuesto con hamburguesa y velo.
- **Menú lateral por rol (PENDIENTE 144, 22-12-2026):** con «Todo» y la barra ancha, arriba «Lo esencial» del rol
  (≤ 10 pantallas), después sus 1-3 categorías principales y el resto dentro de «Más»: como mucho 15 entradas a primer
  nivel (`permisos/menuPorRol.ts`, vigilante `menuPorRol144.test.ts`). Nada sale del menú: cada pantalla sigue en su
  categoría. Una pantalla de «Lo esencial» no despliega además su categoría; una de «Más» abre «Más» sola. Con la
  barra plegada a iconos o un espacio de trabajo concreto, todas las categorías como antes.
- **Barra superior** con migas de pan, búsqueda (Cmd+K), creación rápida,
  cronómetro, avisos y perfil. A 1024 px o menos el **botón del menú es el primero de la barra**, en la fila de la
  ruta (13-12-2026; antes flotaba fijo y tapaba la barra y la banda del MFA). A 640 px o menos los botones son
  cuadrados de `--alto-control-sm` y no se encogen; el perfil y «Salir» suben a la fila de la ruta y la búsqueda y los
  botones ocupan la segunda fila entera (si aún no caben, bajan alineados, nunca montados).
- **Página:** `PageShell` (relleno y ancho máximo) más `PageHeader` (título,
  subtítulo, migas, acciones y exportar). Es el par más usado: 87 y 89
  ficheros. `<Page>` los combina en uno y lo usan 13 páginas.
- **Pestañas** para dividir una página grande (`Tabs`, 24 ficheros). La pestaña
  activa se puede enlazar con `?tab=` (lo hace Ajustes).
- **Configuración:** por bloques. Cada bloque tiene una explicación de una línea
  arriba, a la derecha el botón «+ Nuevo», y debajo la lista o el estado vacío.

**Puntos de corte:** la escala de §5.6 (480, 640, 768, 900, 1024 y 1280 px). Incluye
márgenes seguros (`--safe-*`) para el notch y la PWA instalada.

### 7.1 Cabecera de página y páginas incrustadas (24-11-2026, paso 1 de estabilidad de diseño)

> **Regla: toda pantalla del operador es `PageShell` + `PageHeader` (o `<Page>`, que los junta).** Icono en caja de
> 36 px, título (`h1`), subtítulo de una línea, cifras opcionales (`meta`), acciones a la derecha y «Exportar Excel» si
> la pantalla tiene una lista. El título de página no se pinta con un `<h1>` propio en ningún otro sitio.

```tsx
<PageShell>
  <PageHeader icon={<Shield size={18} />} title={t('nav.raci')} subtitle={t('raci.subtitle')} actions={botonAnadir} />
  …
</PageShell>
```

- **Separación estándar (tokens):** cabecera → contenido `--space-6` (24) con raya y `--space-5` (20) de relleno
  inferior; pestañas → contenido `--space-5` (20), la pone `Tabs` y **ninguna pantalla la cambia** (antes 12, 16, 18, 20
  o 22 según la pantalla). Dentro de `.ds-page` (`<Page>`) la separación es el `gap` de la pila (20) y `Tabs` no suma margen.
- **Ficha de un registro** (proyecto…): la misma cabecera, con `breadcrumb` (vuelta a la lista y código), estado y
  riesgo en `meta` y las acciones a la derecha; las pestañas de la ficha son `Tabs` del kit.
- **Páginas incrustadas: un solo patrón.** Cuando una pantalla entera se monta dentro de otra, el contenedor la envuelve
  en `<PaginaIncrustada.Provider value={…}>` (`components/layout/incrustacion.ts`) y la pantalla no se toca:
  - `PageShell` no añade el relleno ni el ancho de página;
  - **en Configuración** (`value={{ titulo, descripcion }}` con los del catálogo): `PageHeader` pinta una cabecera de
    sección (`h2`, tamaño `--text-lg`, icono de acento sin caja, sin raya), con **el título y la descripción de la sección**
    (los mismos que la navegación de Configuración), sus acciones y su «Exportar Excel» a la derecha;
  - **en una pestaña** (`value={EN_PESTANA}`: Tiempo, ficha del proyecto, Campos personalizados) o en una sección que ya
    pinta su tarjeta con título (`envolver`/`enlace` del catálogo): la pestaña la nombra, así que de la cabecera **solo
    queda la barra de acciones** a la derecha (y las cifras de `meta` a la izquierda);
  - nunca migas ni cabecera fija;
  - **«Exportar Excel» una sola vez:** lo pone la pantalla incrustada (sabe qué lista exportar y cuándo hay algo); el
    contenedor no pone el suyo (`<Page showListExport={false}>` en Configuración; `showListExport={false}` en Tiempo y
    en la ficha del proyecto). Antes, «Tipos de incidencia» en Configuración salía con su cabecera de página y un
    segundo «Exportar Excel».
  - La bandeja (`/inbox`) usa todavía la prop `embedded` de sus tres pantallas, que da el mismo resultado (barra de
    acciones sin cabecera).
- **Portal de clientes:** cabecera propia del portal, `PortalPageHeader` (`pages/portal-client/PortalUI.tsx`), en todas
  sus secciones (inicio, roadmap, UAT, solicitudes, soporte, mensajes, documentos, wiki, facturas, encuestas, avisos y
  perfil), con las mismas medidas que la del operador (caja de icono de 36 px, separación `--space-6`/`--space-5`,
  acciones que bajan de línea). No lleva «Exportar Excel».
- **Pantallas sueltas** (sin menú ni barra; no llevan `PageHeader`): acceso (`LoginPage`, `ResetPasswordPage`, acceso y
  recuperación del portal), públicas (`AprobacionPorCorreoPage`, `PortalPublicViewPage`, `IntakeFormPage`), errores
  (`ForbiddenPage`, `NotFoundPage`) y la llamada a pantalla completa (`CallPage`). Los bloques `heading1` del contenido de
  un documento (wiki, roadmap del portal) son texto del usuario, no cabeceras. El título de un documento dentro de una
  pantalla (wiki) es `h2`.
- **Vigilante:** sección `cabeceras` de `kit-pendientes.json` (`scripts/kit/comprobarCabeceras.mjs`, cupo que solo baja):
  `paginaSinCabecera` (`*Page.tsx` sin `PageHeader` ni `<Page>`, fuera de las pantallas sueltas) **0**; `h1AMano`
  (`<h1>` fuera de `PageHeader`/`PortalPageHeader`) **1** (`WikiPage`: título del modo presentación a pantalla completa).
  Medido antes: 46 `*Page.tsx` sin el literal `PageHeader` (36 usaban `<Page>` en varias líneas y sí tenían cabecera; de
  verdad faltaba en 10, 8 de ellas pantallas sueltas) y 15 `<h1>`.

---

## 8. Componentes

Se importan de `src/components/ui`. Entre paréntesis, en cuántos ficheros
`.tsx` se usan (de 254).

**Separación entre bloques de la página (29-11-2026).** `PageShell` (`.page-content`) y `Page` (`.ds-page`) separan
siempre sus bloques directos con el mismo hueco (`--space-5`) y anulan los márgenes verticales propios de esos bloques;
la cabecera conserva su separación estándar. Ninguna pantalla pone márgenes entre bloques de página: así ningún aviso,
fila de cifras o tabla queda pegado al anterior (caso: aviso de Firma electrónica pegado a las cifras).

**Una sola pila en las tres formas de página (30-11-2026, punto 11).** La regla vale igual para `PageShell`
(`.page-content`), `<Page>` (`.ds-page`) y la página incrustada en Configuración o en una pestaña
(`.page-shell--incrustada`); está en `index.css`, no en cada pantalla:

- **Hueco único `--space-5` (20 px)** entre bloques y **márgenes verticales anulados** en los bloques directos. Antes
  `.ds-page` no los anulaba (un bloque con `margin-bottom: 16px` dejaba 36 px) y la incrustada era un bloque sin hueco
  (los bloques quedaban pegados si la pantalla había quitado sus márgenes).
- **Cabecera:** 24 px en página (`--space-6`); en la incrustada con título, 16 px (`--space-4`), como una sección de
  Configuración; en una pestaña solo queda la barra de acciones, a 20 px.
- **Envoltorio sin clase** (un `<div>` que agrupa los bloques de una pestaña, o el panel `role="tabpanel"` sin clase)
  se apila igual que la página (mismo hueco y márgenes anulados). Con clase propia, la pantalla decide su `display`;
  para una lista dentro de la página, la pila del kit (`.ds-stack-sm` 8 · `.ds-stack` 12 · `.ds-stack-lg` 20), nunca
  márgenes en los elementos (caso: lista de menciones, antes `margin-bottom` en cada tarjeta).
- **Nadie gana al hueco:** una clase de pantalla no vuelve a poner margen vertical a un bloque de página con
  `!important` ni con más especificidad (`.ds-row-wrap.x`, `#id`). Medido el 30-11-2026: 5 (pestañas de Licencias y
  activos ×2 y de Hojas de horas con `!important`; píldoras y barra de filtros de Tareas con `.ds-*.x`) → 0.
- **Vigilante:** sección `ritmo` de `kit-pendientes.json` (`scripts/kit/comprobarRitmo.mjs`, cupo que solo baja):
  `margenSobreElHueco` **0**.

### 8.1 Button (107 ficheros, 708 usos)

- **Variantes:** `primary` (acento con texto `--on-accent`) · `secondary` (`surface-3`
  con borde) · `danger` (fondo y borde de error) · `ghost` (transparente con
  borde de acento) · `link` (texto en acento, sin caja). `subtle` está retirada (se pinta como `secondary`).
- **Tamaños:** `sm` 32 px, letra 12, icono 14 · `md` 38 px, letra 13, icono 16 (por defecto) · `lg` 44 px, letra 14,
  icono 18. `xs` (26 px) está **retirado** desde el 24-11-2026 y se pinta como `sm`: había dos alturas compactas (26 y
  32) en la misma fila que `IconButton variante="caja"` (32).

#### 8.1.1 Regla de tamaño por contexto (24-11-2026, paso 4 del programa de estabilidad de diseño)

> **El tamaño del botón lo pone la zona, no la pantalla.** Un `Button` (o `PortalButton`, `EnlaceBoton`) sin `size` toma
> el de la zona en la que está (`ZonaDeBotones` del kit, `components/ui/tamanoDeBoton.tsx`); el icono lo pone el botón.

| Contexto | Botón con texto | Solo icono | Icono |
|---|---|---|---|
| Cabecera de página (`PageHeader`/`PortalPageHeader` `actions`, incluido «Exportar Excel») | `md` (defecto) | `IconButton variante="caja"` | 16 |
| Cabecera de sección (`Section actions`; la zona la pone el kit) | `sm` | caja `sm` | 14 |
| Filas de tabla (`Tabla`/`TablaSimple`; la zona la pone el kit), filas y tarjetas de una lista (`AccionesDeFila`) | `sm` | caja `sm` (32) | 14 / 16 |
| Barras de herramientas sin campos | `sm` | caja `sm` | 14 |
| Junto a campos (fila de filtros, formulario) | `md` (mismo alto que el campo, 38) | caja `md` | 16 |
| Pie de diálogo (`PieDeModal` / `footer`) | `md`; **nunca** `size` | — | 16 |
| Estado vacío (`EmptyState action`, `Tabla vacio.accion`) | `md` (el kit vuelve a `md`) | — | 16 |
| Chat (`components/chat`) | — | `BotonDeChat` = caja `sm` | 16 |
| Pantallas sueltas (acceso, públicas, errores) | `lg` | — | 18 |

- **Cómo lo hace el kit:** `Section` (acciones) y `Tabla`/`TablaSimple` fijan `sm`; `Modal`, `PortalModal`, `Drawer`,
  `EmptyState` y el vacío de `Tabla` vuelven al defecto (`md`) aunque se abran desde una fila o una sección. Un `size`
  explícito gana siempre y es una excepción contada (`tamanoDeBotonSuelto`): `xs` y `md` explícitos no se escriben (`xs`
  retirado, `md` es el defecto); `lg` solo en pantallas sueltas (excepciones con cupo: el «Enviar» de Imputar y los tres
  controles del cronómetro, acciones únicas de una pantalla de una sola tarea).
- **Acciones de una fila o tarjeta de lista (30-11-2026, punto 11): `AccionesDeFila`.** Fuera de `Tabla`/`TablaSimple`
  y de `Section`, las acciones de cada elemento de una lista (un `<li>`, lo que pinta un `.map`, un componente
  `Fila…`/`Tarjeta…`/`…Item`) van en `<AccionesDeFila>` del kit: es `.ui-acciones` (fila de 6 px, arriba a la derecha,
  sin estirarse) y pone `sm` a sus `Button` con texto, el mismo alto que `IconButton variante="caja"`. Sustituye a
  `<div className="ui-acciones">` (23 usos pasados) y a los `size="sm"` uno a uno (que siguen valiendo cuando el
  contenedor tiene su propia colocación). **No son filas** y van en `md`: una tarjeta suelta (también la compacta) con
  un formulario (su «Guardar» va con los campos), los botones junto a campos, un grupo de botones que es lo que se
  repite (opciones, formatos, sprints de una barra), el pie de un diálogo y el estado vacío. `variant="link"` no tiene
  caja ni alto: va con la letra de su línea y no cuenta.
- **Vigilante de filas:** regla de ESLint `contec/boton-de-fila-en-sm` (`scripts/eslint/kit-sin-marcado-propio.mjs`,
  cupo por fichero en `kit-pendientes.json`, sección `eslint`). Medido el 30-11-2026 con la regla (por la sintaxis, no
  por nombres de clase): **14 botones de fila en `md` en 10 ficheros → 1** (`auditorias/SinConexion.tsx`, zona de
  Auditorías F4: lo cierra su agente). El «≈230» que se estimó el 24-11 contaba los botones sin `size` fuera de una zona
  con un nombre de clase de «fila» (`frm-fila`, `dem-fila`…): casi todos son filas de formulario (`md` correcto), no
  filas de una lista. Recuento completo del 30-11 (fuera del kit): 945 `size="sm"` explícitos y 1.515 botones sin
  `size`: 778 en diálogos, 90 en cabeceras de página, 59 en vacíos, 38 en secciones o tablas, 77 junto a campos y ~470
  en paneles y formularios sueltos (`md` correcto).
- **Icono del botón:** se pasa sin `size` (`icon={<Plus />}` o como hijo directo); el CSS del kit lo pone a 14 / 16 / 18
  según el botón (el de `link`, a 14).
- **Navegar con aspecto de botón:** `EnlaceBoton` (`to` interno o `href` + `externo`), mismas variantes, tamaños, icono y
  zona que `Button`. Nunca una clase propia sobre `<Link>`/`<a>` que imite un botón.
- **Variantes coherentes:** un solo `primary` por zona (pantalla, tarjeta, pie); el resto `secondary`; `ghost` para una
  acción secundaria destacada sin caja rellena; `danger` para borrar/anular. Ninguna clase propia copia una variante
  (`botonQueImitaVariante`).
- **Migración del 24-11-2026:** 359 `size="xs"` → `sm`; 8 `size="md"` explícitos quitados; 6 `size="sm"` en pies de
  diálogo quitados (y uno reordenado: «Cancelar» a la izquierda). Botones propios pasados al kit: cabecera, acciones y
  enlaces de la ficha del proyecto (`pd-btn-*`, `pd-enlace-cabecera`, `pd-enlace-rapido`), «Exportar Excel» de
  `PageHeader` (`pagehead-row-1`), «Ver todas las alertas» (`alertsdr-sx2`), el `Btn` de administración del chat
  (`cadm-btn`), los de Configuración › Organización/Usuarios/Campos (`set-btn-save/cancel/edit/warn/ok/delete`), enviar
  de «Restablecer contraseña» (`rpw-btn-2`), proyectos (`prj-btn-base-2`, `prj-btn-ghost-xs`, `prj-btn-xs-3`), descarga
  de documentos del portal (`cpp-btn`), PDF del acta de activos, métricas de informes (`rep-btn-sm-3`), menciones
  (`ment-btn`), ejemplo de búsqueda (`srch-btn`), botones de ticket en service desk (`u-btn-outline-sm`) y el selector de
  visibilidad de la wiki (`wk-vis-btn` → `Segmentado`). Borradas ~120 reglas CSS de botones propios (65 de ellas, de clases
  que ya no usaba nadie), el bloque `.btn-*` de `index.css` y el CSS muerto de `PortalButton` (`.portal-button*`). Las reglas de botón que quedan, con valores por token (radios, espacios, altos).
- **Vigilante:** sección `iconosYBotones` de `kit-pendientes.json` (`scripts/kit/comprobarIconosYBotones.mjs`, cupo que solo
  baja): `tamanoDeBotonSuelto` **4** (Imputar 1, cronómetro 3), `botonQueImitaVariante` **0**.
- **Comportamiento:** con `loading` muestra un indicador **y se deshabilita**,
  así no se envía dos veces. Al deshabilitarse queda a opacidad 0,5 y con
  `aria-disabled`. Por defecto es `type="button"`, para que no envíe
  formularios sin querer.
- **Reglas:** un solo botón principal por zona. Cancelar va a la izquierda y la
  acción a la derecha. Borrar es `danger`, o `secondary` con el texto en rojo
  si va en una fila de una lista.

### 8.1 bis Botones de solo icono: `IconButton variante="caja"` (23-11-2026)

Las acciones de solo icono de una tarjeta, fila o cabecera (editar, borrar,
más, copiar, historial, cerrar) son **iguales en toda la aplicación y se ajustan
al icono**: cuadrado de 32 px (`--alto-control-sm`) con icono de 16 px, borde
fino `--surface-4`, radio medio, fondo transparente e icono gris centrado; el
de borrar, con el icono en rojo y un borde rojizo suave (`tono="peligro"`).
Van juntos, con 6 px entre ellos, arriba a la derecha, dentro de
`.ui-acciones`. Nunca se estiran con el contenido de al lado: antes, en
Proveedores, un nombre de dos líneas alargaba el botón porque la cabecera
estiraba a sus hijos y el botón no tenía alto fijo.

```tsx
<div className="ui-acciones">
  <IconButton variante="caja" ariaLabel="Editar Acme"><Pencil /></IconButton>
  <IconButton variante="caja" tono="peligro" ariaLabel="Borrar Acme"><Trash2 /></IconButton>
</div>
```

- **Un icono, un significado (24-11-2026):** `Trash2` solo para borrar o
  archivar; desactivar una persona/contacto usa `UserX`; la supresión RGPD,
  `ShieldX`. Dos acciones distintas nunca comparten icono en la misma fila.
- Tamaños `xs` 26 / `sm` 32 (por defecto) / `md` 38 px; tonos `neutro`,
  `peligro`, `acento`. Detalle y excepciones: `frontend/src/components/ui/DESIGN_SYSTEM.md`.
- Migración del 23-11-2026: 115 botones de solo icono hechos a mano
  (`Pulsable`/`Button` con un icono por único hijo o `Button icon` sin texto)
  y 109 `IconButton` simples de editar/borrar/más/copiar pasaron a la caja; 27
  excepciones justificadas en línea; se quitaron ~70 clases CSS propias de botón de icono que quedaron muertas.

### 8.2 Modal (paso 3 del programa de estabilidad, 24-11-2026)

Medido antes: 17 anchos distintos de `width={N}` (380 a 880) en 159 `Modal`, 4 `PortalModal` y 11 `Drawer`.
Ahora el ancho lo da el kit, nunca la pantalla.

- **Anchos de `Modal` y `PortalModal` (prop `size`):** `sm` 480 (formulario corto, confirmación) · `md` 620 (formulario
  normal, **por defecto**) · `lg` 760 (tablas, editores, formularios de varias columnas) · `xl` 1040 (**solo excepcional**).
  Tokens `--ancho-modal-sm/md/lg/xl` en `src/index.css`. `width=` queda como prop obsoleta y está vigilada (cupo 0).
- **Anchos de `Drawer`:** `sm` 480 (por defecto) o `lg` 640 (tablas o fichas largas); tokens `--ancho-drawer-sm/lg`.
- **Desplazamiento de `Drawer`** (15-12-2026): el panel desplaza lo que no cabe (`overflow-y: auto` en `.drawer`).
  Un panel con cabecera fija y cuerpo propio desplazable sigue igual; uno sin él ya no corta el contenido.
- **Cómo se eligió el tamaño al migrar:** hasta 500 → `sm`; 520 a 680 → `md`; 700 en adelante → `lg`. Cifras: `Modal` 39 `sm`,
  101 `md`, 21 `lg` (3 de ellos bajados desde `xl`), 13 `xl`; `PortalModal` 4 `md`; `Drawer` 5 `sm`, 6 `lg` (los modales sin ancho ya usaban el defecto, que
  pasa de 520 a 620).
- **`xl` solo para vistas grandes de lectura** (13 usos, cupo `modalXl`). Revisados el 24-11-2026; bajaron a `lg` la
  configuración del cuaderno, el formulario de lección y el registro de ejecución de ticket a PR (formularios y un bloque de log).
  Se quedan en `xl`, con su motivo: ficha de factura, ficha de presupuesto (pestañas) y ficha de lección (tabla + rejilla);
  ficha de PIR (la carga con su `Spinner` va igual de ancha para que no salte); ficha de software y detalle de hallazgo
  (pestañas y tablas); plan de riesgo de software (tabla de 7 columnas); certificaciones: aplicabilidad (3 tablas) y NIS2
  (relojes + tabla de comunicaciones de 5 columnas); dibujo del cuaderno (el lienzo fija el ancho); adjunto del chat
  (vista previa); traza de la instancia BPM; y, desde el 09-12-2026, plan de auditoría de certificaciones (agenda editable
  en tabla de 7 columnas y tabla de muestras). Desde el 09-12-2026 (PENDIENTE 56) no son cupo de deuda: están, con su
  motivo y cuántos, en `XL_PERMITIDOS` de `scripts/kit/comprobarModales.mjs`. Un `xl` nuevo o de más cuenta como
  `modalXl`: se baja a `lg` o se añade a mano a `XL_PERMITIDOS` con su motivo, y aquí.
- Atrapa el foco, cierra con Esc y al pulsar fuera, y devuelve el foco al elemento que lo abrió. Lleva `role="dialog"` y `aria-modal`.
- **Estructura:** título (16 px, 700), subtítulo opcional, el contenido y el **pie**.
- **Pie:** `PieDeModal` del kit (o la prop `footer` de `Modal`/`PortalModal`, que lo pinta igual): línea fina arriba, botones
  alineados a la derecha. Orden: la acción **destructiva del propio registro** (Borrar, Anular, Cancelar cronómetro…) a la
  izquierda del todo, luego el secundario («Cancelar»/«Cerrar») y por último el **principal** a la derecha. Nunca
  `<div className="u-actions-N">` ni una clase propia (`*-acciones`, `*-botonera`, `*-footer`). Migrados 121 pies de `u-actions-8/10`
  y 125 con clase propia (de ellos 8 con la acción destructiva a la izquierda) y borradas 40 reglas CSS que quedaron sin uso.
  Excepciones: los botones dentro del cuerpo que no son el pie (acciones de fila, de un formulario incrustado en una pestaña
  o tarjeta, p. ej. `cert-acciones` y `almint-acciones` fuera de modales) se quedan como están. Un pie con dos grupos (p. ej. «Sugerencias
  por IA» a la izquierda) va plano dentro de un solo `PieDeModal`, sin anidar. La acción destructiva lleva la clase
  `modal-pie__izquierda` (13-12-2026), que la empuja a la izquierda con `margin-right: auto`; nada de envoltorios ni
  pies propios (`.tsk-footer`, `.tsk-edit-actions` y los de ConfigSla se migraron así).
- **Vigilante `modales`** (`scripts/kit/comprobarModales.mjs`): `anchoSuelto` 0, `pieDeModalAMano` 0, `modalXl` 13. Solo bajan.
- **Nada de `role="dialog"` propio** (30-11-2026, duplicados D-36): un diálogo es `Modal` (o `Drawer` si es un panel
  lateral de detalle). Se migraron 11 que se hacían a mano (planificación inteligente, atajos, comando de voz, nueva
  conversación del portal, EVM, panel de cartera, búsqueda y enlace del chat, nueva conversación y añadir miembros del
  chat, y el detalle de un cambio como `Drawer`). La regla `dialogoPropio` del vigilante tiene cupo `{}`; las únicas
  excepciones, con su motivo, están en `DIALOGOS_PROPIOS_PERMITIDOS` (presentación de la Wiki, popover del planificador
  de recursos, bandeja de avisos, panel flotante del chat, paleta ⌘K, menú de creación del portal y `PortalModal`).
- **Para qué se usa:** crear y editar registros cortos. Si un formulario no cabe en `lg`, es una página.

### 8.3 Confirmación (64 ficheros) y avisos (123 ficheros)

- **Confirmación:** `openConfirmGlobal({ message, onConfirm, danger: true })`
  antes de cualquier acción que destruya algo. Nunca `window.confirm` (quedan 4
  usos antiguos en 3 ficheros).
- **Avisos:** `useToast()` con `success`, `error`, `warning` o `info`. Salen
  abajo a la derecha sobre `surface-1`, con un borde izquierdo del color del
  tipo y fondo y borde de los tokens `-bg`/`-border`, y se cierran solos a los
  4 segundos (6 los errores). El contenedor es una región viva
  (`role="status" aria-live="polite"`), cada error lleva `role="alert"` y el
  botón de cerrar, `aria-label` traducido (`toast.close`).
- **Error del servidor:** `toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))`.
  Se muestra el mensaje del servidor, porque dice qué ha pasado de verdad.

### 8.4 Estados: Cargando, EmptyState, Aviso y esqueletos (29-11-2026, paso 6 de estabilidad de diseño)

> **Regla: una carga, un vacío y un aviso se pintan SIEMPRE con la pieza del kit, con el mismo tamaño y en el mismo
> sitio.** Antes había 45 «Cargando…» escritos a mano, 64 cajas propias alrededor de `<Spinner />` (con rellenos de
> 8 a 60 px), unos 150 vacíos de lista con un texto suelto y unas 45 cajas de aviso propias.

- **Cargando:** `<Cargando />` (kit): el `Spinner` de 22 px centrado, con texto opcional debajo
  (`texto="Cargando facturas…"`, que también es su nombre accesible) y el mismo aire que `EmptyState`
  (`--space-12` arriba y abajo). Dentro de una tarjeta, sección, panel o lista pequeña, `compacto` (`--space-4`).
  Nunca un texto «Cargando…» suelto ni una caja propia con el spinner dentro (`*-loading`, `*-cargando`, 60 px…).
  `<Spinner />` a secas solo va en línea (dentro de una fila, junto a un botón). Para listas y tablas largas, los
  esqueletos (`SkeletonRows`, `SkeletonTable`, `Skeletons.tsx`). La pantalla completa antes de entrar
  (`App.tsx`) es la única caja propia.
- **Vacío:** `<EmptyState icon title description action />`: icono lucide (28 px, sin `size`), título que dice qué
  falta («Aún no hay componentes»), descripción para qué sirve y acción opcional que ofrece crear el primero. El
  vacío de una lista o panel dentro de una tarjeta, sección o pestaña es `<EmptyState compacto title=… />`
  (`--space-5` en vez de `--space-12`, mismo icono). Nunca `lista.length === 0 && <p>{t('…sin_…')}</p>` ni un
  emoji (`u-empty-icon`).
- **Aviso o error en línea:** `<Aviso tono>` (kit): caja con icono de 14 px, fondo y borde del tono, radio
  `--radius-sm` y relleno `--space-3` (la misma caja que `AvisoDeConfiguracion`). Tonos `info` (por defecto),
  `aviso`, `peligro` (errores; `role="alert"`) y `exito`. `titulo` en negrita (p. ej. el mensaje del servidor
  encima de la lista de errores), `icono` propio y `accion` (botón o enlace a la derecha). No es para lo que se va
  solo (`useToast`), para el error de un campo (prop `error` del campo del kit, `.u-field-error`) ni para una carga
  que falla (`EstadoDeError`).
- **Error al cargar:** `EstadoDeError` (o un `Aviso tono="peligro"` dentro de un panel) más el contenido anterior.
  Una pantalla nunca se queda en blanco.
- **Vigilante:** `scripts/kit_pendientes.mjs`, sección `estados` (`scripts/kit/comprobarEstados.mjs`), cupo que solo
  baja: `cargaAMano` 3 (pantalla de arranque de `App.tsx` y dos cargas dentro de una tarjeta: el editor del cuaderno
  y los documentos de una ficha), `vacioAMano` 8 (textos que no son vacíos de lista: ayudas, bienvenida del chat,
  «cumplimiento al día»… y la pantalla de error de `App.tsx` con emoji) y `avisoPropio` 1 (banda de error de la
  llamada, que ocupa todo el ancho).

### 8.5 Superficies: Card, `.ds-card` y Section

**Una sola tarjeta (24-11-2026, paso 2 de estabilidad de diseño).** Toda
superficie con fondo, borde y radio dentro de una página es `<Card>` del kit o,
donde no haya componente (una fila `<li>`, un `<Pulsable>`, un enlace), la clase
`.ds-card`. `<Card>` y `<PortalCard>` pintan `.ds-card` por dentro, así que el
operador y el portal tienen la misma tarjeta.

- **Aspecto fijo:** fondo `surface-2`, borde `1px solid surface-4`, radio
  `--radius-lg` (14). La pantalla no repite fondo, borde, radio ni relleno.
- **Relleno por tamaño, con tokens:** `normal` `--card-pad` (20 px, la de por
  defecto), `compacto` `--card-pad-compacto` (12 × 16 px: filas de una lista
  de tarjetas, avisos, cifras pequeñas) y `plano` (0: lista o tabla dentro, con
  sus filas de `10px 14px` separadas por `border-top: 1px solid var(--surface-4)`
  salvo la primera). En el componente, `<Card tamano="compacto">` /
  `<PortalCard tamano="plano">`; en marcado, `.ds-card--compacto` /
  `.ds-card--plano`. Nunca `padding` propio en la clase de la pantalla.
- **Dentro de otra tarjeta o panel:** `inset` (`<Card inset>` o
  `.ds-card--inset`): fondo `surface-3`, radio `--radius-md`, relleno compacto.
- **Separación entre hijos:** la tarjeta es una columna flex con `--card-gap`
  (12 px; compacta e inset `--card-gap-compacto`, 8 px). Los hijos no se
  separan con márgenes. Una tarjeta cuyo contenido es una fila (icono + texto +
  acción) pone `display: flex; flex-direction: row` en su clase; una con texto
  corrido o elementos en línea, `display: block`.
- **Estados:** `accent` (`.ds-card--accent`) y pulsable (`onClick` en `Card`, o
  `.ds-card--clickable`, con foco visible). El color de un borde de estado
  (`border-color: var(--danger)`) sí va en la clase de la pantalla.
- **Especificidad 0:** las reglas de `.ds-card` van con `:where()`, así que la
  clase propia de la pantalla gana siempre, sea cual sea el orden de carga de
  las hojas (antes un retoque podía perder o ganar según la carga).
- **No son tarjetas** (no llevan `.ds-card`): modales y diálogos (`Modal`),
  menús y paneles flotantes, lienzos y diagramas, chips y pastillas
  (`StatusBadge`), botones (`Button`) y campos (el kit de formularios).

**`gap` siempre con flex o rejilla.** Un `gap` en un elemento que no es
`display: flex` ni `grid` no hace nada y los hijos quedan pegados (pasó con
«Previsualizar» y con «Enviar» del chat del portal). Se pone el `display` en la
misma clase o se usa `.ds-stack` / `.ds-row`.

**Vigilante:** `scripts/kit_pendientes.mjs`, sección `tarjetas`
(`scripts/kit/comprobarTarjetas.mjs`), con cupo que solo baja:
`tarjetaAMano` (regla con fondo de superficie + borde + radio fuera del kit),
`rellenoDeTarjeta` (`padding` propio en una clase que va sobre una tarjeta del
kit) y `gapSinFlex`. Medido el 24-11-2026: 337 reglas de tarjeta propias en 144
hojas, con 77 rellenos distintos; quedan 3 (el botón «Ver todas» del panel de
alertas y los dos enlaces de la cabecera de la ficha del proyecto, que son
botones y van con el paso 4), `rellenoDeTarjeta` 0 y `gapSinFlex` 0.
**30-11-2026 (punto 11): `tarjetaAMano` 6 → 0.** Las piezas pequeñas con borde que
quedaban pasan a la pieza del kit que les toca, no a una tarjeta inventada: el
selector de modo de Buscar → `Segmentado`; los pasos de un flujo de aprobación
(GRC) y de un proceso (BPM) → `Chip`; el plan arrastrable de una celda de
Capacidad → `.ui-chip` (solo queda su colocación en la clase de la pantalla); el
día del calendario del planificador → `.ds-card--inset` (tarjeta dentro de otra,
como el día de Calendario, con el mismo «hoy»: borde y fondo de acento); la caja
con borde del perfil en la barra superior desaparece y «Salir» es
`IconButton variante="caja"` como el resto de botones de la barra.
- `<Section title subtitle actions>`: bloque con título dentro de una página.

### 8.6 Datos: StatusBadge, KpiCard, DataTable y TableControls

- **`Tabla`: columna que titula la fila (13-12-2026).** La celda `cabeceraDeFila` no baja de
  `--tabla-ancho-min-titulo` (240 px) salvo que la columna lleve `ancho`; con muchas columnas el título ya no se
  parte en una palabra por línea (lo demás se desplaza dentro del marco de la tabla).
- **`Tabla`: códigos y última fila (13-12-2026).** La columna `codigo` nunca se parte («ALR-» / «0023»); otras
  columnas que no deben partirse (fechas, importes) llevan `sinSalto`. La última fila no lleva línea en ninguna celda
  (tampoco en la que titula la fila). Vigilante `tablaUltimaFilaSinLinea.test.ts`.
- `<StatusBadge kind>`: `neutral`, `success`, `warning`, `danger`, `info`,
  `accent`, `purple` y `orange`, con punto opcional (`dot`), `outline`, `color` libre (el color de un dato) y
  `caps={false}` para etiquetas de texto (sin mayúsculas).
- **Pastillas (29-11-2026, paso 6):** toda pastilla de estado o etiqueta es `StatusBadge`; un filtro que se
  activa o una etiqueta con aspa para quitarla es `Chip` (`activo`, `onClick`, `onQuitar` + `etiquetaQuitar`
  para el nombre accesible cuando no es un filtro); un contador de pendientes es `Contador`/`BotonConContador`
  (§8.11). Nunca una clase propia con `border-radius: var(--radius-full)` y fondo de tono. El tono sale de una
  función de la pantalla cuando depende de un dato (`tonoDePolitica`, `TONO_DE_ESTADO` de ausencias).
  Vigilante `pastillaPropia` (sección `estados`): medido 33 reglas propias; quedan 12, que no son pastillas de
  estado sino controles o piezas del chat (reacciones, separadores de día, «pincel» arrastrable del cuadrante,
  chips vivos del cuaderno, rótulos sobre el vídeo de la llamada, enlaces a entidades del chat, casillas con
  forma de chip de políticas y del cuadrante, chips pulsables del planificador).
- `<KpiCard icon label value sub trend>` para cifras de panel, en una rejilla
  `.ds-grid-stats` (columnas de 180 px o más).
- **Tablas:** `TableControls` da ordenación (`useSort`, `SortableTH`),
  búsqueda, filtros y alternar entre tabla y tarjetas. `DataTable` existe, pero
  apenas se usa (2 ficheros). Las cabeceras fijas usan `--z-sticky`.
- `ColVisibility` deja al usuario elegir las columnas.
- **Fichas y enlaces (17-12-2026, PENDIENTE 88).** La ficha abierta va en la dirección: `useFichaEnUrl()` lee y escribe
  `?id=`, así se comparte y se cierra con «atrás». Para ir a otra pantalla, `useIr()`: `onClick={ir('/risks')}` devuelve
  `undefined` si la persona no puede abrirla, y la `KpiCard` deja de parecer pulsable. Una cifra sin destino ni filtro
  no lleva `onClick`. Lo que ya no se puede cambiar se enseña en solo lectura y con el motivo.
  Direcciones que abren algo: `/tasks?id=`, `/demand?id=`, `/chat?conv=`, `/projects?create=1`, `/risks?create=1`,
  `/client-portal?tab=messages&project=&conversation=` y `/fde?pestana=portal&aprobacion=`. Quien enlaza con un parámetro
  comprueba que la página lo lee: lo vigila `tests/test_todo_lo_editable_tiene_pantalla_2026_12.py` ([README §16.5](GUIA_DE_IMPLANTACION.md#165-pruebas)).

### 8.6 bis Páginas largas de texto: `DocumentoMarkdown` (16-12-2026)

Para páginas que se leen de arriba abajo (el manual): títulos con ancla, listas numeradas, tablas, avisos con `Aviso`,
capturas y el nombre real de los botones. Las respuestas cortas de la IA y los artículos siguen con `MarkdownText`.
Ninguno admite HTML. Ver [MANUAL.md](MANUAL.md).

### 8.7 Selectores de entidad

`ClientSelect`, `UserSelect`, `ProjectSelect`, `ContractSelect` y otros diez.
Todos los módulos comparten la misma consulta y su caché, así que un cambio de
nombre se ve en todas partes; muestran el nombre, guardan el identificador y no
admiten texto libre. Son un `<select>` con la lista entera. Para entidades que
pueden tener cientos de registros, en una solución nueva, mejor un selector con
búsqueda en el servidor.

### 8.8 Pestañas

`<Tabs items active onChange variant="pill|underline" size>`. Cada pestaña
admite contador e icono. Sigue el patrón ARIA: `role="tablist"` y `role="tab"`,
`aria-selected` en la activa, que es la única en el orden de Tab; las flechas,
Inicio y Fin mueven el foco y seleccionan, saltando las deshabilitadas.
`PortalTabs` usa el mismo teclado (`useTabListKeys`).
Separación pestañas → contenido: `--space-5`, la del propio `Tabs`; no se sobrescribe con una clase (§7.1).
**Móvil (13-12-2026):** a 640 px o menos las pestañas van en **una sola fila con desplazamiento horizontal** (sin barra
visible) y la activa se trae a la vista al cambiar; antes las 10 de FDE ocupaban 4 filas. Lo hace `Tabs`, ninguna pantalla.

---

### 8.9 Selector de contexto de la pantalla: `SelectorDeContexto` (24-11-2026)

El selector de contexto de una pantalla (proyecto, cliente, unidad, sprint, periodo…) es SIEMPRE el de Matriz RACI:
una tarjeta con campos del kit con etiqueta («PROYECTO»), desplegable de ancho estándar y texto claro, y un hueco opcional
de acciones. Ningún selector de contexto va suelto en una barra, a todo el ancho ni con etiqueta propia.

```tsx
<SelectorDeContexto acciones={<Button onClick={sincronizar}>Sincronizar</Button>}>
  <Select label={t('uikit.etiqueta_proyecto')} placeholder={false} value={project} onChange={e => setProject(e.target.value)}>
    <option value="">{t('raci.selecciona_un_proyecto')}</option>
    {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
  </Select>
</SelectorDeContexto>
```

Claves de etiqueta comunes (es/en/zh): `uikit.etiqueta_proyecto`, `etiqueta_cliente`, `etiqueta_sprint`, `etiqueta_periodo`,
`etiqueta_unidad`. Varios campos (proyecto + sprint, proyecto + periodo con `SelectorDePeriodo` bajo una
`<span className="uiinde-estiloetiqueta">`) caben en el mismo `SelectorDeContexto`. Los selectores dentro de un `Modal`,
`Drawer` o `FormField` son campos de formulario, no contexto. El vigilante `selectorDeContextoAMano` cuenta los
`Select`/`ProjectSelect`/`ClientSelect` de contexto fuera de `SelectorDeContexto`. Un diálogo propio (`role="dialog"`,
p. ej. la ficha flotante de una reserva) cuenta como formulario, igual que un `Modal` (24-11-2026).
PENDIENTE 94 (21-12-2026): el vigilante reconoce también nombres con prefijo o sufijo (`jiraProject`, `projectFilter`,
`project_id`). No son contexto: una unidad de medida (minutos/horas), el campo de una fila de lista, el campo de un
objeto de formulario y un filtro con opción «todos» dentro de `BarraDeFiltros`/`FiltrosDeLista` (filtra una lista, no
cambia la pantalla). Un selector que manda en toda la pantalla aunque tenga «todos» (p. ej. gastos del equipo: KPI y
gráficas) va en `SelectorDeContexto`.

### 8.10 Enlaces a Configuración: `AvisoDeConfiguracion` (24-11-2026)

> **Regla (decidida por el usuario el 24-11-2026): desde fuera de Configuración, a Configuración solo se llega con
> `AvisoDeConfiguracion`.** Antes había 28 enlaces a `/settings/…` en 25 pantallas y solo unos 5 miraban el permiso:
> quien no podía configurar pulsaba y acababa en un 403.

El componente dice **qué pasa** (el estado: «Ningún proveedor de firma configurado») y:

- a quien **puede** abrir la sección (la misma regla que el menú de Configuración: capacidad de la sección + bloqueo por
  ruta, `puedeVerSeccion`), le añade el enlace «Ir a Configuración › <sección>»;
- a quien **no puede**, le enseña el mismo aviso con «Pídeselo a tu administrador.» y **sin enlace**.

```tsx
// Aviso (caja con fondo y borde del tono): lo ve todo el mundo.
<AvisoDeConfiguracion seccion="esign">{t('esign.sin_proveedor_configurado')}</AvisoDeConfiguracion>
<AvisoDeConfiguracion seccion="cmdb-software" tono="peligro">{t('sw.esc_fallo', { nombre })}</AvisoDeConfiguracion>
<AvisoDeConfiguracion seccion="proveedores" tono="info">{mensaje}</AvisoDeConfiguracion>
// Solo el enlace, en una ayuda o una barra (sin permiso no pinta nada):
<AvisoDeConfiguracion seccion="policies" consulta="dominio=licencias" variante="enlace" texto={t('alm_uso.ir_a_politicas')} />
// Botón de un estado vacío o de una fila de botones (sin permiso no pinta nada):
<AvisoDeConfiguracion seccion="git" variante="boton" texto={t('git_integration.conectar_repositorios')} />
```

- **Tonos:** `aviso` (falta configurar, por defecto), `peligro` (algo falla por la configuración), `info` (aún no hay
  catálogo). Icono, fondo y borde salen de los tokens `--warning-*`, `--danger-*`, `--info-*`.
- **Texto del enlace:** por defecto «Ir a Configuración › <nombre de la sección>» (`uikit.config_ir_a` + `ajustes.s_<id>`);
  `texto` solo cuando la acción tiene nombre propio («Conectar repositorios», «Credenciales»).
- **Tarjetas o pasos de una lista** (Ausencias → Políticas/Flujos, pasos de los ejemplos): `usePuedeConfigurar(seccion)` +
  `rutaDeConfiguracion(seccion, consulta)`; nunca la ruta escrita a mano.
- Dentro de un modal, `alPulsar={onClose}` lo cierra al navegar.
- **Vigilante:** `enlaceAConfiguracionAMano` (`scripts/kit/comprobarAvisosYContadores.mjs`, sección `avisos` de
  `kit-pendientes.json`, cupo 0): `<Link to>`, `navigate()`, `href` o `to:` a `/settings/…` o a una ruta antigua de
  Configuración fuera de Configuración, del menú, del buscador y de las rutas. No cuentan las redirecciones
  (`<Navigate … replace />`).

### 8.11 Contadores de pendientes: `BotonConContador` y `Contador` (24-11-2026)

> **Regla (pedida por el usuario con captura el 24-11-2026): un contador de pendientes es siempre el de la bandeja.**
> Antes la bandeja (sobre) se ponía del color de aviso con el número AL LADO, y la campana y el chat llevaban una
> pelotita roja con el número ENCIMA sin cambiar de color.

- **`BotonConContador`** — botones de barra con pendientes (campana de avisos del operador y del portal, bandeja, chat):
  32 px (`--alto-control-sm`; 34 px en la barra superior en móvil), radio `--radius-sm`. Sin pendientes: neutro
  (`--surface-3`, borde `--surface-4`, icono `--text-2`). Con pendientes: **el botón entero toma el tono** (fondo, borde e
  icono) y **el número va al lado del icono** («99+» desde 100). Abierto o activo: acento. El nombre accesible lleva el
  número (`ariaLabel`: «Bandeja de entrada: 3 pendientes»); el número visible es `aria-hidden`.

  ```tsx
  <BotonConContador to="/inbox" icono={<Inbox aria-hidden />} contador={total}
    tono={alertas > 0 ? 'peligro' : 'aviso'} ariaLabel={t('layoutshell.bandeja_pendientes', { n: total })} />
  ```

- **`Contador`** — la misma cifra como pastilla en menús y listas (menú lateral del operador y del portal, lista y raíl
  del chat, panel flotante del chat). `punto` es la marca sin número del menú plegado; la clase propia solo lo coloca.
- **Tonos:** `peligro` = alertas; `aviso` = pendientes de hacer (bandeja, aprobaciones, avisos sin leer, pendientes del
  portal); `acento` = mensajes sin leer del chat.
- **Vigilante:** `contadorAMano` (literal «99+» fuera del kit, cupo 0).

### 8.12 Piezas que no se hacen a mano: pies, botones, barras, celdas, insignias, avisos y esqueletos (21-12-2026)

> **Regla (PENDIENTE 99):** al dar nombre con sentido a las clases CSS (`*-pie-acciones`, `*-barra-*`, `*-celda-*`,
> `*-etiqueta-*`…) salieron piezas que repetían una del kit con su propio CSS. Se pasaron todas al kit y el
> vigilante las mira por sus **declaraciones** y por dónde se usan, no solo por el nombre.

| Pieza | Del kit | Nunca |
|---|---|---|
| Pie de diálogo o de formulario | `<PieDeModal>`; en un formulario incrustado (no diálogo) `<PieDeModal enLinea>` (`.modal-pie--en-linea`: sin borde ni fondo, mismo hueco y orden) | `<div className="x-pie-acciones">` con `display:flex; justify-content:flex-end` y solo botones |
| Botón | `Button` (`primary`/`secondary`/`danger`/`ghost`/`link`, `icon`, `loading`, `size`), `IconButton` (`variante="caja"`, `tono="peligro"`); pestañas `Tabs`; opciones `Segmentado`; filtros `Chip` | `Pulsable` con fondo de acento y `--on-accent`, o con `background:none; border:none` y color (es `variant="link"`) |
| Barra de avance | `<BarraDeProgreso valor max tono alto color segmentos marca etiqueta>` (accesible: `role="progressbar"`, `aria-valuenow`); el tono desde un token del dato con `tonoDeToken('success'…)` o desde el % con `tonoDeCarga`; `LoadBar` es la misma barra con `color` | `role="progressbar"` a mano o un relleno con `style={{'--x-width': `${n}%`}}` |
| Celda de tabla | La densidad de `TablaSimple`/`Tabla`; `ui-tabla__sin-salto`, `ui-tabla__num` | Una clase propia con `padding` en un `<th>`/`<td>` de la tabla del kit |
| Insignia | `StatusBadge` (`kind` para el tono, `color` para el color de un dato, `outline`, `caps`); en el portal `PortalBadge` | `<span className="x-etiqueta-…">` con relleno + radio + fondo o borde |
| Caja de aviso | `Aviso` (`tono`, `titulo`, `icono`, `accion`); la clase propia solo pone márgenes | `*-aviso-*` con fondo de tono |
| Esqueleto | `<Esqueleto alto="titulo" ancho>` (altos con nombre: `linea`, `titulo`, `control`, `kpi`…) (exportado desde `components/ui`) | `className="skeleton-line"` suelto o una regla `.uiskel-*` con `height`/`width` |
| Rejilla de campos | `ui-rejilla-campos` (`--ancho-min-campo` en la clase propia, que no repite la rejilla); tarjetas de opción `ds-opciones` | `repeat(auto-fill, minmax(…))` (o `auto-fit`) propio con campos con etiqueta |

- Una clase propia que se queda junto a la pieza del kit **solo coloca** (márgenes, `flex:1`, ancho de la pista en una
  fila): nunca vuelve a pintar la pieza.
- **Vigilante** (`frontend/scripts/kit/comprobarPiezas.mjs`, sección `piezas` de `kit-pendientes.json`, todas a 0):
  `pieAMano`, `botonAMano`, `barraAMano`, `celdaConRelleno`, `insigniaAMano`, `esqueletoAMano`. Las cajas de aviso las
  ve `avisoPropio` (sección `estados`). Prueba con muestras: `src/__tests__/kitPiezasAMano.test.ts`.
- **Excepciones con motivo escrito** (en el propio fichero de reglas): `BARRAS_PERMITIDAS` (barra de carga de la
  navegación, `TopProgressBar`), `BOTONES_PERMITIDOS` (botón de enviar o grabar del chat único, cifra pulsable de una
  métrica en Demanda) y el botón que lleva `eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: …`. Un
  tramo de cronograma (`--x-left`/`--x-inicio` + ancho en %) no es una barra de avance.
- **Rejillas:** `src/__tests__/rejillaDeCamposDelKit.test.ts` añade la sexta regla (rejilla fluida propia con campos);
  `FLUIDAS_CON_CAMPOS_PERMITIDAS`: `pir-fila-editable` (lista editable con papelera) e `iap-grid` (dos zonas, no campos).

## 9. Formularios

> **Mes (24-11-2026):** `<Input label=… type="month" />` es el campo de mes del kit (AAAA-MM, `min`/`max`); nunca
> `<input type="month">` suelto (lo marca `contec/sin-input-nativo`). Los campos personalizados de las tareas también
> van con la prop `label` (`etiquetaDeCampo(f)` añade el «*» de obligatorio; el booleano es `Checkbox label`).

> **Regla (24-11-2026): los campos con etiqueta siempre con la prop del componente del kit; nunca `<label>` + control sueltos.**
> `<Select label=… />`, `<Input label=… />`, `<Textarea label=… />`, `<CampoFecha label=… />` / `<DateInput label=… />`,
> `<SelectRico label=… />`, `<Buscador label=… />`, `<UserSelect label=… />`, `<ClientSelect label=… />`, `<ProjectSelect label=… />`.
> El kit pone la etiqueta `uiinde-estiloetiqueta` (11 px, 600, mayúsculas, `--text-2`), el control a `--alto-control`,
> los desplegables al ancho estándar `--ancho-min-desplegable` (regla `.ui-field[class="ui-field"]:has(> select)`, que solo
> se aplica si el campo NO lleva clase extra) y el texto en `--text-1` también vacío. Por eso un campo con etiqueta
> **no lleva** `className`, ancho, alto ni clase de etiqueta propios (`spl-label`, `spl-input--project`…): el mismo campo
> («Proyecto») sale igual en todas las pantallas. Si el control está en una celda de tabla o barra sin etiqueta visible,
> va suelto (`<Select suelto aria-label=… />`): no es un campo con etiqueta. Una etiqueta a mano sin control del kit
> (p. ej. sobre un `SelectorDePeriodo`) usa la clase `uiinde-estiloetiqueta`, nunca una propia.
> Vigilante: `node scripts/kit_pendientes.mjs` cuenta (sección `campos` de `kit-pendientes.json`, cupo que solo baja)
> `campoConEtiquetaPropia` y `selectorDeContextoAMano` (ver 8.9). Casos especiales de verdad: comentario `/* excepción kit: motivo */`.

El patrón que siguen las pantallas de configuración, en código:

```tsx
const IS: CSSProperties = { width: '100%', background: 'var(--surface-3)', border: '1px solid var(--surface-4)',
  borderRadius: 8, padding: '9px 13px', color: 'var(--text-1)', fontSize: 'var(--text-base)',
  outline: 'none', fontFamily: 'inherit', boxSizing: 'border-box' }
const LS: CSSProperties = { fontSize: 'var(--text-xs)', fontWeight: 600, color: 'var(--text-2)',
  display: 'block', marginBottom: 5, textTransform: 'uppercase', letterSpacing: '0.06em' }

<div>
  <label style={LS} htmlFor="grp-ola">{t('sd_cfg.ola_hours')}</label>
  <input id="grp-ola" type="number" style={IS} aria-invalid={!valido} aria-describedby="grp-ola-hint" … />
  <div id="grp-ola-hint" style={{ fontSize: 'var(--text-xs)', color: valido ? 'var(--text-3)' : COLOR.danger }}>…</div>
</div>
```

En una solución nueva, esos dos objetos son las clases `.ds-input` y
`.ds-field__label`. No hay que repetirlos en cada fichero (véase el apartado 15).
Medido el 16-11-2026: este patrón (`const IS`/`const LS`) queda en 5 ficheros de
`frontend/src`, y la regla `contec/solo-variables-css-en-style` (apartado 14)
marca su uso en `style`.

**Reglas:**

1. Toda etiqueta va unida a su campo (`htmlFor` e `id`). Si no hay etiqueta
   visible, `aria-label`.
2. Un campo obligatorio lleva `*` en la etiqueta y **el botón de guardar se
   deshabilita** mientras falte o sea inválido. No se deja enviar para mostrar
   el error después.
3. La pista va debajo del campo, en `--text-xs` y `--text-3`. Si el valor es
   inválido, la pista se pone en rojo y el campo lleva `aria-invalid`.
4. Un campo opcional vacío se envía como `null`, no como cadena vacía. La pista
   dice qué significa dejarlo vacío («Vacío: sin OLA»).
5. Dos o tres campos cortos van en rejilla (`2fr 1fr`); los largos y los de
   texto ocupan toda la fila.
6. Lo que valida el cliente lo vuelve a validar el servidor (422 con un mensaje
   legible).

### 9.1 Alturas, iconos en campos y filas de filtros (23-11-2026)

- **Un alto por tamaño** con tokens: `--alto-control` 38 px (campo, desplegable,
  fecha, segmentado, botón normal), `--alto-control-sm` 32, `-xs` 26, `-lg` 44.
  Alto fijo en campos de una línea: el relleno de una pantalla no lo cambia.
- **Icono dentro del campo**, nunca superpuesto a mano: el componente lo centra,
  lo oculta al lector y reserva su hueco (`Input icono` / `iconoFinal` /
  `onLimpiar`). La búsqueda es un componente propio (`Buscador`: lupa, X para
  vaciar con nombre accesible, espera opcional antes de consultar).
- **Fila de filtros ancha:** el buscador crece hasta un máximo legible; se salta
  de línea antes de recortar.
- **Todos los desplegables miden lo mismo (24-11-2026).** Un `Select` con
  etiqueta mide `--ancho-min-desplegable` (320 px) y uno suelto
  `--ancho-min-desplegable-suelto` (200 px), sin depender de sus opciones (antes
  «Unidad» y «Proyecto» salían de anchos distintos en la misma pantalla). En una
  rejilla o columna se estiran como siempre. Un `Select` con clase propia (p. ej.
  el selector de periodo) fija su ancho en su CSS.
  Corrección (24-11-2026, tarde): el ancho **exacto** lo fija `SelectorDeContexto` (320 px, nunca más que el hueco);
  fuera de él solo hay un mínimo común. Se quitó un `contain: inline-size` global que dejaba los desplegables a 0 px
  dentro de contenedores que se ajustan a su contenido.
- **Alineación de filas con campos (24-11-2026).** Nada bajo un control puede
  alargar un campo que comparte fila con botones u otros campos: la ayuda larga
  va debajo de la fila (no en `hint` del campo) y las filas con etiquetas se
  alinean **arriba** si algún campo lleva nota. El selector de periodo muestra su
  explicación como icono ⓘ con tooltip en la misma línea (texto oculto para
  lectores de pantalla), no como línea extra.
- **`gap` solo en flex o grid.** Un `gap` en un contenedor sin `display:flex` o
  `grid` (p. ej. una `Card`) no hace nada y deja controles pegados; se declara el
  `display` en la misma regla (caso «Previsualizar» del constructor de informes).
- **Columna estrecha:** buscador a todo el ancho, segmentado de botones iguales
  para 2–4 opciones cortas, y el resto de dos en dos. Nunca tres desplegables
  que no quepan enteros.
- **Lista nativa con el tema:** `color-scheme` por tema y opciones con tokens.
- **Vigilancia barata:** el test de CSS marca alturas de campo a mano y
  selectores que apuntan a una clase que el componente ya no pone.

Detalle y ejemplos: `frontend/src/components/ui/DESIGN_SYSTEM.md`, «Alturas,
campos con icono y filas de filtros».

### 9.2 Rejilla de campos y desplegables con opción vacía (13-12-2026)

- **Formularios de varios campos: `.ui-rejilla-campos`** del kit (con `__ancho` para un campo a todo el ancho,
  `__accion` para un botón alineado con los campos y `--con-accion`), los campos del kit como hijos directos y el
  error en `error=`, sin `<div>` envoltorios. Nada de rejillas de columnas fijas propias (`*-grid-2`, `*-grid-3`…).
- **Vigilante `rejillaDeCamposDelKit.test.ts`, quinta regla:** una clase CSS de columnas fijas
  (`grid-template-columns` con dos o más pistas fijas) usada en un contenedor que tiene campos con `label=` a
  profundidad ≤ 2 falla. Lista `FIJAS_CON_CAMPOS_PERMITIDAS` con motivo (cupo que solo baja).
- **`Select` con opción vacía propia:** si `options` o los hijos ya traen una opción `''` («Sin clasificar», «Todas»…),
  el kit no añade el «Selecciona…»; así el valor vacío se ve con su nombre y no como un desplegable sin elegir.

### 9.3 Filtro «Archivado» (PENDIENTE 79, 14-12-2026)

- **Lo terminado hace años no sale en las listas por defecto** (ajuste `ARCHIVADO_TRAS_ANIOS`, `app/core/archivo.py`).
  Toda lista que archiva lleva **`FiltroArchivado`** del kit (`components/ui/Controles.tsx`): un `Segmentado` con
  «Activos» (por defecto) · «Archivados» · «Todos» (`uikit.archivo_*`, es/en/zh), en la barra de filtros de la
  pantalla, y manda siempre `archivo` a la API. Hoy: proyectos, tareas (no en «Carga»), tickets («Todos»; «Mi cola»
  solo tiene abiertos) y avisos.
- En la URL, el valor por defecto no se escribe (`valorDeArchivo` lee lo que venga; lo desconocido es «Activos»).
- **Vigilante** `src/__tests__/kitFiltroArchivado.test.tsx`: las cuatro pantallas usan la pieza y mandan `archivo`, y
  ninguna fuera del kit escribe los valores a mano.


---

## 10. Texto e idiomas

- **Tres idiomas:** español (el de referencia y el de respaldo), inglés y chino.
  Ficheros `src/i18n/langs/{es,en,zh}.mjs`, unas 6.000 líneas cada uno.
- **Uso:** `const t = useAppT()` y `t('espacio.clave')` (151 ficheros). Las
  variables se escriben `{nombre}`: `t('sd_cfg.ola_of_queue', { group })`.
- Cada pantalla nueva añade sus claves en **los tres** idiomas en el mismo
  cambio, en un espacio con nombre propio (`sd_cfg`, `service_desk`…).
- **Tono:** español de España, frases cortas y concretas. Se dice qué pasa y
  qué hacer («Rechazar pide el motivo: es lo que recibe el solicitante»), no
  «Error de validación».
- Mayúscula sólo al principio de la frase, en títulos y botones también.
- Los botones son verbos: Guardar, Declarar, Añadir. El de crear lleva «+».
- **Fechas y números:** siempre con un formateador, nunca la cadena ISO cruda.
  `fmtDate`, `fmtDateTime` y `fmtMonth` usan `Intl.DateTimeFormat` en el idioma
  activo: el 2 de noviembre de 2026 sale `02/11/2026` en español,
  `11/02/2026` en inglés y `2026/11/02` en chino. `fmtNumber` y `fmtCurrency`
  también: `1.234.567,5` en español y `1,234,567.5` en inglés; la moneda es la
  que se pase, el idioma sólo cambia cómo se escribe.
- **Importes (PENDIENTE 70):** `fmtCurrency(n, moneda)` exige la moneda: la del
  registro y, si el dato no la trae, la de la empresa, escrita en la pantalla
  (`fila.currency || useFormatoMoneda().moneda`); nunca una fija ni ninguna. Una
  suma de varias filas no mezcla monedas: `fmtSumaPorMoneda(filas, importe,
  moneda)` da una cifra por moneda. Vigilante:
  `src/__tests__/importesConMoneda.test.ts`.
- **Nunca `.toFixed()` en pantalla (PENDIENTE 110, 22-12-2026):** escribe siempre con punto («35.8») y en castellano
  es «35,8». Hay 4 formateadores en `utils/helpers`, todos en el idioma activo y con un `Intl.NumberFormat` por idioma
  y decimales reutilizado: `fmtNumber(n, máx)` (hasta `máx` decimales), **`fmtFijo(n, d)`** (decimales fijos, el
  sustituto directo: CPI `1,00`, `35,8 %`; sin dato, `—`), `fmtPct(n, d)` y `fmtHours(h)`. Se sustituyeron los 71 de
  pages y components. Vigilantes: la regla `contec/sin-tofixed-en-pantalla` (error en `src/pages/**/*.tsx` y
  `src/components/**/*.tsx`; excepción solo si el número no se ve —coordenadas de un trazado SVG— con
  `// eslint-disable-next-line contec/sin-tofixed-en-pantalla -- motivo`) y `src/__tests__/cifrasEnElIdioma110.test.ts`.
- **Formatear a mano:** si hace falta un formato propio, el locale es
  `localeActivo()` de `utils/helpers`, nunca `'es-ES'`:
  `d.toLocaleDateString(localeActivo(), { month: 'short' })`. Con el `lang` del
  hook, `localeActivo(lang)`. Un idioma guardado que `Intl` no reconoce cae a
  castellano en vez de romper la pantalla.

### 10.1 Todo traducido: la regla y su vigilante (24-11-2026)

**Regla.** Todo lo que lee el usuario sale de `t()` con su clave en es/en/zh (y,
si es del portal de clientes, en sus 8 idiomas: `src/i18n/portal/*.ts`). En
inglés y chino **no vale copiar el castellano**; sólo se repite un texto si es un
nombre propio, una sigla, una marca o un código. Tampoco vale un literal en
castellano fuera del JSX que acabe en pantalla: `label: 'Pendiente'`,
`toast.error('No se pudo…')`, `confirm('¿Seguro…?')`, `{x ? 'Sí' : 'No'}`. El
respaldo de `t('mod.clave', respaldo)` no cuenta como traducción: si la clave no
existe, el inglés ve el respaldo en castellano.

**Contenido que viene del servidor.** Lo que siembra el servidor (catálogos,
plantillas, preguntas por defecto) o se traduce en el cliente por clave
(`catalogos.*`, `cert.nivel_*`, `alerts.alert_type_*`…), o el servidor lo
devuelve en el idioma de la interfaz: el cliente manda la cabecera `X-Idioma`
en cada petición (`services/api/clienteBase.ts::idiomaDeLaInterfaz`) y, por
ejemplo, la biblioteca de Certificaciones se traduce con un catálogo
(`app/data/certificaciones/i18n/*.yaml`, docs/CERTIFICACIONES_CONTENIDO.md §9).
Lo que el servidor escribe y guarda (avisos, tareas generadas, preguntas
sembradas) se escribe en el idioma del destinatario o de la empresa con
`textos_de_salida.texto(clave, idioma)`. Una clave del modelo (`anexo_a`,
`itgc`, `responsable_cumplimiento`) nunca se pinta cruda.

**Vigilante.** `node scripts/check_i18n_traducido.mjs` (`npm run
check:i18n:traducido`, puerta de `scripts/ci_local.sh`) falla si aparece algo
nuevo de esto:

| Mide | Ejemplo |
|---|---|
| valores de en/zh (operador) o de los 7 idiomas del portal iguales al castellano | `en.cert.nivel_ley: "ley"` |
| claves que faltan o sobran en un idioma del portal | `portal.pt:dem_titulo` |
| literales en castellano fuera de `t()` (JSX, atributos, `label:`/`title:`/`placeholder:`…, toasts, `confirm`, `new Error`, plantillas) | `label: 'Críticas'` |
| claves pedidas a `t()` que no existen ni en el operador ni en el portal | `t('layoutshell.x')` |

Es un trinquete con lista blanca (`scripts/i18n_traducido_baseline.json`): lo
de hoy que es legítimo (siglas, marcas, nombres, respaldos de claves que sí
existen) está apuntado; si algo de la lista se resuelve, `--actualizar` la
encoge. `--detalle` dice fichero y línea. El contenido del servidor lo vigila
`tests/test_certificaciones_traduccion_2026_11.py` (catálogo y documentos de
Certificaciones completos en en/zh, sin copias).

---

**Un código nunca llega a la pantalla.** Estados, tipos y prioridades se
guardan como códigos (`pending_third`, `cab_review`, `p2_high`) y se enseñan
siempre traducidos. Medido el 03-11-2026: el Service Desk pintaba 12 con
`.replace(/_/g, ' ')` («pending third», «cab review», en inglés con la
interfaz en español), y los nombres de prioridad eran literales en español
también en inglés y en chino. La lista de tickets tenía además su propia
copia de `SBadge`, así que traducir el compartido no la arreglaba. En
contecflow: `SBadge`, `PBadge`, `PRIORITY_LABEL` y `etiquetaSd(grupo, valor)`
de `pages/service-desk/sdUtils.tsx`. En una solución nueva: un mapa por
dominio, una sola copia, y una prueba que falle si se pinta el código.

---

### Nunca ids a la vista (regla permanente, 30-11-2026)

**Ningún identificador llega a una persona.** Nada de lo que se lee —pantallas,
tablas, títulos y migas, avisos y toasts, correos y notificaciones, mensajes de
error, exportaciones (CSV/Excel/PDF/PPTX), nombres de fichero de descarga,
registros de auditoría visibles, respuestas de la IA— muestra un UUID, un id
interno, un campo `*_id` ni el nombre técnico de una tabla, vista, columna o
clave. Se muestra siempre **código y nombre** («PRJ-0001 · Rediseño web»,
«TCK-00042 · No arranca el portátil»), el **nombre de la persona** («Ana
Torres») o, si quien mira no puede ver ese nombre, un **seudónimo**. Si el
registro no tiene ni código ni nombre (borrado, de otra empresa), un respaldo
traducido («Proyecto no disponible»), **nunca** el id ni sus 8 primeros
caracteres.

- **Dónde nace.** El servidor devuelve la etiqueta junto al id, como campo
  nuevo (`project_label`, `entity_label`, `task_code`, `actor_name`,
  `subject_label`…), sin quitar el id: `app/services/etiquetas_legibles.py`
  (`etiqueta`, `etiquetas` en bloque, `anotar`, `nombre_de_fichero`), siempre
  filtrado por empresa. Los textos de error y de aviso llevan el nombre o el
  código, nunca `{id}` (`scripts/codemods/errores_con_codigo/*.json` +
  `--sincronizar`).
- **En la pantalla.** `src/lib/legible.ts`: `codigoYNombre`, `legibleO`
  (respaldo `legible.*`), `etiquetaDeTipo` y `etiquetaDeAccion` (tipos y verbos
  de auditoría traducidos: «Mensaje · borrado», nunca `message.deleted`),
  `nombreDeFichero` (descargas con nombre legible). Diccionario `legible` en
  es/en/zh.
- **Dónde sí puede ir un id.** URLs, `key`, `value` de un `<option>`,
  `data-*`, enlaces y atributos internos; nunca en texto, `title` ni
  `aria-label` (también se lee y se oye).
- **Identificadores externos** que la persona necesita tal cual sí se pintan:
  credenciales OAuth/SAML que hay que copiar, CVE, códigos de norma GRC,
  números de teléfono, n.º de credencial, el contacto de un canal externo.
- **GRC.** La etiqueta respeta lo que la persona puede ver: el portal de
  clientes solo recibe la de su proyecto (no la de la CR, la propuesta ni las
  acciones internas de la demanda); tras una supresión RGPD el sujeto queda
  como «Persona no disponible», nunca su seudónimo técnico.
- **IA.** Toda llamada de cara a la persona lleva la prohibición de citar ids
  y la orden de nombrar por código y nombre
  (`app/services/ai_provider_service/sin_identificadores.py`, la añaden
  `call_ai` y los turnos del agente). El motor analítico, además, limpia su
  salida (docs/MOTOR_ANALITICO.md §18).
- **Vigilantes.** `frontend/src/__tests__/sinIdsALaVista.test.ts` (recorre
  `src/`: `id.slice(0, 8)`, `>{x.id}`, `{nombre || x.algo_id}`, columnas
  `*_id` sin `render`, `title`/`aria-label` con id, `#${x.id}`, props de texto
  con respaldo de id, y huecos `{id}` en los diccionarios de la app y del
  portal) y `tests/test_sin_ids_a_la_vista.py` (códigos de error, textos de
  salida, UUID recortados en el servidor, la regla de la IA, las etiquetas).
  Cupo medido: 0. Un falso positivo revisado se marca en la línea con
  `// sin-ids-ok: motivo`.
- **Enumeraciones traducidas (30-11-2026).** Un código de enumeración
  (estado, prioridad, severidad, tipo de recurso, acción, canal, origen,
  intención) tampoco se pinta en crudo («in_review», «UPDATE»,
  «approval_request»): `etiquetaDeCodigo(t, catálogo, código)` de
  `src/lib/legible.ts` busca `<catálogo>.<código>` (`estado`, `rol_usuario`,
  `legible.tipo`, `legible.accion`, `legible.severidad`, `legible.origen` o el
  del módulo) y, si falta, lo **humaniza** («In review»), nunca el código.
  `etiquetaDeTipo`/`etiquetaDeAccion` para tipos y verbos de auditoría. Las
  marcas comerciales se pintan con su nombre («Google Calendar»). Vigilante:
  `frontend/src/__tests__/sinEnumeracionesEnCrudo.test.ts` (`{x.status}`,
  `{x.priority}`, `{x.resource_type}`… como texto de un elemento y columnas de
  `Tabla` con esas claves sin `render`); excepción revisada con
  `{/* sin-enum-ok: motivo */}` en la línea (frases que el servidor ya traduce,
  nombres de Jira o Azure tal cual, referencia de una norma).
- **Elegir a una persona** nunca es escribir su id: selector del kit
  (`UserSelect`, directorio de la propia empresa, solo personas activas) y, si
  la persona no tiene cuenta (RGPD), su correo. El rol del selector sale
  traducido (`rol_usuario`).
- **Exportaciones**: cabeceras del catálogo de textos de salida en el idioma
  de quien exporta (inventario y hallazgos de software) y nombre de fichero
  con el título legible (`nombre_de_fichero`: métrica, informe y panel de BI
  del motor analítico), nunca la clave interna.

### 10.2 Textos que devuelve el servidor (regla permanente, 30-11-2026)

**Regla.** Todo texto que el servidor devuelve a una persona (mensajes de
respuesta, motivos, avisos del validador, recomendaciones, avisos de la campana,
correos, SMS, PDF, Excel/CSV, respuestas de IA de respaldo sin modelo y
narrativas) sale **en su idioma** de un catálogo, nunca como frase fija en
castellano:

- **Catálogo de textos de salida**: `app/services/textos_de_salida.py` y sus
  bloques (`textos_de_salida_*.py`; el de las respuestas es
  `textos_de_salida_respuestas.py`). Cada clave en es/en/zh; lo que lee un
  cliente del portal, además fr/de/it/pt/pl. Mismos `{datos}` en todos los
  idiomas y nunca un identificador interno en el texto.
- **Errores**: código estable de `app/core/codigos_de_error.py` (`error`,
  `error_http`, `ErrorConCodigo`) con su `err_srv.<código>` en la interfaz; el
  `detail` es el texto heredado para clientes antiguos de la API.

**Qué idioma.**

| Situación | Cómo | Idioma |
|---|---|---|
| Respuesta a quien hace la petición | `texto(clave, **datos)` | El de la petición: `X-Idioma` (lo manda la aplicación y el portal en cada llamada) → `Accept-Language` → respaldo |
| Aviso, correo o SMS a OTRA persona | `texto_para(db, clave, user_id=..., **datos)` | El suyo (preferencia → empresa → respaldo) |
| Dato que queda guardado para la empresa (notas del reloj de aprobaciones, motivos de ALM, comentarios automáticos de un ticket) | `texto_para(db, clave, org_id=..., **datos)` | El de la empresa |
| Tabla código → etiqueta (estados, tipos, prioridades) | `rotulo(prefijo, código)` o una tabla `Rotulos(prefijo, códigos)` (`app/services/rotulos.py`, claves en `textos_de_salida_etiquetas.py`: se lee como un diccionario y pinta al leer) | El de la petición; un código fuera del catálogo sale tal cual |
| Contenido de ejemplo que se copia a la empresa («Cargar ejemplos», biblioteca de flujos), PR y cambio ITSM del agente de código, tarjetas de Slack/Teams | `texto(clave, idioma_de_salida(db, org_id=...))` | El de la empresa (es dato suyo o lo lee su equipo) |
| Rótulo de una fila de métrica (`app/services/metrics`) | `etiqueta_de_codigo(prefijo, código)`, `etiqueta_de_metrica(clave)`, `etiqueta_de_mes(fecha)` | El de la petición; nunca el código en crudo ni un id |

El idioma de la petición lo publica `IdiomaDeLaPeticionMiddleware`
(`app/core/idioma_de_la_peticion.py`, ASGI puro, también en WebSocket) y
`texto(clave)` sin idioma lo usa. **Nunca** se llama a `texto()` al cargar un
módulo (en una tabla de nivel de módulo): se resolvería sin petición, siempre
en castellano; la tabla guarda solo códigos/colores y una función la traduce al
servirla (`catalogo_de_widgets`, `pasos_de_onboarding`, `catalogo_de_nodos`).

**Vigilante** (cupo 0): `tests/test_textos_de_salida_sin_frases_fijas.py` lee
`app/` con `ast` y falla si aparece una frase castellana (acentos, palabras
gramaticales o vocabulario típico de mensajes) en `detail=`/`message`/`motivo`/
`reason`/`title`/`label`/`error`... (argumento o clave), en `HTTPException`,
`notify_user(...)`/`avisar(...)` o en las listas de mensajes (`errores`,
`issues`, `warnings`, `dependencies`...). Lo que de verdad no llega a nadie
(prompts del modelo, logs, catálogos YAML del repositorio, avisos con código que
traduce la interfaz) va en su lista de excepciones con el motivo.

**Desde el 01-12-2026 (cierre del 12d)** el vigilante ve además los `return` de
texto, las notas que los canales añaden al ticket (`notas`, `parts`) y las
**tablas código → etiqueta escritas a mano** (`{"draft": "Borrador", ...}`; las
tablas por idioma `{"es": {...}, "en": {...}}` no cuentan); ya no tiene excepciones
«pendientes». Y `tests/test_salidas_legibles_2026_12_01.py` vigila lo que los de
ids y enumeraciones no veían:

- **Exportaciones (CSV/Excel)**: la cabecera sale del catálogo (`export.col.*`) en
  el idioma de quien descarga, y los valores con su rótulo (`Sí/No`, tipo y estado,
  rol, decisión), nunca `Yes/No` ni el código. Solo un formato de intercambio con
  otra máquina (asientos para el ERP) lleva columnas técnicas, con su motivo, y
  junto a él se ofrece su versión legible (PENDIENTE 36, 09-12-2026:
  `formato=legible`, cabecera en el idioma de quien descarga).
- **Métricas de informes**: el rótulo de una fila nunca es un código en crudo
  (`r.status`) ni un identificador (`str(r.client_id)`); la tabla y los gráficos de
  una métrica (`graficos.tsx`) pintan `reports.col_<clave>` como cabecera y como
  nombre de serie, y no pintan las columnas técnicas (`code`, `type`, `status`...).

## 11. Iconos e imagen

- **Iconos:** `lucide-react`. El icono decorativo lleva `aria-hidden`.
- **Escala de tamaños (24-11-2026, paso 4; antes 16 tamaños de 9 a 48):** solo **12 · 14 · 16 · 18 · 20 · 28 · 40**.

  | Tamaño | Dónde |
  |---|---|
  | 12 | dentro de texto pequeño: pastillas, metadatos, `--text-xs`/`--text-sm` |
  | 14 | junto a texto normal: listas, pestañas, menús; botón `sm` |
  | 16 | títulos de sección y tarjeta; botón `md`; `IconButton` caja; KPI |
  | 18 | cabecera de página (caja de 36); títulos grandes; botón `lg` |
  | 20 | icono destacado en una caja de tarjeta |
  | 28 | estado vacío (`EmptyState`, vacío de `Tabla`) |
  | 40 | ilustración de una pantalla de resultado (éxito, grabación) |

- **Donde el kit fija el tamaño, el icono va sin `size`:** `icon` de `Button`/`PortalButton`/`EnlaceBoton` (y su icono
  hijo directo), hijo de `IconButton variante="caja"`, `icon`/`svgIcon` de `EmptyState`, `emptyIcon` de `DataTable`,
  `vacio.icono` de `Tabla`, `icon` de `PageHeader` (18) y de `KpiCard` (16). El CSS del kit manda: un `size` ahí no
  cambia nada y despista.
- **Migración del 24-11-2026:** quitados 2.435 `size` donde el kit ya fija el tamaño (1.146 en `icon` de `Button`, 52 de
  `PortalButton`, 20 hijos de `Button`, 207 hijos de `IconButton` caja, 410 de `KpiCard`, 488 de `EmptyState`, 21 de vacíos
  de tabla, 91 de `PageHeader`) y redondeados 453 a la escala (13 → 14: 271; 15 → 16: 74; 9/10/11 → 12: 97; 22/24 → 20: 9;
  42/48 → 40: 2). Vigilante `iconosYBotones`: `tamanoDeIconoFueraDeEscala` **0**, `tamanoDeIconoEnBoton` **0**.
- Hay emojis como icono en estados vacíos y en algunas listas. Funcionan, pero
  se ven distintos en cada sistema; en una solución nueva, mejor Lucide en todo.
- **Punto de estado:** círculo de 8–10 px (`.ds-status-dot--*`) delante del
  nombre, con el texto del estado al lado: el color nunca va solo.

---

## 12. Gráficas

- **Biblioteca principal:** Recharts (18 ficheros). En `src/charts/` hay además
  tipos especiales (embudo, mapa de calor, indicador, red, Plotly).
- **Colores:** `CHART_COLORS` en orden, siempre el mismo color para la misma
  serie entre gráficas, y los tokens del tema con `useChartTheme()` para ejes,
  rejilla y tooltip.
- Se aplican las mismas reglas de estados: cargando, vacío («sin datos en el
  periodo») y error.

---

## 13. Accesibilidad

**Lo que está bien:**

- todo el texto por encima de AA en los seis temas, también el del botón
  principal (apartado 3.1);
- `prefers-reduced-motion` respetado;
- enlace «saltar al contenido» (`.skip-nav`);
- modal con trampa de foco;
- botones con `aria-busy` y `aria-disabled`;
- foco visible con teclado en todo lo enfocable (`:focus-visible`, contorno
  de 2 px en el acento), sin anillo al hacer clic;
- pestañas con el patrón ARIA y flechas;
- avisos emergentes anunciados (`aria-live`, `role="alert"` para errores);
- 450 `aria-label` en 100 ficheros;
- `jsx-a11y` activo en ESLint;
- un tema de alto contraste;
- listas reordenables también con teclado (menú personalizable, 23-11-2026):
  botones subir/bajar además del arrastre, anuncio en `aria-live` y el foco
  que sigue al elemento; el desplegable del menú contraído se abre con el foco
  y se recorre con flechas (`components/ui/DESIGN_SYSTEM.md`, «Menú lateral»).

**Lo que queda** está en el apartado 15. La revisión automática es `npm run lint:a11y` en `frontend/`
(`scripts/a11y_audit.mjs` para el informe y `lint:a11y:strict:core`, sin avisos, sobre los ficheros núcleo); el
antiguo `docs/A11Y_WCAG_AUDIT.md` se retiró.

---

## 14. Reglas de ESLint para llevarse

`frontend/eslint.config.js` (revisado el 16-11-2026) avisa (`warn`) de:

1. **Hex de marca obsoletos** (`#00d4ff`, `#0ea5e9`, `#7c3aed`): hay que usar el
   token.
2. **Hex fijo en una propiedad de color** (`color`, `background`,
   `backgroundColor`, `borderColor`, `fill`, `stroke`, `outlineColor`): hay que
   usar `var(--token)` o `COLOR.*`.
3. **`fontSize` numérico** (`fontSize: 13`): hay que usar `var(--text-*)`.
4. **Tarjeta montada en línea** (`background: var(--surface-2)` más
   `borderRadius` en el mismo `style`): hay que usar `.ds-card` o `<Card>`.
5. **`style` con algo que no sea una variable CSS**: regla propia
   `contec/solo-variables-css-en-style` (`frontend/scripts/eslint/solo-variables-css-en-style.mjs`).
   `style` solo lleva propiedades personalizadas (`'--x': valor`) que consume
   una clase con `var(--x)`; lo demás va a una clase. Admite los componentes de
   terceros que solo aceptan `style` (Recharts, React Flow; opción
   `componentesPermitidos`) y las funciones que solo devuelven variables
   (opción `funcionesDeVariables`).
6. **`fetch` directo** fuera de `src/services/api`: hay que usar el cliente API.
7. **Botón de icono propio** (error, regla `contec/sin-boton-de-icono-propio`
   de `frontend/scripts/eslint/kit-sin-marcado-propio.mjs`): `<button>`,
   `<Pulsable>` o `<Button>` con un icono de lucide como único hijo, o
   `<Button icon>` sin texto. Hay que usar `IconButton` (`variante="caja"` en
   tarjetas y filas). La comprobación CSS `botonDeIcono`
   (`frontend/scripts/kit/comprobarCss.mjs`) marca las clases propias
   `*-icon-btn` y los retoques de `.icon-button--caja`.
7 bis. **Botón de fila en `md`** (error, regla `contec/boton-de-fila-en-sm`, 30-11-2026, con cupo por fichero):
   `Button`/`PortalButton`/`EnlaceBoton` con texto y sin `size` en una fila o tarjeta de una lista (`<li>`, lo que
   pinta un `.map`, un componente de fila, `.ui-acciones`) fuera de una zona `sm` del kit. Hay que usar
   `<AccionesDeFila>` (o `size="sm"`). Ver §8.1.1.
8. **`jsx-a11y`**: etiquetas de controles, atributos ARIA válidos y demás
   (`click-events-have-key-events` y `no-static-element-interactions` son
   **error**).

Y da **error** en: diálogos nativos (`confirm`, `prompt`, `alert`: usar
`useConfirm()` o `useToast`), `any` explícito en TypeScript
(`@typescript-eslint/no-explicit-any`) y `react-hooks/exhaustive-deps`.

ESLint se lanza a mano (`npm run lint` en `frontend/`); no hay hooks de git que
lo ejecuten. En una solución nueva conviene poner las reglas de estilo como
**error** desde el primer día: quitar miles de estilos en línea después cuesta
mucho más que no escribirlos.

**Capas CSS.** `index.css` mete los resets (`*{margin:0;padding:0}`,
`button{color:inherit}`) en `@layer reset`; todo lo que no está en una capa
(componentes base, clases de página) les gana siempre, sin depender de la
especificidad ni del orden de carga. En una solución nueva, igual.

---

## 15. Defectos: arreglados y lo que no se debe copiar

Medido el 02-11-2026. Los puntos 1 a 8, 10 a 19 eran defectos de
contecflow y **están arreglados** en contecflow; se dejan aquí con la medida de
antes y la de después, porque una solución nueva que copie código antiguo los
puede traer de vuelta. El 9 se corrigió en la guía corta. Los puntos 13, 14,
15 y 17 se cerraron el 09-12-2026 (PENDIENTE 56); con ellos, la deuda registrada
del kit (`frontend/kit-pendientes.json`) quedó a **0** (al empezar: cupo de 67 en 46
ficheros más 1 `modalXl` nuevo por encima del cupo; 73 en 55 cuando se abrió el punto; medido con
`node scripts/kit_pendientes.mjs`).

### Arreglados

| # | Qué pasaba | Antes | Ahora |
|---|---|---|---|
| 1 | El texto blanco del botón principal no llegaba a AA | 2,37:1 en `freight`, 2,54:1 en alto contraste; sólo el claro pasaba (5,17) | Token `--on-accent`: 6,10–8,29:1 en los temas oscuros, 5,17 en el claro; con el acento del perfil, 5,72–10,92 (apartado 3.1). Lo usan `Button`, `.btn-primary` (ya sin el degradado a `#6366f1`), `.skip-nav`, `.ds-segmented`, el contador de `Tabs` y 38 botones en línea con fondo de acento |
| 2 | `--text-3` no llegaba a AA en tres temas, ni `--text-2` en slate | text-3: light 2,56 · midnight 2,34 · slate 1,95; text-2 slate 4,34 | light `#617089` 5,02 (4,58 sobre `surface-1`) · midnight `#7689a8` 5,39 · slate `#8b949e` 5,26; text-2 slate `#9da7b3` 6,64 |
| 3 | En el tema claro, éxito y aviso no llegaban a AA como texto | 3,30 y 3,19 | `#15803d` y `#b45309`: 5,02 cada uno. También el naranja (P2), que estaba a 2,26: `#c2410c`, 5,18 |
| 4 | Se quitaba el foco a botones, enlaces y pestañas (`outline: 0 !important`) | 9 supresiones en `index.css`, 5 con `!important`; sin anillo con teclado | Un `:focus-visible` con contorno de 2 px en el acento y `!important`, que gana a las 3 reglas `outline: none` que quedan en `index.css` y a los 250 `outline: 'none'` en línea. Con ratón no sale |
| 5 | Las pestañas no seguían el patrón ARIA | `role="group"` y `aria-pressed` | `role="tablist"`/`tab`, `aria-selected`, una sola en el orden de Tab y flechas, Inicio y Fin, en `Tabs` y `PortalTabs` |
| 6 | Los avisos emergentes no se anunciaban | Sin `aria-live` ni `role`; cerrar sin nombre | Contenedor `role="status" aria-live="polite"`, errores `role="alert"`, cerrar con `aria-label` en es, en y zh |
| 7 | El color con opacidad se armaba pegando texto a una variable (`'var(--success)' + '20'`) | 371 sitios en 98 ficheros: 183 `` `${color}20` ``, 131 `color + '20'` y 57 `var(--x)30` escritos tal cual | 0. El aviso usa los tokens `-bg`/`-border`; el resto, `alpha(color, '20')`, que deja igual un hex de 6 cifras y da `color-mix()` con un `var()` |
| 8 | `--easing` se usaba y no estaba definida | 6 usos, 0 definiciones: no animaban | Definida en `:root`: `cubic-bezier(0.4, 0, 0.2, 1)` |
| 9 | La guía corta citaba tokens que no existen | `--space-7`, `--shadow-xl`, `--easing-spring` | Corregida; lo que no está en `:root` no existe |
| 10 | La densidad del perfil no cambiaba nada | Escribía `--space-item` y `--font-size-base` (0 usos), desde tres sitios | `applyDensity()` escribe `data-density` desde un sitio y `index.css` mueve la escala de texto y el relleno de página (apartado 5) |
| 11 | `COLOR.*` eran literales del tema oscuro, con `text2` y `text3` viejos | 29 literales | 0: cada uno es su `var(--token)`. `CHART_COLORS` sigue en hex, porque es la paleta fija de series |
| 12 | P1 y P2 tenían el mismo rojo | `TICKET_PRIORITY`, `Badge` y el portal usaban `danger` en P2; el kanban, azul en P3 y verde en P4 | P1 `danger`, P2 `orange`, P3 `warning`, P4 `text-2` en los ocho ficheros con mapa de prioridad de tique |
| 16 | Las fechas salían siempre en formato español | `fmtDate` fijaba `dd/MM/yyyy` y el locale `es` | `Intl.DateTimeFormat` en el idioma activo (apartado 10), en `fmtDate`, `fmtDateTime`, `fmtMonth`, `fmtRelative` y el `fmtDate` del Service Desk |
| 18 | Fechas y números formateados a mano, fuera de `fmtDate`, seguían en español; `fmtNumber` y `fmtCurrency` fijaban `es-ES` | Medido el 03-11-2026 sobre 318 ficheros `.ts`/`.tsx` de `src` (sin pruebas): 64 `toLocale(Date\|Time)?String('es-ES'\|'es')` en 33 ficheros, 9 `Intl.NumberFormat`/`DateTimeFormat('es-ES')` en 4 y 7 `lang === 'en' ? 'en-US' : 'es-ES'` (el chino salía en español) en 5 | 0, 0 y 0. Todos pasan por `localeActivo()` (apartado 10), también las 40 llamadas sin locale (`toLocaleString()` y familia, en 22 ficheros) que usaban el idioma del navegador en vez del de la interfaz: ahora 0 |
| 19 | Filas de pestañas hechas a mano en páginas, sin teclado | 9 filas `role="tablist"` fuera de `Tabs` y `PortalTabs`, en 8 ficheros; 0 con flechas; dos con `aria-pressed` en vez de `aria-selected` | 9 de 9 con `useTabListKeys`: una sola en el orden de Tab, flechas, Inicio y Fin. Mismo aspecto; `.ds-segmented` pinta también `[aria-selected="true"]` |
| 13 | Casi todo el estilo iba en línea | 11.508 `style={{` en 220 ficheros el 02-11-2026; 648 en 144 ficheros el 16-11-2026 | 374 `style={{` en 139 ficheros, **todos** solo con variables CSS calculadas (lo permitido): `estiloEnLineaNoVariable` 0 en `kit-pendientes.json` y en la regla `contec/solo-variables-css-en-style` |
| 14 | Cada pantalla redefinía sus `IS` y `LS` | Decenas de ficheros el 02-11-2026; 5 el 16-11-2026 (`IS_BASE`/`LS_BASE` del Service Desk y `IS`/`LS` de reglas de enrutado) | 0: los campos llevan la prop `label` del kit (`Select`, `Input`, `GrupoDeOpciones forma="chips"` para los días); vigilante `src/__tests__/guiaLoQueQuedaACero.test.ts` |
| 15 | Tres capas de alias de color (`--bg`, `--surface`, `--color-background-primary`…) | 7 alias de compatibilidad + 21 `--color-*` en `:root` y `--bg` redefinido en 5 temas; usos: 62 `var(--border)` y 2 `var(--bg)` | 0 alias definidos y 0 usos: `--surface-4` y `--surface-0` (en cada tema `--bg` era igual a su `--surface-0`); vigilante en el mismo test |
| 17 | Tres familias de fuente cargadas | DM Sans, Geist y Geist Mono: en latín 12 ficheros y 152 KB (DM Sans 5 / 69 KB, Geist 5 / 64 KB, Geist Mono 2 / 19 KB) | Geist y Geist Mono: 7 ficheros y 83 KB. Todos los temas con Geist, la del tema por defecto `freight` (cambio visible en los otros cinco) |

### Lo que queda y no se debe copiar

Nada desde el 09-12-2026: los puntos 13, 14, 15 y 17 están en la tabla de arreglados. En una solución nueva, lo mismo
desde el principio: componentes y clases (en `style`, solo variables CSS), `<Field>`/prop `label` del kit, un solo nombre
por token y una familia de texto más una monoespaciada, solo con los pesos usados.

**Arreglado después (03-11-2026):** `--danger` no llegaba a 4,5 sobre
`surface-3` en freight (4,36) ni sobre `surface-1` en el claro (4,41), y el
botón de peligro sobre su fondo teñido bajaba a 3,80 y 3,89. Con freight
`#e68b8b` y claro `#c62020`, el peor caso en los seis temas es 4,65. Al
elegir un rojo, medirlo también sobre su propio `-bg`, no solo sobre las
superficies.

---

## 17. Un solo chat: las mismas piezas en el interno y en el portal

24-11-2026. Todos los chats (el interno y los tres del portal: conversaciones formales, pestaña «Chat» y chat en
vivo de Soporte, en el lado del operador y en el del cliente) son LA MISMA pantalla, con las piezas de
`frontend/src/components/chat/` (extraídas del chat interno sin cambiarlo): `PantallaDeChat`, `ListaDeChats` /
`FilaDeConversacion`, `PanelDeChat` / `CabeceraDeConversacion` / `ZonaDeMensajes`, `FilaDeMensaje` (burbujas, §17.1; acciones en barra
flotante junto a la burbuja, al pasar el ratón o enfocar) y `EditorDeChat` (un único cuadro: texto,
@ y emoji arriba a la derecha, clip abajo a la izquierda, enviar abajo a la derecha).

- No se pinta un chat «propio»: ni burbujas con iconos dentro, ni tarjetas de conversación con insignias, ni un
  `Textarea` con etiqueta y un botón «Enviar» aparte. Lo que difiere por permisos se pasa por props (acciones,
  botones de llamada solo al operador, notas internas, aprobar, historial).
- Las etiquetas junto al nombre usan `EtiquetaDeAutor` (el estilo de la de bot del interno); el estado de entrega,
  `EstadoDeEntrega`; un indicador de la conversación (p. ej. «Con supervisión», solo al operador), `IndicadorDeCabecera`
  con su explicación.
- Vigilante: `scripts/kit_pendientes.mjs` (`comprobarChatUnico`) y `src/__tests__/chatEnVivoYChatUnico.test.ts`.
  Detalle por chat: `docs/portal/CHAT_DEL_PORTAL.md` §11.

### 17.1 Burbujas: propio a la derecha, ajeno a la izquierda

24-11-2026 (pedido del usuario: «como en WhatsApp o Teams, en todos los chats de todo tipo»). `FilaDeMensaje` pinta
burbujas en TODOS los chats: el interno (y su hilo), el panel flotante, los tres del portal en los dos lados, la
bandeja de canales, el chat de la llamada y los asistentes de IA (NexusAssist, asistente del portal, widget de IA del
portal, Nexus Agent y «Preguntar a la empresa»).

- **Propio** (`propio`): lo que escribe quien mira va a la **derecha**, burbuja con el acento suave del tema
  (`color-mix` de `--accent` al 18 % sobre `--surface-2`, opaco; texto `--text-1`, enlaces en `--text-1` subrayados
  para no bajar de AA), sin avatar ni nombre.
- **Ajeno**: los demás (personas, cliente, bot) a la **izquierda**, burbuja de superficie (`--surface-2` con borde
  `--surface-4`), avatar y nombre dentro de la burbuja; en un directo 1:1 del interno y del panel flotante se omite el
  nombre (`mostrarNombre={false}`).
- **Dentro de la burbuja**: cita, texto (o traducción), adjuntos (imágenes en miniatura, como mucho el ancho de la
  burbuja), tarjetas y, abajo a la derecha y pequeño, insignias («Cliente», GRC, nota interna), fijado, «editado», hora
  y estado (`EstadoDeEntrega`: ✓ enviado, ✓✓ leído en `--info`; el texto va para el lector de pantalla y en el `title`).
- **Debajo**: las reacciones en pastillas. **Ancho máximo** de la burbuja ~70 % (85 % por debajo de 560 px).
- **Agrupación**: mensajes seguidos del mismo autor (menos de 5 min y el mismo día) van compactos: sin repetir avatar
  ni nombre y con 2 px de separación; el primero del grupo lleva la «cola» (esquina de 4 px hacia su lado).
- **Separadores de día** (`SeparadorDeDia` + `cambiaDeDia`): «Hoy», «Ayer» (en el idioma activo, `Intl.RelativeTimeFormat`)
  o la fecha larga, en una pastilla centrada.
- **Mensajes de sistema** (`MensajeDeSistema`): pastilla discreta centrada (p. ej. «El cliente pide hablar con una
  persona», reacciones de la llamada).
- **Barra de acciones**: horizontal, al pasar el ratón o al enfocar, junto a la burbuja: a su **izquierda** en las
  propias y a su **derecha** en las ajenas. Si no cabe en la fila o en la ventana, sube encima de la burbuja y se mete
  hacia dentro: nunca tapa el texto ni desborda.
- **Quién es «propio»** lo decide quien usa la fila: chat interno, hilo y panel flotante, el usuario actual frente al
  autor (`user_id`); conversaciones formales y pestaña «Chat» del portal, el usuario del equipo (operador) o el
  usuario del portal (cliente) frente al remitente; chat en vivo, en el cliente sus mensajes (`customer`) y en la
  bandeja el operador actual (`author_user_id`), con cliente, bot y compañeros a la izquierda; llamada, lo enviado
  desde este navegador; asistentes de IA, la pregunta es propia y la respuesta del asistente (`esBot`) es ajena.
- **Accesibilidad**: el orden de lectura es el cronológico (la derecha/izquierda es solo visual); cada burbuja es un
  `article` con nombre «Mensaje de {autor}, {hora}»; colores solo con tokens, AA en temas claro y oscuro.
- **Ejemplo**:

  ```tsx
  <FilaDeMensaje autor={autor} fecha={m.sent_at} propio={m.user_id === usuario.id}
    compacto={compacto} textos={{ mensajeDe: t('chat.message_from', { author: autor }) }}
    cuerpo={<TextoConEnlaces texto={m.body} className="chat-msg__body" />}
    pie={propio ? <EstadoDeEntrega leido={leido} textoLeido={…} textoEnviado={…} /> : null} />
  ```

- Vigilante: `comprobarChatUnico` también mira los chats de la aplicación (`OTROS_CHATS`) y que cada
  `<FilaDeMensaje` lleve `propio` o `esBot`.

## 16. Arranque de una solución nueva

1. **Copiar los tokens** de `:root` de `frontend/src/index.css` (color, texto,
   escala, espacio, radios, sombras, capas, `--easing` y `--on-accent`), sin
   las capas de alias.
2. **Copiar los temas** que se vayan a ofrecer, tal como están (ya pasan AA,
   apartado 3.1), y los bloques `[data-density]`. Si sólo se ofrece uno,
   `freight` es la identidad por defecto de la casa.
3. **Copiar el foco** del bloque «FOCO» de `index.css`: `:focus-visible` con
   contorno de 2 px en el acento en todo lo que se pueda enfocar.
4. **Copiar los componentes** de `src/components/ui`: `Button`, `Modal`,
   `EmptyState`, `Spinner`, `Card`, `StatusBadge`, `KpiCard`, `Tabs`, `Section`
   y `TableControls`, más `PageShell` y `PageHeader` de `components/layout`.
   Llevarse también `ToastContext`, `ConfirmContext`, `utils/appearance.ts`
   (acento y densidad) y `alpha()` de `constants/theme.ts`.
5. **Copiar las clases `.ds-*`** del final de `index.css`.
6. **Poner las reglas de ESLint** del apartado 14 como error.
7. **Montar la i18n** con los tres idiomas desde la primera pantalla.
8. **Repasar cada pantalla** con esta lista: ¿tiene cargando, vacío y error?
   ¿Guardar avisa y se deshabilita mientras espera? ¿Borrar confirma? ¿Cada
   campo tiene etiqueta? ¿Ningún color ni tamaño literal? ¿Se usa con teclado?
