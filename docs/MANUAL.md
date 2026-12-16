# Manual de usuario dentro de contecflow

Qué es, cómo se escribe una página, cómo se traduce y cómo se sacan sus capturas (PENDIENTE 82, 16-12-2026).

## 1. Qué ve la persona

- **`/ayuda`**: índice por temas, buscador, la página y sus apartados. En su idioma (es, en, zh), imprimible.
- **Botón «Ayuda»** de la barra superior: abre en otra pestaña la página de la pantalla en la que está; si no hay una
  que pueda ver, la portada.
- **`/portal/ayuda`**: las páginas escritas para el cliente, con su botón «Ayuda» en el portal y en su pantalla de
  entrada. Se abre sin sesión (explica cómo entrar y no contiene datos). Si el portal va en un idioma que el manual no
  tiene, sale en inglés.
- Cada cual ve **solo la ayuda de lo que puede usar**: cada página lleva la misma capacidad que su pantalla. No es un
  control de seguridad (el texto no contiene datos): evita explicar lo que no se tiene.

## 2. Piezas

| Pieza | Dónde |
|---|---|
| Índice: páginas, capacidad y pantallas que explica cada una | `frontend/src/manual/indice.ts` |
| Textos (el castellano es la fuente) | `frontend/src/manual/contenido/{es,en,zh}/<página>.md` |
| Lector, buscador y carga por idioma | `frontend/src/manual/{markdown,buscar,contenido}.ts` |
| Visor (índice, buscador y página) y pieza del kit | `frontend/src/components/manual/VisorDelManual.tsx`, `components/ui/DocumentoMarkdown.tsx` |
| Pantallas que lo usan | `frontend/src/pages/AyudaPage.tsx`, `pages/portal-client/PortalAyudaPage.tsx` |
| Capturas | `frontend/public/manual/<idioma>/<nombre>.webp` |
| Traducción | `scripts/manual_traducir.py`, `huellas.json` y `estado.json` |
| Recorridos que comprueban las páginas y hacen las capturas | `e2e/test_2N_manual_*.py`, `e2e/recorrido.py` |

Los textos de un idioma se descargan solo al abrir la ayuda en ese idioma.

## 3. Escribir una página

1. Crear `contenido/es/<página>.md` con su cabecera (`titulo`, `resumen`).
2. Añadirla a `indice.ts` con su `capacidad` y sus `rutas` (o `portal`: las secciones del portal que explica).
3. Traducirla (§4) y, si lleva capturas, añadir su recorrido (§5).

Marcas propias, además del Markdown habitual (`##`, `###`, listas, tablas, negrita):

| Marca | Para qué |
|---|---|
| `{{modulo.clave}}` | El texto **real** de un botón o campo, en el idioma de quien lee. Nunca se escribe a mano: si el botón cambia de nombre, el manual también |
| `{{portal:clave}}` | Lo mismo, con un texto del portal de clientes (`i18n/portal`) |
| `[texto](app:/ruta)` · `[texto](portal:sección)` · `[texto](manual:página)` | Abre la pantalla o la sección del portal (en otra pestaña) · otra página del manual |
| `![descripción](captura:nombre)` | Una captura |
| `> [!consejo]` · `[!importante]` · `[!ojo]` | Aviso |

### Estilo (aprobado por el usuario el 16-12-2026)

La referencia son `registrar-horas.md` (página de tarea) y `flujo-oportunidad-a-cobro.md` (flujo completo).

- **Para quien lo usa, no para quien lo programa.** Nada de nombres de tablas, campos internos, API, ajustes técnicos ni
  identificadores. Se tutea. Frases cortas. Se dice «pulsa», no «clicar» ni «hacer click».
- **Estructura:** `## Antes de empezar` (qué hace falta: papel, datos previos), un `##` por tarea real con pasos
  numerados, y `## Si algo no sale` con la tabla «Qué ves | Qué hacer». Sin introducciones de relleno ni resúmenes finales.
- **Cada tarea es un ejemplo que se puede seguir** con personas y datos de la demo (Luis registra, Ana aprueba, cliente Acme
  Industries SA) y acaba diciendo qué se ve cuando ha salido bien.
- **Un paso, una acción.** El porqué, solo si evita un error.
- **Los nombres de botones, campos y pestañas van siempre como `{{clave}}`**, comprobados en la pantalla (el `.tsx`), no
  supuestos. Los mensajes de error, igual si tienen clave.
- **Solo lo que existe.** Cada paso se comprueba en el código de la pantalla; si el papel que lee no puede hacerlo, se dice
  quién puede. Si algo no funciona como debería, se arregla o se anota: no se disimula en el manual.
- **Medida:** 350-800 palabras una página de tarea; 700-1.200 un flujo. Lo raro o avanzado, en su apartado al final.
- Avisos (`> [!consejo]`…), tres como mucho por página.

### Capturas de una pantalla

Las páginas de tarea llevan una o dos capturas de su pantalla. Se declaran en `e2e/capturas/<área>.json` y las hace
`e2e/test_21_manual_capturas.py` en los tres idiomas:

```json
[{"nombre": "gastos-lista", "rol": "employee", "ruta": "/expenses",
  "pasos": [{"pestana": "expenses.tab_mios"}, {"boton": "expenses.nuevo"}]}]
```

`rol`: `admin`, `pm`, `employee`, `hr`, `cliente`. `pasos` (opcional): `pestana`, `boton` o `texto` con una clave de
texto. Solo navegan y abren: no guardan ni borran nada.

## 4. Traducir

```
python scripts/manual_traducir.py                         # traduce solo lo que ha cambiado
python scripts/manual_traducir.py --comprobar             # dice qué falta, sin traducir
python scripts/manual_traducir.py --revisada <página> en  # una persona la da por buena
python scripts/manual_traducir.py --registrar             # apunta las escritas fuera de aquí, como «sin revisar»
```

- De cada apartado (`##`) se guarda la huella del castellano del que salió su traducción: cambiar un párrafo retraduce
  solo su apartado.
- Traduce el proveedor que tenga elegido la aplicación (ajuste `TRANSLATION_PROVIDER`: la IA configurada, DeepL o Azure).
- Una traducción que pierde o cambia un botón, un enlace o una captura se rechaza y no se guarda.
- La pantalla avisa si una página sale en castellano por falta de traducción, si se ha quedado atrás o si la ha
  traducido una máquina y nadie la ha revisado.
- Al proveedor solo sale el texto del manual: no hay datos de empresas ni de personas.

## 5. Capturas y comprobación

Cada flujo tiene un recorrido que hace en la aplicación, por la pantalla, lo mismo que cuenta la página.

```
python scripts/e2e.py --capturas   # copia limpia; es, en y zh; guarda las capturas (con --historia, pantallas llenas)
python scripts/e2e.py --capturas -k negocio   # solo un área
```

En la pasada normal (`python scripts/e2e.py`) los recorridos se ejecutan en castellano y sin capturas: si el manual deja
de ser verdad, fallan. Las capturas de un idioma solo se guardan si su recorrido acaba bien.

## 6. Vigilantes

`frontend/src/__tests__/Manual.test.tsx`: las mismas páginas en los tres idiomas, que cada botón, enlace, pantalla y
captura exista, y que cada pantalla de la aplicación, cada sección de Ajustes y cada sección del portal de clientes tenga
su página. `tests/test_manual_traducir_2026_12_16.py`: ninguna traducción atrasada.

**Norma:** un cambio visible actualiza su página del manual en el mismo cambio.
