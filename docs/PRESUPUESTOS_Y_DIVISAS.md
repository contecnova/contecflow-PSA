# La IA y las herramientas en los presupuestos; tipos de cambio del BCE

PENDIENTE 77 (13-12-2026). Propuesta de origen: [propuestas/PROYECTO_EJEMPLO_CONTECFLOW.md](propuestas/PROYECTO_EJEMPLO_CONTECFLOW.md).
Procesos: [BPM.md §24](BPM.md). GRC: [INVENTARIO_GRC_BPM.md §7.23](INVENTARIO_GRC_BPM.md).

## 1. Partidas `ia` y `herramientas`

Dos tipos de partida más en `BUDGET_LINE_TYPES` (la migración 320 los añade también al valor guardado en Ajustes).

| Partida | Plan | Real (mes a mes) |
|---|---|---|
| `ia` (`BUDGET_AI_LINE_TYPE`) | asientos (unidades × precio, recurrencia y moneda) y consumo por uso (importe) | `ai_usage_logs.cost_usd` con el `project_id` del presupuesto, convertido al tipo de cambio **de su día**; el uso sin proyecto se reparte según `BUDGET_AI_UNATTRIBUTED_RULE` (`horas`: a los proyectos de la persona según sus horas imputadas del mes; `ninguno`: no se reparte) |
| `herramientas` (`BUDGET_ALM_LINE_TYPE`) | licencias, suscripciones, contratos | licencias y contratos de ALM de los **meses pasados** (cada licencia en su `partida_presupuesto`; vacía = la de ajustes), más los gastos de tipo `software` (`BUDGET_EXPENSE_TYPE_MAP`) |

- Los meses futuros de ALM siguen como **comprometido** (columna aparte), igual que antes.
- `ai_usage_logs` guarda ahora `project_id` y `task_id` (migración 320; `SET NULL` al borrar). Los guardan los usos
  que conocen su proyecto (el ticket → PR y quien llame a `_registrar_uso(..., project_id=, task_id=)`).
- Previsión al cierre de la IA: `BUDGET_AI_FORECAST_METHOD` (`ritmo` = el consumo real medio hasta el cierre; también `plan`
  o `manual`; el método fijado en cada presupuesto manda).
- Semáforo por tipo: consumido / plan con los cortes del umbral `presupuesto` (Ajustes › Umbrales). Si la previsión
  pasa del plan, ámbar aunque el consumo vaya bien.
- Ficha del presupuesto → pestaña **IA y herramientas** (solo si hay plan o real): KPI plan, real, previsión y
  desviación; gráfico plan/real por mes; IA por agente y modelo, y las 10 tareas que más gastan (código y título);
  herramientas por recurso de ALM. En **Seguimiento**, columna «Consumo» con el semáforo y la previsión por tipo.
- Plantillas nuevas: traen las partidas de `BUDGET_TEMPLATE_DEFAULT_TYPES` (de serie `ia,herramientas`); guardar
  plantilla deja rastro en la cadena (`CREATE`/`UPDATE budget_templates`).
- Moneda del precio (`budget_lines.moneda`, ISO de 3 letras): en las partidas «unidades × precio» cada mes se
  convierte al tipo de ese mes a la moneda del presupuesto.

### Cómo se calcula el real (PENDIENTE 86, 16-12-2026)

Un solo cálculo, `app/services/presupuestos_real.py`: `RealEnLote(db, presupuestos).real(b)`. La ficha es un lote de uno;
la lista, el resumen, el cuadro de control y las alertas, un lote por empresa y ejercicio (`por_lotes`). Las cifras no
cambian.

- Las horas y su coste llegan sumados por proyecto o persona y mes; por día, solo si el presupuesto está en otra moneda que
  la empresa (cuenta el tipo de ese día). El coste está ya en la moneda de la empresa, cobre en la que cobre la persona
  (PENDIENTE 172, 25-12-2026).
- Un presupuesto que empieza a mitad de mes cuenta desde su día: también las horas con las que se reparte el uso de IA sin
  proyecto.
- Los selectores (ejercicio, «copiar de», plantilla) usan `GET /budgets/names`: última versión de cada uno, sin cifras.
- Lista, resumen y cuadro van a la caché del panel (`PANEL_CACHE_TTL_S`). Se rehacen al confirmar un cambio en
  presupuestos, gastos, facturas, licencias, contratos o tipos de cambio; las horas y el uso de IA, en un minuto. Si nada
  cambia, lo guardado vale hasta una hora (PENDIENTE 87).
- Los meses cerrados de las horas salen del resumen mensual de imputaciones; el mes en curso, los meses que el presupuesto
  empieza a medias y los presupuestos en otra moneda se suman en vivo (`imputaciones_de_presupuestos.py`).

### Editar (PENDIENTE 88, 17-12-2026)

La cabecera de un presupuesto se edita en borrador o rechazado. Una campaña se corrige y se amplía su plazo. Cada
plantilla se abre con sus partidas, que se añaden y se quitan; los presupuestos ya creados no cambian. En el seguimiento,
cada apunte abre su gasto o su pedido; las imputaciones quedan en texto. Un tipo de cambio se corrige en su fila, con su
fecha. Uno propio de la empresa se borra (`DELETE /currency/rates/{id}`, `divisas.administrar`, auditado); los comunes (BCE, OpenExchangeRates), no (403). La lista
dice cuáles son propios (`own`).

## 2. Tipos de cambio del BCE

Reutiliza `exchange_rate_service`, `currency_sync` y el trabajo `actualizar-tipos-de-cambio` del worker.

| Ajuste | Para qué |
|---|---|
| `TIPOS_BCE_HISTORICO_URL` | URL de `eurofxref-hist.xml` (todos los días desde 1999) |
| `EXCHANGE_RATES_HISTORY_FROM` | fecha desde la que cargar el histórico si no se indica otra (vacío = todo) |
| `EXCHANGE_RATES_AUTO_UPDATE` | actualización diaria (activada en la demo; recomendada) |
| `EXCHANGE_RATES_STALE_DAYS` | días sin tipos nuevos antes de avisar (de serie 5) |

- `cargar_historico_bce(db, desde)`: inserta en lote solo los días/pares que faltan (idempotente); filas globales
  (sin empresa), como la descarga diaria. En segundo plano (`encolar`).
- Conversión: cada importe al tipo de **su fecha** (el resolutor único `currency_rates_service.tipo_exacto`, en
  `Decimal`, o `tipo_de_cambio` en `float` para agregados: último tipo ≤ fecha, directo, inverso o cruzado por EUR;
  PENDIENTE 129 retiró los dos `get_rate`); un tipo propio de la empresa gana al del BCE el mismo día.
- **Dinero exacto** (PENDIENTE 105, 22-12-2026): la conversión de un importe se hace con `dinero.convertir(importe,
  tipo, inverso=)` de `app/core/dinero.py` (en `Decimal`, redondeo comercial al céntimo de cada importe convertido) y
  las sumas con `dinero.sumar` (sin error acumulado). Lo usan el resumen de facturas en la moneda de la empresa, el
  informe multimoneda (`GET /api/v1/currency/report`) y las cifras de facturas y gastos del asistente. El tipo se
  guarda con 6 decimales (`Rate`) y se lee como número; los presupuestos (real y comprometido) siguen sumando en
  `float` (pendiente, fila 105 de `docs/auditoria/PENDIENTE.md`).
- Pantalla **Configuración → Divisas** (capacidad `divisas.administrar`): última fecha publicada, días sin
  actualizar, monedas, histórico desde; «Actualizar ahora», «Cargar histórico» desde una fecha; tabla paginada con
  buscador (moneda o fecha). Aviso de tipos antiguos también en la ficha de cada presupuesto.

| Ruta | Capacidad | Cadena |
|---|---|---|
| `GET /api/v1/currency/estado` | `divisas.usar` | — |
| `GET /api/v1/currency/tipos` | `divisas.usar` | — |
| `POST /api/v1/currency/sync-ecb` | `divisas.administrar` | `SYNC` |
| `POST /api/v1/currency/cargar-historico` | `divisas.administrar` | `SYNC` |

## 3. GRC

- **Auditoría**: actualizar y cargar histórico dejan `SYNC` en la cadena HMAC; las plantillas, `CREATE`/`UPDATE`.
- **RGPD**: los tipos de cambio no son datos personales. `ai_usage_logs.project_id/task_id` no añaden datos
  personales (el uso ya tenía `user_id`); su retención es la de `ai_usage_logs`.
- **Privilegios**: lectura con `divisas.usar`, escritura con `divisas.administrar`; el desglose va dentro del
  detalle del presupuesto (mismas guardas de siempre).
- **Multitenant**: los tipos del BCE son globales (sin empresa) por diseño; la siembra de la demo los carga con
  `sin_filtro_de_tenant` (permitido con motivo en el vigilante).

## 4. Demo

`historia/p12_tipos_bce.py` (ORDEN 12) activa la actualización automática y carga el histórico desde el inicio de
la historia (~160.000 tipos). `historia/p80_proyecto_contecflow.py` (ORDEN 80) siembra el proyecto «Contecflow ·
plataforma PSA a medida» con su presupuesto (partidas de IA y herramientas incluidas), consumo de IA por tarea y
licencias de ALM, desde `app/data/demo/proyecto_contecflow.json` (`scripts/extraer_proyecto_contecflow.py`).

## 5. Avisos al actualizar

- `BUDGET_ALM_LINE_TYPE` pasa de `licencias` a `herramientas`, y `software` en `BUDGET_EXPENSE_TYPE_MAP` va a
  `herramientas`. Quien quiera lo de antes, lo cambia en Ajustes.
- Las licencias de ALM de meses pasados cuentan ahora como **real** (antes solo comprometido).
