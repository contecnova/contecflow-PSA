# PENDIENTE 55 [A3] — Calidad, funcionalidad, código muerto, valores fijos y deuda menor (09-12-2026)

Parte A3 de la auditoría final (A1 rendimiento, A2 seguridad y arquitectura, A4 testing y usabilidad). Todo lo que
sigue sale de un comando ejecutado el 09-12-2026; los comandos están en cada fila. Tests nuevos:
`tests/test_calidad_55_a3.py` (14), `frontend/src/__tests__/csvComun.test.ts` (3). Script nuevo:
`frontend/scripts/i18n_sin_uso.mjs`.

## 1. Recuentos antes / después

| Elemento | Antes | Después | Cómo se mide |
|---|---|---|---|
| `TODO #56` (relaciones sin inversa) | 19 | **0** | `grep -rn "TODO #56" app` |
| «TODO type» desfasados (frontend) | 27 | **0** | `grep -rn "TODO type" frontend/src` |
| `TODO #82` (claves de consulta) | 2 | **0** | `grep -rn "TODO #82" frontend/src` |
| TODO/FIXME/XXX en `app` + `frontend/src` | 153 | 105 → **0 marcas reales** (10-12-2026, PENDIENTE 70: los 106 del `grep` ingenuo eran `METODOS…`, `TODOS`, «TODO» castellano y el prefijo de ejemplo de `config.py`; vigilante `tests/test_deuda_menor_p70.py`) | `grep -rn "TODO\|FIXME\|XXX" … --include=*.py,*.ts,*.tsx` |
| `except` en `app/services/metrics` que devolvían `[]` (error disfrazado de «sin datos») | 66 | **0** | vigilante `test_ninguna_metrica_traga_errores_ni_fija_rotulos` |
| `except` en `olap/query_engine` que devolvían `[]`/`{"source": "unavailable"}` | 5 | **0** | `grep -n except app/services/olap/query_engine.py` |
| `y_label` fijos en castellano que pisaban el rótulo del catálogo | 36 | **0** | `grep -rn '"y_label": "' app/services/metrics` |
| Lectores de `rules_json` del diseñador de flujos | 0 (se escribía en cada versión) | columna retirada | migración 306 |
| `ruff check app` | 151 avisos | 78 (81 tras los commits de otros agentes del mismo día) → **47 → 2** el 10-12-2026 (PENDIENTE 70; los 2 en ficheros abiertos por otro agente; ver la fila 70 de PENDIENTE) | `ruff check app --statistics` |
| — de ellos `F401` (imports sin uso) | 68 | 2 (`lightgbm` de comprobación de disponibilidad y uno de otro agente) | `--select F401` |
| — `F822` (`__all__` con un nombre que no existe: `import *` rompía) | 1 | 0 | `app/models/collaboration.py` |
| `vulture app --min-confidence 100` reales (sin firmas de eventos de SQLAlchemy) | 11 | 2 (con motivo: cabecera del protocolo TUS y `ai_confidence` documentado) | `vulture app --min-confidence 100` |
| Claves i18n del operador sin uso | 482 (× es/en/zh) | **0** (28.835 → 28.353) | `node scripts/i18n_sin_uso.mjs` |
| Claves i18n del portal sin uso | 209 (× 8 idiomas) | **0** (1.680 → 1.471) | `node --experimental-strip-types scripts/i18n_sin_uso.mjs --portal` |
| Exports del frontend sin ningún uso (ni interno) | 93 | 34 (25 solo los usan tests, 2 por paridad con el backend `COMBINADORES`/`PUNTUABLES`, el resto falsos positivos de uso abreviado) → **8 con motivo escrito** el 10-12-2026 (PENDIENTE 70: medidos 5 sin uso + 19 solo de tests; 16 borrados con sus tests, `IDIOMA_FUENTE` en uso; quedan 2 de paridad, 2 listas vigiladas por tests y 4 `_reiniciar…` de tests) | script TS de `tsc` (`getExportsOfModule` + referencias) |
| Copias de la lógica CSV en el frontend | 4 (coma fija) | 1 (`utils/csv.ts`) | `grep -rn "text/csv" frontend/src` |
| CSV del servidor con separador regional | 0 (siempre `,`) | todos los que no fijan uno | `exportar.formato_csv` |
| Campos `str` de entrada sin `max_length` (esquemas) | 1.149 de 1.276 (`app/schemas`); recontado sobre los cuerpos de petición de todas las rutas: 1.755 de 2.702 | **0** (10-12-2026, PENDIENTE 68, ver §4) | vigilante `tests/test_esquemas_con_max_length.py` (recorre `body_params` de cada ruta) |
| Campos `float` de dinero en esquemas | 80 de 272 `float`; recontado el 10-12-2026 en `app/schemas`: 88 de 243 (85 por nombre + `monthly_retainer` ×2 y `sin_tipo_de_cambio`; 4 falsos positivos: tiempo, puntuación, porcentaje, ratio) | **0** (10-12-2026, PENDIENTE 69, ver §4): 88 a `Dinero`/`Tarifa`; quedan 155 `float` que no son dinero | vigilante `tests/test_dinero_sin_float.py` |
| Columnas `Float` de dinero (modelos) | 89 (09-12, sobre el código anterior a `Money`); recontado el 10-12-2026: 254 `Float`, 14 de dinero | **0** (migración 310 → `Money`); 240 `Float` que no son dinero (horas, %, puntuaciones, probabilidades, cantidades, segundos) | ídem |

## 2. Funcionalidad rota encontrada y arreglada

1. **Correo «enviado» sin SMTP.** `cab_service.send_email_smtp` devolvía `True` sin servidor y el registro quedaba
   `sent` con `sent_at`. Ahora devuelve `sent`/`failed`/`simulated`; el registro dice `simulated`, sin fecha de
   envío, y la respuesta lleva `simulated` y `status`. Etiqueta «Simulado (SMTP sin configurar)» en es/en/zh. Fusionado
   con el SMTP por empresa de A2.
2. **Métricas y KPI: error ≠ vacío.** Las 66 métricas y los 5 KPI tragaban cualquier excepción y devolvían una lista
   vacía; el contrato `meta.error` de `/analytics/query` y el 503 `informe_bi_sin_datos` del PDF nunca saltaban. Ahora
   `metrica_fallida` / `_fallo` lanzan 503 con código; la API de informes responde con `meta.error` (no se cachea) y el
   PDF y la entrega programada lo distinguen de «sin datos».
3. **`/analytics/olap/*` en otra sesión.** Al dejar de tragar errores salió que los KPI abrían **siempre** su propia
   `SessionLocal()` (una conexión más por llamada y fuera de la transacción de la petición; en los tests, otra base:
   `portfolio-health` daba 200 con `[]` sobre una tabla inexistente). Ahora usan la sesión de la petición
   (`_sesion`), que además baja la complejidad de las cuatro funciones.
4. **Parámetros aceptados e ignorados** (la API decía que filtraba y no lo hacía): `include_risk_assessment`
   (`/resources/forecast-advanced`), `exclude_contractors` (`/load-scoring`), `excluir_pedido`
   (`presupuestos_seguir.comprobar_disponible`), `since_key`/`until_key` (`get_utilization_by_user`),
   `imputation_totals`/`billed_milestones_total` (`calc_project_profitability`). Ningún cliente los enviaba (medido en
   `frontend/src` y `app`); fuera, y fuera el test que solo comprobaba que se ignoraban.
5. **Errores crudos y sin traducir.** `VoiceCommandModal` y `UserProfilePanel` pintaban `response.data.detail` tal cual
   (sin el código de error traducido): ahora `extractErr`. `analytics_extended` devolvía `Error interno: <excepción>`
   (texto interno hacia fuera y en castellano): ahora `analitica.consulta_error_interno` con código, y el 400
   `analitica.consulta_datos_no_validos` en es/en/zh. Avisos de margen (`get_metric_breaches`) con `texto()`.
6. **Código inalcanzable**: `collaboration/portal.toggle_reaction` (30 líneas tras un `return`) y
   `asyncio.Lock() if False else None` en `ws.py`. `texto` sombreado por la variable de un bucle en `ai_providers`.
7. **CSV con coma** (separador y escape según idioma o ajuste): ver §3.

## 3. Valores fijos

- **CSV**: nuevo ajuste `CSV_SEPARADOR` (`auto` por defecto; `,`, `;`, `tab`). En `auto`, `;` y coma decimal en los
  idiomas con coma decimal (es, de, fr, it, pt, pl, nl…) y `,` con punto en en/zh/ja, según el idioma de la petición o
  `DEFAULT_LANGUAGE`. Comillas solo cuando hacen falta; fórmulas neutralizadas como siempre. Los CSV de interfaz con
  otros programas (asientos al ERP `;`, seguimiento de presupuestos `,`) llevan su separador fijo y no cambian. El
  navegador sigue el mismo criterio (`utils/csv.ts`, idioma activo).
- 36 `y_label` en castellano fuera; el eje sale del catálogo.
- Textos de respuesta fijos en castellano en `analytics_service` y `analytics_extended`, al catálogo.
- **Medido y no corregido aquí** (barrido de textos devueltos con forma `"title"/"description"/"detail": "Frase…"`:
  312 coincidencias): 119 en `bpmn_process_service` (catálogo de procesos), 86 en `ai_chat/tool_execution/schema.py`
  y 19 en `mcp_herramientas.py` (descripciones de herramientas para el modelo, no para la persona), 18 en
  `marketplace_service`, 14 `responses=` de OpenAPI en `ai_auto_resolution`. Los que llegan a la persona los vigila
  `tests/test_textos_de_salida_sin_frases_fijas.py`; hoy falla por ficheros de otros agentes
  (`actualizaciones/ejecutor.py`, `client_portal_service/peticiones.py`, `conocimiento/vision.py`, `pir/ia.py`).

## 4. Pendiente con medida y plan (no hecho en esta pasada)

- ✅ **Hecho 10-12-2026 (PENDIENTE 68): todos los textos de entrada con tope.** 1.755 campos sin `max_length` → 0;
  861 toman la longitud de su columna (`largo_de_columna`), el resto un tipo con nombre de
  `app/core/topes_de_texto.py`; vigilante `tests/test_esquemas_con_max_length.py`. Detalle y criterio en
  [`../seguridad/entrada_y_salida.md`](../seguridad/entrada_y_salida.md) §14.
- ✅ **Resuelto 10-12-2026 (PENDIENTE 69): dinero en decimal.** 14 columnas `Float` de dinero → `Money`
  (NUMERIC(18, 2), migración `310_dinero_en_decimal`) y 88 campos `float` de dinero de los esquemas →
  `Dinero`/`Tarifa` (`app/schemas/_dinero.py`, misma precisión que `Money`/`Rate`); vigilante
  `tests/test_dinero_sin_float.py`. Detalle, lista medida y criterio en
  [`../seguridad/entrada_y_salida.md`](../seguridad/entrada_y_salida.md) §15. El párrafo de abajo queda como
  histórico.
- **Esquemas sin `max_length` (1.149) y dinero en `float` (80 campos de esquema; 89 columnas `Float` según
  `docs/seguridad/entrada_y_salida.md` §9).** Hay tope global de cuerpo (`MAX_REQUEST_BODY_MB`), así que el riesgo es
  un 500 de PostgreSQL («value too long») en vez de un 422, no un agotamiento. Plan: derivar `max_length` de la
  longitud de la columna `String(n)` que recibe cada campo (generador sobre `model_fields` ↔ `__table__`), por
  dominios, con un vigilante que no deje campos nuevos sin tope; y `Decimal` por dominios con su migración. Es un
  cambio masivo que no se puede probar entero en esta pasada sin la suite completa (punto 62).
- **Idioma por defecto**: decisión del usuario. Propuesta medida en [`../DECISIONES.md`](../DECISIONES.md) §9,
  **pendiente de confirmar**.

## 5. Código muerto: criterio

- Backend: `ruff --select F401,F822,F402,B009,B013,W292 --fix` comprobando antes que ningún nombre se reexportaba
  (1 caso: `JIRA_STATUS_MAP`, el test pasa a importarlo de `jira_service`); `vulture` al 100 % revisado a mano.
- Relaciones sin inversa (`TODO #56`): 0 usos de una inversa en `app/` (medido por nombre de atributo); una relación
  unidireccional es correcta y añadir 19 colecciones a `User`/`Project`/`Task` solo abriría cargas perezosas. Se deja
  el motivo en cada línea.
- Frontend: exports sin ningún uso borrados por el árbol sintáctico de TypeScript (declaración entera), con `tsc` y
  eslint limpios después (cascada: 13 imports y 5 tipos que solo servían a lo borrado).
- i18n: `scripts/i18n_sin_uso.mjs` es conservador (clave entera en el código o en el backend, prefijo dinámico
  `` `ns.x_${…}` `` o `'ns.x' +`, literal que es prefijo de clave, o resto entre comillas para traductores con
  ámbito). Borrado sobre el árbol sintáctico y verificado: el conjunto resultante es exactamente el original menos las
  borradas y con los mismos valores (0 faltan, 0 sobran, en los 11 ficheros). Dos tests exigían claves que ningún
  componente usa (`sw.ir_a_configuracion`, `sw.pide_a_la_direccion`, y tres de `frasesConVariables`): ajustados.

## 6. Pruebas

- Tests de lo tocado: Python 2.823 en verde en la pasada de los 179 ficheros afectados; los 19 fallos + 1 error de esa
  pasada fallan igual en `main` sin estos cambios (comprobado con `git stash`; son de otros puntos en curso:
  `actualizaciones`, `conocimiento`, `ticket_a_pr/sandbox`, rutas, BPM, SoD, etc.). Uno era nuevo y era real
  (`test_el_pm_si_entra_en_las_suyas`, el 3 del §2): arreglado.
- Vitest de lo relacionado (`vitest related`): 773 en verde; 2 fallos previos en `configuracionUnica.test.ts` (fallan
  igual sin estos cambios). `tsc` limpio. `check_i18n_*` (sin definir, duplicadas, variables, cobertura) en verde;
  `check_i18n.mjs` ya fallaba (1.690 faltan → 1.683).
- Migración 306: ida, vuelta e idempotencia en SQLite (`test_migracion_306_sube_y_baja_en_sqlite`); una sola cabeza.
  Los tests de migración que suben desde vacío (`test_migracion_200/201`) fallan en SQLite en `main` (migración 125,
  `no such column: organization_id`): previo, lo cubre el 62 con PostgreSQL.
- `tests/test_complejidad_no_empeora.py` en verde.

## 7. GRC, RGPD y privilegios

- Auditoría: el registro de correo (`email_logs`) dice la verdad (`simulated`); no se toca la cadena HMAC.
- RGPD: el aviso de correo simulado ya no escribe destinatarios en el log (A2). Las claves i18n y exports borrados no
  tratan datos personales. Sin cambios de retención ni de bloqueo legal.
- Privilegios: sin rutas nuevas ni retiradas (`RUTAS_ESPERADAS` igual); se quitan dos parámetros de consulta.
