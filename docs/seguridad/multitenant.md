# Aislamiento entre empresas (multitenant): el modelo completo y la revisión del 29-11-2026

Una instalación de contecflow sirve a varias empresas. Lo que es de una no lo ve ni lo toca otra. En los
portales, además, un cliente o un proveedor no ve lo de otro cliente o proveedor de la misma empresa. Este
documento reúne las capas que lo garantizan, qué hace cada una y dónde vive, y la tabla de lo revisado el
29-11-2026 con su arreglo.

Documentos relacionados: [empresa_obligatoria.md](empresa_obligatoria.md) (NOT NULL y deducción),
[rutas_anonimas.md](rutas_anonimas.md) (cómo fija la empresa cada ruta sin sesión),
[guardas_por_capacidad.md](guardas_por_capacidad.md) (permisos dentro de la empresa) y README §7.

## 1. Las capas

| # | Capa | Qué hace | Dónde |
|---|---|---|---|
| 1 | **Empresa de la sesión** | `get_current_user` (o el portal, o la ruta anónima tras verificar su token) publica en `session.info` la empresa activa. Estados: `empresa`, `libre` (superadmin, `sin_filtro_de_tenant`, contexto de sistema declarado con motivo) o `sin_contexto` (cerrado por defecto: `TENANT_SESION_SIN_CONTEXTO=cerrar`) | `app/core/deps.py`, `app/db/contexto_de_tenant.py` |
| 2 | **Filtro de lectura del ORM** | Cada SELECT (también `session.get`, joins y alias) lleva `organization_id = <empresa>`. Un modelo sin columna de empresa ni exención declarada lanza `TenantIsolationError` | `app/db/session.py` (`TenantSession`, `do_orm_execute`) |
| 3 | **UPDATE/DELETE masivos** | `Query.update/delete`, `update(Modelo)` y `update(tabla)` Core se acotan a la empresa. **Desde el 29-11-2026, nunca alcanzan las filas globales** de los catálogos | `app/db/session.py` (`_acotar_core`) |
| 4 | **Sellado** | Una fila nueva sin empresa toma la de la sesión o la de su padre. **Desde el 29-11-2026 también en los catálogos y ajustes** (`_tenant_filter_include_global`): una empresa ya no crea filas globales | `app/db/session.py` (`_sellar_organizacion`) |
| 5 | **Guarda de escrituras** (29-11-2026) | En una sesión de empresa: fila nueva con la empresa de otra o fila movida de empresa → `TenantIsolationError`; fila global de un catálogo cambiada o borrada → 403 `valor_sistema_no_editable`. Excepción escrita: `users` y `user_organization_memberships` (el admin con pertenencia en varias empresas) | `app/db/session.py` (`_vigilar_escrituras_entre_empresas`, `ESCRITURA_ENTRE_EMPRESAS_PERMITIDA`) |
| 6 | **Empresa obligatoria** | `organization_id` NOT NULL en todas las tablas salvo 21 catálogos y ajustes con motivo | `app/db/empresa_obligatoria.py`, migración 208 |
| 7 | **RLS en PostgreSQL** | Una política por tabla con empresa (misma regla que el ORM), `app.tenant` por transacción y rol de aplicación sin `BYPASSRLS`. Cubre el SQL a mano y lo que se escape del ORM. La preparan `setup.sh`/`setup.bat` (`scripts/rol_de_aplicacion.py`) y cada `alembic upgrade` | `app/db/rls.py` |
| 8 | **Únicos por empresa** | Todo índice único de una tabla con empresa incluye `organization_id`, salvo la lista de identidades globales con motivo | `tests/test_unicos_por_organizacion.py` |
| 9 | **Cachés** | Toda caché con datos de empresa lleva la empresa en la clave (Redis, `TTLCache`, dicts de módulo) | ver §3 |
| 10 | **Ficheros** | Clave de almacenamiento con la empresa y sin componentes del nombre del usuario; la descarga pasa siempre por una consulta filtrada o un token firmado de un solo fichero | `app/services/s3_service.py` (`clave_de_documento`) |
| 11 | **Tiempo real** | Tickets de WebSocket de un solo uso con la empresa activa; canales por UUID tras comprobar acceso; `bi:kpi:<empresa>`. **Desde el 29-11-2026 toda conexión abierta revalida cada 30 s** que la persona sigue activa y en la empresa (activa) del canal; si no, se cierra con 4403 (§6.3) | `app/api/v1/endpoints/ws.py`, `collaboration/ws.py`, `app/services/conexiones_vivas.py` |
| 12 | **Fondo** | Celery/APScheduler recorren con `en_cada_organizacion`/`con_empresa`; las tareas por fila usan `como_organizacion` | `app/services/trabajos_de_fondo.py`, `app/worker.py` |
| 13 | **Portales** | El cliente se publica con `es_cliente=True` y cada consulta acota además por sus proyectos y su cliente; el proveedor sale del usuario autenticado; el auditor externo, de un token de 256 bits (solo su huella en base) | `client_portal_service/`, `proveedores/portal.py`, `certificaciones/externos.py` |
| 14 | **Navegador** | Al salir o cambiar de empresa se vacía la caché de react-query y lo local de la persona; el service worker no guarda respuestas de la API | `frontend/src/context/AuthContext.tsx`, `frontend/src/utils/limpiezaDeSesion.ts`, `frontend/public/sw.js` |
| 15 | **Identificadores externos** (29-11-2026) | Dirección de soporte, workspace, tenant, números y dominio propio: únicos entre empresas al guardarlos, con prueba de propiedad; declarados por varias, van a la única verificada o a ninguna (§6.1) | `app/services/identificadores_reclamables.py` |
| 16 | **Identidad en los bots** (29-11-2026) | Teams: solo por el vínculo `(tenant, aadObjectId)` que crea la persona con un código; nunca por nombre visible (§6.2). Slack: por su ID de usuario dentro del workspace vinculado | `app/services/vinculos_de_bot.py` |

**Superadmin de plataforma** (decidido el 29-11-2026, hecho el 30-11-2026; §7). Sin filtro (estado `libre`) solo
en las **rutas de plataforma** (`RUTAS_DE_PLATAFORMA`, §7.2). Para ver o tocar datos de una empresa **elige
empresa** (motivo obligatorio y caducidad; auditado en la empresa y en la plataforma) y su sesión queda en estado
`empresa` (filtro, sellado, guarda de escrituras y RLS) con su propia identidad; sin empresa elegida, 409
`empresa_requerida`. Sus lecturas van a un **registro agregado** en la auditoría de la empresa leída
(`SUPERADMIN_READ`, §7.3). «Entrar como» un usuario sigue aparte (motivo obligatorio, auditado en la empresa
visitada, README §7.5). Lo que modifica sigue en `SUPERADMIN_ACTION` (`app/services/accion_superadmin.py`), ahora
con la empresa elegida.

## 2. Lo que no puede volver (guardianes)

| Guardián | Qué impide |
|---|---|
| `tests/test_multitenant_estructura_2026_11_29.py::test_el_sql_a_mano_solo_donde_hay_motivo_escrito` | SQL a mano (`sqlalchemy.text`, `exec_driver_sql`, `raw_connection` y `x.execute("…")`/`x.execute(f"…")` del controlador, DuckDB o sqlite3; por AST, ampliado el 21-12-2026, PENDIENTE 94) en un fichero que no está en `SQL_A_MANO_PERMITIDO` con su motivo |
| `…::test_sin_filtro_de_tenant_no_crece_sin_motivo` | Un bloque más de `sin_filtro_de_tenant` (cuota por fichero, con motivo) |
| `…::test_el_nombre_del_usuario_no_llega_en_bruto_a_la_clave_de_almacenamiento` | `file.filename` directo a `upload_file` |
| `…::test_la_clave_de_documento_sale_de_un_solo_sitio_y_limpia` | Claves de 32 bits en carpetas comunes; sobrescribir un fichero |
| `…::test_la_guarda_de_escrituras_va_en_la_clase_de_sesion` | Quitar la guarda o ampliar sus excepciones sin escribirlo aquí |
| `…::test_el_service_worker_no_guarda_respuestas_de_la_api`, `…::test_salir_limpia_la_cache_en_la_app_y_en_el_portal` | Volver a guardar la API en el SW o salir sin limpiar |
| `tests/test_tenant_filter_coverage.py`, `test_tenant_filter_fail_closed.py` | Modelos sin forma declarada de filtrarse |
| `tests/test_rls_politicas.py`, `test_rls_postgres.py` | Tablas sin política; rol con `BYPASSRLS` |
| `tests/test_empresa_obligatoria.py`, `test_unicos_por_organizacion.py` | Columnas de empresa nulables o únicos globales sin motivo |
| `tests/test_multitenant_abiertos_2026_11_29.py::test_todos_los_websockets_revalidan` | Un WebSocket de sesión larga sin el vigilante de pertenencia (§6.3) |
| `tests/test_acceso_de_superadmin_2026_11_30.py::test_la_lista_de_rutas_de_plataforma_es_cerrada` | Una ruta más en la que el superadmin trabaja sin filtro (`RUTAS_DE_PLATAFORMA`, §7.2) sin escribirla aquí |
| `tests/test_multitenant_abiertos_2026_11_29.py` (resto) | Identificador de otra empresa guardado sin 409, enrutado a una empresa sin verificar entre varias, bot de Teams por nombre, enlace público sin fila o sin revocar, revocación de BI que no corta (§6) |
| `tests/test_multitenant_caminos_2026_12_09.py` (PENDIENTE 58) | Cualquier camino de `execute` (lectura Core en alias, JOIN, subconsulta, EXISTS o UNION; INSERT/UPDATE masivo con otra empresa; recarga de un objeto fabricado; sesión de otra fábrica; sesión sin contexto) que alcance la fila de otra empresa (§8) |

## 3. Tabla de lo revisado (29-11-2026)

Medido en el código. «Arreglado» lleva comentario fechado 29-11-2026 en el sitio y test en
`tests/test_multitenant_revision_2026_11_29.py` salvo que se indique otro.

### 3.1 Hallazgos y arreglos

| Fichero (antes del arreglo) | Riesgo | Arreglo |
|---|---|---|
| `app/services/currency_rates_service.py` (`_fila_vigente`, antes `get_rate`/`get_rate_inverse` — PENDIENTE 129; `TablaDeTipos`) — PENDIENTE 20, 06-12-2026 | **Medio** (dinero). La consulta de tipos confiaba en el filtro de la sesión: en una sesión sin empresa (tarea de fondo que recorre todo) veía los tipos propios de todas las empresas y, a igual fecha, podía coger el de otra | Toda consulta de tipos se acota en el SQL a la empresa (la indicada con `tipos_de_la_empresa`/`organization_id=` o la de la sesión) y a los globales; sin empresa, solo globales. La rentabilidad usa la empresa del proyecto. La tabla precargada es de una sola empresa |
| `app/db/session.py` `_sellar_organizacion` | **Alto.** Los modelos `_tenant_filter_include_global` (ajustes, catálogos, tipos de cambio, proveedores de IA, matriz GRC) no se sellaban: lo que una empresa creaba sin poner la empresa quedaba **global** y lo leían todas (plantillas del Report Builder, estado del despliegue de cambios, planes de impacto, estadísticas de autorresolución, marca de aviso de rotación) | Se sellan en las sesiones de empresa; una fila global solo la crea el superadmin o quien declara `fila_global` |
| `app/db/session.py` `_acotar_core` y criterio ORM masivo | **Alto.** Un UPDATE/DELETE masivo de una empresa sobre un catálogo llevaba `org = X OR org IS NULL`: cambiaba o borraba el valor común de todas | Estricto en escrituras masivas |
| `app/db/session.py` (sin guarda de escritura) | **Alto.** Una fila nueva con `organization_id` de otra empresa (llegado en el cuerpo de la petición) o una fila movida de empresa se guardaban en SQLite; en Postgres las cortaba RLS sin mensaje. El cambio de una fila global por una empresa no lo cortaba nadie (RLS la enseña a todas) | Guarda `_vigilar_escrituras_entre_empresas` en `TenantSession` |
| 6 servicios que guardan estado en `app_settings` buscando solo por clave (`bi_data_versioning_service`, `bi_embed_service`, `report_builder_service`, `ai_auto_resolution_service`, `change_impact_service/planes`, `change_management_service`) | **Medio.** Podían leer y sobrescribir la fila global y creaban filas globales con datos de una empresa | `settings_service.por_empresa.fila_de_ajuste_propia/para_leer/guardar_ajuste_propio` |
| `app/services/key_management.py::get_integration_rotation_status` (llamada desde colaboración) | Bajo. Una empresa escribía la marca global del aviso | Sesión de sistema propia para la marca |
| `app/api/v1/routers/auth_core.py::switch_organization` | Bajo (fallo). La auditoría del cambio, de la empresa de destino, se escribía desde la de origen: RLS la rechazaba | `con_empresa(destino)` + flush |
| `app/services/s3_service.py:43-49,178-180` | **Alto.** Path traversal de **escritura**: con el nombre `a./../../../../x` la validación no veía extensión y la clave terminaba en `/../../../../x` (fuera de `uploads/` o en carpetas de otra empresa) | `clave_de_documento`: extensión `[a-z0-9]{1,10}`, segmentos validados, `resolve()` dentro de la raíz; `safe_filename` en `documents.py` y `gastos_avanzados.py` |
| `app/api/v1/endpoints/documents.py:425`, `app/services/alm_actas.py:175` | **Medio.** Carpetas comunes a todas las empresas (`documents/pending/`, `documents/alm/`) con 32 bits de azar: dos subidas podían chocar y la segunda pisaba el fichero de otra empresa | UUID completo, empresa en la ruta, `open(..., "xb")` (nunca sobrescribe) |
| `app/api/v1/endpoints/ws.py:659` `/ws/notifications/stats` | Bajo-medio. Cualquier usuario veía los ids de usuarios y clientes conectados de todas las empresas | Solo superadmin (403 `solo_superadmin`) |
| `app/api/v1/endpoints/ws.py:668` `/ws/token` | Bajo. Sin claim `org`: el WebSocket caía en la empresa de ficha, no en la activa | Claim `org` |
| `app/services/integrations.py:683-768` (bot de Teams y Slack) | **Alto.** Sin vínculo `TEAMS_TENANT_ID`/`SLACK_TEAM_ID` el usuario se buscaba por **nombre visible** en todas las empresas; un tenant de M365 ajeno con un usuario llamado como alguien de B actuaba como B | Sin vínculo, solo con una única empresa activa; con varias, nadie |
| `app/services/service_desk/inbound_mail.py:272-285` | **Alto.** La dirección de soporte se resolvía con la primera fila que casara: A podía declarar la de B y recibir sus correos como tickets | Dirección declarada por más de una empresa = ninguna |
| `app/services/integration_credentials_service.py` (`sd_mailbox`) | Medio. El buzón heredaba campo a campo el global: una empresa con solo `protocol=imap` leía el buzón de la plataforma | `sd_mailbox` en `_SIN_RESPALDO_GLOBAL` |
| `app/services/service_desk/monitoring_ingest.py:65` | Bajo (defensa). Una fila vacía resolvía al valor del entorno | Solo el valor de la propia fila (el entorno, solo en la global) |
| `app/api/v1/endpoints/esign.py:446` (DocuSign) | Bajo. El webhook seguía en contexto de sistema al actualizar el sobre | `publicar_empresa(env.organization_id)` |
| `app/worker.py::sync_connector_data` | Bajo. Sin empresa corría sin contexto | Sin empresa no corre |
| `app/services/bi_embed_service.py:351` | Bajo. Ponía la empresa a mano y no cortaba una empresa desactivada | `publicar_empresa`; sin empresa, 401 |
| `app/services/bi_bookmarks_service.py`, `app/services/collaboration/files.py` (enlaces con token) | Bajo. No publicaban la empresa ni cortaban si estaba desactivada | `publicar_empresa` |
| `app/services/portal_conversation_service/hilos_antiguos.py` | **Medio** (misma empresa). Las notas internas del equipo (raíz o respuesta) de los hilos antiguos llegaban al cliente | `_para_el_cliente` filtra `is_internal` |
| `app/services/portal_conversation_service/conversaciones.py:84` | Bajo (misma empresa). Sin proyectos accesibles, la lista enseñaba conversaciones de proyectos que el detalle le niega | Solo las que no cuelgan de un proyecto |
| `client_portal_service/peticiones.py::client_decide_fr`, `uat.py::submit_uat_result` | Bajo (misma empresa). Aprobar un presupuesto o firmar una UAT sin `can_approve_deliverables` | 403 `sin_permiso` |
| `frontend/public/sw.js` | **Medio.** Respuestas de BI guardadas con la URL como única clave y servidas sin red a la siguiente persona del navegador (otra empresa) | El SW ya no guarda la API (v26 borra la caché antigua); la copia offline de BI sigue en IndexedDB separada por empresa y usuario |
| `frontend/src/pages/portal-client/portalClientContext.tsx:323` | **Alto** (puesto compartido). Salir del portal no vaciaba react-query (claves sin el cliente): el siguiente cliente veía facturas y tickets del anterior | Vacía la caché y las claves del portal al salir y al entrar |
| `frontend/src/context/AuthContext.tsx` | Bajo. Copias del cuaderno e ids de la última conversación sobrevivían a la sesión | Se borran al salir |

### 3.2 Revisado y correcto

- **Caché de rol, matriz GRC y ABAC** (PENDIENTE 14, 06-12-2026; `app/core/cache_de_politicas.py`): clave con la
  empresa en los tres espacios (rol: empresa, rol personalizado y rol base; GRC: empresa, rol, módulo y acción; ABAC:
  empresa). Guarda valores simples, nunca filas del ORM. Se vacía al escribir esas tablas y en los demás workers por
  Redis.
- **SQL a mano**: 22 ficheros, todos con motivo (DDL, cerrojos, `order_by(text(...))` sobre consultas filtradas,
  pgvector solo entre ids ya filtrados, resumen con `WHERE organization_id`). Lista en el guardián.
- **`sin_filtro_de_tenant`**: 101 bloques en 67 ficheros revisados uno a uno; todos acotan en la misma consulta
  por `organization_id`, recorren empresas con `con_empresa`, resuelven la empresa de una entrada o son
  supresión RGPD/baja de empresa. Cuotas en el guardián.
- **Ask-the-Data (NL→SQL)**: solo SELECT, tablas de lista blanca por el árbol del parser de DuckDB, sin nombres
  calificados ni funciones de tabla; el OLAP se adjunta en solo lectura con alias aleatorio y cada tabla se expone
  como vista temporal filtrada por empresa; sin acceso a ficheros y configuración bloqueada. Sin empresa, solo el
  superadmin (vista de plataforma, registrada en el acceso de BI).
- **OLAP y BI**: un único DuckDB con filtro por empresa en cada consulta; exportaciones CSV/Excel/PDF generadas en
  memoria desde el ORM filtrado.
- **Búsqueda**: colaboración con FTS sobre consulta filtrada; KB con pgvector solo entre ids visibles; clasificador
  semántico con un índice TF-IDF por empresa.
- **Cachés**: analítica, cuadro de mando, narrativa BI, ajustes en vivo, credenciales, políticas de cuenta y de
  acceso, Slack, bandeja de canales en vivo: todas con la empresa en la clave. Tickets de WebSocket de un solo uso
  con `usuario|empresa`; limitador por usuario o IP; presencia tras `puede_ver`.
- **Ficheros**: colaboración (`{org}/{conv}/…`, contra `..`), adjuntos del chat del portal y del chat en vivo
  (`…/{org}/…`), reuniones (`reuniones/{org}/…`), cuaderno, demanda, adjuntos de canal; descargas siempre tras la
  consulta filtrada o con token de un solo fichero. No hay `StaticFiles` que sirva `uploads/`.
- **Tiempo real**: notificaciones, portal, documento y cuaderno publican la empresa antes de consultar; el bus de
  colaboración solo suscribe conversaciones autorizadas; `broadcast()` global sin uso.
- **Fondo**: tareas clasificadas en global, sujeto, fila u organización; `en_cada_organizacion` solo empresas
  activas; APScheduler replica el beat.
- **Webhooks**: Stripe, Jira, GitHub/GitLab, WhatsApp, SMS/voz, monitorización, CAB, colaboración, Slack y Adobe
  Sign resuelven la empresa por firma, token o slug y la publican antes de leer o escribir.
- **Portales**: login y recuperación del portal por empresa (correo único por empresa); facturas, documentos,
  encuestas, UAT, mensajes, peticiones y demanda acotados por proyecto y cliente; portal del proveedor por el
  usuario autenticado; auditor externo con token de 256 bits, revocable, con plazo y NDA.
- **Únicos y numeraciones**: guardián de únicos; `NumberingSequence` por empresa.
- **RLS**: política en toda tabla con empresa, rol sin `BYPASSRLS`, preparado por `setup` y `alembic upgrade`.
- **Frontend**: logout y caducidad vacían react-query y lo local; cambio de empresa y «Entrar como» recargan la
  página; cola offline e IndexedDB de BI separadas por empresa y usuario.

## 4. Cómo escribir código que respete el aislamiento

1. Consulta con el ORM y la sesión de la petición. No pongas `organization_id` a mano en las lecturas: ya va.
2. Para leer entre empresas, `sin_filtro_de_tenant(db)` con el filtro explícito en la misma consulta, y añade el
   fichero (o sube la cuota) en `SIN_FILTRO_PERMITIDO` con el motivo.
3. Para escribir en otra empresa (un trabajo que recorre empresas), `with con_empresa(db, org): …; db.flush()`.
4. Un catálogo con valores globales: la empresa crea los suyos (se sellan solos) y nunca cambia los globales.
5. Estado en `app_settings`: `guardar_ajuste_propio` / `fila_de_ajuste_para_leer`.
6. Ficheros: `file_storage.upload_file(..., organization_id=...)` con `safe_filename(nombre)`.
7. Una caché: la empresa en la clave.
8. Una ruta sin sesión: `sesion_de_sistema("motivo")` y, en cuanto sepas la empresa, `publicar_empresa(db, org)`.
9. Un valor externo que decide a qué empresa va algo (dirección, número, workspace, dominio…): añádelo a
   `identificadores_reclamables.ESPACIOS`, llama a `comprobar_*` al guardarlo y enruta con `organizacion_unica`.
10. Un WebSocket: corre su bucle con `conexiones_vivas.correr_vigilado` (o un `vigilar` al lado).
11. Un enlace o token que se pueda filtrar: con fila (`jti`), listable, revocable uno a uno y auditado.

## 5. Lo que queda abierto (con motivo)

Revisado de nuevo el 29-11-2026 tras los cierres de §6. Lo técnico que quedaba (identificadores reclamables, bot
de Teams por nombre, conexiones sin revalidar, `portal_share` sin revocación, revocaciones de BI recortadas a 200,
filas globales antiguas) está cerrado en §6. Queda:

### 5.1 Decisiones de producto — DECIDIDAS (29-11-2026) Y HECHAS (30-11-2026)

**Decisión del usuario (29-11-2026): B2 + A3**, las dos recomendadas. Hechas el 30-11-2026 (migración
`220_acceso_de_superadmin`); cómo funcionan, en §7. Se dejan abajo las opciones que se valoraron.

**A. Lecturas del superadmin sin registro.** Hoy queda registrado lo que el superadmin MODIFICA
(`SUPERADMIN_ACTION`), lo que hace con «Entrar como» (en la empresa visitada) y sus vistas de plataforma de BI;
sus lecturas sueltas de datos de una empresa, no.

| Opción | Qué supone | Contra |
|---|---|---|
| A1. Dejarlo así | Sin coste | Una empresa no puede saber si el personal de plataforma ha leído sus datos (ISO 27001 A.8.15, SOC 2 CC6/CC7, cláusulas de encargado del tratamiento lo piden) |
| A2. Registrar cada lectura | Trazabilidad completa | El sondeo de la interfaz (notificaciones, contadores, cada 10-30 s) llena la cadena de auditoría y la hace inútil |
| A3. **Registro agregado** de las rutas de datos de empresa | Una entrada por (superadmin, empresa, grupo de ruta, hora) en la auditoría DE LA EMPRESA leída, con el recuento; fuera las rutas de plataforma y de sondeo (`/ws/*`, notificaciones, salud) | Pierde el detalle fino de cada petición (queda en el log técnico) |

**Recomendación: A3**, junto con B2: la empresa ve en su propia auditoría que la plataforma ha leído sus datos, sin
ruido. Coste: un middleware que, para peticiones de superadmin con empresa en la sesión, acumula en Redis/memoria
`(usuario, empresa, prefijo de ruta)` y vuelca una vez por hora `SUPERADMIN_READ` con el recuento.

**B. Superadmin con «empresa elegida».** Hoy el superadmin no tiene empresa: o lo ve todo (estado `libre`: sin
filtro de ORM, RLS abierta) o «Entra como» una persona (motivo obligatorio).

| Opción | Qué supone | Contra |
|---|---|---|
| B1. Dejarlo así | Sin coste | En modo `libre` una lectura o un cambio por error alcanza a todas las empresas; la guarda de escrituras no aplica |
| B2. **Empresa elegida** como modo por defecto para datos | El superadmin elige empresa (motivo, caducidad, auditado en esa empresa) y su sesión queda en estado `empresa` (filtro, sellado, guarda, RLS), con su identidad propia; `libre` solo en las rutas de plataforma (empresas, métricas, soporte) | Un paso más para el soporte; hay que marcar qué rutas son «de plataforma» |
| B3. Quitar `libre` del todo | Máximo aislamiento | Rompe las vistas de plataforma que necesitan cruzar empresas |

**Recomendación: B2.** Es el modelo de los SaaS multiempresa maduros (consola de plataforma separada + acceso a una
empresa con motivo y caducidad) y hace atribuibles las lecturas de A3. Puede hacerse por fases: primero la elección
de empresa (opt-in), después `libre` restringido a una lista de rutas de plataforma.

**Hecho (30-11-2026):** B2 sin fases: la empresa elegida es el modo por defecto para los datos desde el primer día
y `libre` queda solo en la lista cerrada de rutas de plataforma (§7.2). A3 con franja, grupo y exclusiones
configurables (§7.3).

### 5.2 Técnico, con motivo

- **Ventana de revalidación de 30 s** en los WebSockets (§6.3): quien pierde el acceso puede recibir hasta 30 s más.
  Bajarla multiplica las consultas por conexión; 30 s es el valor que ya usaba colaboración. Las salas de documento
  y de cuaderno revalidan la pertenencia a la empresa, no el permiso sobre esa página (se comprueba al entrar).
- **Propiedad con credenciales de plataforma**: un número de Twilio o WhatsApp que una empresa usa con las
  credenciales GLOBALES no se puede verificar «por proveedor» (no hay cuenta propia que lo pruebe). Sigue valiendo
  la unicidad al guardar.
- **Un identificador ocupado antes del 29-11-2026** por quien no es su dueño: el dueño lo verifica y se lo queda
  («verificado gana»), pero la fila de la otra empresa no se borra sola (no se escribe en otra empresa); su pantalla
  avisa de que ya no se le entrega.
- **Enlaces de estado de proyecto emitidos antes de la migración 217** dejan de valer (no tienen fila; plazo máximo
  72 h). No hay pantalla que los cree (solo la API), así que no hay botón que cambiar.
- **Filas antiguas** escritas como globales: desde el 04-12-2026 (PENDIENTE 11) `scripts/migrar.py` aplica el script
  de §6.6 tras cada migración (setup local y servicio `migrate` de Docker); el informe se guarda solo si había filas.
- **`app/services/analitica/`**: revisado fichero a fichero el 21-12-2026 (PENDIENTE 94); ya no está en las listas
  del guardián como paquete. SQL a mano: `catalogo/vistas.py` (DDL de las vistas, que en Postgres filtran por
  `app.tenant`), `sql/sesion.py` y `sql/coste.py` (SQL ya reescrito por `sql/politica.py` con
  `organization_id = '<empresa>'` en cada referencia, más `app.tenant`, solo lectura y rol propio) y `motor/almacen.py`
  (un fichero DuckDB por empresa; la carga lee con `WHERE organization_id = :org`). `sin_filtro_de_tenant`: 5 bloques
  con su cuota (catálogo por empresa, RGPD de la persona y gasto de IA acotado por `organization_id`). Sin fugas.

## 6. Cierres del 29-11-2026 (migración `217_cierres_multitenant`)

Migración `217_cierres_multitenant` (padre `216_retira_conector_ext`): tablas `vinculos_de_bot`,
`codigos_de_verificacion`, `identificadores_verificados`, `enlaces_de_estado_de_proyecto` y `bi_embed_tokens`, todas
con `organization_id` NOT NULL, RLS (la aplica `env.py`) y únicos encabezados por la empresa; copia a
`bi_embed_tokens` los tokens de BI embebido aún vigentes del JSON antiguo. Tests:
`tests/test_multitenant_abiertos_2026_11_29.py` (escritos, se ejecutan en la prueba general).

### 6.1 Identificadores reclamables: unicidad, propiedad y enrutado

`app/services/identificadores_reclamables.py`. Espacios (un espacio agrupa claves que comparten valores):

| Espacio | Se declara en | Prueba de propiedad |
|---|---|---|
| `correo_soporte` | ajuste `SD_INBOUND_ADDRESS` | código de un solo uso por correo a la dirección (`Auto-Submitted` + `X-Contecflow-Verificacion`: el lector de buzones lo ignora, `inbound_mail.es_automatico`; si no, lo leería como ticket quien ocupa la dirección) |
| `slack_workspace` | ajuste `SLACK_TEAM_ID` | código que se escribe al bot (`/contecflow verificar <código>`): la petición la firma Slack y trae el `team_id` real |
| `teams_tenant` | ajuste `TEAMS_TENANT_ID` | código que se escribe al bot de Teams (`verificar <código>`): actividad firmada por Microsoft con el tenant real |
| `twilio_numero` | ajuste `TWILIO_PHONE_NUMBERS` (CSV) y credencial `twilio.from_number` | el número está en la cuenta de Twilio PROPIA de la empresa (`IncomingPhoneNumbers`) |
| `whatsapp_numero` | credencial `whatsapp.phone_number_id` | el token PROPIO de la empresa lee ese `phone_number_id` |
| `dominio_portal` | `OrgBranding.custom_domain` | registro TXT `_contecflow-verificacion.<dominio>` con un testigo HMAC por empresa |

Los canales de entrada de Slack (`SD_SLACK_INTAKE_CHANNELS`) y los usuarios de Teams no son espacios propios: van
dentro del workspace o tenant de la empresa (§6.2), así que su unicidad se sigue de la de éste.

- **Al guardar** (`set_runtime_value`, `update_setting`, `set_credential`, `guardar_marca`): un valor que ya declara
  otra empresa → **409 `identificador_ya_reclamado`** (sin decir cuál), salvo que quien guarda lo haya verificado y la
  otra no. Una fila global no enruta y no se comprueba.
- **Al enrutar** (correo entrante, Slack/Teams, Twilio, WhatsApp, portal por dominio): declarado por una sola
  empresa → suyo; por varias → de la ÚNICA que lo ha verificado; si no, de ninguna (lo de siempre, ahora también el
  portal por dominio, que antes cogía cualquiera con `.first()`).
- **Pantalla**: Configuración › Integraciones › Credenciales, bloque «Identificadores que enrutan datos hacia la
  empresa» (`components/security/IdentificadoresReclamados.tsx`): cada identificador con su estado (verificado o
  no), botón «Verificar» según el método y aviso rojo si otra empresa declara el mismo, con a quién se entrega hoy.
- **API** (`integraciones.administrar`): `GET /identidad-externa/identificadores`,
  `POST /identidad-externa/identificadores/{espacio}/verificar` `{valor}`, `.../confirmar` `{codigo}` (correo),
  `POST /identidad-externa/identificadores/dominio_portal/comprobar` `{valor}`.
- **Códigos**: 8 caracteres de un alfabeto sin ambigüedades, 30 minutos, solo la huella SHA-256 en la base, 5
  intentos (correo), un solo uso; uno nuevo anula los anteriores de la misma persona y propósito.
- **GRC**: auditoría `IDENTIFICADOR_VERIFICACION_INICIADA` / `_FALLIDA` / `IDENTIFICADOR_VERIFICADO` en la empresa;
  rechazos al guardar en el log. Privilegio: `integraciones.administrar` (dirección).

### 6.2 Bot de Teams: solo por vínculo, nunca por nombre

`app/services/vinculos_de_bot.py`. Antes, dentro del tenant vinculado, el bot identificaba por el nombre visible
exacto (lo elige quien escribe y puede repetirse); `find_user_by_teams_name` se ha retirado.

1. La persona pide un código en su perfil (panel de perfil › Seguridad › «Bot de Teams»;
   `POST /identidad-externa/teams/codigo`, `integraciones.usar`).
2. Escribe al bot `vincular <código>`. El código dice persona y empresa; la actividad firmada dice tenant y
   `from.aadObjectId`. Si la empresa declara `TEAMS_TENANT_ID`, el tenant tiene que ser ese.
3. Desde entonces el bot la reconoce por `(tenant, aadObjectId)`. Sin vínculo no identifica a nadie y contesta cómo
   vincularse. Un vínculo de una empresa que declara otro tenant no vale; vinculada en varias empresas sin tenant
   declarado, nadie. Se comprueba en cada mensaje que la persona sigue activa y en esa empresa (activa).

Quitar: la persona (`DELETE /identidad-externa/teams/mios/{id}`) o quien administra integraciones
(`GET/DELETE /identidad-externa/teams/vinculos[/{id}]`). GRC: auditoría `BOT_VINCULO_CODIGO` / `_CREADO` /
`_RECHAZADO` / `_QUITADO`; la supresión RGPD borra vínculos y códigos de la persona (`supresion_service._CREDENCIALES`);
clave ajena en cascada con la persona y la empresa. BPM: proceso `bot_identity_link` (docs/BPM.md §10).

### 6.3 Conexiones abiertas: revalidación de la pertenencia

`app/services/conexiones_vivas.py`. Cada 30 s (`SEGUNDOS_ENTRE_REVALIDACIONES`, el valor de colaboración), con una
sesión corta propia (la de la conexión guarda la ficha leída al abrir): la persona existe, está activa, sigue
perteneciendo a la empresa activa del canal y esa empresa está activa (portal: el cliente activo de su empresa
activa). Si no, cierre con **4403**. Aplicado a `/ws/notifications` (incluye la bandeja de chats en vivo y del
portal del operador), `/ws/portal-notifications` (chats del portal del cliente), `/ws/doc/{id}`,
`/ws/notebook/{id}`, `/bi/collaboration/dashboards/{key}/updates` y `/bi/intelligence/realtime/stream` (que además
ya no se abre sin acceso vigente: antes, sin usuario activo, se suscribía al canal `global`). El chat de
colaboración ya lo hacía. Guardián: `test_todos_los_websockets_revalidan`.

### 6.4 Enlace público de estado de proyecto (`portal_share`)

Cada enlace tiene su fila en `enlaces_de_estado_de_proyecto` (id = `jti` del token firmado, 72 h). La vista pública
exige la fila, sin revocar y sin caducar. API (`clientes.gestionar`): `POST /portal/share-link/{project_id}` (como
antes, ahora devuelve también `id` y `expires_at`), `GET /portal/share-links?project_id=&incluir_inactivos=` y
`DELETE /portal/share-links/{id}`. GRC: auditoría `PORTAL_SHARE_CREATED` / `PORTAL_SHARE_REVOKED`; retención §6.5.

### 6.5 Tokens de BI embebido: sin recorte, con retención

`bi_embed_tokens` sustituye al JSON `bi.embed.tokens.<org>` recortado a 200 (con más de 200 vigentes, revocar uno
expulsado de la lista no hacía nada y el token seguía valiendo). Validar exige la fila de la empresa del token y sin
revocar; un token sin fila se rechaza. `DELETE /bi/embed/token/{jti}` da 404 si el token no es de la empresa (antes
200 sin efecto) y audita `BI_EMBED_TOKEN_REVOKED`; `GET /bi/embed/tokens` los lista. Sin empresa (superadmin) no se
emiten: 409 `empresa_requerida`.

**Limpieza por retención**: tarea diaria `purgar_caducados_de_seguridad` (03:45, por empresa,
`app/services/caducados_de_seguridad.py`): borra tokens de BI, enlaces de estado y códigos de verificación caducados
o usados hace más de 30 días. Lo que dice la auditoría (alta, revocación, verificación) no se purga aquí.

### 6.6 Filas antiguas escritas como globales

`app/services/filas_globales.py` + `scripts/asignar_filas_globales.py` (sin `--aplicar` solo informa; idempotente:
solo mira filas sin empresa). Lo ejecuta solo `scripts/migrar.py` en cada setup con `--aplicar --solo-si-hay`. Solo las claves de los seis servicios corregidos:

| Clave | Empresa deducida de |
|---|---|
| `bi.embed.tokens.<org>`, `bi.embed.config.<org>` | el sufijo |
| `bi.versioning.meta.<dataset>.<org>`, `bi.versioning.data.<dataset>.<v>.<org>` | el sufijo |
| `bi.etl.sync_data.<dataset>.<org>` | el sufijo |
| `sd.auto_resolution.<algo>::<org>` | el sufijo (`::global` no es una empresa) |
| `report_templates:<user_id>` | la empresa de ficha de ese usuario |
| `sd.change.{rollout,impact,rollback,testing,comms}.<change_id>` | la empresa del cambio |

Resultado por fila: `asignada`; `conflicto` (la empresa ya tiene su fila con esa clave: manda la suya, la global se
deja); `no_deducible` (claves heredadas sin empresa: `sd.auto_resolution.feedback_stats`, `.config`, `.job_runtime`,
`.job_history`; usuario o cambio inexistente); `org_inexistente`. La constancia es el informe JSON
(`docs/seguridad/informes/filas_globales_<fecha>.json` por defecto), con todas las filas. La marca del aviso de
rotación de claves es global por diseño y no se mira. **No se ha ejecutado contra ninguna base real**: hazlo en cada
instalación tras `alembic upgrade head` y una copia (`scripts/copia_antes_de_migrar.py`):

    venv/bin/python scripts/asignar_filas_globales.py            # informe, sin escribir
    venv/bin/python scripts/asignar_filas_globales.py --aplicar  # asigna

## 7. Superadmin con empresa elegida y registro agregado de lecturas (30-11-2026, migración 220)

Decisiones B2 y A3 de §5.1. Migración `220_acceso_de_superadmin` (padre `219_catalogo_unico_bi`): tablas
`accesos_de_superadmin` y `lecturas_de_superadmin`, con `organization_id` NOT NULL, RLS (la aplica `env.py`) y el
único encabezado por la empresa. Código: `app/services/acceso_de_superadmin.py`,
`app/services/lecturas_de_superadmin.py`, `app/core/deps.py` (`_resolver_usuario`), API
`app/api/v1/endpoints/acceso_de_superadmin.py`. Tests: `tests/test_acceso_de_superadmin_2026_11_30.py`.

### 7.1 Cómo funciona

1. En cada petición de un superadmin, `aplicar_a_la_peticion` mira la ruta:
   - **ruta de plataforma** (§7.2): estado `libre`, como antes;
   - **cualquier otra**: la empresa elegida de ESTA sesión. Con ella, estado `empresa` (filtro del ORM, sellado,
     guarda de escrituras entre empresas y RLS), `organization_id` en memoria y lectura anotada (§7.3). Sin ella,
     **409 `empresa_requerida`** («Elige una empresa para ver o cambiar sus datos»). Nunca se elige por él.
2. **Elegir** (`POST /plataforma/acceso-empresa` `{organization_id, motivo, minutos?}`): motivo obligatorio (3-500
   caracteres; 422 `motivo_obligatorio`), empresa activa, duración entre 5 min y `SUPERADMIN_ACCESS_MAX_MINUTES`
   (480; por defecto `SUPERADMIN_ACCESS_DEFAULT_MINUTES`, 60). Va atada a la sesión (claim `sid`, la clave de
   `user_sessions`), no al token: sobrevive a la rotación del refresco. Elegir otra cierra la anterior (`cambio`).
3. **Salir** (`DELETE /plataforma/acceso-empresa`, o cerrar sesión): cierre `salida`. **Caducar**: la primera
   petición tras `expires_at` la cierra (`caducado`) y responde 409; la tarea periódica cierra las demás.
4. **Identidad propia**: no suplanta a nadie. Lo que crea queda a su nombre en la empresa elegida; sus cambios,
   además, en `SUPERADMIN_ACTION` (cadena de la plataforma, con `empresa` en los metadatos).
5. **Clave de API de un superadmin**: no hay sesión en la que elegir. Trabaja en la empresa en la que se creó la
   clave (con registro de lecturas) y, sin ella, solo en las rutas de plataforma; `POST /plataforma/acceso-empresa`
   con una clave → 409 `acceso_superadmin_sin_sesion`.
6. **Sesiones que abre la petición** (SSE, segundo plano en el proceso): `publicar_contexto_de_tenant` respeta la
   empresa elegida (`_empresa_elegida`): no vuelven a `libre`.
7. **Ajustes de plataforma** en Configuración (`PUT /settings/runtime/{grupo}/{clave}` de una clave de
   `AJUSTES_DE_PLATAFORMA`): la escritura global va dentro de `modo_plataforma` (solo superadmin, solo ese bloque).
8. «**Entrar como**» un usuario sigue aparte, con sus garantías (README §7.5); no cambia.
9. **Interfaz**: en la cabecera, el selector del superadmin (`SelectorDeEmpresaDePlataforma`, dentro de
   `SelectorDeEmpresa`) con empresa, motivo y duración; arriba, fija, la franja «Estás viendo la empresa X hasta las
   HH:MM» (la misma que «Entrar como») con «Cambiar» y «Salir». Un 409 `empresa_requerida` en cualquier pantalla abre
   la elección (evento `contecflow:empresa-requerida` del cliente), salvo los sondeos (`deFondo`). Cambiar o salir vacía lo de la empresa anterior
   (`limpiarAlCambiarDeEmpresa`: react-query, caché de la API del service worker, copia offline de BI y claves
   locales) y recarga en el inicio.

### 7.2 Rutas de plataforma (sin filtro)

Lista cerrada en el código (`RUTAS_DE_PLATAFORMA`), no en un ajuste: ampliarla abre datos de todas las empresas.
La vigila `test_la_lista_de_rutas_de_plataforma_es_cerrada`.

| Prefijo (bajo `/api/v1`) | Por qué es de plataforma |
|---|---|
| `/auth` | La identidad de la propia persona (perfil, MFA, passkeys, sesiones, renovar, salir, cambiar de empresa): no son datos de una empresa y hacen falta antes de elegirla |
| `/plataforma` | La propia elección de empresa (elegir, cambiar, salir) y la lista de empresas entre las que elegir |
| `/organizations` | Consola de empresas: alta, límites, suspensión, baja, exportación, token SCIM y «Entrar como». Operan sobre `Organization` (sin columna de empresa) y cruzan empresas por definición; la baja, la exportación y «Entrar como» se auditan en la empresa afectada |
| `/ws/notifications/stats` | Métrica de plataforma: conexiones vivas de todas las empresas (solo superadmin) |

Fuera de la API autenticada y sin cambios: `/health`, `/ready`, `/metrics` (token propio), `/status` y la
documentación. El producto no tiene licencias «de plataforma» con API propia (las licencias de ALM son datos de
cada empresa). Todo lo demás (BI y Ask-the-Data incluidos) es de empresa: el superadmin elige empresa.

### 7.3 Registro agregado de lecturas (`SUPERADMIN_READ`)

- Cada GET/HEAD del superadmin con empresa elegida suma 1 en `lecturas_de_superadmin` (empresa, superadmin, grupo
  de ruta, inicio de franja) en una sesión aparte que se confirma en el acto. Es un contador, no un registro.
- **Grupo**: los primeros `SUPERADMIN_READS_GROUP_DEPTH` (1) segmentos de la ruta sin ids (`projects`,
  `sd/tickets`). **Franja**: `SUPERADMIN_READS_WINDOW_MINUTES` (60; divisor de 1440: la franja empieza a hora
  redonda UTC).
- No cuentan: escrituras (ya van a `SUPERADMIN_ACTION`), rutas de plataforma y las de
  `SUPERADMIN_READS_EXCLUDED_PREFIXES` (sondeo: `/ws`, `/notifications`, `/client-errors`,
  `/settings/app-translations`, `/settings/general`, `/settings/org-defaults`, `/imputations/timer`).
- Al cerrar la franja, **una** entrada `SUPERADMIN_READ` en la auditoría DE LA EMPRESA (recurso `lecturas`,
  nombre = grupo; metadatos: recuento, franja, primera y última lectura, acceso) y se borra el contador. La vuelca la
  tarea `volcar_lecturas_de_superadmin` (cada 15 min, por empresa) y, de paso, la primera lectura de la franja
  siguiente. El contador se borra antes de escribir y solo escribe quien lo borró: dos volcados no duplican.
- Los ajustes son de plataforma (Configuración › Sistema › Config. dinámica › `tenants`): solo el superadmin los
  cambia y cada cambio queda en el rastro de ajustes y en `SUPERADMIN_ACTION`. Se pueden excluir rutas; no se puede
  apagar el registro.

### 7.4 GRC

- **Auditoría**: `SUPERADMIN_EMPRESA_ELEGIDA`, `SUPERADMIN_EMPRESA_SALIDA` (salida o cambio) y
  `SUPERADMIN_EMPRESA_CADUCADA`, cada una DOS veces: en la cadena de la empresa elegida (la ve su administración) y
  en la de la plataforma (`organization_id` NULL), con motivo, minutos, caducidad y cierre. `SUPERADMIN_READ` en la
  de la empresa. `SUPERADMIN_ACTION` gana `empresa` y se escribe de verdad en la cadena global (`fila_global`:
  antes el sellado podía deducir por `user_id` la empresa de la ficha del superadmin).
- **Retención**: el contador vive como mucho una franja más 15 min. Las entradas de auditoría siguen la retención y
  el bloqueo legal de `audit_logs` de cada empresa. Las filas de accesos cerrados se borran a los
  `SUPERADMIN_ACCESS_RETENTION_DAYS` (365; el rastro queda en la auditoría).
- **RGPD**: se guarda el nombre del superadmin (instantánea, como en `audit_logs`) y su IP al elegir; nada de la
  empresa. La supresión de la persona seudonimiza `user_id`/`user_name` como en el resto de tablas.
- **Privilegios**: el superadmin con empresa elegida sigue teniendo todas las capacidades dentro de esa empresa; lo
  que cambia es el alcance (una empresa, con motivo y plazo) y la constancia. Las políticas de cuenta de la empresa
  (IP, horario, MFA obligatorio) no se le aplican: es la vía de recuperación (docs/seguridad/politicas_de_cuenta.md).
- **Informe de cumplimiento**: control `platform_privileged_access` (ISO 27001 A.8.2 y A.8.15, SOC 2 CC6.1 y
  CC6.3): accesos y superadmins de los últimos 30 días, abiertos ahora, caducados sin cerrar, sin motivo, entradas
  `SUPERADMIN_READ` y «entrar como». `attention` si hay caducados sin cerrar o sin motivo.
- **BPM**: proceso `superadmin_company_access` (docs/BPM.md §10).

### 7.5 Restos cerrados (30-11-2026) y lo que queda (con motivo)

**WebSockets del superadmin (cerrado).** Antes, el ticket (`/ws/ticket`) y el token (`/ws/token`) ya exigían empresa
elegida, pero la conexión abierta publicaba al superadmin en estado `libre` (sin filtro) y no revalidaba la elección.
Ahora, como en HTTP (`acceso_de_superadmin.aplicar_a_la_conexion`, llamado desde `ws.usuario_en_su_organizacion_activa`,
que usan los seis WebSockets de usuario: notificaciones, documento, cuaderno, chat de colaboración y los dos de BI):

- el ticket y el token llevan la empresa elegida (`org`; antes el token del superadmin no la llevaba);
- al abrir: si el superadmin tiene una elección **abierta y sin caducar de esa empresa** (y la empresa está activa),
  la conexión queda en estado `empresa` en ella (`_empresa_elegida`; `publicar_contexto_de_tenant`); si no,
  **ninguna empresa** (`_sin_empresa_elegida`): estado `empresa` sin empresa, que no devuelve filas. Nunca `libre`;
- cada 30 s (`conexiones_vivas.comprobar_usuario`): sigue dentro mientras la elección siga abierta y sin caducar
  (`acceso_vigente_en`, por superadmin y empresa; el ticket no lleva la sesión) y la empresa activa. Al salir,
  cambiar o caducar, la conexión se cierra con 4403 en ≤ 30 s. Sin empresa no se mantiene;
- el chat de colaboración ya cerraba sin empresa (4403); el flujo de KPIs de BI ya no se abre sin ella.

Tests: `tests/test_restos_superadmin_y_nexus_2026_11_30.py` §1a.

**Catálogos de fábrica creados desde una ruta de datos (medido y decidido).** Medidas todas las siembras perezosas
que corren al abrir una pantalla (una ruta de datos: con B2, el superadmin siempre llega con empresa elegida):

| Siembra | Dónde | Decisión |
|---|---|---|
| Biblioteca de Certificaciones (`certificaciones.catalogo.asegurar_sembrado`) | `cert_marcos`/`cert_controles`/`cert_correspondencias`, por empresa con `sembrado`/`editado` | **En la empresa, a propósito**: cada empresa edita y desactiva lo suyo (3d) |
| Auditorías: tipos, niveles LPA, plantillas, reglas de escalado (`auditorias.catalogo.sembrar`, `escalado.sembrar_reglas`, `formularios.biblioteca.sembrar`) | por empresa (`org` explícita) | **En la empresa** |
| Procesos BPM (`bpmn_process_service.seed_catalogue`) | `organization_id` = la de quien siembra | **En la empresa** (cada una edita y publica los suyos) |
| Reglas SoD y matriz de permisos de GRC por empresa (`grc_sod.sembrar_reglas_por_defecto`, `reset_permission_matrix`) | por empresa; los valores por defecto de la matriz son globales y se siembran sin filtro al arrancar | **En la empresa** (la matriz global no cambia) |
| Roles de sistema, tipos de tarea, numeración, umbrales de alerta (`advanced_config_service.semillas`) | tablas con empresa obligatoria | **En la empresa** |
| Reglas de alertas de BI, bots de colaboración, preguntas de evaluación, tipos documentales, plantilla piloto de demanda | por empresa | **En la empresa** |
| **Valores de fábrica de los catálogos comunes**: tipos y estados de proyecto, estados de tarea, sectores, categorías de gasto, tipos de servicio y unidades de proveedor (`settings_service.catalogos`, `catalogos_de_clave`), conectores del marketplace (`marketplace_service._seed_connectors`) | `_tenant_filter_include_global`: antes, globales en `libre` y **sellados en la empresa** en estado `empresa` (cada empresa acababa con su copia) | **De plataforma**: `app/services/catalogos_de_fabrica.sembrar_globales_si_faltan` los escribe siempre como filas globales (`fila_de_plataforma` solo durante el bloque, solo los valores fijos del código y solo si quien mira no ve ninguno). Editar o desactivar un global sigue siendo del superadmin (`_exigir_propio`) |
| Presets de coste por país (`cost_service.seed_country_presets`, `POST /user-costs/countries/seed`) | buscaba globales que una empresa no lee (`CountryEmployerCost` no incluye las globales en el filtro), creaba filas sin empresa que el sellado metía en la empresa y a la segunda chocaba con el único (país, empresa) | **En la empresa** (explícito, `organization_id` de la petición): es la copia de la empresa, editable por ella |
| Proveedor de IA (`ai_provider_service.gestion`) | alta a mano, no siembra | Con empresa elegida, el proveedor es **de esa empresa** (el superadmin la está configurando); el global del despliegue sale del `.env` |

Filas ya selladas en una empresa antes de este cambio (copias de fábrica de un catálogo común): siguen siendo de
esa empresa y puede verlas junto a las globales si estas se siembran después; las desactiva su administración.
Tests: `tests/test_restos_superadmin_y_nexus_2026_11_30.py` §1b.

**Tests e2e (cerrado).** `tests_e2e/conftest.py` (`logged_in_context`) y `test_e2e_portal_bi_smoke.py` eligen
empresa tras entrar si quien entra es superadmin (`E2E_ORG`, id o slug, por defecto la primera activa; motivo
`E2E_MOTIVO`); un administrador de empresa no hace nada.

**Queda:**

- **El superadmin configura su propio registro** (franja y exclusiones): cada cambio queda auditado; un segundo
  aprobador sería el siguiente paso si se pide.

## 8. Revisión de `TenantSession.execute` y `_es_recarga` (PENDIENTE 58, 09-12-2026)

Se leyó `app/db/session.py` (`TenantSession.query`, `execute`, `_es_recarga`, el escuchador `do_orm_execute`, el
sellado y la guarda de escrituras), `contexto_de_tenant.py`, `rls.py`, `app/worker.py` y `app/core/segundo_plano.py`,
y se escribió **un test por camino** (`tests/test_multitenant_caminos_2026_12_09.py`, 40 casos): la sesión trabaja en
la empresa «1», hay una fila de «org-b» y ninguna forma de leerla, cambiarla, borrarla o escribir en «org-b» debe
funcionar. Medido en SQLite (sin RLS debajo, que es el peor caso):

| Camino | Antes | Ahora |
|---|---|---|
| `query(Modelo)`, `query(columna)`, `query(func.count()).select_from(Modelo)` | acotado | acotado |
| `execute(select(Modelo))`, `select(tabla)`, `count` sobre la tabla, subconsulta ORM, `get`, `scalars` | acotado | acotado |
| `execute` con la tabla Core de un modelo de empresa en un **alias**, un **JOIN** (también LEFT), una **subconsulta**, una **subconsulta escalar**, un **EXISTS** o una **UNION** | **devolvía filas de otra empresa** (5 caminos) | acotado: cada tabla lleva su condición en el WHERE de su SELECT o en el ON del JOIN (un LEFT JOIN sigue siendo LEFT) |
| UPDATE/DELETE masivos (`Query.update/delete`, `update/delete(Modelo)`, Core) sobre filas ajenas | acotado | acotado |
| **INSERT masivo** (Core u ORM, una fila, varias, `from_select`) con la empresa de otra | **se guardaba** (4 caminos) | `TenantIsolationError`; un INSERT masivo lleva la empresa de la sesión en cada fila (sin ella, también se corta: no deja filas sin empresa ni globales) e `INSERT … SELECT` en una tabla de empresa no se admite desde una sesión de empresa (0 usos en `app/`) |
| **UPDATE masivo que cambia la columna de empresa** a otra (o a NULL) | **movía las filas propias** (3 caminos) | `TenantIsolationError` (lo mismo que la guarda del flush) |
| `refresh`/atributo caducado de un objeto **fabricado** con el id de otra empresa (`make_transient_to_detached` + `add`) | **traía la fila ajena** (`_es_recarga` y RLS lo daban por recarga) | solo se recarga sin filtro lo que trajo la base (`InstanceState.runid`) o insertó la propia sesión (marca en `pending_to_persistent`); lo demás va filtrado. La recarga legítima (también lo leído dentro de `sin_filtro_de_tenant`) sigue |
| `TenantSession` de **otra fábrica** (script, test) | el escuchador iba en `SessionLocal`: **un UPDATE masivo tocaba otra empresa** | el escuchador va en la clase `TenantSession`, como RLS y la guarda de escrituras |
| Sesión **sin contexto** con `TENANT_SESION_SIN_CONTEXTO=cerrar`: SELECT sobre la tabla Core e INSERT masivo | **pasaban** (2 caminos) | `TenantIsolationError`, como el resto |
| SQL de texto (`text(...)`) | sin filtro de ORM; RLS en PostgreSQL | igual (por diseño): la sesión publica su empresa a RLS también para el texto (test) y el SQL a mano solo vale en los ficheros de `SQL_A_MANO_PERMITIDO` |
| Tareas del worker | trabajo de sistema declarado con su nombre (`TareaDeSistema`) | igual; el test comprueba que el contexto se retira al acabar y no se hereda en el hilo |

**Rendimiento.** El recorrido de la sentencia solo clona cuando hay una tabla Core de empresa (las consultas ORM ni se
clonan) y el resultado se memoriza por la clave de caché de la sentencia. Medido con 3000 ejecuciones de un SELECT
ORM con JOIN: 2,15–2,20 ms por consulta antes y 2,10–2,16 ms después (sin coste medible). La primera versión, que
contaba la tabla que el ORM guarda en `_setup_joins`, costaba +0,4 ms (+19 %) y se descartó.

**Queda (con motivo).**

- Las condiciones que añade el recorrido a una subconsulta **dentro del WHERE de un UPDATE/DELETE** masivo no se
  aplican: el destino ya está acotado a la empresa y esa subconsulta solo decide qué filas propias cambian.
- Una relación cuyo hijo es de otra empresa (clave ajena cruzada) solo puede existir si se escribió desde un contexto
  de sistema: la guarda de escrituras impide crearla desde una sesión de empresa.
- PostgreSQL con RLS: la prueba de las políticas sigue en `tests/test_rls_postgres.py` (punto 62, `./setup.sh test-postgres`).

## 9. Revisión de la línea base multitenant (PENDIENTE 57, 09-12-2026)

`scripts/audit_tenant_isolation.py` marca cada `db.query(` de `app/services` sin pista de empresa en el texto. Su
línea base (`scripts/tenant_audit_baseline.txt`) tenía 2 955 entradas, 1 637 sin motivo. Ahora quedan 2 949 (las que ya no
existían en el código salen; 7 nuevas del punto 41 traen su motivo y el grafo confirma que no son alcanzables sin filtro) y **todas llevan su motivo** `revisado 09-12-2026`.

**Método.** En tiempo de ejecución toda consulta pasa por el filtro de empresa de la sesión (§1, capas 2-3) y por RLS
salvo que la sesión esté en estado `libre`. Lo que hay que mirar es, por tanto, qué consultas pueden correr en `libre`.
`scripts/alcance_sin_filtro.py` lo calcula con un grafo de llamadas estático (AST de `app/`, resolución por imports):

- **Raíces libres:** bloques `sin_filtro_de_tenant`/`contexto_de_sistema`/`trabajo_de_sistema`, `declarar_sistema`,
  tareas Celery (`TareaDeSistema`), rutas de plataforma y rutas anónimas con `sesion_de_sistema`, y lo lanzado fuera
  de la petición (`encolar` sin empresa, `add_task`, hilos, `add_job`).
- **Corte:** `with con_empresa/como_organizacion` y, dentro de una función, todo lo que va después de publicar la
  empresa (`publicar_empresa`, `publicar_contexto_de_tenant`, `fijar_contexto`, `info["is_superadmin"] = False`) o de
  llamar a una función que la publica.

Medido (tras los arreglos): 79 entradas alcanzables con la resolución estricta (`--ambiguedad 1`) y 102 con la amplia (`--ambiguedad 10`;
las de más son caminos falsos por nombre, p. ej. `smtplib.send_message` o `re.search`, revisados uno a uno). Esas **92
se leyeron a mano**, con motivo propio (identidad por id o huella de token antes de saber la empresa, tabla global
`Organization`, RGPD por el `user_id` de la persona, operaciones de plataforma declaradas…). Las otras **2 850 se
clasificaron por herramienta, no leídas una a una**: su motivo dice que no hay camino desde un contexto libre y cómo se
acota su modelo (los 588 modelos tienen `organization_id` salvo `Organization` y `FlujoMotorViejo`, exentos; `User`
por miembros; 12 catálogos con filas globales).

**Lo que se arregló (6), con su test en `tests/test_multitenant_linea_base_2026_12_09.py`:**

| Dónde | Qué pasaba | Arreglo |
|---|---|---|
| `informe_de_cumplimiento.generar` | Todo el informe corría en `sin_filtro_de_tenant`: los controles de una docena de módulos que no acotaban a mano (turnos, festivos y sedes del horario efectivo, que usa el control de horas extra) mezclaban filas de otras empresas | `con_empresa(db, org)` |
| `approval_engine/por_correo._leer` | Un superadmin que aprueba por el enlace del correo quedaba en `libre`: la decisión (siguiente paso, avisos) corría sin filtro | `publicar_empresa(db, req.organization_id)` |
| `ai_chat/agente_en_segundo_plano` | El agente de un superadmin en el worker corría en `libre` (lee y escribe con herramientas) | `entrada_service.fijar_empresa_fuera_de_peticion`: la empresa elegida vigente o ninguna, como el WebSocket (§7.5) |
| `vinculos_de_bot` (Teams) | Igual con un superadmin vinculado al bot | El mismo ayudante |
| `canal_slack.procesar_interaccion` | Un superadmin que pulsa un botón de Slack quedaba en `libre` y abría tickets de cualquier empresa | En la empresa del workspace (`is_superadmin=False`) |
| `client_portal_service.client_login` | Ruta anónima: los proyectos de la cuenta se leían sin empresa; uno mal enlazado de otra empresa salía con su nombre | Filtro explícito por la empresa de la cuenta |

**Lectura una a una (09-12-2026, segunda pasada).** Las 2 850 clasificadas por herramienta se leyeron todas, por
módulos: cada motivo empieza por `leída 09-12-2026` y dice la función, su llamador real (ruta, tarea por empresa,
callback, despacho dinámico) y cómo se acota. Se siguieron a mano las llamadas que el grafo no ve (`METRICS_REGISTRY`,
`_HANDLERS` de las herramientas de IA, `approval_engine.fuentes`, `segundo_plano.FUNCIONES_ENCOLABLES`, `reloj.RELOJES`,
verbos de Slack/Teams por `getattr`, `conocimiento.fuentes.adaptadores()`, callbacks de `numbering.siguiente_codigo`,
lambdas del worker). `python scripts/alcance_sin_filtro.py --sin-leer` = 0. Salieron 5 caminos más, cerrados con test
en el mismo fichero:

| Dónde | Qué pasaba | Arreglo |
|---|---|---|
| `predictive_retraining_service.run_periodic_evaluation_and_retraining` (POST de reentreno del superadmin) | Corría entero en `modo_plataforma` (`libre`): la evaluación y el reentreno de cada empresa leían y escribían sin filtro, y los tickets se acotaban por la empresa de **ficha** de sus personas (una persona con pertenencia en varias metía los de otra); sin empresas, `[None]` = sin filtro alguno | Cada empresa en `con_empresa`; filtro explícito `Ticket.organization_id` (también en `recompute_predictive_baselines`); `modo_plataforma` es raíz libre del grafo |
| `alm_integracion` `kits.proponer`, `bajas.al_dar_de_baja`, `programar_baja` | `en_organizacion(user.organization_id)` pasaba la sesión de A a la empresa de ficha B de una persona miembro de A: leía kits y licencias de B, creaba la propuesta o la baja en B y avisaba a B | Se queda en la empresa de la sesión (`_comun.empresa_de_trabajo`); la de ficha solo sin empresa en la sesión. `_fines_de_contrato` sella con la empresa del trabajador |
| `auth_service.sso.get_saml_health` (`/auth/saml/health`, ruta de plataforma) | Un superadmin (sesión `libre`) veía las configuraciones SAML de todas las empresas | Filtro explícito por la empresa elegida o la de la persona |
| `collaboration/_scheduler._tick` (lifespan, `declarar_sistema`) | Solo los avisos y el índice iban en `con_empresa`; la conversación, `_serialize_message` (autor, cita, reacciones) y los avisos se leían en `libre`, acotados solo por las claves del mensaje | `_entregar` corre entero en `con_empresa(msg.organization_id)` |
| `enterprise_service/subcontratas.next_sub_code` (siembra, `sesion_de_siembra`) | Los callbacks `_maximo`/`_existe` leían los códigos `SUB-*` de todas las empresas | Filtro explícito por `org_id` cuando llega |

Anotado sin arreglo (no cruza filas; el cambio del correo propio ya da 400 desde el 17-12-2026): la unicidad de `users.email`/`username` se mira solo entre miembros de la empresa
(`user_service`, `scim_service`, `subcontratas._sincronizar_usuario_enlazado`, `externos/ciclo.py`); desde el 21-12-2026
(PENDIENTE 99) un correo o usuario de otra empresa lo frena el índice único dentro de un punto de guardado
(`user_service.guardar_usuario`) y da **409** `email_ya_registrado`/`usuario_ya_existe` sin decir de quién es (antes
`IntegrityError`, 500); en el trabajador subcontratado el correo simplemente no cambia, como si fuera de esta empresa; `olap/query_engine._pg_*` con `org_id=None` declararía sistema
(ningún llamador lo pasa); `cost_service.get_active_profile` y `horas_extra/config.fila` dependen del filtro de sesión
(siempre con empresa hoy). Código sin llamadores visto (para el punto 55; los de `absence_service` se borraron el 21-12-2026, PENDIENTE 94, y
`advanced_config_service.list_rate_tables/create_rate_table/delete_rate_table` sí tienen uso en `rate_cards`):
`ai_modules.client_portal.client_portal_chat`, `turnos._paises_de_oficinas`, `recertificacion.pendientes_de`,
`catalogos_de_clave.exigir_clave`, `get_margin_evolution`, `get_nps_responses_since`.

**Queda abierto (con motivo).** `publicar_contexto_de_tenant` con un superadmin sin empresa elegida sigue dejando
`libre` (lo fija `tests/test_sesiones_a_mano_con_contexto.py::test_un_superadmin_queda_marcado_como_tal`); los sitios
que podían recibir un superadmin fuera de HTTP quedan arreglados arriba o ya pasaban por `aplicar_a_la_conexion`. El
grafo es una ayuda: no ve llamadas dinámicas (`getattr`, tablas de despacho); por eso las raíces son amplias y las
rutas anónimas se revisan además en [rutas_anonimas.md](rutas_anonimas.md).

**Tercera pasada (PENDIENTE 88, 17-12-2026).** El código escrito desde el 09-12 dejaba 243 hallazgos sin revisar en
`--strict`. Leídos uno a uno con quien los llama: ninguna fuga. Seis se alcanzan en una sesión sin filtro (supresión
del art. 17, inicio de sesión SSO, idioma de una persona, si tiene clave de acceso y las dos precargas de modelos al
arrancar) y los seis van por un id global de la persona o no devuelven datos de empresa. En las subconsultas,
`union_all` y ventanas se comprobó en el SQL generado que el filtro entra en cada rama. Cada línea lleva su motivo en
la línea base («leída 17-12-2026»), y `--pendientes` acepta ya cualquier fecha de revisión.

**Mantenerlo.** Una entrada nueva en `--strict`: pasar `python scripts/alcance_sin_filtro.py --pendientes`; si sale,
leerla y arreglarla o escribir su motivo; si no, anotar su contexto y cómo se acota su modelo.

## 10. Rutas con sesión de sistema, auditoría inmutable y proyectos del cliente (PENDIENTE 106-108, 22-12-2026, migración 383)

### 10.1 Rutas con `sesion_de_sistema` (PENDIENTE 106)

Revisados uno a uno los **88 usos** de `sesion_de_sistema(` en `app/api` (35 ficheros), con su ruta montada. Tabla
completa, cómo resuelve cada una la empresa y por qué es segura: [rutas_con_sesion_de_sistema.md](rutas_con_sesion_de_sistema.md).
Regla: en cuanto la credencial resuelve la empresa, se publica (`publicar_empresa`, `con_empresa`,
`como_organizacion`, `fijar_contexto`) y el resto corre con filtro y RLS; todo id que llega se busca dentro de esa
empresa. Cambios:

- **Publican ya la empresa** al resolver la credencial (antes solo filtraban a mano): webhooks de GitHub/GitLab tras la
  firma, Adobe Sign, callback OAuth de colaboración, `userinfo` del portal de desarrolladores, página de estado
  pública, entrada del portal (clave y SSO) y Slack (antes `db.info` a mano).
- **Credencial y empresa cruzadas**: el token de BI embebido tiene que ser de la empresa pedida (`claims.org ==
  org_id`, si no 401 `bi_token_otro_panel`); el acceso del auditor de Certificaciones exige auditor y acceso de la
  misma empresa (como ya hacía Auditorías); el aviso de Teams sin elementos ya no pasa la comprobación de
  `clientState` (403).
- **Auditor externo de Auditorías**: `auditoria_del_alcance` busca por id, empresa y origen en una consulta (antes
  cargaba hasta 500 auditorías por petición y filtraba en Python).
- **Restablecer la clave del portal**: cada cuenta encontrada por correo se avisa y audita dentro de `con_empresa`.

Vigilante `tests/test_rutas_con_sesion_de_sistema_106.py`: cada uso con su fila (y al revés), cada fila con motivo,
la ruta existe, y acceso cruzado (credencial de A con id de B) en auditor externo, certificaciones, disparador de
webhooks, BI embebido, OAuth de colaboración y Teams.

### 10.2 El rol de la aplicación no borra auditoría (PENDIENTE 107)

Antes `rls.crear_rol` daba `INSERT, UPDATE, DELETE` sobre todas las tablas: el rol de la aplicación podía insertar un
permiso en `audit_log_purge_permits` y borrar el registro de auditoría de cualquier empresa. Ahora:

- `rls.crear_rol` termina con `quitar_borrado_de_auditoria`: **REVOKE DELETE, TRUNCATE** de `audit_logs` e
  **INSERT, UPDATE, DELETE, TRUNCATE** de `audit_log_purge_permits` (`REVOCADO_AL_ROL_DE_APLICACION`). El `UPDATE` de
  `audit_logs` se mantiene (los triggers solo dejan poner `user_id` a NULL y encadenar).
- La purga legítima (`baja_de_empresa_service.purgar`) llama a `purgar_auditoria_de_empresa(org)`, función
  `SECURITY DEFINER` del dueño del esquema (`search_path` fijo, `REVOKE ALL FROM PUBLIC`, `GRANT EXECUTE` solo al rol
  de la aplicación) que se niega si la empresa no tiene la cuarentena vencida (`deletion_purge_after <= now()`, el
  criterio de `purgar_caducadas`) o tiene un bloqueo legal activo. El permiso se abre y se borra dentro de la propia
  función. En SQLite (desarrollo y pruebas) sigue el permiso de siempre.
- Vigilante `tests/test_auditoria_sin_borrado_107.py` (estático y, con `scripts/test_postgres.py`, con los dos roles).

### 10.3 `client_user_projects` con empresa y RLS (PENDIENTE 108)

La tabla de proyectos de cada usuario del portal no tenía `organization_id` ni política, y el alta buscaba cada
proyecto con una consulta sin mirar su empresa (N+1 y, para un superadmin sin filtro, acceso a un proyecto ajeno).

- Columna `organization_id` NOT NULL con clave ajena en cascada, índice y política `aislamiento_por_empresa` (migración
  383; la rellena con la empresa del usuario del portal y **borra los enlaces a proyectos de otra empresa**, que se
  cuentan en el registro de la migración).
- `_proyectos_de_la_empresa` valida todos los ids en una consulta acotada a la empresa del usuario del portal (alta:
  400 `proyecto_no_encontrado`; edición: 404) y `_enlazar_proyectos` escribe los que faltan en un solo INSERT con la
  empresa. Antes un id ajeno o inexistente se ignoraba en silencio.
