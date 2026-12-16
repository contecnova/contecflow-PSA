# Manual de usuario dentro de contecflow

Qué es, cómo se escribe una página, cómo se traduce y cómo se sacan sus capturas (PENDIENTE 82, 16-12-2026).

## 1. Qué ve la persona

- **`/ayuda`**: índice por temas, buscador, la página y sus apartados. En su idioma (es, en, zh), imprimible.
- **Botón «Ayuda»** de la barra superior: abre en otra pestaña la página de la pantalla en la que está; si no hay una
  que pueda ver, la portada.
- Cada cual ve **solo la ayuda de lo que puede usar**: cada página lleva la misma capacidad que su pantalla. No es un
  control de seguridad (el texto no contiene datos): evita explicar lo que no se tiene.

## 2. Piezas

| Pieza | Dónde |
|---|---|
| Índice: páginas, capacidad y pantallas que explica cada una | `frontend/src/manual/indice.ts` |
| Textos (el castellano es la fuente) | `frontend/src/manual/contenido/{es,en,zh}/<página>.md` |
| Lector, buscador y carga por idioma | `frontend/src/manual/{markdown,buscar,contenido}.ts` |
| Pantalla y pieza del kit | `frontend/src/pages/AyudaPage.tsx`, `components/ui/DocumentoMarkdown.tsx` |
| Capturas | `frontend/public/manual/<idioma>/<nombre>.webp` |
| Traducción | `scripts/manual_traducir.py`, `huellas.json` y `estado.json` |
| Recorridos que comprueban las páginas y hacen las capturas | `e2e/test_2N_manual_*.py`, `e2e/recorrido.py` |

Los textos de un idioma se descargan solo al abrir la ayuda en ese idioma.

## 3. Escribir una página

1. Crear `contenido/es/<página>.md` con su cabecera (`titulo`, `resumen`).
2. Añadirla a `indice.ts` con su `capacidad` y sus `rutas`.
3. Traducirla (§4) y, si lleva capturas, añadir su recorrido (§5).

Marcas propias, además del Markdown habitual (`##`, `###`, listas, tablas, negrita):

| Marca | Para qué |
|---|---|
| `{{modulo.clave}}` | El texto **real** de un botón o campo, en el idioma de quien lee. Nunca se escribe a mano: si el botón cambia de nombre, el manual también |
| `[texto](app:/ruta)` · `[texto](manual:página)` | Abre la pantalla (en otra pestaña) · otra página del manual |
| `![descripción](captura:nombre)` | Una captura |
| `> [!consejo]` · `[!importante]` · `[!ojo]` | Aviso |

Estilo: un ejemplo con personas de la demo que se pueda repetir, un paso por línea, qué se ve al acabar y qué hacer si
algo no sale.

## 4. Traducir

```
python scripts/manual_traducir.py                         # traduce solo lo que ha cambiado
python scripts/manual_traducir.py --comprobar             # dice qué falta, sin traducir
python scripts/manual_traducir.py --revisada <página> en  # una persona la da por buena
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
python scripts/e2e.py --capturas   # copia limpia; es, en y zh; guarda las capturas
```

En la pasada normal (`python scripts/e2e.py`) los recorridos se ejecutan en castellano y sin capturas: si el manual deja
de ser verdad, fallan. Las capturas de un idioma solo se guardan si su recorrido acaba bien.

## 6. Vigilantes

`frontend/src/__tests__/Manual.test.tsx`: las mismas páginas en los tres idiomas, y que cada botón, enlace, pantalla y
captura exista. `tests/test_manual_traducir_2026_12_16.py`: ninguna traducción atrasada.

**Norma:** un cambio visible actualiza su página del manual en el mismo cambio.
