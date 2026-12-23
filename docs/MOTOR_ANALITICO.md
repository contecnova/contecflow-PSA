# Motor analítico: manual técnico

**Estado (01-12-2026): todas las fases del plan están escritas (F0 a F6) y probadas en la prueba
general del 01-12-2026** (commit `c2eebd3f`). Resumen por fase: F1 núcleo (§1–§10),
F2 pregunta en lenguaje natural (§11), F3 pantallas (§12), F4 Nexus, MCP y retirada de lo viejo (§13), F5 una sola pieza
por función en BI y su cierre (§14, §15) y F6 cierre: BPM, GRC, despliegue y vigilantes (§16). Auditorías en la capa semántica (seis entidades, 14 métricas, migración 239): §19.

Historial: fases F1 (núcleo backend) y F2 (flujo de la pregunta en lenguaje natural, §11) escritas el
29-11-2026 y probado en la prueba general del 01-12-2026 (tests escritos en `tests/test_motor_analitico_f1.py` y
`tests/test_motor_analitico_f2.py`; ejecutados en la prueba general del 01-12-2026). Plan completo y decisiones:
`docs/propuestas/MOTOR_ANALITICO.md` (§7 decisiones D1–D9). Pantallas (F3, §12) escritas el
29-11-2026; probado en la prueba general del 01-12-2026 (`frontend/src/__tests__/motorAnaliticoPantallas.test.ts`); manual de uso en el
README §33.10. Nexus, MCP y retirada de Ask-the-Data, OLAP compartido y constructores visuales (F4,
§13) escritos el 29-11-2026 y probado en la prueba general del 01-12-2026 (`tests/test_motor_analitico_f4.py`). F5 (§14) y su cierre (§15,
30-11-2026) escritos y probados en la prueba general del 01-12-2026 (`tests/test_motor_analitico_f5.py`, `tests/test_informes_unicos.py`). F6 (§16)
escrita el 30-11-2026 y probado en la prueba general del 01-12-2026 (`tests/test_motor_analitico_f6.py`).

El motor analítico responde preguntas sobre los datos de la empresa con **cifras gobernadas**: una capa
semántica por empresa, métricas certificadas que compila el sistema (el modelo de lenguaje nunca escribe el
SQL de una métrica), una política de SQL de solo lectura, un enrutador entre PostgreSQL en directo y un
almacén DuckDB por empresa, y un recibo firmado por respuesta.

---

## 1. Piezas

| Capa | Ubicación |
|---|---|
| Modelos (10 tablas `analitica_*`) | `app/models/analitica.py` |
| Migración | `alembic/versions/215_motor_analitico.py` (padre `214_grabacion_con_consentimiento`) |
| Semilla de producto | `app/data/analitica/entidades.yaml`, `metricas.yaml`, `glosario.yaml` (textos es/en/zh) |
| Servicio | `app/services/analitica/` (fachada `servicio.py`) |
| API | `app/api/v1/endpoints/analitica.py`, montada en `routers/delivery.py` con prefijo `/analitica` |
| Ajustes | `app/core/config_groups/analitica_config.py` y grupo `analitica` de Configuración |
| Tarea programada | `analitica-carga-almacen` (`app/worker.py`, cada hora a :07) |

```
app/services/analitica/
  ajustes.py          ajustes por empresa, JSON e i18n
  servicio.py         fachada: consultar_metrica, ejecutar_sql, recibo, estado_almacen, cargar_almacen
  catalogo/           vistas.py (DDL ana_v_*), semilla.py, esquema.py (en memoria), repositorio.py (edición)
  metricas/           modelo.py (MetricQuery), compilador.py, uniones.py, version.py, gobierno.py, calculadas.py
  sql/                politica.py (sqlglot), sesion.py (solo lectura), coste.py (EXPLAIN)
  motor/              enrutador.py (D1), almacen.py (DuckDB por empresa), ejecutar.py (camino único)
  salida/             recibos.py (Ed25519), graficos.py, confianza.py, narrativa.py (F2)
  gobierno/           alcance.py (capacidades y filas), auditoria.py, rgpd.py
  pregunta/ (F2)      flujo.py (máquina de estados), ia.py (call_ai), contexto.py, prompts.py, aclarar.py,
                      verificacion.py, limites.py, conversaciones.py
  explicar/ (F2, F4)  cambio.py («¿por qué ha subido X?»), proyeccion.py y anomalias.py (cálculo único, §13.4)
  mejora/ (F2)        ejemplos.py (banco validado), valoraciones.py
```

Patrones de intención de la verificación (F2): `app/data/analitica/verificacion/{es,en,zh}.yaml`.

## 2. Modelo de datos (migración 215)

Todas con `organization_id` NOT NULL (FK a `organizations`, `ON DELETE CASCADE`, índice) y RLS generada por
`env.py`. Los únicos llevan `organization_id` delante.

| Tabla | Para qué | Retención |
|---|---|---|
| `analitica_entidades` | Entidad semántica (`clave`, `vista`, etiquetas, columna de fecha y de alcance, `activa`, `origen`). Además el estado de la carga del almacén (`almacen_estado`, `almacen_cargado_en`, `almacen_completa_en`, `almacen_marca`, `almacen_filas`, `almacen_error`) | configuración |
| `analitica_columnas` | Columna: tipo, etiquetas, `value_map`, unidad, sinónimos, **sensibilidad** (`publica`, `interna`, `personal`, `salarial`), `capacidad_requerida`, `visible`, perfilado | configuración |
| `analitica_relaciones` | Relación n:1 (`fk`, `medida` o `manual`) con `admite_nulos` | configuración |
| `analitica_glosario` | Término, definición es/en/zh, alias, entidad o métrica | configuración |
| `analitica_metricas` | Métrica `declarativa` (expresión) o `calculada` (handler del registro Python), estado, **versión (huella)**, ensayo, certificación (quién y cuándo), retirada, propietario, autor | configuración |
| `analitica_conversaciones` | Conversación (canal `pantalla`, `nexus`, `mcp`, `informe`, `api`) | `analitica_conversaciones` |
| `analitica_preguntas` | Fila de auditoría de cada consulta: pregunta, modo, plan, SQL, métrica y versión, **motor, motivo y frescura**, alcance, filas, estado (`ok`, `vacio`, `aclarar`, `error`, `rechazada`), motivo del rechazo, ms. F2: `respuesta` (JSON del turno; solo en la fila FINAL de cada pregunta en lenguaje natural), verificación, confianza, gráfico, tokens, coste e idioma | `analitica_preguntas` |
| `analitica_recibos` | Recibo firmado (payload canónico, firma, `kid`, huella de los datos) | con su pregunta |
| `analitica_ejemplos` | Banco de ejemplos (validada, corrección, certificada) | configuración |
| `analitica_valoraciones` | Valoración +1/−1 y comentario | `analitica_valoraciones` |

**Migración de datos** (idempotente, mismos ids): `ask_data_examples` → `analitica_ejemplos` (inactivos y con
`origen='ask_data'`: su SQL era del OLAP viejo), `ask_data_conversations` → `analitica_conversaciones`,
`ask_data_turns` → `analitica_preguntas`. Las tablas viejas se borran en F4.

**Downgrade real:** borra vistas, rol y tablas.

## 3. Capa semántica

- **Vistas `ana_v_<entidad>`** (7 en la semilla: imputaciones, proyectos, tareas, tickets, oportunidades,
  clientes, personas). Las genera `catalogo/vistas.py` desde `entidades.yaml`; la migración las crea y
  `python -m app.services.analitica.catalogo.vistas` las rehace si cambia la semilla. Exponen solo columnas
  descritas, con nombres de negocio, más `organization_id`. Sin correo, teléfono ni contraseñas.
- **PostgreSQL:** `security_barrier` y filtro `organization_id = current_setting('app.tenant')`: sin empresa
  en la transacción, cero filas. Se eligió frente a `security_invoker` porque con él el rol de solo lectura
  necesitaría SELECT sobre las tablas base, y porque así filtra aunque la aplicación conecte con un rol que
  se salte la RLS (medido en `app/db/rls.py`). Rol sin login `contecflow_analitica` con SELECT solo sobre las
  vistas; si el usuario de la migración no puede crear roles, se sigue sin él (lo dice
  `GET /analitica/almacen/estado` → `rol_solo_lectura`).
- **SQLite** (desarrollo y tests): vistas simples; el filtro lo pone la política (§5).
- **Legibles y tipo de personal** (30-11-2026, semilla v2): cada entidad declara `legibles` (código y nombre con que
  se enseña una fila) y `personas` / `imputaciones` exponen `tipo_personal` (interno / externo). Ver §18.
- **Por empresa:** `catalogo/semilla.py` siembra la primera vez que la empresa usa el motor (`asegurar`) y
  pone al día en el arranque (`sincronizar_todas`, desde `app/main.py`): inserta lo que falta, actualiza lo
  `origen='semilla'` atrasado y respeta lo `origen='empresa'`. Una métrica de semilla cuya definición cambia
  vuelve a borrador (auditado).
- **Edición** (`analitica.catalogo`): etiquetas, descripciones, sinónimos, `value_map`, unidad, visibilidad,
  sensibilidad y relaciones manuales. **Bajar** la sensibilidad o quitar la capacidad de una columna es
  desclasificar: exige `analitica.certificar`. Nunca se cambia el DDL.

## 4. Métricas

- **Declarativa:** expresión de agregado sobre columnas de la entidad base (`SUM(horas)`), dimensiones
  declaradas (propias o `entidad.columna` alcanzable), filtros por defecto, grano y gráfico (lista blanca de
  12). **Calculada:** `handler` = id del registro `app.services.metrics` (nunca una ruta importable).
- **Compilador** (`metricas/compilador.py`): de `MetricQuery` (métrica, dimensiones, filtros con operadores
  cerrados, ventana temporal y grano, orden, límite) a SQL con sqlglot. Identificadores contra la capa
  semántica; valores como literales; fechas ISO o relativas cerradas (`CURRENT_DATE - INTERVAL '12 months'`),
  nunca SQL; fin inclusivo convertido a corte exclusivo; mismo plan en PostgreSQL, DuckDB y SQLite.
- **Uniones** (`metricas/uniones.py`): solo n:1 desde la entidad medida (camino más corto, 3 saltos); la
  dirección contraria se rechaza con el motivo «duplicaría filas». LEFT si la clave admite nulos.
- **Versión** (`metricas/version.py`): huella SHA-256 (16 hex) de lo que define el SQL; no de etiquetas.
- **Gobierno** (`metricas/gobierno.py`): `borrador` → ensayo (`WHERE 1 = 0` ejecutado contra la vista, sin
  leer datos; guarda la versión ensayada) → `certificada` → `retirada`. **D9:** certifica solo
  `analitica.certificar` (administración) y **nunca quien la creó**; exige que la versión actual sea la
  ensayada. Las de semilla no tienen autor. Editar la definición de una certificada la devuelve a borrador.
- Quien no tiene `analitica.catalogo` solo ve y consulta métricas **certificadas**.

## 5. Defensas del SQL (en capas)

1. **Preferir métrica a SQL:** el compilador compone el SQL.
2. **Política AST** (`sql/politica.py`), para TODO SQL (compilado o libre) y en los dos motores: una sola
   sentencia de lectura (`SELECT`, `WITH`, uniones); sin DDL/DML, `INTO`, `FOR UPDATE`, `SET`, `COPY`,
   `PRAGMA`, `ATTACH`, comentarios; funciones con prefijos denegados (`pg_`, `lo_`, `dblink`, `read_`,
   `current_setting`, `set_config`…) y anónimas solo de una lista blanca; fuentes solo `ana_v_*` activas,
   sin esquema ni funciones de tabla, y dentro del alcance; columnas `personal` (`analitica.datos_personales`)
   y `salarial` (`costes.ver`) solo con la capacidad, ocultas nunca. **Reescritura:** cada referencia a una
   vista pasa a `(SELECT <columnas visibles> FROM vista WHERE organization_id = '<empresa>' [AND alcance]) AS
   alias`; las columnas no permitidas ni existen para la consulta exterior. `LIMIT` forzado a
   `ANALITICA_FILAS_MAX`.
3. **Sesión** (`sql/sesion.py`): conexión propia, `SET TRANSACTION READ ONLY`, `statement_timeout`,
   `app.tenant` local, `SET LOCAL ROLE contecflow_analitica` si existe, rollback al final. En SQLite,
   `PRAGMA query_only`. Con réplica de lectura (`ANALITICA_DATABASE_URL` o `DATABASE_READ_URL`, PENDIENTE 79
   pieza 8) lee de ella mientras responda y vaya al día (`DATABASE_READ_MAX_LAG_S`); si no, de la principal
   con su pool propio y un aviso en el registro (`app/db/lectura.py`, docs/RENDIMIENTO.md).
4. **Coste** (`sql/coste.py`): `EXPLAIN (FORMAT JSON)`; por encima de `ANALITICA_COSTE_MAX`, rechazo legible.
   En DuckDB: filas y tiempo máximo (`interrupt()`), conexión `read_only` con `enable_external_access=false`.
5. **Alcance de filas** (`gobierno/alcance.py`): con `analitica.ver` o `analitica.auditar`, toda la empresa;
   si no, sus proyectos (responsable o miembro) y, en entidades sin proyecto, lo suyo; lo que no se puede
   acotar queda fuera. El alcance va en la auditoría y en el recibo.
6. **SQL libre** (D3): `ANALITICA_SQL_LIBRE` encendido por defecto, apagable por empresa; con
   `analitica.preguntar`.

Cada rechazo se audita (`analitica_preguntas.estado = 'rechazada'` con su motivo y evento
`analitica.rechazo`) y se confirma aunque la petición termine en error.

## 6. Enrutado PostgreSQL / almacén DuckDB (D1)

**Almacén:** un fichero DuckDB **por empresa** (`<ANALITICA_ALMACEN_DIR>/<organization_id>.duckdb`), con una
tabla por entidad con el mismo nombre y columnas que su vista. Misma capa semántica y mismo SQL compilado
⇒ misma cifra en los dos motores (test de equivalencia). La política reescribe el filtro de empresa también
aquí.

**Carga** (`motor/almacen.py`, adaptada del ETL OLAP: transacción única y resultado apuntado): lee de las
vistas con la empresa en una transacción de solo lectura; **completa** si no hay una reciente
(`ANALITICA_CARGA_COMPLETA_HORAS`), si la entidad no tiene fecha, si cambiaron las columnas o si la última
falló; si no, **incremental** desde `marca − ANALITICA_CARGA_SOLAPE_DIAS`. Lo borrado o editado antes de esa
ventana se corrige en la siguiente completa. Tarea `analitica-carga-almacen` cada hora (empresas con
`ANALITICA_ALMACEN_ACTIVO`) y `POST /analitica/almacen/cargar` (en cola con `segundo_plano.encolar`).

**Reglas** (`motor/enrutador.py::decidir`, pura y probada): por defecto PostgreSQL en directo. Al almacén
solo si (1) está activo, DuckDB instalado y el fichero se abre (bloqueado por una carga → PostgreSQL),
(2) todas las entidades están cargadas sin error, (3) está al día **para lo pedido** — ventana que toca lo
reciente: última carga ≤ `ANALITICA_FRESCURA_RECIENTE_MIN` (o la frescura pedida); ventana histórica: última
carga completa ≤ `ANALITICA_FRESCURA_HISTORICO_HORAS` — y (4) es pesada (filas ≥
`ANALITICA_UMBRAL_FILAS_ALMACEN` o ventana ≥ `ANALITICA_UMBRAL_DIAS_ALMACEN`). `preferencia` `postgres`
fuerza el directo; `duckdb` se cumple solo si (1)–(3). Si el almacén falla al ejecutar, se repite en
PostgreSQL (`motivo = almacen_fallo`).

**La respuesta indica** `motor`, `motivo`, `frescura` y `en_directo`; se guardan en la pregunta y en el
recibo. **Panel de frescura:** `GET /analitica/almacen/estado` (por entidad: estado, filas, última carga,
última completa, antigüedad, error; fichero y tamaño; rol de solo lectura).

Motivos: `preferencia`, `almacen_desactivado`, `almacen_no_disponible`, `sin_entidades`,
`almacen_incompleto`, `almacen_desfasado`, `almacen_desfasado_historico`, `volumen`, `ventana_larga`,
`consulta_ligera`, `calculada`, `almacen_fallo`.

## 7. GRC

- **Auditoría** (`gobierno/auditoria.py`): fila en `analitica_preguntas` y evento encadenado en `audit_logs`
  (`analitica.consultar`, `.preguntar`, `.rechazo`, `.certificar`, `.retirar`, `.ensayar`,
  `.catalogo.cambiar`, `.almacen.cargar`). El `seq` y la huella del evento van en el recibo.
- **Recibos** (`salida/recibos.py`): Ed25519 con **una clave por despliegue** (D8, `ANALITICA_CLAVE_FIRMA`,
  base64 de 32 bytes o PEM) y `kid` = SHA-256 de la pública (16 hex). Rotación: la clave nueva en
  `ANALITICA_CLAVE_FIRMA` y la pública anterior en `ANALITICA_CLAVES_ANTERIORES` (`kid:base64`). Sin clave,
  `firma: null`. Contenido: pregunta, origen del número (métrica, versión, uniones o «SQL del modelo»), SQL
  ejecutado, motor y frescura, alcance, **huella de los datos** (valor solo si es 1×1; nunca filas),
  auditoría y aviso («acredita cómo, no que sea correcto»). La huella normaliza decimales y fechas: la misma
  fila da la misma huella en PostgreSQL y en DuckDB. Clave pública en `GET /analitica/recibos/clave-publica`.
- **Retención y bloqueo legal** (`app/db/bloqueo_legal.py`): tipos `analitica_conversaciones`,
  `analitica_preguntas` (recibos en cascada) y `analitica_valoraciones`; bloqueables por persona,
  conversación, pregunta o métrica. La capa semántica y las métricas no se retienen.
- **RGPD** (`gobierno/rgpd.py`): la copia (`cab_service/gdpr.py`) incluye `analytics_conversations`,
  `analytics_questions` y `analytics_feedback`; la supresión (`supresion_service.suprimir_persona`) borra lo
  suyo y deja **anonimizado** (`user_id` a NULL) lo que está bajo bloqueo legal.
- **Privilegios:** capacidades de §8, SoD de certificación (D9), desclasificar columnas solo con
  `analitica.certificar`, revisión de accesos sobre `analitica.datos_personales` y `analitica.certificar`.
- **Multitenant:** `organization_id` en cada consulta del servicio además del filtro de `TenantSession`;
  filtro de empresa reescrito en el SQL; vistas que filtran por `app.tenant`; fichero de almacén por empresa.

## 8. Capacidades y ajustes

| Capacidad | Roles | Para qué |
|---|---|---|
| `analitica.preguntar` | internos | Preguntar (F2) y SQL libre validado |
| `analitica.metricas` | internos | Consultar métricas certificadas y sus recibos |
| `analitica.catalogo` | admin, pm | Capa semántica, métricas en borrador, ensayo, almacén |
| `analitica.certificar` | admin | Certificar y retirar (D9) |
| `analitica.datos_personales` | admin, hr | Columnas `personal` |
| `analitica.auditar` | admin | Auditoría y recibos de toda la empresa |

Ajustes por empresa (grupo `analitica`): `ANALITICA_SQL_LIBRE`, `ANALITICA_FILAS_MAX`,
`ANALITICA_TIEMPO_MAX_MS`, `ANALITICA_COSTE_MAX`, `ANALITICA_PREGUNTAS_POR_MINUTO`, F2:
`ANALITICA_GASTO_DIARIO_USD`, `ANALITICA_REINTENTOS`, `ANALITICA_UMBRAL_CLARIDAD`, `ANALITICA_MEMORIA_TURNOS`,
`ANALITICA_FILAS_A_LA_IA`, `ANALITICA_TOKENS_MAX`; almacén:
`ANALITICA_ALMACEN_ACTIVO`, `ANALITICA_FRESCURA_RECIENTE_MIN`, `ANALITICA_FRESCURA_HISTORICO_HORAS`,
`ANALITICA_UMBRAL_FILAS_ALMACEN`, `ANALITICA_UMBRAL_DIAS_ALMACEN`, `ANALITICA_CARGA_SOLAPE_DIAS`,
`ANALITICA_CARGA_COMPLETA_HORAS`. Del despliegue: `ANALITICA_ALMACEN_DIR`, `ANALITICA_CLAVE_FIRMA`,
`ANALITICA_CLAVES_ANTERIORES`. Detalle en `docs/REFERENCIA_DE_AJUSTES.md`.

Dependencia nueva: `sqlglot` (D2, `requirements.txt`). Sin LangGraph.

## 9. API base (`/api/v1/analitica`) y fachada

Rutas de F1. Las de F2 (pregunta, SSE, conversaciones, historial, valorar, ejemplos y explicar) están en §11.11.

| Método y ruta | Capacidad |
|---|---|
| `GET /metricas`, `GET /metricas/{clave}` | `analitica.metricas` |
| `POST /metricas/{clave}/consultar` (`consulta`, `preferencia`, `frescura_max_min`) | `analitica.metricas` |
| `POST /metricas`, `PUT /metricas/{clave}`, `POST /metricas/{clave}/ensayar` | `analitica.catalogo` |
| `POST /metricas/{clave}/certificar`, `/retirar` | `analitica.certificar` |
| `POST /consulta-sql` | `analitica.preguntar` |
| `GET /catalogo/entidades`, `PUT /catalogo/entidades/{clave}`, `PUT /catalogo/entidades/{clave}/columnas/{columna}` | `analitica.catalogo` |
| `GET/POST /catalogo/glosario`, `PUT/DELETE /catalogo/glosario/{id}` | `analitica.catalogo` |
| `GET/POST /catalogo/relaciones`, `PUT /catalogo/relaciones/{id}` | `analitica.catalogo` |
| `GET /recibos/clave-publica`, `GET /recibos/{id}`, `POST /recibos/{id}/verificar` | `analitica.metricas` (el recibo: propio o con `analitica.auditar`) |
| `GET /auditoria` | `analitica.auditar` |
| `GET /almacen/estado`, `POST /almacen/cargar` | `analitica.catalogo` |

Un superadmin trabaja en una empresa con `?org_id=`. Respuesta de una consulta: `pregunta_id`, `columnas`,
`filas`, `truncado`, `motor` {`motor`, `motivo`, `frescura`, `en_directo`}, `sql`, `metrica` {`clave`,
`version`, `estado`, `uniones`}, `alcance`, `recibo` {`id`, `firmado`}, `ms`, `coste_estimado`, `avisos`.

**Contrato para F2/F4** (`servicio.py`; F2 añade `conversacion_id=` a las dos primeras): `consultar_metrica(db, usuario, clave, MetricQuery, canal=…,
preferencia=…, frescura_max_min=…, pregunta=…)`, `ejecutar_sql(db, usuario, sql, …)`, `recibo(…)`,
`estado_almacen(…)`, `cargar_almacen(…)`. `metricas/compilador.catalogo_para_prompt` da lo que el modelo
puede elegir (sin expresiones).

## 10. Límites conocidos de F1

- ~~Sin pregunta en lenguaje natural, verificación, confianza, aclarar ni gráficos~~: hecho en F2 (§11).
- La carga incremental no ve lo borrado fuera de la ventana de solape hasta la siguiente completa (por eso
  la frescura de lo histórico se mide con la completa).
- En SQLite no hay tiempo máximo ni coste; las vistas no filtran por sí solas (lo hace la política).
- ~~Las 110 métricas Python siguen fuera de la semilla~~: hecho en F5 (§14): la semilla tiene 255 métricas
  (14 + 108 + 133) con textos es/en/zh; en F1 eran 12 declarativas y 2 calculadas de ejemplo.

---

## 11. F2: la pregunta en lenguaje natural

Escrita el 29-11-2026; probado en la prueba general del 01-12-2026 (`tests/test_motor_analitico_f2.py`). Fachada: `servicio.preguntar()`,
`preguntar_eventos()` (SSE), `explicar_cambio()`, `conversaciones()`, `conversacion()`,
`crear_conversacion()`, `borrar_conversacion()`, `historial()`, `valorar()` y `guardar_ejemplo()`. Nexus y
MCP (F4) llamarán a `servicio.preguntar(..., canal="nexus"|"mcp")`, nunca a la API por HTTP.

### 11.1 Flujo (`pregunta/flujo.py`)

```
límites → conversación → entendiendo (contexto + ejemplo exacto | plan del modelo)
        → ¿aclarar? ──sí──> aclaración (fin)
        → consultando (métrica certificada | SQL validado | explicar cambio)
             ↺ corrección si el plan se rechaza, falla o la verificación encuentra un fallo
               (como mucho ANALITICA_REINTENTOS)
        → verificando → dibujando → redactando → respuesta (fin)
```

Máquina de estados síncrona (sin LangGraph). `eventos()` emite diccionarios; `preguntar()` los consume y
devuelve el final o lanza el error con su código. Todo SQL sale por el camino único de F1
(`consultar_metrica` / `ejecutar_sql`): política, enrutado D1, auditoría de cada rechazo y recibo firmado.
**El modelo nunca escribe el SQL de una métrica**: para una métrica solo decide la intención (`MetricQuery`).

### 11.2 Lo que ve el modelo (`contexto.py`, `prompts.py`)

Determinista y recortado a lo que la persona puede consultar: métricas **certificadas** (sin expresión),
esquema de las vistas `ana_v_*` dentro de su alcance con **solo sus columnas visibles** (la política decide;
solo si la empresa permite SQL libre), glosario, ejemplos validados parecidos y la memoria de la conversación.
Ninguna fila de datos entra en el plan. Dos llamadas por pregunta como mucho (planificar y redactar) más las
correcciones. Las instrucciones van en castellano y el idioma de salida se manda aparte.

Plan (JSON): `accion` (`metrica`, `sql`, `explicar`, `aclarar`, `fuera_de_alcance`), `claridad` 0-10,
`aclaracion`, `metrica` (`MetricQuery`), `sql`, `explicar` (métrica, dimensión, `periodo_a`, `periodo_b`),
`grafico` (sugerencia) y `titulo`.

### 11.3 IA de la empresa (`ia.py`)

Siempre `call_ai` con `module="analitica"` (nuevo en `MODULOS_DE_IA`): proveedor y modelo de la empresa
(ruta «Por función» del Hub de IA), respaldo, guardarraíles de entrada y salida, redacción del contexto,
registro de uso (`AIUsageLog`) y tope general `AI_DAILY_BUDGET_USD`. Además, el interruptor y el tope por
persona del módulo en Gobierno de IA (`modulos_ia.comprobar_modulo`) y el tope propio del motor
(`ANALITICA_GASTO_DIARIO_USD`). Tokens y coste de cada pregunta se leen del `AIUsageLog` y se guardan en
su fila. Sin proveedor, caído o bloqueado: `analitica_ia_no_disponible` (503) o `analitica_ia_bloqueada`.

### 11.4 Aclarar antes de contestar (`aclarar.py`)

Se pregunta solo si el plan lo pide (`accion = aclarar` o `claridad < ANALITICA_UMBRAL_CLARIDAD`; 0 = nunca)
**y** trae dudas concretas (como mucho 3, las que tienen opciones primero; las opciones son respuestas, sin
signos de interrogación). La persona contesta con otra pregunta en la misma conversación o mandando las
opciones en `aclaraciones` (se pegan a la pregunta). A mitad de una corrección no se repregunta.

### 11.5 Límites

| Límite | Ajuste | Error |
|---|---|---|
| Preguntas por persona y minuto (contadas en la base: filas finales con `respuesta` de los últimos 60 s; vale con varios procesos) | `ANALITICA_PREGUNTAS_POR_MINUTO` (0 = sin límite) | 429 `analitica_limite_por_minuto` (`Retry-After: 60`) |
| Gasto diario del motor (suma del `AIUsageLog` del módulo desde las 00:00 UTC) | `ANALITICA_GASTO_DIARIO_USD` (0 = sin tope propio) | 429 `analitica_tope_de_gasto` |
| Tope general de IA de la empresa | `AI_DAILY_BUDGET_USD` | 429 `ia_presupuesto_diario_agotado` |
| Módulo apagado o tope por persona (Gobierno de IA) | módulo `analitica` | 403/429 `modulo_ia_*` |
| Intentos de corrección | `ANALITICA_REINTENTOS` (0-5) | el error del último intento |
| Tokens por llamada | `ANALITICA_TOKENS_MAX` | — |
| Métricas que ve el modelo por pregunta (las más pertinentes; las de la conversación, el glosario y los ejemplos van siempre) | `ANALITICA_METRICAS_AL_MODELO` (0 = todas) | — |

Los límites cortan **antes** de crear filas (no consumen la cuota) y dejan el evento `analitica.limite`.

### 11.6 Conversaciones e historial (`conversaciones.py`)

Una conversación es de una persona en una empresa: toda lectura filtra por `organization_id` **y**
`user_id`; la de otra persona u otra empresa da 404. Turnos = filas con `respuesta`. La memoria del modelo
son los últimos `ANALITICA_MEMORIA_TURNOS` turnos (pregunta, resumen de la respuesta y plan), para los
seguimientos. Borrar mira el bloqueo legal de la conversación, de cada pregunta y de cada valoración (409) y
borra recibos y valoraciones explícitamente (SQLite sin `foreign_keys` no aplica la cascada).

### 11.7 Mejora: ejemplos y valoraciones (`mejora/`)

- **Ejemplos validados** (`analitica_ejemplos`): si la pregunta normalizada coincide con un ejemplo activo, se
  usa su plan sin llamar al modelo (+0,05 de confianza); un ejemplo con SQL solo si la empresa permite SQL
  libre, y siempre por la política. Los parecidos guían el prompt. Los guarda `analitica.catalogo` desde una
  pregunta (`validada`, `correccion` con su plan o SQL, `certificada`); se guarda el SQL del modelo **antes**
  de la reescritura (sin la empresa). Auditado (`analitica.ejemplo`). **Lista y retirada** (30-11-2026, §17.1):
  `GET /preguntas/ejemplos` y `PUT /preguntas/ejemplos/{id}` (`activa`), pestaña «Ejemplos» de `/metricas/catalogo`.
- **Valoraciones**: +1/−1 y comentario, una por persona y pregunta; solo quien preguntó o `analitica.auditar`.
  Auditado (`analitica.valorar`) sin el comentario.

### 11.8 Verificación y confianza (`verificacion.py`, `salida/confianza.py`)

Comprobaciones deterministas: `gobernada`, `ventana_temporal`, `serie_temporal`, `desglose`, `ranking`,
`escalar`, `porcentaje`, `media`, `distintos` (estas tres solo en SQL), `vacio`, `truncado` y `frescura`. Cada una
`{nombre, estado (ok|fallo|atencion|sin_evaluar), codigo "<nombre>.<estado>", datos}`; la pantalla traduce el
código. Los patrones de intención son datos por idioma (`verificacion/{es,en,zh}.yaml`) y se aplican los tres.
Un `fallo` en un plan del modelo dispara una corrección; en el último intento se entrega con confianza baja.

Confianza 0..1 con sus `factores`: base métrica certificada 0,9 / borrador 0,7 / SQL 0,6; ejemplo +0,05;
fallo −0,2; atención −0,05; cada corrección −0,05. `fragil` si < 0,5. No mide si el número es correcto:
mide cuánto respaldo tiene.

### 11.9 Salida: gráfico y texto (`salida/graficos.py`, `salida/narrativa.py`)

Gráfico de la lista blanca de 12: el del modelo si **encaja con los datos**, si no el de la métrica, si no el
de la forma del resultado, si no tabla (tarta ≤ 12 porciones y sin negativos, embudo que no crece,
dispersión con X numérica, indicador de una fila, mapa con lat/lon en rango…). Salida `{tipo, x, y, z,
titulo, origen}`; los datos van en `columnas`/`filas`.

Texto en el idioma de quien pregunta (`X-Idioma` de la interfaz o, si no es es/en/zh, el del perfil;
respaldo `es`). Con `ANALITICA_FILAS_A_LA_IA` > 0 lo redacta el modelo con como mucho esas filas (ya
filtradas por la política); con 0 o si la IA falla, plantillas deterministas es/en/zh sin enviar datos.

### 11.10 «¿Por qué ha subido X?» (`explicar/cambio.py`)

La métrica certificada se consulta dos veces (periodo anterior y reciente), cada una auditada y con recibo, y
si hay dimensión, desglosada: totales, diferencia, variación % y por valor A, B, diferencia y **aporte** al
cambio (suma 100 %). En métricas no aditivas (medias, ratios) no hay aporte y se avisa
(`analitica_cambio_no_aditivo`). El modelo como mucho elige métrica, periodos y dimensión. También directo:
`POST /metricas/{clave}/explicar`.

### 11.11 API F2 (`/api/v1/analitica`)

| Método y ruta | Capacidad |
|---|---|
| `POST /preguntar` (respuesta completa o aclaración) | `analitica.preguntar` |
| `POST /preguntar/stream` (SSE) | `analitica.preguntar` |
| `GET /conversaciones`, `POST /conversaciones`, `GET /conversaciones/{id}`, `DELETE /conversaciones/{id}` | `analitica.preguntar` (solo las propias) |
| `GET /preguntas` (historial propio) | `analitica.preguntar` |
| `POST /preguntas/{id}/valorar` (`valor` 1/−1, `comentario`) | `analitica.preguntar` (propia o `analitica.auditar`) |
| `POST /preguntas/{id}/ejemplo` (`tipo`, `plan` o `sql`) | `analitica.catalogo` |
| `GET /preguntas/ejemplos` (`activa`, `tipo`, `origen`, `texto`, `page`, `page_size`; 30-11-2026) | `analitica.catalogo` |
| `PUT /preguntas/ejemplos/{id}` (`activa`: retirar o volver a activar; 30-11-2026) | `analitica.catalogo` |
| `POST /metricas/{clave}/explicar` (`periodo_a`, `periodo_b`, `dimension`) | `analitica.metricas` |

Entrada de `/preguntar`: `pregunta`, `conversacion_id`, `aclaraciones`, `canal` (`pantalla`|`api`),
`preferencia`, `frescura_max_min`. Respuesta (`tipo = "respuesta"`): `pregunta_id`, `conversacion_id`,
`estado` (`ok`|`vacio`), `accion`, `texto`, `titulo`, `columnas`, `filas`, `truncado`, `grafico`, `motor`
{`motor`, `motivo`, `frescura`, `en_directo`}, `metrica` {`clave`, `version`, `estado`, `etiqueta`,
`uniones`}, `sql`, `alcance`, `verificacion`, `confianza` {`valor`, `fragil`, `factores`}, `recibo` {`id`,
`firmado`}, `recibos` y `explicacion` (explicar), `avisos`, `ejemplo_id`, `intentos`, `idioma`, `ms`, `uso`
{`tokens`, `coste`}. Aclaración (`tipo = "aclaracion"`): `pregunta_id`, `conversacion_id`, `texto`
(motivo), `aclaracion` {`claridad`, `motivo`, `preguntas` [{`texto`, `opciones`}]}.

SSE: líneas `data: {json}` con `tipo` = `fase` (`entendiendo`, `consultando` con `accion` e `intento`,
`verificando`, `dibujando`, `redactando`) y un final `aclaracion`, `respuesta` o `error` (`estado_http`,
`codigo`, `params`, `mensaje`, `pregunta_id`). El generador abre su propia sesión, recarga a la persona,
publica su contexto de tenant y trabaja en la empresa de la petición (`con_empresa`).

Códigos de error nuevos (textos es/en/zh en `codigos_de_error.py` y `err_srv` de `es/en/zh.mjs`):
`analitica_pregunta_vacia`, `analitica_limite_por_minuto`, `analitica_tope_de_gasto`,
`analitica_ia_no_disponible`, `analitica_ia_bloqueada`, `analitica_plan_no_valido`, `analitica_sin_respuesta`,
`analitica_sin_metrica_sql_apagado`, `analitica_conversacion_no_encontrada`, `analitica_pregunta_no_encontrada`,
`analitica_dimension_no_valida`, `analitica_ejemplo_sin_plan`, `analitica_error_interno`.

### 11.12 GRC de F2

- **Auditoría:** cada pregunta deja su fila final (`ok`, `vacio`, `aclarar` o `error`) con respuesta,
  verificación, confianza, gráfico, tokens y coste, y el evento encadenado `analitica.pregunta` con la
  **huella** SHA-256 del texto (no el texto), la acción, la conversación, la confianza, los intentos, el
  gasto y el ejemplo usado. Cada SQL del modelo rechazado por la política queda como `rechazada`
  (`analitica.rechazo`), enlazado a la conversación; las consultas descartadas por una corrección quedan con
  `plan.rol = "descartada"` y las auxiliares de «explicar» con `plan.rol = "comparacion"` (auditadas, fuera
  del historial). Eventos nuevos: `analitica.pregunta`, `.aclarar`, `.error`, `.limite`, `.valorar`,
  `.ejemplo`, `.conversacion.borrar`. Las filas y el texto de las preguntas no van al registro encadenado.
- **Retención y bloqueo legal:** sin tipos nuevos (`analitica_conversaciones`, `analitica_preguntas` con su
  `respuesta` y recibos, `analitica_valoraciones`, de F1). El borrado manual de una conversación respeta el
  bloqueo de la conversación, de cada pregunta y de cada valoración.
- **RGPD:** la copia añade el texto de la respuesta y el idioma de cada pregunta (`answer`, `language`); nunca
  filas. La supresión de F1 ya cubre conversaciones, preguntas (con su respuesta) y valoraciones.
- **Datos al modelo:** el plan no ve filas; la redacción ve como mucho `ANALITICA_FILAS_A_LA_IA` filas ya
  filtradas por la política (sin columnas `personal`/`salarial` sin capacidad) y pasa por la redacción de
  `call_ai`. Con 0, ningún dato sale hacia el proveedor.
- **Privilegios:** `analitica.preguntar` (pregunta, conversaciones propias, historial, valorar),
  `analitica.metricas` (explicar), `analitica.catalogo` (ejemplos), `analitica.auditar` (valorar y ver
  preguntas ajenas en `/auditoria`). Sin capacidades nuevas.
- **Multitenant:** conversación por `organization_id` + `user_id`; el contexto del modelo sale del esquema y
  las métricas de la empresa; el SQL sigue por la política con el filtro de empresa reescrito.

### 11.13 Límites conocidos de F2

- El parecido de ejemplos es por solapamiento de palabras (sin embeddings).
- La verificación de `porcentaje`, `media` y `distintos` solo mira el SQL del modelo; en métricas queda
  `sin_evaluar`.
- Sin valores reales cuando un filtro no da filas, sin proyección ni anomalías en la conversación, sin
  reproducir un número antiguo (`/repetir`), sin deriva ni banco de pruebas (fase 2 del plan).
- Sin Nexus/MCP (F4). Las pantallas (F3) están en §12.

## 12. F3: pantallas

Escritas el 29-11-2026; probado en la prueba general del 01-12-2026 (`frontend/src/__tests__/motorAnaliticoPantallas.test.ts`, se ejecuta en
la prueba general). Manual de uso: README §33.10. Todo con el kit y el diseño estándar (`PageShell` +
`PageHeader`, `SelectorDeContexto`, campos con `label`, `Card`, `Modal` por `size` con `PieDeModal`,
`Button`/`IconButton`, `StatusBadge`, `EmptyState`, `Cargando`, `Aviso`, `Tabla`, `Tabs`), **sin CSS propio**
(solo clases de utilidad); gráficos con Recharts 2, la paleta `CHART_COLORS` y los tokens de `useChartTheme`.

### 12.1 Pantallas, rutas y capacidades

| Pantalla | Ruta | Capacidad (`permisos/navegacion.ts`) | Fichero |
|---|---|---|---|
| Preguntar a los datos | `/preguntar` | `analitica.preguntar` | `frontend/src/pages/analitica/PreguntarPage.tsx` |
| Métricas (catálogo, ficha, consulta, gobierno; pestaña Auditoría con `analitica.auditar`) | `/metricas` | `analitica.metricas` | `pages/analitica/MetricasPage.tsx` |
| Capa semántica (entidades, columnas, relaciones, glosario, frescura del almacén y, desde el 30-11-2026, ejemplos validados) | `/metricas/catalogo` | `analitica.catalogo` | `pages/analitica/CatalogoSemanticoPage.tsx` |

Menú: grupo **Analítica y BI** (`components/layout/menuLateral.tsx`), claves `nav.preguntar`,
`nav.metricas` y `nav.metricas_catalogo`. Dentro de cada pantalla, los botones dependen de la capacidad
(`useAuth().puede`): crear, editar y ensayar con `analitica.catalogo`; certificar y retirar con
`analitica.certificar`; ver el SQL con `analitica.catalogo` o `analitica.auditar`. El servidor vuelve a
exigirlo todo.

**Redirecciones D7** (`pages/analitica/rutas.ts`): `/ask-company` → `/preguntar` (ya).
`/data-explorer` → `/preguntar`: en F3 quedó **preparada** con `DATA_EXPLORER_RETIRADO = false`; desde F5
(29-11-2026) es `true`, `DataExplorerPage` está borrada y el menú ya no tiene «Data Explorer».

### 12.2 Piezas (`frontend/src/components/analitica/`)

| Pieza | Qué hace |
|---|---|
| `RespuestaAnalitica.tsx` | Anatomía de una respuesta: texto (Markdown), aclaración, gráfico, tabla (`Tabla`, 200 filas visibles), avisos, «de dónde sale el dato» (motor, motivo traducido, frescura), confianza y «este número es frágil», «Cómo se ha calculado» (modo, métrica y versión, uniones, alcance, tiempo, verificación por comprobación, SQL según permiso), recibo, valorar (+1/−1 con comentario), «¿Por qué ha cambiado?», **Guardar como ejemplo** (`analitica.catalogo`, con confirmación; `POST /preguntas/{id}/ejemplo`) y seguimiento |
| `GraficoAnalitico.tsx` | Lista blanca sobre Recharts 2: barras, líneas, línea temporal, áreas, tarta, dispersión, embudo (barras horizontales), combinado y cifra (`KpiCard` del kit). Mapa de calor, mapa de puntos y tabla quedan en la tabla |
| `ReciboAnalitico.tsx` | Modal `lg` del recibo: firmado o no, `kid`, contenido, **Verificar firma** (`POST /recibos/{id}/verificar`) y **Descargar JSON** |
| `ConsultaDeMetrica.tsx` | Formulario de la intención (`MetricQuery`: dimensiones, filtros con los operadores cerrados, periodo con `SelectorDePeriodo` + `usePeriodo` y grano opcional, preferencia de motor) y la consulta gobernada. Nunca SQL |
| `FichaDeMetrica.tsx` | Modal `lg` con pestañas Ficha / Consultar y el gobierno (editar, ensayar, certificar, retirar). `puedeCertificar()` explica D9 (capacidad, estado, autor, ensayo) |
| `EditorDeMetrica.tsx` | Crear o editar (borrador): textos es/en/zh, tipo, entidad base y expresión o `handler`, dimensiones (propias y a un salto n:1), grano y gráfico |
| `CapaSemantica.tsx` | `EntidadesSemanticas` (con columnas y su sensibilidad; desclasificar avisa y exige `analitica.certificar`), `RelacionesSemanticas`, `GlosarioSemantico` y `FrescuraDelAlmacen` (panel por entidad y cargas) |
| `ExplicarCambio.tsx` | Modal `lg` de «¿Por qué ha cambiado?» (30-11-2026): dos periodos con `DateInput` (por defecto 30 días y los 30 anteriores), dimensión opcional, `KpiCard` de totales y diferencia, `GraficoAnalitico` (barras con la diferencia por valor), `Tabla` con el aporte y el aviso `analitica_cambio_no_aditivo` traducido. Se abre desde `FichaDeMetrica` (métrica certificada, `analitica.metricas`) y desde `RespuestaAnalitica` (respuesta de una métrica) |
| `EjemplosValidados.tsx` | Pestaña «Ejemplos» de `/metricas/catalogo` (30-11-2026, §17.1): `Tabla` paginada del banco con `Buscador` y filtros (estado, tipo, origen), modal `lg` con el plan o el SQL y retirar / volver a activar con confirmación |
| `comun.tsx` | Formato de celdas, pastillas de estado y sensibilidad, texto del motor |

**Un solo chat:** `/preguntar` usa `components/chat` (`PantallaDeChat incrustada`, `ListaDeChats`,
`FilaDeConversacion`, `PanelDeChat`, `CabeceraDeConversacion`, `ZonaDeMensajes`, `FilaDeMensaje` con `propio`
—derecha— y `esBot`, `SeparadorDeDia`, `EditorDeChat` con `AvisoDelEditor` para detener). Lo vigila
`comprobarChatUnico` (`scripts/kit_pendientes.mjs`, lista `OTROS_CHATS`).

### 12.3 Cliente (`frontend/src/services/api/analitica.ts`)

`analiticaApi` con las rutas de F1 y F2. `preguntarEnFlujo()` lee el SSE de `POST /preguntar/stream`
(`partirSse`, pura): `fase` (con la `conversacion_id` de una conversación nueva), `aclaracion`, `respuesta` y
`error` (`codigo`, `params`, `mensaje`). Si la ruta de flujo no existe (404/405 **sin código**), cae a
`POST /preguntar`; si tampoco, avisa con `analitica.analitica_pregunta_no_disponible`. `apiStream` manda
ahora también `X-Idioma`, y `/analitica/preguntar` usa el plazo largo de las rutas de IA (`_core.ts`).

`normalizarRespuesta()` convierte lo que llegue (consulta de F1, respuesta o aclaración de F2, turno guardado)
en lo que pinta la pantalla: gráfico de F2 `{tipo, x, y, z, titulo}` con `columnas`/`filas`; si no hay gráfico
(consultas de F1), se deduce de la forma (1×1 cifra; categoría o fecha + números, barras o línea); si el
servidor decide «tabla», no se deduce otro. Verificación `{nombre, estado, codigo, datos}`; confianza
`{valor, fragil, factores}`; `accion` como modo.

**Aclaraciones:** «Preguntar con esto» manda la pregunta original con las respuestas elegidas en
`aclaraciones` (§11.4). **«Contesta igual»** manda `sin_aclarar: true` y una aclaración de texto
(`analitica.aclarar_sin_precisar`) que pide contestar con la interpretación más probable. El servidor lee
`sin_aclarar` desde el 29-11-2026 y no vuelve a aclarar (`pregunta/flujo.py`, test
`test_motor_analitico_f2.py::test_sin_aclarar_llega_hasta_el_flujo_29_11`).

### 12.4 i18n

Grupo `analitica` en `es.mjs`, `en.mjs` y `zh.mjs` (las mismas claves en los tres) y `nav.*`. Los valores que
manda el servidor (motivo del motor, modo, comprobación, canal, estado de carga, origen) se traducen con
`t(clave, respaldo)`: un valor nuevo del servidor sale tal cual en vez de como clave. Errores:
`err_srv.<codigo>` (los de F1 ya están); si un código aún no está en el diccionario, se muestra el `mensaje`
que manda el servidor (ya en el idioma de quien pregunta).

### 12.5 GRC de F3

Las pantallas no guardan nada propio: todo pasa por la API, que audita (preguntas, consultas, certificación,
cambios de catálogo, cargas), retiene y aplica el RGPD (§7 y §11.12). Privilegios: cada ruta pide la capacidad
de su API; los botones de gobierno solo salen con su capacidad; el SQL, solo con `analitica.catalogo` o
`analitica.auditar`; desclasificar una columna exige `analitica.certificar`. El recibo se descarga en el
navegador (no se envía a ningún sitio). Nada en `localStorage`.

### 12.6 Lo que F3 dejó para F4 y cómo acabó

Estado final (F6): la retirada y el panel de Nexus están **hechos** (§13, §15); la tesela de métrica está hecha en
6 paneles (`useCifraDelCatalogo`, §14) y el resto queda sin métrica equivalente; «¿Por qué ha cambiado?» y «guardar
como ejemplo» **pintados el 30-11-2026** (§12.2; ver §16.6). Lo que se pedía entonces:

- Retirar `DataExplorerPage` y sus widgets (`AskDataWidget`, `NarrativeCard`, `VisualQueryBuilderWidget`,
  `BiQueryBuilderPanel`, `EstadoDelAlmacen`) y sus claves i18n (`askdatawidget`, `dataexplorer`…), poner
  `DATA_EXPLORER_RETIRADO = true`, quitar «Data Explorer» del menú y reapuntar `BI_LEGACY_TARGETS`
  (`explore`, `analytics`) de `App.tsx` a `/preguntar`.
- Panel de Nexus con `RespuestaAnalitica` compacta cuando la respuesta viene del motor; tesela de métrica en
  `DashKit` (sustituye a las métricas incrustadas retiradas).
- «¿Por qué ha cambiado?» (`POST /metricas/{clave}/explicar`) en la ficha de la métrica y «guardar como
  ejemplo» (`POST /preguntas/{id}/ejemplo`) en la respuesta: las rutas existen y F3 no las pinta.

---

## 13. F4: Nexus y MCP sobre el motor, y retirada de lo viejo (backend)

Escrita el 29-11-2026; probado en la prueba general del 01-12-2026 (`tests/test_motor_analitico_f4.py`). La parte de pantallas que retira
F4 (Data Explorer y sus widgets) la cierra el frontend; lista en §13.8.

### 13.1 Nexus (`app/services/ai_chat/tool_execution/analitica.py`)

Tres herramientas de solo lectura, sin aprobación, en `AGENT_TOOLS` (agente y agente en segundo plano):

| Herramienta | Llama a | Política (ruta equivalente y capacidad) |
|---|---|---|
| `consultar_metrica` (sin `clave`: el catálogo que ve la persona) | `servicio.consultar_metrica` | `POST /analitica/metricas/{clave}/consultar`, `analitica.metricas` |
| `preguntar_datos` (`pregunta`, `conversacion_id`, `aclaraciones`) | `servicio.preguntar` | `POST /analitica/preguntar`, `analitica.preguntar` |
| `explicar_cambio` (`clave`, `periodo_a`, `periodo_b`, `dimension`) | `servicio.explicar_cambio` | `POST /analitica/metricas/{clave}/explicar`, `analitica.metricas` |

Todas con `canal="nexus"` (fila en `analitica_preguntas`, evento encadenado y recibo, como la pantalla). La
salida al modelo: `columnas`, como mucho 50 `filas`, `truncado`, `avisos` y el **origen** (`origen:
"catalogo"`, `metrica` con clave y versión, `motor` con motor y frescura, `pregunta_id` y `recibo` con su
ruta). Un fallo del motor vuelve como resultado `{error, code, params}` (el modelo lo explica), no como
excepción. La aclaración vuelve como `tipo: "aclaracion"` con las dudas: el agente se las pregunta a la
persona y repite con `aclaraciones` y el mismo `conversacion_id`. El prompt (`tool_execution/prompt.py`)
manda usar el motor para toda cifra agregada y citar métrica, versión, motor y recibo.

**NexusAssist (chat)**: `POST /ai/chat` con `context_type: "analitica"` responde con el motor
(`respuesta_para_el_chat`, canal `nexus`); la conversación del motor viaja en `context_id`. La respuesta
añade `analitica` (`tipo`, `conversacion_id`, `pregunta_id`, `columnas`, `filas` ≤ 200, `grafico`,
`metrica`, `motor`, `confianza`, `recibo`) y el texto termina con la línea de fuente (es/en/zh,
`nexus.analitica.fuente_*`). El turno se guarda en la conversación de Nexus como cualquier otro.

### 13.2 Las 4 herramientas agregadas, al catálogo

`cifra_del_catalogo()` ejecuta la métrica por el camino único (canal `nexus`, con recibo y con el alcance de
quien pregunta) y, si el catálogo no la sirve, devuelve `{"origen": "operativo", "motivo": <código>}` y la
herramienta usa su cálculo de siempre. Así la cifra de Nexus es **la de BI**:

| Herramienta | Métrica | Qué cambia |
|---|---|---|
| `get_dashboard_summary` | `proyectos_activos`, `tickets_abiertos`, `horas_imputadas` (lunes a hoy), `pipeline_ponderado` (etapas abiertas; solo si ve finanzas) | Los totales del resumen salen de la métrica; `cifras` trae cada una con su origen. El detalle sigue siendo el contexto operativo |
| `get_budget_status` | `horas_imputadas` por `proyecto_id` | `hours_origen` |
| `get_profitability` | `margen_por_proyecto` (calculada sobre `margen_en_bloque`) | El desglose usa el mismo cálculo y **el periodo de la métrica** (últimos 12 meses, el de BI), antes toda la vida del proyecto; `origen.periodo` |
| `get_pipeline` | `pipeline_ponderado` filtrado por etapa | El ponderado es de TODAS las oportunidades de las etapas pedidas, no solo de las 20 listadas; `weighted_pipeline_origen` |

La política de cada una (su ruta REST y capacidad) no cambia. Mientras una métrica de semilla esté en
borrador, la sirve solo a quien tiene `analitica.catalogo`; al resto, el cálculo operativo con
`motivo: analitica_metrica_no_certificada`. Certificar las 6 métricas usadas cierra la diferencia. Desde el PENDIENTE 102 (22-12-2026, §22) las de serie nacen certificadas por el producto: la diferencia solo
queda si la empresa edita una (vuelve a borrador hasta que la certifica otra persona).

### 13.3 MCP (`app/services/mcp_herramientas.py`)

| Herramienta | Capacidad | Notas |
|---|---|---|
| `list_metrics` | `analitica.metricas` | El catálogo que ve el dueño de la credencial |
| `query_metric` (`metric`, `dimensions`, `filters`, `start`, `end`, `granularity`, `limit`, `question`) | `analitica.metricas` | |
| `ask_data` (`question`, `conversation_id`, `clarifications`) | `analitica.preguntar` | Puede devolver `tipo: "aclaracion"` |
| `explain_metric_change` (`metric`, `period_a_start/end`, `period_b_start/end`, `dimension`) | `analitica.metricas` | |

Canal `mcp`; además el registro de MCP de siempre (`ai_action_logs`, módulo `mcp`). Son lecturas: se ven con
una credencial de solo lectura y con `MCP_WRITE_MODE=off`. Las tres herramientas de Nexus **no** se ofrecen
por MCP (`mcp_service._herramientas` las quita), para que el canal de auditoría sea siempre el verdadero.

### 13.4 Proyección y anomalías: un solo cálculo

`explicar/proyeccion.py` (`tendencia`, `media_movil`, `holt` por defecto, `arima` y `prophet` si están
instalados, con caída a Holt dicha en `metodo`; bandas ±1,96·σ de los residuos de Holt a un paso) y
`explicar/anomalias.py` (z-score ≥ umbral; Isolation Forest con `contamination="auto"` si hay
scikit-learn). Los usan `bi_forecasting_service` (`/bi/forecasting/*`), `bi_anomaly_service`
(`/bi/anomaly/detect`) y `bi_intelligence_service` (previsión y anomalías de ingresos), que solo conservan su
contrato. Sobre una métrica: `servicio.proyectar()` y `servicio.anomalias()` (serie por mes si no se pide
grano, por el camino gobernado) y `POST /analitica/metricas/{clave}/proyectar` y `/anomalias`
(`analitica.metricas`). `ml_trainer` (sobrecoste) se mantiene: es un modelo de dominio. Diferencias: el
z-score de `bi_anomaly_service` pasa de «> 2,5» a «≥ 2,5», y ARIMA sin statsmodels dice `holt`.

**D-23 (30-11-2026, [DUPLICADOS.md](propuestas/DUPLICADOS.md)):** cerrados los dos restos que quedaban. `bi_intelligence_service.ml_forecast_prophet` (`/bi/intelligence/ml/forecast/timeseries`) usa `proyectar_serie(metodo="prophet")` (antes su propio Prophet multiplicativo con bandas del modelo y respaldo de regresión ±15 %); el motor se informa como `prophet` o `<método>_fallback`. Las alertas inteligentes (`bi_smart_alerts/statistics`) toman el z y el z robusto (mediana y MAD) de `explicar/anomalias.z_frente_a` y `z_robusto_frente_a`, con la misma aritmética que tenían.

### 13.5 Retirado (backend)

| Pieza | Sustituta |
|---|---|
| `app/services/ask_the_data.py`, `ask_memoria.py`, `ask_banco.py`, `ask_verificacion.py`, `ask_valores_reales.py` | `pregunta/`, `mejora/` y `pregunta/verificacion.py` del motor |
| Rutas `GET/DELETE /analytics/ask/conversations[/{id}]`, `GET/POST /analytics/ask/examples`, `DELETE /analytics/ask/examples/{id}` | `/analitica/conversaciones*`, `/analitica/preguntas/{id}/ejemplo` |
| Modelos `AskDataExample`, `AskDataConversation`, `AskDataTurn`; tipo de retención `ask_data_conversations` | `analitica_*` (215) y tipo `analitica_conversaciones` |
| Ajustes `ASK_DATA_*` (7) y función de IA `ask_the_data` | `ANALITICA_*` y función `analitica` |
| OLAP compartido: `olap/etl.py`, `olap/schema.py`, tarea `olap-nightly-etl`, `GET /analytics/olap/status`, `POST /analytics/olap/refresh` | Almacén DuckDB por empresa (D1): `/analitica/almacen/estado` y `/cargar`, tarea `analitica-carga-almacen` |
| Rama DuckDB de `olap/query_engine.py` | Siempre PostgreSQL (`/analytics/olap/kpis`, `/pipeline-funnel`, `/portfolio-health`, `/margin-evolution`, `/utilization`, PDF ejecutivo y narrativa siguen igual). En F5 leen del catálogo |
| Constructores visuales: `bi_query_builder_service.py` y `endpoints/bi_query_builder.py` (6 rutas `/bi/query-builder/*`); esquema, vista previa y plantillas de `/bi/intelligence/query-builder/*` (5 rutas) | Consulta gobernada de métricas (`MetricQuery`) |

El gobierno de BI (`bi_collaboration_service/gobierno.py`) mira ahora la frescura del almacén de la empresa
(con el almacén apagado: disponible y en directo). La supresión RGPD pide la recarga completa del almacén de
cada empresa de la persona (antes borraba en el fichero compartido).

### 13.6 Alias durante una versión

| Ruta antigua | Qué hace ahora | Se borra |
|---|---|---|
| `POST /analytics/ask` (`analitica.preguntar`) | `servicio.preguntar(canal="api")` con la respuesta de antes (`question`, `sql`, `columns`, `rows` como objetos, `row_count`, `truncated`, `error`, `verification`, `conversation_id`) más `text`, `chart`, `metric`, `engine`, `receipt`, `clarification`, `deprecated` y `successor`. Cabeceras `Deprecation: true` y `Link: </api/v1/analitica/preguntar>; rel="successor-version"`. Las conversaciones de antes siguen (mismo id, migración 215) | En la versión siguiente |
| `GET /analytics/query/{id}` | Las 110 métricas del registro, igual que siempre. Si `id` no es del registro pero es una métrica del motor: `servicio.consultar_metrica(canal="api")` (exige `analitica.metricas`), filas con `label`/`value`, `meta.source = "analitica"` y cabeceras `Deprecation`/`Link` hacia `POST /analitica/metricas/{id}/consultar` | El alias del motor, en la versión siguiente; el registro se funde en F5 |

### 13.7 Migración `218_retira_ask_data` y GRC

- **Datos**: repite la copia idempotente de la 215 y **comprueba** que toda fila con empresa de
  `ask_data_*` tiene gemela en `analitica_*`; si no, para sin borrar nada. Las filas sin empresa (huérfanas
  antiguas) se cuentan en el log y se van con la tabla. Después borra las tres tablas.
- **Retención y bloqueo legal**: `legal_holds` y `retention_policies` de `ask_data_conversations` pasan a
  `analitica_conversaciones` (mismos campos `id`/`user_id`; si ya había política del motor, gana esa).
- **Ajustes**: borra `ASK_DATA_*` guardados y las consultas y plantillas de los constructores retirados
  (`bi.query_builder.saved*`, `bi.intelligence.query_builder.templates*`); la ruta de IA `ask_the_data`
  pasa a `analitica`.
- **Auditoría**: el registro encadenado no se toca. Canales en uso: `nexus` y `mcp` (columna `canal` de
  `analitica_preguntas` y metadatos de los eventos del motor), filtrables en `GET /analitica/auditoria`.
- **Privilegios**: sin capacidades nuevas. Nexus y MCP piden la capacidad de la ruta equivalente; dentro,
  el alcance y la sensibilidad de columnas del motor (los de la persona). La revisión de accesos de
  `analitica.preguntar` y `analitica.metricas` cubre ya Nexus y MCP.
- **RGPD**: lo de Nexus y MCP son filas del motor: las cubren la copia y la supresión de F1/F2.
- **Deshacer**: recrea las tablas vacías; no copia datos de vuelta ni revierte GRC, ruta de IA o ajustes.

### 13.8 Piezas de frontend que quedan por retirar (F3/F5)

**F5 (29-11-2026): retiradas todas las de esta lista salvo las claves i18n `retencion_tipo_ask_data_conversations`, `ask_the_data` y `ASK_DATA_*` y el conmutador opcional de Nexus (ver §14.6).**

Mientras sigan, `tests/test_rutas_del_frontend.py` las verá llamando a rutas que ya no existen:

- `frontend/src/services/api/_core.ts`: `ask`, `askConversations`, `askConversation`, `deleteAskConversation`,
  `deleteAskConversations`, `olapStatus`, `olapRefresh`, `saveAskExample` (y la de borrar ejemplo si la hay),
  `queryBuilderSchema`, `queryBuilderPreview`, `queryBuilderTemplates`, `saveQueryBuilderTemplate`,
  `deleteQueryBuilderTemplate` y el cliente `/bi/query-builder/*` (`getSchema`, `previewQuery`, `saveQuery`,
  `listQueries`, `executeQuery`, `deleteQuery`).
- Tipos: `tipos-analitica.ts` (`RespuestaDeAskTheData`, `EjemploDeAskGuardado`, `EstadoDelAlmacenOlap`,
  `CargaOlapRealizada`, `ConversacionDeAsk`) y `tipos-bi.ts` (consulta visual).
- Pantallas y componentes: `DataExplorerPage` (+ `.css`), `components/bi/AskDataWidget` (+ `.css`),
  `ConversacionDeAsk.tsx`, `VisualQueryBuilderWidget` (+ `.css`), `BiQueryBuilderPanel` (+ `.css`),
  `EstadoDelAlmacen` si solo lo usa el explorador; su uso en `BIPage.tsx`; rutas `/data-explorer` y
  `/ask-company` → `/preguntar` en `App.tsx`; tests `BIPage.test.tsx` y `disenoSinEmojis.test.ts`.
- i18n (es/en/zh): `askdatawidget`, `dataexplorer`, `biquerybuilder`, `visual_query_builder`,
  `retencion_tipo_ask_data_conversations`, la función de IA `ask_the_data` y las etiquetas de ajustes
  `ASK_DATA_*`.
- Nexus (opcional): en `NexusAssistPanel` un conmutador «Preguntar a los datos» que mande
  `context_type: "analitica"` y pinte `data.analitica` con `RespuestaAnalitica` compacta.

### 13.9 Límites conocidos de F4

- Las métricas de semilla llegan en borrador: hasta que se certifiquen, Nexus da a quien no edita el catálogo
  la cifra operativa (dicha como tal).
- `proyectar`/`anomalias` sobre una métrica calculada (filas `etiqueta`/`valor`) no forman una serie temporal.
- La narrativa ejecutiva (`bi_storytelling`) y los KPI de `/analytics/olap/*` siguen con su cálculo
  PostgreSQL propio: pasan al catálogo en F5, con informes y paneles.

## 14. F5: una sola pieza por función en BI (29-11-2026; probado en la prueba general del 01-12-2026)

Decisión D4 (consolidar todo el BI duplicado). Tests escritos en `tests/test_motor_analitico_f5.py` y
`frontend/src/__tests__/motorAnaliticoPantallas.test.ts` (se ejecutan en la prueba general). Migración
`219_catalogo_unico_bi` (tras `218_retira_ask_data`).

### 14.1 Catálogo único de métricas (`catalogo/fichas.py`)

| Fichero de semilla | Métricas | Tipo | Clave |
|---|---|---|---|
| `app/data/analitica/metricas.yaml` (versión 2) | 14 | 12 declarativas compiladas + 2 calculadas (`margen_por_proyecto`, `indice_de_sobrecarga`) | propia |
| `app/data/analitica/metricas_registro.yaml` | 108 | calculada (handler = id del registro Python) | id del registro (`hours_by_person`…) |
| `app/data/analitica/metricas_series.yaml` | 133 | calculada (serie mensual de 24 meses) | `serie_<clave de alerta>` |

- Las 110 del registro (`app/services/metrics/`) y las 133 de las alertas son ahora filas de
  `analitica_metricas` de cada empresa (sincronización de la semilla en el arranque y al primer uso), con
  textos es/en/zh, estado, certificación (D9), versión y propietario. Las calculadas **no** se reescriben a
  expresión: el handler Python sigue siendo el cálculo (mismo número que antes) y la fila lo gobierna. Las
  equivalentes declarativas (`horas_imputadas`, `coste_imputado`…) conviven y se distinguen por la clave.
- `CATALOGUE` de `analytics.py` (≈ 740 líneas) y `SUPPORTED_METRICS` de `bi_smart_alerts/constants.py`
  **se leen de la semilla** (`catalogo_de_informes()`, `metricas_de_alerta()`): mismas claves, campos y
  orden (comparado al generarlo: 0 diferencias).
- `capacidad_requerida` (columna nueva): `costes.ver` en las 8 de `user_costs`, `cost_by_person` y las
  series de coste; `analitica.datos_personales` en `absences_by_person`, `performance_scores_by_person` e
  `indice_de_sobrecarga`. El motor no las lista ni las consulta sin ella (`analitica_metrica_sin_capacidad`,
  403); el explorador de Informes no las ofrece y `GET /analytics/query/{id}` responde
  `metrica_no_disponible` (403), igual que con una métrica que la empresa **retiró** en su catálogo.
- 4 ids registrados dos veces (`absences_by_type`, `absences_by_person`, `sprint_completion_rate`,
  `tasks_by_status`): se borró la copia que **perdía** en el registro (`rrhh.py`, `projects.py`,
  `remaining.py`), así que ninguna cifra cambia. 114 decoradores → 110.

### 14.2 Alertas sobre el catálogo (`bi_smart_alerts/catalogo.py`, `metrics/series_de_alertas.py`)

- `serie_<clave>` es una métrica registrada que llama al **mismo resolutor** que las alertas
  (`serie_con_meses`): misma cifra en alertas, motor, BI y Nexus. Es serie de empresa: a quien solo ve sus
  proyectos no le devuelve filas (y lo dice).
- Las reglas aceptan `serie_revenue` o `revenue` y guardan la clave de siempre (no hace falta migrar reglas).
- Una métrica de serie **retirada** en el catálogo de la empresa no se puede elegir en reglas nuevas y sus
  reglas no se evalúan. `GET /bi/alerts/supported-metrics` oculta además las que exigen una capacidad que la
  persona no tiene y devuelve `catalogo` y `etiqueta_i18n`.
- Las métricas compuestas del cliente (`custom_*`) siguen igual. Alertas sobre métricas declarativas o de
  desglose: no (ver §14.8).

**Edición (17-12-2026, PENDIENTE 88).** De una regla se cambian nombre, umbral, gravedad y espera entre avisos; la métrica
y la condición no, para que el historial siga cuadrando. Una métrica propia se corrige con
`PATCH /bi/alerts/custom-metrics/{key}` (`bi.usar`, auditado).

### 14.3 Exportador único (`salida/exportar.py`)

`exportar(formato, nombre, cabecera, filas)` → `Descarga` CSV (BOM), XLSX (cabecera fija, números como
números) o PDF (el PDF tabular común con marca), con fórmulas neutralizadas; `respuesta_tabular` (solo
CSV/XLSX, pantallas de exportación) y `a_bytes` (adjuntos). `auditar_exportacion` deja `exportar.<origen>`
(quién, qué, formato y filas; nunca las filas). Ruta nueva `POST /analitica/metricas/{clave}/exportar?formato=`
(`analitica.metricas` + `exportar.usar`): la misma ejecución gobernada que `/consultar` (alcance, capacidad de
la métrica, auditoría y recibo, cabecera `X-Recibo`). Borrado `exportador_tabular.py`; delegan el CSV del
constructor de informes, el CSV de recursos de `analytics_extended` y el Excel/PDF de las entregas de BI.

**Nombre del fichero (30-11-2026, «nunca ids a la vista»)**: la métrica, el informe y el panel de BI se
descargan con su título legible (`etiquetas_legibles.nombre_de_fichero`: «ingresos-por-cliente.xlsx»,
«informe-bi-contecflow-2026-01-01-2026-03-31.pptx»), nunca con la clave interna (`ingresos_cliente`, `bi_report`).
La pantalla del constructor usa el mismo criterio (`nombreDeFichero(inf.nombre)`).

**D-22 (30-11-2026):** es el único `csv.writer`/`Workbook` del servidor: `csv_texto(cabecera, filas, delimitador=, entrecomillar=, neutralizar=)` y `libro_xlsx(hojas)` (varias hojas, preámbulo) los usan además cargos internos, seguimiento de presupuestos, CMDB de software, recertificación de cuentas, el Excel de gastos y el de BI de M365. El PDF tabular vive en `report_pdf_service` (absorbió `report_pdf`). Vigilante: `tests/test_exportacion_unica.py`.

### 14.4 Un solo motor de envíos programados

`scheduled_reports.ejecutar_programados_vencidos` (beat `run-scheduled-reports`, cada hora) despacha los
informes de `scheduled_reports` y las entregas de BI (`bi_report_delivery_service.run_due_deliveries`); un
fallo de una no para la otra. Retirado el beat `bi-scheduled-delivery` (la tarea queda una versión como
alias). Retirada la «entrega condicional» (`bi_conditional_delivery_service`, 5 rutas `/bi/delivery/rules*`,
`BiConditionalDeliveryPanel`): guardaba reglas que nunca se ejecutaban; «enviar solo si cambia» ya era
`send_only_on_change` de las entregas. Sus reglas guardadas (`bi.cond_delivery.*`) quedan sin uso en
`app_settings` una versión.

### 14.5 Gobierno en el catálogo

La sensibilidad de campo de BI (`/bi/governance/field-sensitivity`) lee y escribe
`analitica_columnas.sensibilidad` cuando el campo es una columna de la capa semántica (bajarla exige
`analitica.certificar`; queda auditado como cambio del catálogo). La migración 219 movió allí lo guardado en
`bi.governance.field_sensitivity`. Versionado: la huella (`version`) y el historial auditado de cada métrica
(§4) son el versionado de las métricas.

### 14.6 Pantallas

- `/data-explorer` redirigió a `/preguntar` una versión (retirada el 08-12-2026, PENDIENTE 33); `/bi/explore` y
  `/bi/analytics` también. Borrados `DataExplorerPage`, `VisualQueryBuilderWidget`, `BiQueryBuilderPanel`,
  `EstadoDelAlmacen`, `AskDataWidget` (y su uso en `BIPage`), `ConversacionDeAsk` y
  `BiConditionalDeliveryPanel`, sus clientes de API (`ask*`, `olapStatus`, `olapRefresh`, `saveAskExample`,
  `queryBuilder*`, `biQueryBuilderApi`, `biConditionalDeliveryApi`), sus tipos y sus grupos i18n es/en/zh
  (`dataexplorer`, `visual_query_builder`, `biquerybuilder`, `askdatawidget`, `ask_memoria`,
  `biconditionaldelivery`, 15 claves de `prediccion_bi`, `nav.data_explorer`). Entrada del menú quitada.
- El explorador de Informes (`/reports`) lee la ficha del catálogo único.

### 14.7 GRC

- Auditoría: exportaciones del motor (`exportar.analitica`); cambios de sensibilidad por la capa semántica.
- Privilegios: `capacidad_requerida` por métrica (salarial y personal) en motor, explorador,
  `/analytics/query` y lista de alertas; la revisión de accesos de `costes.ver` y
  `analitica.datos_personales` cubre ahora también estas métricas.
- Retención y RGPD: sin tablas nuevas con datos personales; consultas y exportaciones del motor son filas de
  `analitica_preguntas` (con la retención, el bloqueo legal y el RGPD de F2).
- BPM: ningún proceso modelaba los informes programados ni las alertas; sin cambios (F6 añade dos procesos del motor: §16.1).

### 14.8 Lo que no se cerró en F5 (y por qué)

**Cerrado el 30-11-2026 (versión 24-11-2026): ver §15.** La lista queda como estaba.

- **Constructores de informes (siguen 4)**: `report_builder` (entidades), `bi_report_builder_v2` (presets; lo
  usan las entregas de BI), los presets de `bi_intelligence` y el catálogo de informes de facturación.
  Fusionarlos exige un generador sobre métricas del catálogo y migrar presets y plantillas guardadas.
- **Almacenamiento de los programas**: un solo motor, pero dos formas de guardar (tabla `scheduled_reports` y
  JSON de entregas en `app_settings`). Pasar las entregas a la tabla pide columnas nuevas (canales, webhooks,
  preset, «solo si cambia», diff) y migrar los JSON.
- **Previsiones y anomalías**: el cálculo único lo hizo F4 (§13.4); `forecast_revenue`, `resource_forecast` y
  `predictions` siguen con su cálculo de dominio.
- **Narrativa**: `bi_storytelling` sigue sobre `query_engine.get_kpi_summary` (zona de F4); pasarla a métricas
  del catálogo es el siguiente paso.
- **Alertas sobre métricas declarativas**: el motor de alertas corre sin usuario; ejecutar una declarativa por
  el camino gobernado exige una identidad de sistema con su alcance.
- **Colaboración de paneles duplicada** (`bi_collaboration_service` y `bi_dashboard_collab_service`),
  `bi_export_service` (Excel/PPTX de paneles con gráficos) y el versionado de datasets de `bi_platform` /
  `bi_data_versioning`: sin tocar.
- **Teselas de DashKit leyendo del catálogo**: los paneles de dominio siguen con sus endpoints.

## 15. Cierre de F5: lo que F5 dejó abierto (30-11-2026, versión 24-11-2026; probado en la prueba general del 01-12-2026)

Decisión D4 (una sola pieza por función en todo el BI). Cierra la lista de §14.8. Tests escritos en
`tests/test_informes_unicos.py`, `tests/test_bi_collaboration_reacciones.py`, `tests/test_exportar_panel.py`,
`frontend/src/__tests__/constructorDeInformes.test.tsx`, `cifraDelCatalogo.test.tsx` y
`nexusPreguntarDatos.test.tsx` (se ejecutan en la prueba general; solo `py_compile` y `tsc`). Migración
`221_informes_y_programas_unicos` (tras `220_acceso_de_superadmin`).

### 15.1 Generador único de informes (`analitica/informes.py`, `/analitica/informes*`)

- **Un informe = lista de bloques; un bloque = una métrica del catálogo** de la empresa con su consulta
  (`dimensiones`, `periodo` relativo: `sin_periodo`, `mes_en_curso`, `ultimos_3_meses`, `ultimos_12_meses`,
  `proximas_12_semanas`; `grano`; `limite`; como mucho 12). Cada bloque se ejecuta por
  `servicio.consultar_metrica` (canal `informe`): alcance, certificación, `capacidad_requerida`, sensibilidad,
  auditoría y recibo. Un bloque que el motor no sirve vuelve con su `error` (código) y el resto sale.
- **Informes de sistema**: `app/data/analitica/informes.yaml` (24, es/en/zh). Son los 30 presets de antes con
  su id; los 6 que repetían otro son `alias` (`exec_top_clients`, `margin_by_project`,
  `project_health_dashboard`, `capacity_forecast_12w`, `sla_compliance` y el `ops_delivery_mix` de
  `bi_intelligence`). Equivalencias aproximadas dichas en la ficha: `aged_wip` → `invoice_overdue_amount`,
  `resource_skills_matrix` → `certifications_by_user`.
- **Informes guardados**: filas de `report_definitions` (`data_source = "analitica"`, `clave`, `definicion`
  JSON). Con `is_system` y la clave de un informe de sistema es la personalización de la empresa.
- **API** (7 rutas): `GET /analitica/informes`, `GET /analitica/informes/{clave}` (clave, alias o id),
  `POST /analitica/informes`, `PUT` y `DELETE /analitica/informes/{id}`, `POST /analitica/informes/{clave}/ejecutar`
  y `/exportar?formato=csv|xlsx|pdf` (exportador único, evento `exportar.informe`). Capacidades:
  `analitica.metricas` + `informes.usar` (ver y ejecutar), `informes.gestionar` (guardar y borrar),
  `exportar.usar` (exportar). Guardar y borrar dejan `informe.guardar` / `informe.borrar` en la auditoría con
  valores antes y después.
- **Pantalla**: `/informes` (`ReportBuilderPage`, kit; `/report-builder` redirigió una versión y se retiró el 08-12-2026,
  `REPORT_BUILDER_RETIRADO`). Plataforma de datos enlaza al constructor en vez de sus presets.
- **Borrado**: `report_builder_service.py` + `endpoints/report_builder.py` (6 rutas `/reports/*`),
  `bi_report_builder_v2_service.py` + `endpoints/bi_report_builder_v2.py` (18 rutas `/bi/reports/v2/*`; sus
  presets llamaban al constructor de entidades con argumentos que no existían y siempre salían vacíos),
  presets de `bi_intelligence` (2 rutas `/bi/intelligence/reports/*`), `billing_reports/report_catalog_service.py`,
  `data_source_service.py`, los `run_*_report` de `billing_reports_service/informes.py` y 5 rutas
  `/billing-reports/report-catalog/*`; esquemas `ReportSave(Out)`; clientes, tipos e i18n del frontend.
- **Cambio de función**: el listado de filas de ~20 entidades con columnas sueltas desaparece (no es una
  métrica). Para filas sueltas: Exportación de datos (`/exports`) o SQL libre del motor (`/preguntar`, D3).

**Desde el 17-12-2026 (PENDIENTE 88)**: los filtros de cada bloque se editan con nombres, y un informe programado se edita
(día, hora, destinatarios) y enseña el error de su último envío.

### 15.2 Narrativa (`bi_storytelling`)

Los KPI salen del informe de sistema `exec_kpi_summary` ejecutado con la identidad de sistema (proceso
`narrativa`): proyectos activos, horas del mes, % facturable, pipeline ponderado y tickets abiertos, cada uno
con métrica, versión y recibo (`origenes`). Un KPI que el catálogo no sirve va como «sin datos» con su motivo.
Ya no usa `query_engine.get_kpi_summary` (que siguen usando el PDF ejecutivo y los KPI de `/analytics/olap/*`).
Cambio visible: la narrativa ya no habla de margen medio, oportunidades abiertas ni proyectos en riesgo alto
(no hay métrica escalar certificable equivalente). Clave de caché `v4`. **Superado el 30-11-2026 (§17.5)**: vuelven
con `margen_medio_proyectos`, `oportunidades_abiertas` y `proyectos_riesgo_alto`; clave `v5`.

### 15.3 Identidad de sistema y alertas sobre métricas declarativas

- **`analitica/gobierno/sistema.py`**: `identidad_de_sistema(org, proceso)` con `proceso` ∈ `alertas`,
  `informes`, `narrativa`. Sin persona (`id = None`), empresa comprobada, capacidades fijas
  `analitica.metricas` y `analitica.ver` (alcance de empresa). Sin `analitica.catalogo`: solo métricas
  **certificadas**; sin `costes.ver` ni `analitica.datos_personales`: nunca salariales ni personales. No es
  superadmin, no inicia sesión y no se guarda. `alcance.capacidades()` la reconoce y `auditoria.registrar()`
  añade `identidad: "sistema"` y `proceso` al evento; la fila de `analitica_preguntas` queda con `user_id`
  NULL y el canal del proceso (`alertas` o `informe`).
- **Alertas**: una regla puede vigilar una métrica **declarativa certificada** de la empresa
  (`declarativas_de_alerta`); `GET /bi/alerts/supported-metrics` las lista con `declarativa: true`. Se evalúa
  con `serie_declarativa` (24 meses por mes, ceros donde no hay dato) por el camino gobernado; si el motor no
  la sirve, serie vacía y la regla no dispara. Las series de siempre (`serie_<clave>`) y las compuestas no cambian.
- **Envíos programados** (§15.4) también la usan.

### 15.4 Programas en una sola tabla

`scheduled_reports` guarda TODOS los programas. Columnas nuevas: `informe_clave`, `export_format`, `channels`,
`teams_webhook`, `cron_expression`, `send_only_on_change`, `ultima_foto`, `last_diff`,
`last_change_detected_at`, `error_count`, `updated_at`. Los de `report_type = "informe"` son las antiguas
entregas de BI (antes JSON `bi.delivery.schedules` y fotos `bi.delivery.snapshot.<id>` en `app_settings`):
`bi_report_delivery_service` mantiene el contrato de `/bi/delivery/schedules*` (el `report_preset_id` es la
clave o alias del informe) y genera con el generador único y la identidad de sistema. Un solo despacho:
`ejecutar_informes_vencidos` (beat `run-scheduled-reports`) envía los dos tipos con la misma decisión
(`envios_programados.vencido` sobre `next_run_at`; cron o frecuencia; PENDIENTE 31, D-12); `run_due_deliveries`
borrado. «Ejecutar ahora» de
Informes programados también los despacha. Altas, cambios y bajas auditados (`informe.programa.*`, sin la URL
de los webhooks). Solo queda en `app_settings` el registro de ejecuciones `bi.delivery.log` (300).

### 15.5 Colaboración de paneles, exportador de paneles y versionado de datasets

- **Colaboración 2 → 1**: queda `bi_collaboration_service` (`/bi/collaboration/*`). Borrados
  `bi_dashboard_collab_service.py` y `endpoints/bi_dashboard_collab.py` (8 rutas `/bi/collab/*`, ningún cliente
  las usaba). Sus reacciones pasan a `bi_collaboration_service/reacciones.py` (misma clave
  `bi.collab.reactions`; +2 rutas `/bi/collaboration/reactions`); los comentarios ya estaban en la misma tabla;
  sus «vistas» (filas de `dashboard_versions` sin `created_by_id` y con `is_public`) se copian a
  `bi.phase3.shared_views` en la 221.
- **Avisos de paneles en la bandeja común (D-28 de DUPLICADOS.md, 30-11-2026, migración 232).**
  `dashboard_notifications` se retiró: compartir o retirar un panel a alguien avisa en la bandeja común
  (`notifications`, campana, preferencias de aviso y WebSocket; `resource = "bi_dashboard.<evento>"`,
  `resource_id` = clave del panel, que pasa de 36 a 120 caracteres; título traducible `bi_panel.aviso.*`).
  La pestaña «Avisos» del panel y `/bi/collaboration/notifications` leen esas mismas filas con la misma
  respuesta (`payload` vacío). Los eventos sin destinatario (comentario, versión, comentario resuelto) ya no
  se escriben: nadie los veía (la lista filtraba siempre por destinatario); la 232 deja la tabla si quedaban.
- **`bi_export_service` → exportador único**: `salida/exportar.py` gana `exportar_panel(formato, nombre, panel)`
  (`FORMATOS_PANEL = xlsx, pptx`; hoja Resumen y datos con totales por fórmula y un gráfico por serie;
  diapositivas de portada, KPI y una por serie), fórmulas neutralizadas. `/bi/export/*` es fachada fina,
  pide `bi.gestionar` (+ `exportar.usar` para descargar) y deja `exportar.bi_panel`. Se pierde la hoja
  «Tickets SLA», que repetía datos. Borrado `bi_export_service.py`.
- **Versionado de datasets 2 → 1**: retiradas las 3 rutas `/bi/platform/versioning/*` (guardaban un JSON que
  mandaba el cliente, sin datos). Queda `bi_data_versioning` (`/bi/versioning/*`, ahora con
  `bi.administrar` y evento `bi.versioning.snapshot`). **No se integra en el versionado del catálogo**: versiona
  DATOS, no definiciones. Cada versión es una copia inmutable de lo que trajo un conector ETL
  (`bi.etl.sync_data.<conector>.<empresa>`) y su diff es de filas añadidas y quitadas; la huella `version` y el
  historial auditado de `analitica_metricas` versionan la definición de una métrica (expresión, filtros,
  certificación). Las claves `bi.phase3.versioning.*` quedan sin uso una versión.

### 15.6 Teselas de DashKit y NexusAssist

- **`useCifraDelCatalogo`** + `KpiDelCatalogo` / `OrigenDeLaCifra` (DashKit) y `KpiCard` con `origen` (kit):
  la tesela pide la métrica a `POST /analitica/metricas/{clave}/consultar` y pinta valor, «Catálogo: clave
  vX · motor · frescura» y el recibo; si el catálogo no la sirve, el dato del panel con su motivo. Mapeadas:
  `proyectos_activos` (Proyectos), `horas_imputadas` (Mi trabajo, semana y mes), `tickets_creados` y
  `satisfaccion_media` (Métricas del service desk), `tickets_creados` (Mi panel ITIL). Sin equivalente (y por
  qué) en el informe de la ronda: finanzas, pipeline sin ponderar, abiertos por estado, MTTR, SLA con la base
  del panel, equipo. Auditoría: canal `api`, `pregunta = "panel: <panel>/<tesela>"`. **Cerrado el 30-11-2026
  (§17.2 y §17.3)**: 18 métricas nuevas; 15 teselas y el indicador de SLA leen del catálogo; canal propio `panel`.
- **NexusAssist**: conmutador «Preguntar a los datos» (`Switch`, con `analitica.preguntar`) que manda
  `context_type: "analitica"`, reenvía la conversación del motor en `context_id` y pinta `data.analitica` con
  `FilaDeMensaje` + `RespuestaAnalitica`.
- **i18n**: borradas `grc.retencion_tipo_ask_data_conversations`, `aihub.modulo.ask_the_data` y las 7
  `ajuste_clave.ASK_DATA_*`; añadidas sus sustitutas (`retencion_tipo_analitica_*`, `aihub.modulo.analitica`,
  18 `ajuste_clave.ANALITICA_*`).

### 15.7 Migración `221_informes_y_programas_unicos`

Columnas de §15.1 y §15.4 y copia idempotente (ids conservados o derivados con `uuid5`): entregas de BI →
`scheduled_reports` (con su foto); presets personalizados → personalización de la empresa; plantillas y diseños
de v2 → informes públicos de la empresa (`diseno` conservado); plantillas por persona del constructor de
entidades → informes privados con la métrica base de la entidad, `revisar = true` y la plantilla original en
`definicion.origen`; definiciones del catálogo de facturación → informes en la misma fila (y su envío, si lo
tenían, a `scheduled_reports`); vistas de la colaboración retirada → `bi.phase3.shared_views`. Comprueba que
cada entrega tiene fila (si no, para sin borrar) y borra `bi.delivery.schedules`, `bi.delivery.snapshot.*`,
`bi.report_builder_v2.*`, `report_templates:*` y las reglas sin uso `bi.cond_delivery.*`. Lo que no tiene
empresa se descarta con aviso en el log. Deshacer quita las columnas (no devuelve los JSON).

### 15.8 GRC

- **Auditoría**: ejecución y exportación de informes (`analitica_preguntas` canal `informe`,
  `exportar.informe`), guardar/borrar informes y programas con antes/después, procesos sin persona marcados
  `identidad: sistema`, exportación de paneles (`exportar.bi_panel`), instantáneas (`bi.versioning.snapshot`).
- **Privilegios**: sin capacidades nuevas. La identidad de sistema tiene 2 capacidades fijas (revisión de
  accesos: no amplía nada; un envío o alerta nunca ve más que una persona con `analitica.ver` y menos que
  ella en datos salariales y personales). `/bi/export/*` y `/bi/versioning/*` se cierran (ver §15.5). La
  sonda de `analitica.ver` pasa a `/analytics/olap/portfolio-health`; el módulo `reports` incluye `/informes`.
- **Retención y RGPD**: sin tablas nuevas con datos personales. Ejecuciones = filas del motor (retención y
  RGPD de F2). Informes guardados: `created_by` (SET NULL al borrar la persona). Programas: destinatarios ya
  validados (A36). Huecos previos anotados: el borrado RGPD no recorre comentarios ni reacciones de paneles, y
  las instantáneas de datos ETL en `app_settings` no tienen retención (solo las ve `bi.administrar`). **Cerrados el
  30-11-2026 (§17.6).**
- **BPM**: ningún proceso modelaba informes programados ni alertas (§14.7); sin cambios (los dos del motor, en §16.1).

### 15.9 Rutas y lo que queda

Rutas (decoradores `@router.<método>(` en `app/api/v1/endpoints`, recursivo): −6 `/reports/*`, −18
`/bi/reports/v2/*`, −2 `/bi/intelligence/reports/*`, −5 `/billing-reports/report-catalog/*`, −8 `/bi/collab/*`,
−3 `/bi/platform/versioning/*`, +7 `/analitica/informes*`, +2 `/bi/collaboration/reactions` = **−33**; total
medido 2.931 (incluye lo del superadmin hecho en paralelo).

Queda: ~~teselas sin métrica equivalente; canal `panel` propio; conversación del motor al restaurar en
NexusAssist; rótulos del Excel/PPTX de paneles en castellano~~ (hechos el 30-11-2026, §17); `bi.phase3.versioning.*` y `/report-builder` se borraron el 08-12-2026 (PENDIENTE 33, migración 271); `docs/auditoria/LINEA_BASE_AUDITORIA.md` citan aún `/report-builder` (histórico).

---

## 16. F6: cierre (30-11-2026; probado en la prueba general del 01-12-2026)

### 16.1 BPM

Dos procesos nuevos (categoría `admin`, lineales; `app/services/bpmn_process_service.py`, textos es/en/zh en
`frontend/src/pages/bpm/catalogo/textosLineales/`) y uno ajustado. Sembrados: 64; lineales: 48.

| Proceso | Pasos |
|---|---|
| `metric_certification` (Certificación de métricas) | Propuesta (autor) → Ensayo y validación contra los datos → Revisión de negocio → Certificación (administrador distinto del autor, D9) → Publicada en el catálogo → Revisión periódica → Retirada (auditada) |
| `analytics_question_review` (Revisión de preguntas analíticas) | Valoración negativa o confianza frágil → Triaje → Corrección del catálogo o ejemplo validado → Publicado en el banco de ejemplos → Deriva vigilada |
| `data_governance_review` (ajustado) | Misma cadena; su descripción añade que catalogar y clasificar incluye la sensibilidad de columnas de la capa semántica |

Informes programados y alertas: no hay proceso que modelar (un programa único `scheduled_reports` y alertas sobre el
catálogo único, sin aprobación). Detalle en `docs/BPM.md` §10.

### 16.2 Informe de cumplimiento

`app/services/analitica/gobierno/cumplimiento.py` añade tres controles al informe de GRC
(`informe_de_cumplimiento.generar`), medidos sobre los datos vivos de la empresa:

| Control | Mide | Estado |
|---|---|---|
| `analytics_signed_receipts` | Recibos de 30 días y cuántos van sin firma (sin `ANALITICA_CLAVE_FIRMA`), `kid` usados | `attention` si hay sin firma |
| `analytics_metric_certification_sod` | Métricas por estado, certificadas por quien las creó, certificadas sin certificador (fuera de la semilla) | `attention` si hay alguna |
| `analytics_question_audit_and_spend` | Preguntas, rechazos y valoraciones negativas (30 días), columnas `personal`/`salarial` de la capa semántica, tope diario de IA y gasto de hoy | `attention` si el tope diario es 0 (sin tope) |

Marcos: ISO 27001 A.8.15, A.8.24, A.5.3, A.8.32, A.8.11, RGPD art. 5.1.f y 25, SOC 2 CC6.1, CC7.2 y CC8.1. Los títulos
(`informe_control_analytics_*`) están en es/en/zh. En Certificaciones, la medida `analitica_gobernada`
(`catalogo.MEDIDAS`, `programas._medida`) agrupa los tres controles y está enlazada, sin duplicar contenido, al control
común «Enmascaramiento de datos» (`enmascaramiento-datos`, ISO 27001 A.8.11) en `app/data/certificaciones/controles.yaml`.

### 16.3 Despliegue

`docs/DESPLIEGUE.md` §E: rol `contecflow_analitica`, clave de firma (D8, copia y rotación) y almacén DuckDB (ruta,
carga, copia). Lo que se añadió para que el entorno lo prepare solo:

- `scripts/clave_de_recibos.py`: genera `ANALITICA_CLAVE_FIRMA` en `.env` si falta (nunca sustituye ni imprime).
  Lo llaman `setup.sh` y `setup.bat` tras la rotación de `SECRET_KEY`, y `scripts/docker_stack.py` al crear el `.env`.
- `docker-compose.yml`: volumen `contecflow_analitica_data` en `api` y `worker` (`/var/contecflow/analitica`, con
  `ANALITICA_ALMACEN_DIR`); `deploy/Dockerfile.backend` crea la carpeta para `appuser`. Antes el almacén caía en un
  directorio temporal del contenedor.
- El rol, las vistas y las tablas los crea la migración 215 (que ejecutan `setup.*` con `alembic upgrade head`);
  `sqlglot` y `duckdb` entran por `requirements.txt`.

### 16.4 Vigilantes

- `tests/test_motor_analitico_f6.py`: los ficheros, importaciones y rutas retirados en F4/F5 no vuelven; toda métrica de
  la semilla tiene etiqueta y descripción es/en/zh; los dos procesos BPM existen en los tres idiomas; el informe de
  cumplimiento incluye la analítica con sus textos.
- `frontend/scripts/kit_pendientes.mjs` (`comprobarChatUnico`): `/preguntar` y Nexus pintan la respuesta del motor con
  `RespuestaAnalitica`, y ningún fichero de `src` importa las piezas retiradas (`AskDataWidget`, `ConversacionDeAsk`,
  `VisualQueryBuilderWidget`, `BiQueryBuilderPanel`, `BiConditionalDeliveryPanel`, `DataExplorerPage`,
  `PreguntarALaEmpresaPage`, `EstadoDelAlmacen`). `/preguntar` ya estaba en `OTROS_CHATS` desde F3.
- Siguen vigentes los de F1 a F5 (`test_motor_analitico_f1.py`, `_f2`, `_f4`, `_f5`, `test_informes_unicos.py`,
  `motorAnaliticoPantallas.test.ts`, `nexusPreguntarDatos.test.tsx`).

### 16.5 Mapa de secciones (qué manda en caso de duda)

F1 §1–§10 (los «límites de F1» de §10 están tachados donde F2–F5 los cerraron); F2 §11; F3 §12 (§12.6 con su estado
final); F4 §13; F5 §14 y su cierre §15 (§15 manda sobre §14.8); F6 §16; F5b §17 (manda sobre §15.9 y §16.6). Números
actuales: 273 métricas en la semilla (255 + 18 de F5b),
110 en el explorador de informes, 24 informes de sistema, 62 entradas del beat, migraciones 215 a 221 del motor (las 222
a 224 son del gestor documental; cabeza de Alembic medida: `224_indice_de_conocimiento`).

### 16.6 Lo que queda abierto

- ✅ Cerrado (30-11-2026): «¿Por qué ha cambiado?» y «guardar como ejemplo» ya se pintan (§12.2); la lista de ejemplos
  validados en `/metricas/catalogo` también (§17.1).
- ✅ Teselas de paneles sin métrica equivalente, canal `panel` propio y los demás puntos de §15.9 (§17).
- **Prueba general obligatoria** (backend, frontend, vigilantes y `git grep -i` del nombre del origen = 0) antes de
  subir o dar nada por hecho.

---

## 17. F5b: ejemplos validados y restos de BI (30-11-2026; probado en la prueba general del 01-12-2026)

Cierra los puntos 6 y 7 de `docs/auditoria/PENDIENTE.md` §8. Tests (ejecutados en la prueba general del 01-12-2026):
`tests/test_motor_analitico_f5b.py` y `frontend/src/__tests__/motorAnaliticoF5b.test.tsx` (más los ajustes de
`test_motor_analitico_f5.py` —recuento de calculadas— y `cifraDelCatalogo.test.tsx` —canal—). **Sin migración**: los
ejemplos ya tenían `activa`, el canal es texto libre y la retención va sobre `app_settings`.

### 17.1 Banco de ejemplos validados: lista y retirada

| Método y ruta (`/api/v1/analitica`) | Capacidad | Qué hace |
|---|---|---|
| `GET /preguntas/ejemplos` | `analitica.catalogo` | Ejemplos de la empresa, del más reciente al más antiguo. Filtros `activa`, `tipo` (`validada`/`correccion`/`certificada`), `origen` (`motor`/`ask_data`), `texto` (sobre la pregunta normalizada, como la reutilización); `page`, `page_size` (máx. el común). Cada uno con plan o SQL, usos, quién lo validó (nombre solo si es de la empresa), alta y último uso |
| `PUT /preguntas/ejemplos/{id}` (`{"activa": bool}`) | `analitica.catalogo` | Retira (desactiva) o vuelve a activar. Un retirado ni se reutiliza ni guía al modelo; **no se borra** (queda para la auditoría y para reactivarlo). Un ejemplo migrado del banco anterior sin plan no se activa (409 `analitica_ejemplo_migrado_no_activable`: su SQL era del OLAP viejo); 404 `analitica_ejemplo_no_encontrado` si no es de la empresa |

Servicio: `mejora/ejemplos.py` (`listar`, `activar`), fachada `servicio.listar_ejemplos` / `activar_ejemplo`. Auditoría:
`UPDATE analitica_ejemplos` con antes/después de `activa` y evento `analitica.ejemplo.retirar` o
`analitica.ejemplo.activar` (solo si cambia). Pantalla: pestaña **«Ejemplos validados»** de `/metricas/catalogo`
(`components/analitica/EjemplosValidados.tsx`, kit: `SelectorDeContexto` con `Buscador` y 3 `Select`, `Tabla`,
`Pagination`, `StatusBadge`, `IconButton` caja, `Modal lg` con `PieDeModal`, `confirmar`). Cliente:
`analiticaApi.ejemplos(filtro)` y `activarEjemplo(id, activa)`, clave `CLAVES_ANALITICA.ejemplos`. i18n: claves
`analitica.tab_ejemplos`, `analitica.ejemplo_*`, `analitica.sin_ejemplos*` y `analitica.canal_panel` (es/en/zh).
BPM: el paso «Deriva vigilada» de `analytics_question_review` se hace ahora en esta pestaña (retirar el ejemplo que
deriva); el proceso no cambia.

### 17.2 Métricas nuevas para las teselas (semilla `metricas.yaml` v3)

18 métricas nuevas (es/en/zh), **en borrador** como toda la semilla: hasta que un administrador las certifica, quien no
tiene `analitica.catalogo` ve la cifra del panel con el motivo (como antes). Las calculadas usan el MISMO código que el
panel (`app/services/metrics/paneles.py`), así que tesela, BI, «Preguntar a los datos» y Nexus dan la misma cifra; son
cifras de empresa: con alcance por proyecto no dan filas (y lo dicen), como las series de las alertas.

| Clave | Tipo | Cálculo | Tesela |
|---|---|---|---|
| `ingresos_cartera`, `costes_cartera`, `margen_bruto_cartera` | calculada (`panel_*`), `finanzas.gestionar` | `get_summary_projects` + `margen_en_bloque` + `calc_project_profitability` (lo de `GET /profitability/summary`) en los días del periodo | Finanzas: Ingresos, Costes, Margen bruto |
| `facturas_pendientes_importe` | calculada, `facturacion.gestionar` | `query_invoices` con estado `sent`/`overdue`, foto de hoy | Finanzas: Facturas pendientes |
| `clientes_activos` | declarativa | `COUNT(*)` de `clientes` con `estado = active` | Finanzas: Clientes activos |
| `pipeline_abierto` | declarativa | `SUM(ingreso_esperado)` de oportunidades ni ganadas, ni perdidas, ni canceladas (sin ponderar) | Finanzas: Pipeline |
| `oportunidades_abiertas` | declarativa | Cuántas oportunidades abiertas (misma definición) | Narrativa |
| `proyectos_riesgo_alto` | declarativa | `COUNT(*)` de proyectos `active` con `riesgo = high` | Narrativa |
| `margen_medio_proyectos` | calculada (sin capacidad extra) | Media del % de margen de los proyectos activos con ingresos (`margen_en_bloque`, como el antiguo resumen de KPI) | Narrativa |
| `tickets_en_curso` | declarativa | Tickets creados en el periodo que no están `resolved`/`closed`/`cancelled`; dimensión `estado` («abiertos por estado») | Service desk: Abiertos |
| `tickets_resueltos` | declarativa | Tickets creados en el periodo con `resuelto_en` | Service desk: Resueltos |
| `mttr_minutos` | calculada (`panel_mttr_minutos`) | `get_itil_metrics_payload` (el payload del panel) | Service desk: MTTR |
| `sla_cumplimiento_resueltos` | calculada | `sla_compliance_pct` del payload: resueltos con el SLA de resolución cumplido / resueltos (la base del panel; distinta de `porcentaje_sla_incumplido`) | Service desk: indicador circular de SLA (`GaugeDelCatalogo`) |
| `sla_brechas_resolucion` | calculada | `breached_sla` del payload (SLA de resolución incumplido) | Service desk: Brechas de SLA |
| `personas_activas` | declarativa | `COUNT(*)` de `personas` | Equipo: Tamaño del equipo |
| `ausencias_hoy`, `ausencias_pendientes` | calculadas (`equipo_*`) | Ausencias aprobadas que incluyen hoy; solicitudes pendientes (solo el número) | Equipo |
| `objetivos_okr` | calculada | Objetivos OKR sin borrar (con alcance por proyecto, los de sus proyectos) | Equipo: OKR |

**Ventana exacta**: las calculadas recibían solo días. Un handler marcado `ventana_exacta` (los tres del service desk)
recibe ahora `periodo` (`app.core.periodo.Periodo`) con el `[desde, hasta)` que pidió la tesela
(`calculadas.periodo_exacto`): la misma ventana con hora que el panel. Pantallas: `FinanceDashboardPage` (6 teselas,
`periodo.fechas`), `MetricsDashboardTab` (5 teselas más el indicador de SLA; `MOTIVO_SIN_DATOS` sin tickets) y
`TeamDashboardPage` (4 teselas; evaluaciones —las mías— y formación siguen con el dato del panel). Pieza nueva del kit
de paneles: `GaugeDelCatalogo` (DashKit). Cambio visible: el pipeline y las oportunidades abiertas del panel de
finanzas ya no cuentan las canceladas (misma definición que BI y Nexus).

### 17.3 Canal de auditoría `panel` y NexusAssist

- `POST /metricas/{clave}/consultar` acepta `canal` (`api` por defecto, `panel`); `useCifraDelCatalogo` manda `panel`, así
  que las lecturas de las teselas se distinguen en la auditoría del motor (pestaña Auditoría, `analitica.canal_panel`).
- **NexusAssist**: `GET /ai/conversations/{id}` devuelve `context_id` cuando `context_type = analitica` (la conversación
  del motor). Al restaurar la última conversación o abrir una del historial, el panel recupera la del motor
  (`analiticaApi.conversacion`), sigue en ella (`context_id`), enciende «Preguntar a los datos» y cada respuesta vuelve
  con su tabla, gráfico y recibo (`emparejarTurnosDelMotor`: por pregunta y, si no, por orden). Si la del motor se borró
  (retención, RGPD), quedan los textos guardados. Solo con `analitica.preguntar`.

### 17.4 Excel y PowerPoint de paneles en el idioma de quien descarga

`bi_export._panel` toma el idioma con `idioma_de_salida(user_id=…)` y pone todos los rótulos con `textos_de_salida`
(`panel_bi.*`, es/en/zh): hojas, indicadores, series, títulos, subtítulo, «Mes», «Valor», «TOTAL» y «N/D». `Panel` gana
`hoja_de_resumen`, `rotulo_valor` y `rotulo_total` (por defecto, los de siempre).

### 17.5 Narrativa

El informe de sistema `exec_kpi_summary` (`informes.yaml` v2) suma `margen_medio_proyectos`, `oportunidades_abiertas` y
`proyectos_riesgo_alto` (8 bloques). `bi_storytelling` los nombra `avg_margin_pct`, `open_opps` y `high_risk_projects`,
el prompt los pide (cartera y pipeline) y la plantilla de respaldo los dice si hay dato; uno no certificado va «sin
datos». Clave de caché `v5`.

### 17.6 GRC

- **RGPD**: `bi_collaboration_service/rgpd.py`. La copia (`_gdpr_portability_export`) añade `dashboard_comments` y
  `dashboard_reactions`; el borrado (`suprimir_persona`, informe `paneles_bi`; `dashboards` en la solicitud RGPD) tacha
  el texto y el nombre de sus comentarios (`[ERASED]`, sin autor; bajo bloqueo legal de la tabla se queda el texto sin
  autor), tacha su nombre en «resuelto por» y quita su id de las reacciones (`bi.collab.reactions`; una reacción sin
  personas desaparece). También recorre el JSON heredado `bi.phase1.comments`. No confirma (lo hace quien llama).
- **Retención**: tipo `bi_instantaneas_de_datos` (`app/db/bloqueo_legal.py`) sobre `app_settings` con clave
  `bi.versioning.data.%` (datos de las instantáneas del versionado de datasets) o `bi.etl.sync_data.%` (datos de un
  conector que dejó de sincronizarse), desde su última escritura; se bloquea por `id` o `key`. Lo configura la política
  general de retención (`grc.retencion_tipo_bi_instantaneas_de_datos`, es/en/zh) y respeta el bloqueo legal. Una versión
  cuyos datos se purgaron sale `purgada: true` en `list_versions`.
- **Bloqueo legal de comentarios** (01-12-2026): tipo `dashboard_comments` en `app/db/bloqueo_legal.py` (desde que se
  escribieron; se bloquea por `id`, `author_id` o `dashboard_key`; texto `grc.retencion_tipo_dashboard_comments`, es/en/zh).
  El borrado RGPD mira el bloqueo ANTES de quitar el autor (un bloqueo por `author_id` cuenta). Antes el tipo no estaba
  registrado y el borrado fallaba con `KeyError`.
- **Auditoría**: retirar/activar ejemplos (antes/después), lecturas de teselas con canal `panel`; la exportación de
  paneles sigue con `exportar.bi_panel`.
- **Privilegios**: sin capacidades nuevas. Ejemplos con `analitica.catalogo`; importes de finanzas con
  `finanzas.gestionar` / `facturacion.gestionar` como `capacidad_requerida` de la métrica; las demás,
  `analitica.metricas`. Las ausencias solo dan el número, nunca quién.
- **BPM**: sin cambios de proceso (ver §17.1).
- **Rutas**: +2 (`GET /analitica/preguntas/ejemplos`, `PUT /analitica/preguntas/ejemplos/{id}`).

## 18. Nada técnico a la persona y «tipo de personal» (30-11-2026; probado en la prueba general del 01-12-2026)

**Fallos de origen** (capturas de la pregunta «qué personal interno y externo tengo, sepáralos por tipo interno o
externo y dame las horas de cada uno imputadas por proyecto»):

1. «Ana Torres ha imputado 66.2 horas al proyecto 9a9ae322-…». Causa: la métrica agrupaba por la dimensión
   `proyecto_id` y devolvía el id tal cual; ni la tabla ni el texto lo traducían, y el prompt de redacción no lo
   prohibía (el modelo copió el id de las filas).
2. La aclaración decía «La vista `ana_v_personas` contiene una columna `rol`…» con la opción «Considerar "Interno" a
   los roles X, Y, Z… (por favor, especifica)». Causa: el planificador ve el esquema técnico (lo necesita para el SQL)
   y nada impedía que lo citara en la aclaración ni que inventara marcadores como opciones; `rol` no tenía `value_map`.
3. Se aclaraba porque la capa semántica no tenía el dato «interno / externo», aunque existe y es fiable: rol base
   `subcontractor` (el mismo criterio que `capacidades.roles_publicos`: `interno = rol != subcontractor`) o ficha de
   persona de un proveedor (`subcontractor_workers.user_id`, que crea `enterprise_service/subcontratas.py` en el alta
   de un externo). No hay `is_external` ni tipo de usuario aparte; `client_users` son contactos del portal de clientes
   (no imputan) y quedan fuera.

### 18.1 Capa semántica (`entidades.yaml` v2, `glosario.yaml` v2, `metricas.yaml` v4)

- `legibles` por entidad: proyectos `[codigo, nombre]`, tareas `[codigo, titulo]`, tickets `[numero]`, oportunidades
  `[codigo, nombre]`, clientes `[nombre]`, personas `[nombre]`. `Esquema.destino_de_id` dice si una columna es un id
  técnico (el `id` de su entidad o el origen de una relación n:1) y a qué entidad apunta: sale del catálogo, no del
  nombre.
- `tipo_personal` (`interno` | `externo`, etiquetas y códigos es/en/zh, sinónimos «externo», «subcontratista»,
  «plantilla»…) en `ana_v_personas` y en `ana_v_imputaciones` (de quien imputó, sin unir con `ana_v_personas`, que solo
  tiene a las activas: las horas de un externo dado de baja siguen contando). `rol` lleva su `value_map` (los 6 roles
  base, es/en/zh).
- Glosario: «personal interno» y «personal externo».
- `horas_imputadas` y `horas_facturables` añaden las dimensiones `usuario_id` y `tipo_personal`. **Cambia su
  definición: vuelven a borrador y hay que certificarlas otra vez (D9, auditado como siempre).**
- Migración `235_analitica_tipo_de_personal` (autónoma, PostgreSQL y SQLite): rehace las dos vistas con DDL escrito en
  la migración (igual al que genera `catalogo/vistas.py`; lo comprueba un test) y vuelve a dar SELECT al rol
  `contecflow_analitica`. Deshacer las deja sin la columna. Las filas `analitica_columnas` las pone la semilla en el
  arranque; el almacén DuckDB rehace sus tablas solo porque cambian las columnas.

### 18.2 Compilador: agrupa por el id, devuelve código y nombre (`metricas/compilador.py`)

Una dimensión que es un id se agrupa por el id (dos proyectos con el mismo nombre no se mezclan) pero se devuelve por
las legibles de su destino (`proyectos_codigo`, `proyectos_nombre`, `personas_nombre`), con LEFT JOIN (una etiqueta que
falta no quita filas ni horas). Solo las legibles que quien pregunta puede ver (`ContextoPolitica.visibles()`, que pasa
`servicio.consultar_metrica`; sin él, nada `personal`/`salarial`). Solo si la unión pasa por ESA columna: con
`usuario_id` y `proyectos.responsable_id` a la vez, el responsable sale como id y lo etiqueta la salida. `order_by` por
la dimensión-id ordena por su primera legible. Mismo plan → mismo SQL (determinista); la huella de la métrica no cambia.

### 18.3 Vigilante de la salida (`salida/legible.py`)

Última defensa, independiente del modelo, en `pregunta/flujo.py`:

- **Tabla** (`presentar`): cada columna técnica (id del catálogo o valores UUID) se sustituye por «código · nombre» de
  su fila, leída con un SELECT construido con sqlglot que pasa por la política (empresa, alcance de la persona, columnas
  que puede ver) y la sesión de solo lectura; lo que no puede ver sale como seudónimo («Persona 1») con aviso; si no se
  sabe a qué apunta, la columna se esconde. Si ya viene la legible de esa entidad, el id sobra y se esconde. Los
  códigos con `value_map` salen con su etiqueta, cada columna lleva su etiqueta de negocio (`etiquetas`, con la unidad
  h o % en la cabecera) y las columnas sumables (métrica SUM/COUNT o unidad h/moneda) llevan su total. Nunca lanza: si
  falla, esconde lo técnico.
- **Texto** (`vigilar_texto`): UUID → su etiqueta; uno desconocido → se usa el texto determinista (sale de la tabla ya
  presentada); vistas `ana_v_*`, tablas base y columnas técnicas → etiqueta de negocio. Si corrige, aviso.
- **Aclaración** (`vigilar_aclaracion`): igual en motivo, dudas y opciones; las opciones de marcador («X, Y, Z»,
  «(por favor, especifica)», «…», `<…>`) se quitan y, si la duda habla de una columna con códigos, las opciones son sus
  valores reales del catálogo. Sin dudas útiles no se repregunta.
- **Título**: también pasa por `limpiar`.

La respuesta (en vivo y guardada en el turno) lleva `columnas` y `filas` ya presentadas y `etiquetas`; la tabla de la
pantalla (`TablaDeResultado`) y los ejes del gráfico usan las etiquetas.

### 18.4 Prompts y respuesta típica de horas por persona y proyecto (`pregunta/prompts.py`, `salida/narrativa.py`)

- Planificar: los ids solo para unir y agrupar (devuelve código y nombre); si el catálogo tiene la columna para lo que
  preguntan (p. ej. «tipo de personal»), se usa y no se pregunta; motivo, dudas, opciones y título sin vistas, tablas,
  columnas técnicas ni ids; opciones = valores reales del catálogo, nunca marcadores.
- Redactar: el modelo recibe columnas con etiqueta de negocio, filas sin ids, el **periodo** (`legible.periodo`: del
  plan de la métrica o de las fechas del SQL; sin ventana, «todo el histórico disponible»), las **unidades** y los
  **totales** calculados por el sistema. Debe decir el periodo, poner la unidad (h), dar total y mayores y nombrar cada
  fila exactamente como viene en la tabla. El texto determinista (sin modelo) dice también periodo y totales.

### 18.5 GRC

- **Alcance de datos**: la lectura de etiquetas pasa por la política (empresa + alcance + sensibilidad); un nombre
  `personal` solo con `analitica.datos_personales`. No es una consulta nueva de la persona: etiqueta ids que su propia
  consulta ya devolvió, así que no crea fila en `analitica_preguntas` (queda dentro del turno auditado).
- **RGPD y retención**: los nombres que se enseñan ya se guardaban en el turno (`analitica_preguntas.respuesta`):
  misma retención, bloqueo legal y copia/borrado RGPD de esa tabla. `etiquetas` no añade datos personales.
- **Privilegios**: sin capacidades nuevas. **BPM**: sin cambios de proceso. **Errores**: sin códigos nuevos.

### 18.6 Vigilantes y límites

- `tests/test_motor_analitico_legible.py`: legibles y `tipo_personal` en la semilla (es/en/zh, dato real), compilador
  sin ids (y sin confundir dos relaciones a la misma entidad), política, tabla/texto/aclaración del fallo real,
  seudónimos, periodo, prompts, plantilla determinista, que el flujo y la pantalla usan el vigilante, y la migración 235
  (una sola cabeza, DDL igual a la semilla, sube y baja en SQLite).
- Límites: la consulta directa de una métrica (`/metricas/{clave}/consultar`, informes, paneles) se beneficia del
  compilador (sin ids en las dimensiones) pero no pasa por `presentar`: sus cabeceras siguen siendo los alias del
  motor. Una persona inactiva no está en `ana_v_personas`: sus horas cuentan, pero su nombre sale vacío al agrupar por
  persona. Con alcance «propio», `ana_v_personas` solo tiene a quien pregunta: los demás salen sin nombre.
  **Cerrados en §18.7.**

### 18.7 Una sola capa legible para todas las salidas, personas dadas de baja y seudónimos (30-11-2026; probado en la prueba general del 01-12-2026)

Regla del usuario: **nunca sale un identificador en ninguna parte de la herramienta**. Cierra los tres límites de
§18.6 y el caso de SQL libre «¿Cuántas horas se imputaron el mes pasado por proyecto?» (tabla con `PROYECTO_ID` y
`TOTAL_HORAS`, tooltip del gráfico con el UUID).

**Capa única** (`salida/legible.py`):

- `presentar_respuesta(db, lector, cat, respuesta, base=)`: la respuesta del motor lista para la persona. `columnas`
  siguen siendo las claves estables (contrato de la API); `etiquetas` = cabecera de negocio en el idioma de quien
  pregunta, con su unidad (h, %); `unidades`, `totales`; filas sin ids (código · nombre por el camino de la política,
  seudónimo si no puede verlo, escondido si no se sabe a qué apunta) y códigos del `value_map` traducidos.
  `cabecera(respuesta)` da la cabecera para exportar y para el modelo. `Lector(org, politica, limites)` es lo que la
  lectura de etiquetas necesita de quien pregunta.
- `servicio.legible(...)` la aplica con el alcance y las columnas de la persona. `consultar_metrica` y `ejecutar_sql`
  la aplican **por defecto** (`presentar=True`). `presentar=False` solo para quien calcula con la clave y no enseña
  la respuesta tal cual: el flujo de preguntas (verifica con las claves y presenta él mismo, paso 5), «¿por qué ha
  cambiado?» (presenta UNA vez la tabla del cambio: seudónimos coherentes entre periodos), las series de proyección y
  anomalías, las alertas y las herramientas agregadas de Nexus (`get_budget_status` suma por `proyecto_id`). Un test
  impide que aparezca en otro sitio.
- Caminos cubiertos: `POST /metricas/{clave}/consultar` y `/consulta-sql` (pantalla y teselas de los paneles),
  `/metricas/{clave}/exportar` (cabecera de negocio; título = nombre de la métrica), informes (`bloques[].etiquetas`,
  `informes.tabla(r, idioma)` para exportar y para las entregas programadas), Nexus y MCP (`columnas` = cabecera de
  negocio, `totales` con etiqueta, `dimension` = su etiqueta), ruta antigua `/analytics/query/{clave}`
  (`column_labels`, idioma de la persona), fichas y lista de métricas (`dimensiones_etiquetas`: los selectores de
  dimensión de «Consultar una métrica» y «¿Por qué ha cambiado?» ya no enseñan `usuario_id`), «¿por qué ha
  cambiado?» (una columna de dimensión «código · nombre» y `dimension_etiqueta`), informes en pantalla (las
  etiquetas del bloque; el origen del bloque dice el nombre de la métrica, no su clave).
- SQL libre: alias de suma (`total_horas`, `horas_totales`, `suma_coste`, en mayúsculas o minúsculas) → etiqueta y
  unidad de la columna que suman («Horas (h)», con total); una media o un máximo NO (diría otra cosa). Una columna con
  UUID llamada como una entidad (`proyecto`) se etiqueta con esa entidad. Un valor que ya es una etiqueta («PRJ-0001 ·
  Portal», «Persona 1») no se toma por id. Columnas del propio motor (`periodo_a`, `diferencia`, `aporte_pct`,
  `etiqueta`, `valor`…) con etiqueta es/en/zh. El planificador lleva un ejemplo: «horas por proyecto» une con
  proyectos, agrupa por id, código y nombre (`AS proyectos_codigo`, `AS proyectos_nombre`) y nombra la suma como la
  columna (`AS horas`).
- Gráficos: la pantalla ya ponía `etiquetas` en ejes, leyenda y tooltip (`normalizarRespuesta`); como los datos llegan
  presentados, ni el eje ni el tooltip ven un UUID.

**Compilador**: una dimensión-id sale también con su id, DELANTE de sus legibles (`proyecto_id, proyectos_codigo,
proyectos_nombre`). Lo usan Nexus (la clave en la primera columna) y la capa legible, que lo empareja con las legibles
que van justo detrás: si llegan vacías, seudónimo por id; después lo esconde. Con dos relaciones a la misma entidad
(`usuario_id` y `proyectos.responsable_id`) cada id va con lo suyo.

**Personas dadas de baja** (semilla `entidades.yaml` v3, migración `237_analitica_personas_con_bajas`): `ana_v_personas`
ya no filtra `is_active` y lleva la columna `activa` (es/en/zh) junto a `estado`, así que las horas de quien se fue
salen con su nombre (o seudónimo). «Personas activas» lo filtra la métrica: `personas_activas` con
`filtros_defecto: {activa: true}` (y `tipo_personal` como dimensión; `metricas.yaml` v5). Glosario v3: «persona
activa». La descripción de la entidad avisa al planificador de SQL libre de filtrar «Activa» para contar plantilla.
Migración autónoma (DDL en la propia migración, igual al de la semilla, comprobado por test; sube y baja en SQLite;
deshacer deja la de la 235), padre `236_auditorias_f5`, una sola cabeza.

**Alcance «propio»**: `ana_v_personas` solo tiene a quien pregunta, así que el nombre de los demás llega vacío; ahora
sale «Persona 1», «Persona 2»… (mismo id, mismo seudónimo) con el aviso de seudónimo. Nunca vacío ni el id.

**Recertificación automática** (`catalogo/semilla.py`): cuando la semilla cambia una métrica certificada y el cambio
SOLO añade dimensiones (misma expresión, base, filtros, grano y cálculo: ninguna cifra ya certificada cambia) y la
definición nueva compila, sigue certificada; queda auditado (`APPROVE` en `analitica_metricas`, evento
`analitica.certificar.automatica`, con las dos huellas). Quitar dimensiones o cambiar cualquier otra cosa la devuelve
a borrador como siempre (D9). La edición manual (`gobierno.editar`) no cambia: cualquier cambio de definición
descertifica. Efecto en esta versión:

- `horas_imputadas` y `horas_facturables` (v3 → v5: solo añaden `usuario_id` y `tipo_personal`) **siguen
  certificadas** al actualizar. Si una instalación ya aplicó la semilla v4 antes de este cambio, quedaron en borrador:
  un administrador las certifica (Analítica → Catálogo → Ensayar → Certificar).
- `personas_activas` cambia su filtro: **vuelve a borrador** y un administrador debe certificarla tras actualizar.
- Mientras una métrica está en borrador, la tesela del panel que la usa (`useCifraDelCatalogo`, p. ej. «Personas» del
  panel de equipo, horas de «Mi trabajo») muestra **el dato del propio panel con el motivo** («métrica sin
  certificar», `analitica_metrica_no_certificada`), igual que las demás en borrador; quien tiene `analitica.catalogo`
  ve la cifra del catálogo con el aviso «métrica sin certificar». Nexus usa su cálculo operativo y lo dice en `origen`.

**GRC**:

- Alcance: toda etiqueta se lee por la política (empresa, alcance de la persona, sensibilidad de columnas); el nombre
  es `personal` (solo con `analitica.datos_personales`; sin ella, seudónimo). Las entregas programadas (identidad de
  sistema, sin datos personales) salen con seudónimos.
- Seudonimización: por id y por respuesta; nunca el id. La vista de personas no expone datos nuevos de nadie: de las
  personas dadas de baja, solo lo que ya salía de ellas en sus horas.
- Auditoría: las consultas siguen auditadas y con recibo como antes (la capa no crea filas en `analitica_preguntas`);
  la recertificación automática deja su evento encadenado; las exportaciones, `exportar.analitica` / `exportar.informe`.
- RGPD y retención: los de `users` y `analitica_preguntas` (sin cambios). Privilegios: sin capacidades nuevas.
  Errores: sin códigos nuevos. BPM: sin cambio de proceso (la certificación sigue siendo D9; la automática solo
  cuando la cifra no cambia).

**Vigilantes** (ejecutados en la prueba general del 01-12-2026): `tests/test_motor_analitico_salida_unica.py` (todos los caminos de salida
por la capa —lista `CAMINOS`—, `presentar=False` solo donde toca, el caso exacto de SQL libre con y sin mayúsculas,
cabeceras en es/en/zh, personas dadas de baja, `personas_activas` filtra activas, migración 237, seudónimo con
alcance propio, recertificación solo si se añaden dimensiones) y los de §18 ajustados (el id va delante de su
etiqueta; la 235 ya no es la última de `ana_v_personas`).

## 19. Auditorías en la capa semántica (Auditorías F6, 30-11-2026; probado en la prueba general del 01-12-2026)

Docs del módulo: [AUDITORIAS.md](AUDITORIAS.md) §15.1. Tests escritos: `tests/test_auditorias_f6.py` (y los recuentos de
`tests/test_motor_analitico_f5.py`: +3 calculadas, 124 registros). **Migración `239_auditorias_f6`** (solo vistas).

### 19.1 Semilla (`entidades.yaml` v4, `metricas.yaml` v6, `glosario.yaml` v4)

- Seis entidades: `tipos_auditoria`, `ambitos_auditoria`, `auditorias`, `hallazgos_auditoria`, `acciones_auditoria` y
  `escalados_auditoria` (vistas `ana_v_*` sobre `aud_tipos`, `aud_ambitos`, `aud_auditorias`, `aud_hallazgos`,
  `aud_acciones` —con `tasks` para el código— y `aud_escalados`), con legibles de código y nombre, `value_map`
  es/en/zh de estados, semáforos, clasificaciones, clases, métodos, familias y motivos, y relaciones n:1 (`auditorias.tipo`
  apunta a la CLAVE del tipo, único por empresa).
- 14 métricas de categoría `auditorias` (11 declarativas, 3 calculadas: `auditorias_cumplimiento_plan`,
  `auditorias_nc_repetidas`, `auditorias_lpa_por_capa` en `app/services/metrics/auditorias.py`, con las mismas funciones
  que la pantalla del módulo). Todas con `capacidad_requerida: auditorias.gestionar`. Las declarativas usan
  `CURRENT_DATE` para «vencidas hoy» (función tipada que la política admite).
- Glosario: cumplimiento del plan de auditorías, no conformidad repetida, no conformidad mayor, auditoría por capas,
  eficacia de las acciones.

### 19.2 Cambios en el motor (genéricos)

- **`capacidad_requerida` de entidad**: si la entidad la trae, la heredan sus columnas que no traen la suya
  (`catalogo/semilla.py` al sembrar y `esquema.desde_semilla`). Con ella, sin la capacidad no se ve ninguna columna
  (ni por métrica ni por SQL libre).
- **`expr_<dialecto>` por columna** (`vistas.columnas_de(entidad, dialecto)`): para lo que no se escribe igual en
  PostgreSQL y SQLite (el nombre del tipo, en JSON: `->>` y `json_extract`).
- **`requiere` por entidad y `vistas.solo_con_tablas`**: `vistas.aplicar` (lo usa la 215 y
  `python -m app.services.analitica.catalogo.vistas`) solo crea las entidades cuyas tablas existen. Desde cero, la 215
  corre antes que las tablas de Auditorías (225): esas vistas las crea la 239. El rol de solo lectura recibe `SELECT`
  solo de las creadas.

### 19.3 GRC

Sin capacidades nuevas en el motor (la de las métricas es la del módulo, `auditorias.gestionar`). Las consultas quedan
en `analitica_preguntas` con recibo (canal `panel` desde la pestaña Panel de `/auditorias`). Los nombres de persona
siguen siendo `personal` (seudónimo sin `analitica.datos_personales`). Las métricas llegan en borrador: un
administrador las ensaya y certifica (D9); mientras tanto las teselas del panel enseñan el dato del panel con el motivo.

## 20. Rótulos de las métricas en el idioma de quien las recibe (PENDIENTE 35, 09-12-2026)

Los handlers del registro (`app/services/metrics/*`) rotulan sus filas con `texto()`/`rotulo()` sin idioma: el de la
petición. Fuera de una petición (informes programados, entregas de informes, bots) no hay idioma de petición y salían
en castellano aunque el PDF, el correo o el informe fueran en inglés o chino. Medido con `grep METRICS_REGISTRY`: cuatro
sitios ejecutan un handler.

| Sitio | Antes | Ahora |
|---|---|---|
| `report_pdf_service.datos_de_la_metrica` (informes programados y su vista previa) | filas en castellano (o en el idioma de la petición, distinto del del PDF); título = id técnico con mayúsculas («Tasks By Status») | `en_idioma(idioma del PDF)`; título = nombre de la métrica del catálogo (`nombre_de_la_metrica`) |
| `analitica/metricas/calculadas.ejecutar` (catálogo: entregas `bi_report_delivery`, Nexus, informes) | castellano fuera de una petición | recibe `idioma` de `servicio.consultar_metrica` y ejecuta con `en_idioma` |
| `/analytics/query` | idioma de la petición, pero la caché no lo separaba: quien pedía después en otro idioma recibía los rótulos de quien la llenó | la clave de caché (`build_cache_key`) lleva el idioma |
| `analytics_service.get_metric_breaches` | dentro de su petición | sin cambios |

`app/core/idioma_de_la_peticion.en_idioma(idioma)` fija el idioma para lo que se calcula dentro y lo restaura; sin
idioma no cambia nada. Vigilante: `tests/test_rotulos_y_asientos_2026_12_09.py` (todo sitio que ejecuta un handler
fuera de los permitidos, con motivo, usa `en_idioma`).

**Estados con nombre.** `tasks_by_status` usa `rotulos.nombres_de_estados_de_tarea`: los del sistema del catálogo de
textos (`metricas.tarea.*`, al que le faltaban `backlog` y `cancelled`) y uno propio de la empresa (`workflow_states`,
catálogo de Ajustes o flujo de un proyecto) con el nombre que le puso; solo sin fila, el código. Al catálogo de estados
de proyecto (`metricas.proyecto.*`) le faltaban `on_hold`, `completed` y `archived`. Lo mismo en los textos de error
de imputar en una tarea cerrada y de transición no permitida, en la respuesta de Slack (`/estado CÓDIGO`, ahora además
en el idioma de la empresa y con la prioridad rotulada) y en la interfaz (`useNombreDeEstado` de
`frontend/src/pages/tareas/compartido.tsx`: columnas del tablero, selector, tarjetas, lista, detalle e historial).

Límite medido (no cambiado): `tasks.status` es una enumeración cerrada (tipo `taskstatus` en PostgreSQL y
`TaskStatus` en los esquemas), así que una tarea solo puede estar en los siete estados del sistema; un estado propio del
catálogo aparece como columna del tablero, pero mover una tarea a él lo rechaza la API (422). Decidir si los estados
propios deben poder asignarse (cambiar la columna a texto con migración) es del usuario; anotado en la fila 35 de PENDIENTE como hallazgo aparte.

## 21. RGPD: personas fuera de la analítica (PENDIENTE 7b, 09-12-2026)

`alcance_de` añade a `Alcance.excluidos` los ids de las personas fuera de la finalidad `analitica`
(`rgpd_tratamiento.ids_excluidos`): una limitación vigente, un consentimiento `analytics` retirado o, con
`RGPD_CONSENT_REQUIRED_ANALYTICS`, no haber consentido.

`contexto_de` lo pone en cada vista con `columna_usuario` (`entidades.yaml`), y `aplicar` reescribe:

- en la vista de personas (`columna_usuario: id`), `NOT (id IN (...))`: la ficha no sale;
- en el resto, `CASE WHEN col IN (...) THEN NULL ELSE col END AS col`: la fila cuenta en los totales, pero no se puede
  atribuir.

`como_dict` informa `personas_excluidas` (cuántas, sin quiénes). Las pantallas de BI de siempre usan `RutaConRgpd`.
Detalle en [docs/seguridad/rgpd_tratamiento.md](seguridad/rgpd_tratamiento.md).

## 22. Las métricas de serie nacen certificadas por el producto (PENDIENTE 102, 22-12-2026; sin migración)

**Hecho medido** (auditoría del 22-12-2026): la siembra dejaba las 287 métricas de serie en `borrador` y
`servicio.consultar_metrica` responde 403 `analitica_metrica_no_certificada` a quien no tiene `analitica.catalogo`
(empleado, RR. HH.…). En el e2e, 25×403 de `/analitica/metricas/*/consultar` (`horas_imputadas` ×6, tickets, SLA…),
8 «informe exec_kpi_summary: bloque … no servido» y, en «Mi día», «La métrica «Horas imputadas» no está certificada».
Ninguna instalación nueva tenía el panel bien hasta que un administrador certificara a mano una por una.

**Decisión** (`catalogo/semilla.py`):

- Una métrica de **serie** (`origen='semilla'`) en `borrador` cuya definición es **exactamente** la de la semilla
  (misma huella `version`) y que se puede servir la **certifica el producto**: `estado='certificada'`,
  `certificada_por` vacío (no la certifica ninguna persona) y `certificada_en` la hora. «Se puede servir»: una
  declarativa compila con todas sus dimensiones contra la capa semántica de la semilla (en tandas del tope de
  `MetricQuery.dimensions`, que `auditorias_total` supera); una calculada tiene su cálculo registrado. Medido: las 287
  pasan (`tests/test_metricas_de_serie_certificadas_102.py`).
- Así **nace** la siembra, así se **arreglan solas** las empresas ya sembradas (el arranque, `sincronizar_todas`, pasa
  por todas: no hace falta migración de datos) y así queda una de serie tras una **versión nueva** de la semilla que
  cambia su definición: la certificación anterior caduca (D9, `UPDATE` con `analitica.descertificar.semilla`) y la
  definición nueva la certifica el producto (`APPROVE`), los dos eventos en la cadena. Si solo añade dimensiones sigue
  como en §18.7.
- **No se tocan**: las **retiradas** (decisión de la empresa) ni las **editadas** por la empresa (`gobierno.editar`
  las pasa a `origen='empresa'` y a borrador: necesitan ensayo y certificación por un administrador distinto de quien
  las creó, D9). Las que crea la empresa siguen naciendo en borrador. No hay «descertificar» a mano: lo único que
  una empresa hace a propósito con una de serie es editarla o retirarla, y las dos se respetan.
- **Auditoría**: un solo `APPROVE` por empresa y sincronización (no 287), sin persona, con `evento:
  analitica.certificar.sistema`, el motivo traducido (`metrica.semilla_certificada`) y la lista de claves y huellas
  en `metadata.metricas`. El `resource_name` (255) lleva las claves que caben; antes se juntaban todas y en PostgreSQL
  no habría cabido. El evento de descertificación lleva ahora también `evento`, `metricas` y `organization_id`.
- **Rendimiento** (medido): la comprobación se hace una vez por definición y proceso (caché por huella; las
  definiciones de serie son iguales en todas las empresas): 1,5 s la primera vez en el arranque, 14 ms las 287
  después; en una empresa ya certificada no se compila nada (solo se miran las de serie en borrador).
- **Informe de cumplimiento** (`gobierno/cumplimiento.py`, control `analytics_metric_certification_sod`): nueva
  evidencia `certified_by_product`. Las certificadas sin persona de origen `semilla` ya no contaban como
  `certified_without_certifier`.
- **«Preguntar a los datos»** (`pregunta/contexto.py`): con las de serie certificadas, el modelo solo ve las que quien
  pregunta puede consultar (las que exigen `capacidad_requerida` —salariales, personales, auditorías: 46 de 287— se
  quitan, como en `listar`). Medido: el catálogo entero para el modelo son 41 074 caracteres (287 métricas); queda
  propuesto acotarlo por pertinencia (ver la entrega del PENDIENTE 102).

**Pantallas** (`DashKit.tsx`, `useCifraDelCatalogo.ts`, `FichaDeMetrica.tsx`):

- Si aun así una tesela recibe `analitica_metrica_no_certificada` o `analitica_metrica_retirada`
  (`MOTIVOS_DE_GOBIERNO`), quien no tiene `analitica.catalogo` ve solo «Dato del panel» (sin jerga ni enlaces); quien
  la tiene ve el motivo y «Ver la métrica en el catálogo» (`/metricas?metrica=<clave>`; la clave va en la URL, nunca en
  el texto). Textos `dashkit.cifra_del_panel` y `dashkit.ver_en_el_catalogo` en es/en/zh.
- La ficha de una métrica certificada por el producto dice «Certificada: El producto (definición de fábrica), el
  <fecha>» (`analitica.certificada_por_producto`) en lugar de «—, el <fecha>».
- `exec_kpi_summary` y los informes de sistema: sus 8 bloques son de serie sin `capacidad_requerida`, así que la
  narrativa vuelve a tener cifras sin certificar nada a mano.

**GRC**: control en [INVENTARIO_GRC_BPM.md §7.56](INVENTARIO_GRC_BPM.md). BPM: `metric_certification` no cambia para
las métricas de la empresa; las de serie llegan certificadas por el producto ([BPM.md](BPM.md)). UAT-MIT-268 y
UAT-BI-191.
