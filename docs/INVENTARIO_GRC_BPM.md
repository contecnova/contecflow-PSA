# Inventario GRC y BPM de todos los módulos (30-11-2026)

> **Diario y registro (PENDIENTE 145, 22-12-2026).** Este inventario es el **diario por cambio**: qué se midió y qué se
> tocó en cada punto, con su fecha. El **registro auditable de controles** (control, riesgo, tipo, dueño, frecuencia y
> evidencia, una fila por control y sin duplicados) es [grc/REGISTRO_DE_CONTROLES.md](grc/REGISTRO_DE_CONTROLES.md); cada
> control cita aquí las secciones que lo describen. Al tocar un control, se anota en este diario y se corrige el registro.

Encargo del usuario (literal): «todo siempre ha de estar en GRC y BPM, además de la documentación». Se había visto
que «Del ticket al PR» estaba documentado pero sin proceso BPM (lo añadió otro agente: `ticket_to_pr`). Aquí se mide
**todo**, nuevo y antiguo, se arregla lo que falta y se deja un vigilante para que no vuelva a pasar.

Cómo se ha medido (sin suponer; scripts sobre el código, sin ejecutar el backend):

- **Módulos**: el primer segmento de cada ruta bajo `/api/v1`, resolviendo los `include_router` desde
  `app/api/v1/router.py` (3168 rutas, **146 módulos**; es la misma noción de módulo que la matriz GRC,
  `app/core/grc_catalog.module_for_path`) y los **68 grupos** de capacidades de `app/core/capacidades.py`. Las
  pantallas (`frontend/src/permisos/navegacion.tsx`) cuelgan de esas capacidades, así que no añaden módulos.
- **BPM**: `PROCESS_CATALOGUE` (procesos sembrados) y los «flujos en el BPM» (`app/services/bpm/flujos/adaptadores.py`:
  aprobación, automatización regla y flujo, demanda, estados de proyecto, diseñador SD, política, ciclo de ticket).
- **Auditoría**: llamadas a `audit_log`, `auditar*` o `AuditLog(` en cada fichero de rutas con escrituras y en los
  servicios que importa.
- **Privilegios**: cada ruta de escritura (1746) con su guarda en el decorador, la firma o el cuerpo.
- **RGPD**: columnas que identifican a una persona en los modelos (359 de 612 tablas) frente a la copia y la
  supresión (`cab_service/gdpr.py`, `supresion_service.py`, los `rgpd.py` de cada módulo).
- **Retención**: funciones que borran por antigüedad frente a `app/db/bloqueo_legal.TIPOS`.
- **SoD**: aprobaciones del código y si comparan a quien aprueba con quien pidió (`exigir_que_no_sea_suyo`).

## 1. Resumen

| Tipo | Medido | Huecos encontrados | Arreglo |
|---|---|---|---|
| BPM | 146 módulos de la API y 68 grupos de capacidades | **44 módulos** y **21 grupos** sin proceso (contratos, presupuestos, pipeline, riesgos, OKR, ALM, proveedores, PIR, reuniones, horas extra, cargos internos, lecciones, usuarios y SCIM, recertificación, cambios de seguridad, baja de empresa, IA, MCP, integraciones, cambios de alcance, cartera, formularios públicos, bloqueo legal y chat); **8 procesos** que no reflejaban el código | 16 procesos sembrados con el diagrama que ya tenían en el catálogo del frontend, 12 lineales nuevos (es/en/zh) y 8 corregidos; registro módulo → proceso y vigilante |
| Auditoría | 189 ficheros de rutas con escrituras | **66 ficheros** (447 rutas de escritura) sin ninguna entrada de auditoría ni en la ruta ni en sus servicios; en otros, solo algunas acciones (alta de usuario, roles, proveedores de IA, webhooks, OAuth, conectores, purga final de empresa) | Auditoría común de las escrituras (`API_WRITE`) para todo lo que confirma cambios sin auditarlos |
| RGPD | 359 tablas con datos de personas | La copia (art. 15/20) solo cubría unos 20 módulos: fuera ausencias, gastos, partes, evaluaciones, formación, competencias, tareas, contratos, oportunidades, riesgos, OKR, ALM, IA, avisos, actividad… | Copia genérica por tabla, acotada a la empresa y sin secretos; la supresión ya era genérica |
| Retención y bloqueo legal | 37 funciones que purgan | 2 tipos sin bloqueo posible (mensajes del chat interno y accesos del superadmin) y 1 purga que no miraba bloqueos | 2 tipos nuevos en `TIPOS`, purga del superadmin con bloqueo, registro `RETENCIONES` y vigilante |
| Privilegios | 1746 rutas de escritura | 0 (91 sin guarda en la firma: autoservicio de lo propio, propiedad comprobada en el servicio, públicas firmadas o del portal) | — |
| SoD | Aprobaciones del código | 2: decisión de fase de la cartera en pantalla y publicación de artículos de la KB con revisión obligatoria | `exigir_que_no_sea_suyo` en los dos |
| Certificaciones | Medida `procesos_documentados` | No medía si los procesos de cada módulo están en el BPM de la empresa | `cobertura_de_modulos` en la evidencia |
| Documentación | docs/, README, CHANGELOG | Sin inventario ni regla escrita | Este documento, docs/BPM.md §13, README §15, CHANGELOG |

## 2. BPM

### 2.1 Procesos nuevos

Sembrados con su diagrama propio del catálogo del frontend (`estructura.ts`), que existía pero no se sembraba; los
pasos del backend salen de los estados y funciones reales de cada servicio: `risk_management`, `okr_cycle`,
`contract_management`, `budget_management`, `asset_lifecycle`, `tenant_lifecycle`, `user_onboarding`,
`user_offboarding`, `subcontractor_onboarding`, `subcontractor_invoice`, `sales_process`, `meeting_followup`,
`security_incident`, `scope_change`, `public_form_intake`, `portfolio_review`. Su diagrama del catálogo del frontend es
el de siempre (plantilla); el proceso sembrado en el BPM de cada empresa lleva los pasos reales. **01-12-2026 (cierre):** ese diagrama «de siempre» era el que se veía (un proceso sembrado sin editar
se pinta con el del catálogo): se rehízo desde el código, con estos 16 y 16 más; ver docs/BPM.md §13.

Lineales nuevos (es/en/zh en `textosLineales/`): `access_review_campaign`, `security_change_request`,
`legal_hold_ediscovery`, `ai_governance`, `ai_assistant_action`, `integration_connection`, `overtime_request`,
`internal_chargeback`, `lessons_learned`, `software_license_compliance`, `software_vulnerability_management`,
`post_implementation_review`. Lineales: 58 → 70. Los procesos sembrados sin editar de las empresas se ponen al día
solos al arrancar (`sincronizar_catalogo_sembrado`); los nuevos entran al sembrar.

**09-12-2026 (PENDIENTE 38):** de las 29 plantillas de diagrama propio del frontend que el backend no sembraba, 11 se
siembran con pasos reales (`release_mgmt`, `status_page_comms`, `event_mgmt`, `autonomous_resolution`,
`cmdb_management`, `feature_request`, `deliverable_management`, `resource_allocation`, `development_plan`,
`devops_release`, `epic_management`; módulos `sd`, `portal`, `deliverables`, `bookings`, `performance`, `git`, `epics`,
`epic-dependencies`) y 18 se retiran (13 duplicadas de procesos sembrados y 5 que dibujaban lo que no existe). Detalle y
pruebas en docs/BPM.md §13. Sin GRC nuevo: no hay datos, rutas ni permisos nuevos (solo catálogo). **Cierre (decisión
del usuario, opción a; migración 280):** se retiran las plantillas globales; `bpmn_processes.organization_id` NOT NULL,
fuera de `TABLAS_SIN_EMPRESA_PERMITIDA`, las globales copiadas a cada empresa con rastro en la cadena HMAC y borradas;
sembrar sin empresa da `bpm_proceso_sin_empresa`. Auditoría: siembra auditada y copias en la cadena; RGPD sin impacto
(sin datos personales); privilegios sin cambios (`bpm.gestionar`). Vigilante
`tests/test_procesos_bpm_siempre_de_una_empresa.py`.

### 2.2 Procesos corregidos (no reflejaban el código)

| Proceso | Antes | Ahora (lo que hace el código) |
|---|---|---|
| `gdpr_request` | Recibir, verificar identidad, procesar, completar, notificar (no hay verificación ni aviso en el código) | Registrar con plazo, comprobar persona y bloqueo legal, procesar por tipo, completar o rechazar con motivo, copia cifrada que caduca |
| `change_management` | 7 pasos sin ejecución, PIR, fallo ni cancelación | 9 pasos con votación del CAB (el solicitante no vota), ventana del calendario, ejecución, PIR y cierre con éxito o fallo |
| `expense_approval` | «Rechazado» como paso lineal | Aprobación sin el propio gasto; el rechazado vuelve a borrador; reembolso auditado |
| `timesheet_approval` | «Revisión PM», «Cierre semanal» (no existe) | Revisión sin el propio parte; aprobar, devolver o rechazar; imputaciones aprobadas |
| `absence_request` | «Validar saldo» y «Calendario» como pasos | Políticas, saldo y cupo con lista de espera; flujo del tipo sin el propio solicitante |
| `invoice_workflow` | «Emitida» y «Cerrada» (no existen) | Borrador, aprobación si hay flujo, enviada, vencida, pagada o cancelada |
| `kb_authoring` | «Mantenimiento» (no existe) | Revisión publicar o devolver, publicado e indexado, barrido de caducados y huecos, archivado |
| `anomaly_detection` | «Anomaly score», «Alertar SecOps», «Bloquear» (no existen) | Reglas por umbral o histórico, anomalía con severidad, detección, incidente, contener o falso positivo |

`problem_management` sí refleja los estados reales (el error conocido caduca y vuelve a investigación). La demanda
no lleva proceso fijo: sus fases son configurables y llegan al BPM como `flujo_demanda_*`.

### 2.3 Registro y vigilante

`app/core/procesos_de_modulo.py`: `PROCESOS_DE_MODULO` (119 módulos → procesos o `flujo:<tipo>`), `SIN_PROCESO`
(27 con motivo), `PROCESOS_DE_CAPACIDAD` (59 grupos), `SIN_PROCESO_CAPACIDAD` (9) y `PROCESOS_SIN_MODULO` (1:
`onboarding`, plantilla de incorporación de RR. HH. que ningún módulo ejecuta). `tests/test_vigilantes_grc_bpm_2026_11_30.py`
falla si aparece un módulo o grupo sin declarar, si un proceso enlazado no existe, si un proceso sembrado no lo
ejecuta ningún módulo o si una excepción no lleva motivo.

## 3. Auditoría de las escrituras

`app/core/auditoria_de_escrituras.py`, dependencia de todo el router (`_ROUTER_GUARDS`). Si la petición **confirmó
cambios** (eventos `after_flush` y `after_commit` de la sesión) y **ningún servicio escribió su entrada**, deja
`API_WRITE` en la cadena encadenada de la empresa: persona, módulo GRC, plantilla de la ruta, método, parámetros de
ruta, IP y navegador. No audita lecturas, vistas previas que no confirman ni rutas que fallan. Fuera, con motivo
(`SIN_AUDITORIA_COMUN`): acceso (`/auth`), portales de cliente y proveedor, SCIM, chat interno (registro propio
encadenado), errores del navegador, traducción al vuelo, marcas de leído, reacciones, disposición del panel,
preferencias personales y el cronómetro (la imputación que crea sí). Nunca rompe la petición.

Ficheros que no auditaban nada (medido; ahora con la entrada común): activity, advanced_config, ai_modules,
ai_planning, alerts, approval_builder, automations, bi_anomaly, bi_bookmarks, bi_collaboration, bi_etl,
bi_forecasting, bi_platform, bi_smart_alerts, bi_tokens, branding, budgets (plantillas y campañas), capacity, cmdb,
contracts, currency_sync, custom_fields, deliverables, epics, errores_del_frontend, events, git_integration,
integrations, issue_types, jira_integration, m365_bi, milestones, okrs, pdf_export, performance, pipeline,
politicas, predictions, projects, public_forms, raci, rate_cards, resources, risks, salesforce_sync, scenarios,
security_observability, skills, slack, sprints, timesheets, training, user_costs, auth_sessions y 12 del Service
Desk (alert_correlation, analytics, change_impact, change_rollout, cmdb_3d, connectors_marketplace, dynamic_forms,
incident_assignment, multichannel, oncall, sla, templates). Algunos auditan en servicios importados de otra forma
(por ejemplo, `budgets_service` sí audita el ciclo del presupuesto); la entrada común no duplica: solo actúa si nadie
auditó en esa petición.

## 4. RGPD

`app/services/rgpd_cobertura.py`: la copia del art. 15/20 (`_gdpr_portability_export`) lleva ahora `other_records`,
todas las filas de cada modelo con columnas de persona (FK a `users.id`, `user_id`, `*_user_id`, `*_by`, `*_por_id`,
`owner_id`, `assignee_id`, `autor_id`, `responsable_id`…, correo y teléfono) en las que aparece la persona. Va por la
sesión de quien tramita, así que el filtro de empresa la acota; sin secretos (contraseñas, huellas, tokens, claves,
vectores) ni binarios; tope de 1000 filas por tabla con aviso; cada tabla en su punto de guardado. Fuera, con motivo
(`SIN_COPIA_GENERICA`): `users` (va como `user`), `audit_logs` (evidencia, art. 17.3.b/e), `organizations`,
`gdpr_requests`, `client_user_projects` (portal; lo cubre `datos_personales_de_contactos`) y las credenciales (se
borran en la supresión). La supresión sigue siendo la genérica (`suprimir_persona`) más los manejadores de cada
módulo. Vigilante: una tabla nueva con datos de personas que la copia no alcance y no esté justificada hace fallar
el test.

**Autoservicio del interesado (04-12-2026).** Las personas (aplicación y portal de clientes, por correo) piden sus
derechos y ven el estado desde «Mis datos personales (RGPD)» (`app/services/rgpd_autoservicio.py`,
`/mis-datos-rgpd/*` y `/portal/mis-datos-rgpd/*`). Mismo registro `gdpr_requests`, mismo plazo; sujeto fijado por la
sesión, solo ven lo suyo, multitenant, límite de frecuencia, sin duplicar abiertas; alta y descarga en la auditoría
común (`self_service`). La tramitación sigue siendo del administrador (proceso `gdpr_request`, que ya recoge el alta
por la propia persona). Pruebas: `tests/test_rgpd_autoservicio_2026_12_04.py`.
Cada alta avisa a los administradores de la empresa (`notify_role`).

**Un solo registro y limitación (PENDIENTE 7, 04-12-2026).** Las solicitudes de BI (`/bi/gdpr/dsr`, por `subject_ref`)
van a `gdpr_requests` (la migración 263 traslada las de `app_settings` `bi.gdpr.dsr` y borra la clave); el informe de
cumplimiento ya no las cuenta aparte. Tipo nuevo `restriction` (art. 18): al procesarse crea una fila vigente en
`rgpd_limitaciones` hasta que se levanta con motivo y quién (`/cab/gdpr/restrictions`).
Pruebas: `tests/test_rgpd_registro_unico_y_limitacion_2026_12_04.py`.

**Auditorías en campo (PENDIENTE 37, 09-12-2026; docs/AUDITORIAS.md §17.6).** Fotos anotadas (difuminar caras:
minimización, marcado `anotada` en la evidencia y en la cadena); la cámara del lector de QR no guarda ni envía imagen;
las copias sin conexión de personas de fuera (`aud_copias_sin_conexion.externo`, migración 274) entran en la copia
del externo (`audit_external_offline_copies`) y su supresión seudonimiza quién, quita dispositivo y ubicación (salvo
bloqueo legal `auditoria_copias_sin_conexion`). Cadena: ámbitos y QR (solo la huella del código), QR leído en el
sitio, in situ (manual o «sistema»), `SYNC_OFFLINE`/`CONFLICT_OFFLINE` de fuera. Privilegios: +6 rutas con guarda
(`auditorias.administrar` ámbitos y QR, `auditorias.gestionar` in situ, `proveedores.portal` copias), +2 del portal
de clientes con su sesión, +2 anónimas del enlace (alcance del acceso). BPM: `supplier_audit` y `audit_execution`.

**Consentimiento y limitación aplicados (PENDIENTE 7b, 09-12-2026).** La analítica, la IA y la grabación consultan un
solo punto (`app/services/rgpd_tratamiento.py`):

- la limitación vigente saca a la persona de todo;
- retirar el consentimiento la saca de esa finalidad;
- con `RGPD_CONSENT_REQUIRED_*`, solo cuenta quien consintió.

Cada exclusión deja `RGPD_TRATAMIENTO_EXCLUIDO` en la cadena (cuántas y dónde, sin quiénes). Detalle y lista de sitios
en [docs/seguridad/rgpd_tratamiento.md](seguridad/rgpd_tratamiento.md). Pruebas: `tests/test_rgpd_tratamiento_7b.py`.

Límite conocido (decisión, no olvido): el texto libre escrito por la persona (comentarios, mensajes) se conserva
seudonimizado con la ficha; se tachan solo las copias exactas de su correo y su nombre. Es lo que ya hacía la
supresión.

**Estadísticas de consultas (PENDIENTE 13, 14-12-2026).** `pg_stat_statements` guarda el texto de cada consulta y
PostgreSQL no garantiza quitarle los valores (se vio una entrada con ellos a la vista). `make consultas-lentas` los
tapa antes de enseñarlos (`tests/test_consultas_lentas_tapa_literales.py`); el exportador de Prometheus solo publica
`queryid` y tiempos, nunca el texto. Privilegios: la herramienta lee con el rol propietario
(`DATABASE_MIGRATIONS_URL`), que es de administración y vive solo en el `.env` local; la aplicación no gana permisos.
Retención: las estadísticas viven en memoria de PostgreSQL (tope `pg_stat_statements.max=5000`, se pierden al
reiniciar; `--reiniciar` las borra).

## 5. Retención y bloqueo legal

- `collaboration_messages` (por mensaje, autor o conversación): la retención del chat ya miraba los bloqueos de esa
  entidad, pero `validar_bloqueo` la rechazaba porque no estaba en `TIPOS`; ahora se puede bloquear y el borrado
  manual de un mensaje bloqueado da 409.
- `superadmin_accesses` (accesos del superadmin a una empresa, cerrados): se purgaban a los
  `SUPERADMIN_ACCESS_RETENTION_DAYS` sin mirar bloqueos; ahora la purga excluye lo bloqueado.
- `RETENCIONES` en `app/db/bloqueo_legal.py`: cada función que purga (37) con el tipo cuyo bloqueo respeta o el motivo
  (copias RGPD caducadas, credenciales caducadas, caché de traducciones, subidas a medias, registro técnico de
  sincronizaciones). El vigilante busca en `app/` las funciones que purgan y falla si falta alguna.
- Etiquetas `grc.retencion_tipo_*` es/en/zh para la pantalla de retención.

## 6. Privilegios y SoD

Privilegios: 1746 rutas de escritura. 91 no llevan guarda de rol o capacidad en la firma; revisadas una a una:
autoservicio de lo propio (`/my`, `/me`, `mio`, marcas, preferencias, cronómetro), propiedad comprobada en el
servicio (tareas por lote, evaluaciones del evaluador, demanda visible, documentos con nivel de acceso, ausencias
visibles, canales del chat), públicas con firma o token (webhooks, formularios públicos, IdP SAML, contraseña
olvidada) y portal (principal `ClientUser`). Ningún hueco.

SoD: con aprobación y sin comprobar a quien pidió, había dos: decisión de fase de la cartera en pantalla
(`cartera_service.decidir_en_pantalla`; la bandeja sí lo impedía) y publicación de un artículo de la KB por su autor
cuando la empresa exige revisión (`kb_service.revisar`). Ahora los dos usan `exigir_que_no_sea_suyo` (403
`sod_no_puedes_aprobar_lo_tuyo` y registro de la infracción). Sin aprobación por diseño (se documenta, no se
inventa una): contratos, oportunidades, riesgos, OKR, bloqueo legal, integraciones, gobierno de la IA y baja de
empresa (solo superadmin).

**Reglas SoD de verdad (PENDIENTE 6, 04-12-2026).** Las reglas se retiran (`retired_at`, `retired_by`) en vez de
borrarse; la comprobación por rol evalúa también los roles declarados en la regla (además de la matriz de
capacidades); la violación guarda quién la resolvió (`resolved_by`) y la gravedad sale del riesgo de la regla.
Migración 262. Pruebas: `tests/test_sod_de_verdad_2026_12_04.py`.

**IA agnóstica (PENDIENTE 8, 04-12-2026).** Aislamiento: la voz a texto copiaba la clave del primer proveedor
OpenAI de **cualquier** empresa (`openai_key_from_db`, sin filtro de empresa); eliminado: la voz usa el proveedor de
la propia empresa (`stt/hub_stt.py`). RGPD: en reuniones sin STT externo permitido, el de IA solo vale si es local;
lo confidencial sigue sin salir a vectores externos (D6). Gasto: los vectores de un proveedor de IA quedan en
`ai_usage_logs` (módulo `vectores`) y suman al tope diario. Vigilante: `tests/test_ia_agnostica_vigilante.py`.

**Voz a texto probada contra whisper.cpp en Docker (PENDIENTE 47, 09-12-2026, agente W2, sin migración).** RGPD: el
texto de error del proveedor (que puede repetir parte de lo enviado) ya no llega a la pantalla ni a la respuesta de la
API, solo al log; el STT `whisper_local` con whisper.cpp funciona de verdad, así que el audio puede quedarse en el
servidor sin proveedor externo. Sin datos nuevos ni cambio de proceso (BPM igual); el uso y el coste siguen en
`ai_usage_logs` (módulo `voice`). Pruebas: `tests/docker/test_stt_whisper_docker.py`, `tests/test_stt_respuestas_2026_12_09.py`.

**Descubrimiento de vSphere probado contra vcsim (PENDIENTE 47, 09-12-2026, agente W2, sin migración).** Seguridad: el
certificado del vCenter se verifica con la CA de la empresa (`ca_cert`, dentro de la conexión cifrada) en lugar de
desactivar la verificación; la sesión se cierra siempre. Privilegios: la prueba de conexión es la ruta que ya existía
(`cmdb.administrar`) y solo lee una máquina. Sin datos personales nuevos; los CI siguen el proceso de descubrimiento y
reconciliación de siempre (BPM igual). Pruebas: `tests/docker/test_vsphere_vcsim_docker.py`, `tests/test_cmdb_vsphere_2026_12_09.py`.

**Descubrimiento de GCP con doble fiel (PENDIENTE 47, 09-12-2026, agente W2, sin migración).** Mínimo privilegio: la
cuenta de servicio pide solo `compute.readonly` (antes, el alcance por defecto del SDK). Prueba de conexión con la ruta
existente (`cmdb.administrar`); el error devuelve la clase, no el texto remoto. Sin datos nuevos (BPM igual). Pruebas:
`tests/test_cmdb_gcp_2026_12_09.py`.

**Descubrimiento de Azure con doble fiel (PENDIENTE 47, 09-12-2026, agente W2, sin migración).** La credencial es la
de la empresa (principal de servicio cifrado en la conexión); la del servidor solo con el permiso explícito de siempre.
Cliente y credencial se cierran al acabar. Prueba de conexión con la ruta existente (`cmdb.administrar`); el error
devuelve la clase, no el texto de Entra ID. Sin datos nuevos (BPM igual). Pruebas: `tests/test_cmdb_azure_2026_12_09.py`.

**Capacidades, privilegios y SoD (PENDIENTE 59, 09-12-2026, sin migración).** Revisión medida de toda la API
(`scripts/revision_de_privilegios.py`, vigilante `tests/test_revision_de_privilegios_2026_12_09.py`): 3 168 pares;
129 escrituras sin capacidad, todas con control de objeto; 55 lecturas sensibles abiertas (23 huecos); 70
aprobaciones, 40 con «quien pide no aprueba» y 7 huecos de SoD. Privilegios: sin cambios; los 30 huecos quedan como
decisión pendiente (cambian quién ve o aprueba), con su recomendación en `docs/seguridad/guardas_por_capacidad.md`.
RGPD: dos de los huecos son datos de personas (IP y anomalías de acceso del SOC, rendimiento por agente) y uno es
el trámite de la propia solicitud RGPD. BPM: sin cambios de flujo.
Relevo (09-12): las rutas nuevas de aprobar y rechazar una actualización de la plataforma (PENDIENTE 53, solo
superadmin) entran en la revisión: aprobar ya exige que no sea quien la propuso (403 `act_sod`, en la cadena);
rechazar no instala nada (motivo obligatorio y rastro). Sin cambios de privilegios.

**Privilegios y SoD: los 30 huecos, cerrados (PENDIENTE 59, segunda parte, 09-12-2026, migración 285).** Decisión del
usuario (`docs/DECISIONES.md` §7). Privilegios: 22 lecturas con su capacidad en la firma (SOC 12 y voz 2 solo
dirección; ABAC 3 solo dirección; tarifas 3 y rendimiento por agente para responsables; hitos de rentabilidad para
dirección y PM) y el histórico 360 con `_can_view_subject`. SoD: 7 aprobaciones con `exigir_que_no_sea_suyo` (factura
de ALM, líneas base 2, entregables 2 con `delivered_by`, análisis de causa, rechazo RGPD). Auditoría: todo intento
bloqueado deja `sod_violation_detected` en la cadena aunque la empresa no tenga regla de ese módulo; entregar, aceptar
y rechazar entregables y aprobar un análisis de causa, antes sin rastro, van a la cadena. RGPD: la IP y las anomalías
de acceso del SOC y el rendimiento por persona dejan de verse fuera de quien los gestiona; `delivered_by` y
`updated_by` guardan el id de una persona (FK `SET NULL`, se vacía al suprimirla). BPM: *Gestión de Entregables* y
*Solicitud GDPR* describen la regla (es/en/zh). Medido: 0 huecos (lecturas sensibles abiertas 55 → 33, todas con
motivo; aprobaciones con SoD 40 → 47).

**Caminos de `TenantSession.execute` (PENDIENTE 58, 09-12-2026, sin migración).** Aislamiento: 16 caminos (14 que
alcanzaban otra empresa sin RLS debajo y 2 sin contexto que no cerraban: lecturas Core en alias/JOIN/subconsulta/EXISTS/UNION, INSERT y UPDATE
masivos fuera de la empresa, recarga de un objeto fabricado, sesión de otra fábrica) cerrados y con un
test cada uno (`tests/test_multitenant_caminos_2026_12_09.py`; detalle en `docs/seguridad/multitenant.md` §8).
Sin cambios de privilegios, datos personales, retención ni flujos BPM; auditoría sin cambios (no hay datos nuevos).

**Línea base multitenant leída una a una (PENDIENTE 57, 09-12-2026, sin migración).** Las 2 850 entradas restantes,
leídas; 5 caminos más cerrados con test: reentreno predictivo del superadmin (por empresa y por la empresa del ticket),
kits y bajas de ALM (en la empresa de la sesión, no la de la ficha de la persona: privilegios), salud SAML de una sola
empresa, programador de mensajes de colaboración entero en su empresa y numeración `SUB-*` por empresa. RGPD: las
copias y supresiones (`process_gdpr_request`) se leyeron: siempre con empresa (409 sin ella). Auditoría sin cambios.

**Línea base multitenant (PENDIENTE 57, 09-12-2026, sin migración).** Aislamiento: 6 caminos que corrían sin filtro de
empresa, cerrados con test (`tests/test_multitenant_linea_base_2026_12_09.py`): el informe de cumplimiento (ISO 27001,
SOC 2, ENS) ya se mide solo sobre la empresa del informe (antes, sus controles de horas extra mezclaban turnos y
festivos de otras); la aprobación por correo, el agente en segundo plano, el bot de Teams y el botón de Slack de un
superadmin trabajan en la empresa (elegida vigente o la de la solicitud/workspace), nunca en todas; el login del portal
no devuelve proyectos de otra empresa. Privilegios: el superadmin fuera de HTTP sin empresa elegida no ve nada (antes,
todo). RGPD: las copias y supresiones de la persona se revisaron (acotadas por su `user_id`, con bloqueo legal); sin
datos nuevos. Auditoría sin cambios. Detalle: `docs/seguridad/multitenant.md` §9.

**Retirada de lo de compatibilidad (PENDIENTE 33, 08-12-2026, migración 271).** Superficie: fuera las 91 parejas
método+ruta `deprecated` y `POST /analytics/ask` (0 llamadas medidas); las vigentes conservan guardas y auditoría y el
recuento de rutas con guarda baja en consecuencia (`tests/test_guardas_deniegan.py`). Datos: `task_types`,
`vacation_policies` y las claves `bi.phase3.versioning.*` eran configuración sin lector, sin datos de personas ni
tipo de retención o bloqueo legal; la migración es destructiva con copia previa del setup. Aislamiento: vaciar la
papelera de documentos filtra además por empresa explícita; la línea base del análisis estático de aislamiento
(`scripts/tenant_audit_baseline.txt`) revisada con 0 hallazgos sin revisar. BPM: sin cambios de flujo.

**Rótulos de métricas en su idioma y estados de tarea con nombre (PENDIENTE 35, 09-12-2026, sin migración).**
Revisado: sin datos personales nuevos, retención ni bloqueo legal (solo cambia el texto con que se rotula). Privilegios
sin cambios (mismas rutas y guardas). Auditoría: la consulta de métricas del catálogo sigue registrando su idioma en
`analitica_preguntas`. Aislamiento: el nombre de un estado propio se lee de `workflow_states` con la sesión de la
empresa (`TenantSession`, filas de fábrica incluidas por `_tenant_filter_include_global`); la caché de
`/analytics/query` separa ahora por idioma además de por empresa. BPM: sin cambios de flujo.

**Cadena única del idioma (PENDIENTE 64, 10-12-2026, sin migración).** Revisado: el único dato de persona es la
preferencia de idioma (`user_preferences.language`, `client_users.language`), que ya existía; ahora se guarda
normalizada y vacía vuelve al automático. Medido: `UserPreference` no aparece por nombre en los servicios de copia ni
supresión RGPD (hueco previo, no de este cambio; se borra en cascada con el usuario). **Cerrado el 10-12-2026:** la
copia de acceso y portabilidad (`cab_service/gdpr._gdpr_portability_export`) lleva `preferences` (idioma elegido,
tema, densidad, panel; `tests/test_rgpd_copia_con_preferencias.py`); la supresión sigue por la cascada. Sin retención ni bloqueo
legal nuevos. Privilegios sin cambios (las mismas rutas `/users/me/preferences` y `/portal/auth/me`, de la propia
persona). Auditoría: sin escrituras nuevas (la preferencia de interfaz no se audita, como antes). Aislamiento: el
idioma de la empresa se lee del ajuste de la propia empresa u `organizations.locale` de su fila. BPM: sin cambios.

**Importes con su moneda y deuda menor (PENDIENTE 70, 10-12-2026, sin migración).** Revisado: sin datos personales,
retención ni bloqueo legal nuevos; las respuestas de licencias, renovaciones y licencias/contratos del cliente añaden
la moneda que ya estaba en la fila (la del contrato), dentro de la misma sesión de empresa (`TenantSession`; los
contratos de las licencias del cliente se leen en una consulta). Privilegios sin cambios (mismas rutas y guardas).
Auditoría: sin escrituras nuevas. Seguridad: el texto de documentos subidos (XML de ofimática) y las exportaciones XML de escáneres de terceros (Qualys)
se leen con `defusedxml` (sin entidades ni DTD); la descarga de actualizaciones solo abre `http(s)`. BPM: sin cambios.

**Asientos de cargos internos: intercambio y legible (PENDIENTE 36, 09-12-2026, sin migración).** Proceso
`internal_charge` sin cambios: solo el formato de intercambio marca los cargos como exportados (como antes); el legible
es de solo lectura. Auditoría: toda descarga deja `EXPORT` de `internal_charge` en la cadena con su formato
(`metadata.format`). Privilegios: la misma capacidad `interno.cargos` para los dos formatos. RGPD: el legible lleva lo
mismo que el de intercambio (unidad, centro, cuenta e importes; ningún dato de personas).

**Un solo programador de envíos (PENDIENTE 31, 07-12-2026, D-12, sin migración).** Revisado: sin cambios de datos
personales, retención ni privilegios (programas con `informes.*`/BI como antes; altas, cambios y bajas auditados
igual). Seguridad: Slack y Teams siguen por la API única con la URL validada contra SSRF; el resumen de programas deja
el SQL a mano con filtro de empresa repetido y pasa al filtro común del ORM. BPM: sin proceso propio (`docs/BPM.md`).

**Últimos historiales a la cadena (PENDIENTE 30, 07-12-2026, migración 270).** Integridad: el disparo de una regla de
escalado es solo el evento `escalated` de la cadena HMAC (con `rule_id` y `disparado_en`); `sd_escalation_logs`
(duplicado, borrado en cascada con el ticket) se retira. Las notas de versión del proyecto quedan auditadas con
antes/después (`project.changelog`). Retención: `activity_events` deja de ser tipo de retención y de bloqueo legal
(tabla sin escritores, retirada; políticas y bloqueos con esa clave quedan inertes; la etiqueta se conserva). RGPD
(minimización): lo importado no lleva nombres de personas (actor por `user_id`). Privilegios: sin cambios (la lista
de escalados sigue con `sd.config`; las notas, con `proyectos.responsables`). BPM: sin cambios de flujo.

**Datos de e-firma en una sola fuente (PENDIENTE 29, 06-12-2026, migración 269).** Secretos y configuración: el id
de cuenta y las URL base de DocuSign y Adobe Sign salen del registro de credenciales (como sus claves desde la 258);
cada cambio, con la auditoría común de credenciales (`record_change`) y la misma rotación; lo distinto que había se
conserva en `interno.heredado`. Solo el modo demo queda en `app_settings`.

**Documentos de demanda en el gestor (PENDIENTE 27, 06-12-2026, migración 268).** Retención: tipo propio
`demand_documents` (nace apagado) con bloqueo legal (mismo id que antes: los bloqueos existentes siguen valiendo); el
expediente entero sigue con `demand_requests`. RGPD: copia por `created_by` (documentos de módulo del gestor) y
supresión de `metadatos.subido_por` (`demanda.documentos.suprimir`, desde `suprimir_persona`; antes la cubría la
columna `uploaded_by_name`). Privilegios: el permiso es el del expediente; no sale en listas ni búsqueda del gestor;
descarga auditada con la marca de agua del gestor. BPM: sin cambio (el flujo de demanda no cambia).

**Datos personales en los bloques JSON de BI (PENDIENTE 25, 06-12-2026).** RGPD y retención: medidos once servicios
`bi_*` que guardan JSON en `app_settings`; las copias con personas (`bi.o365.data.*`, `bi.etl.sync_data.*`,
`bi.versioning.data.*`, `bi.delivery.log`) entran en la copia del art. 15 y en la supresión del art. 17
(`bi_datos_personales.py`, mismas reglas y seudónimos que las tablas); el tipo de retención
`bi_instantaneas_de_datos` (con bloqueo legal) alcanza ahora también `bi.o365.data.*`; `bi.delivery.log` es una lista
con tope (no caduca por antigüedad). Fuera con motivo: registros técnicos de sincronización, configuración y
reglas (sin personas); los consentimientos se seudonimizan pero no se retienen por antigüedad (son la evidencia).

**Refresco OAuth de las integraciones del chat (PENDIENTE 24, 06-12-2026).** Secretos: los tokens nuevos se guardan
en el almacén común cifrado (`conexion.colaboracion`, con su auditoría); en el log solo el estado HTTP. Aviso a quien
creó la integración cuando hay que volver a autorizar; la marca se quita al autorizar.

**Documentos de siempre con capacidad (PENDIENTE 23, 06-12-2026).** Privilegios: las rutas de siempre de
`/documents` piden `documentos.ver` (antes, sesión y permiso del documento: un externo con concesión entraba por la
API); el permiso por documento sigue decidiendo y los ficheros de módulo con token firmado no cambian.

**Invitación al portal sin contraseña por correo (PENDIENTE 22, 06-12-2026).** Secretos y privilegios: ninguna
contraseña del portal viaja por correo; el titular recibe un enlace de un solo uso con caducidad
(`PORTAL_INVITE_TTL_HOURS`) y elige la suya con la política de la empresa; se cierran sus sesiones. Auditoría:
`PORTAL_USER_CREATED`, `PORTAL_PASSWORD_SET`, «reenviar_acceso» y `PORTAL_PASSWORD_RESET_COMPLETE`, sin enlace ni
contraseña. RGPD: el correo solo lleva nombre, correo y enlace. BPM: `portal_user_access`.

**Aprovisionamiento sin secretos en la respuesta (PENDIENTE 19, 06-12-2026).** Secretos y retención: la orden de
Terraform/Ansible se devuelve y se guarda en `workflow_executions.steps_log` sin los valores de `-var` y `--extra-vars`,
y esos valores se tapan en la salida guardada; la migración 267 limpia el historial anterior.

**Portal: CR con solicitante y credenciales de UAT cifradas (PENDIENTE 17, 06-12-2026).** SoD y aprobaciones: la
CR que nace de un presupuesto aceptado en el portal lleva solicitante interno (jefe del proyecto o quien presupuestó),
así un flujo «por responsable» encuentra aprobador y la regla «no apruebas lo tuyo» tiene a quién comparar; el
rechazo del cliente cancela la aprobación pendiente (registro `cancelled` en el historial de aprobaciones) y no toca
una CR ya decidida. Privilegios: el presupuesto del panel solo con `can_view_budget`. Secretos: las credenciales de
prueba de la UAT se cifran en la base (`app/db/texto_cifrado.py`, migración 266). BPM: `uat_acceptance` al día.

**Caché corta de rol, matriz GRC y ABAC (PENDIENTE 14, 06-12-2026).** Las tres comprobaciones de cada petición
(módulos cerrados del rol, casilla GRC, «hay políticas ABAC activas») se reutilizan `POLICY_CACHE_TTL_SECONDS` (30 s)
por empresa en cada worker (`app/core/cache_de_politicas.py`; la clave lleva siempre la empresa). Privilegios: no
hay ventana de cambio a ciegas en el worker que guarda (se vacía al escribir, confirmar o deshacer) y, con Redis, en
los demás (canal de `settings_pubsub`, ámbito `politicas`); sin Redis, un permiso retirado puede seguir valiendo en
otro worker como mucho ese tiempo (0 la apaga). Nada cambia en qué se decide ni en lo que se audita: las decisiones
ABAC que aplican se siguen registrando. La sesión (revocada, caducada, IP u horario) se comprueba ahora antes que
las políticas.

## 7. Certificaciones

La medida `procesos_documentados` (controles con `medible_por_plataforma: procesos_documentados`) añade
`cobertura_de_modulos`: procesos que exigen los módulos y los que faltan en el BPM de la empresa (pasa a `info` si
falta alguno). La auditoría común alimenta `registro_auditoria_inmutable` (misma cadena) y la copia RGPD completa
respalda los controles de privacidad. La recertificación (`access_review_campaign`) ya era evidencia
(`recertificacion_accesos`).

PENDIENTE 39 (09-12-2026): la importación del texto oficial desde fichero (`certificaciones.administrar`) queda en la
cadena (`IMPORT texto_oficial`, con nombre, bytes y huella SHA-256 del fichero en la licencia) y la edición de la agenda
y las muestras de una auditoría (`certificaciones.auditar`; bloqueada si está cerrada) guarda su antes y después en
`UPDATE auditoria`. RGPD: «participantes» de la agenda es texto libre sin enlace a la persona (la pantalla pide puestos
o áreas); retención y bloqueo legal, los de la auditoría. BPM: sin cambio de proceso (`cert_audit_capa` ya tenía el
paso «muestras»).

## 7.1 Gestor documental (PENDIENTE 40, 09-12-2026)

- **Auditoría:** marcar y quitar favoritos (`FAVORITE`/`UNFAVORITE`) y enlazar fichas de cualquier clase (`LINK`/
  `UNLINK`, como antes) en la cadena HMAC. El uso de vectores con proveedor queda en `AIUsageLog` (módulo `vectores`).
- **Privilegios:** el selector de fichas exige la capacidad que declara cada ficha (de alcance de empresa); marcar
  favorito exige poder leer el documento; enlazar exige editar el documento y que la ficha sea de su empresa.
- **RGPD:** `documentos_favoritos` (persona, documento) entra en la copia genérica por `user_id`; la supresión
  seudonimiza a la persona; cascada con documento, persona y empresa. Sin retención propia (preferencia que vive lo
  que el documento).
- **Gasto de IA:** los vectores cuentan para el tope diario `AI_DAILY_BUDGET_USD`.
- **BPM:** sin proceso nuevo (preferencia personal y utilidad de enlace; el ciclo del documento sigue en su proceso).

## 7.2 Conectores del marketplace con código (PENDIENTE 42, 09-12-2026; migración 279)

Detalle: [integraciones/CONECTORES_MARKETPLACE.md](integraciones/CONECTORES_MARKETPLACE.md).

- **Auditoría** (cadena HMAC): `UPDATE integration_instance` al configurar (solo qué claves cambiaron; los secretos,
  además, con `record_change` del almacén de credenciales), `SYNC integration_instance` por sincronización (recuentos
  por entidad, errores, avisos y, en Salesforce, conflictos con quién ganó), `CREATE client` por cada cliente creado al
  conciliar SAP S/4HANA o NetSuite, `DELETE integration_instance` al desinstalar (filas borradas).
- **Privilegios:** las 5 rutas nuevas (`/integrations/instances/{id}/config` GET y PUT, `/test`, `/sync`, `/records`)
  con `integraciones.administrar` + ABAC `integration_instance`; ABAC y GRC por el prefijo `/api/v1/integrations`.
  `RUTAS_ESPERADAS` +3 (las de escritura).
- **Multitenant:** `registros_de_conector` con `organization_id` NOT NULL (RLS por `env.py`); las consultas del servicio
  llevan además el filtro explícito de empresa (`audit_tenant_isolation.py --strict`: 0 nuevos).
- **RGPD:** datos de personas (nombre y correo de empleados, candidatos, usuarios de Google y asignados de Azure
  DevOps), minimizados. Copia (art. 15/20) y supresión (art. 17) por correo, tenga o no cuenta, enlazadas en la
  solicitud RGPD (`conectores_marketplace/rgpd.py`, 409 con bloqueo legal); la copia genérica también la alcanza por
  `correo` y `user_id`. Retención y bloqueo legal: tipo `registros_de_conector` (etiquetas `grc.retencion_tipo_*` y
  `grc.bloqueo_campo_{correo,entidad}` es/en/zh). Lo que la fuente ya no tiene se borra (salvo bloqueo legal), y todo
  al desinstalar.
- **BPM:** proceso `integration_connection` (paso «Sincronizar» con frecuencia y regla de conflictos).

## 7.3 Índice de documentos: IA local, visión, imágenes, tablas y datos personales (PENDIENTE 50, 09-12-2026; migración 282)

Detalle: [DOCUMENTOS.md](DOCUMENTOS.md) §29.

- **Auditoría:** sin escrituras de negocio nuevas (el indexado es trabajo de sistema, como F2). Cada descripción con IA
  de visión deja su fila en `AIUsageLog` (módulo `conocimiento`: proveedor, modelo, tokens, coste, éxito o error).
- **Privilegios:** sin rutas nuevas (`RUTAS_ESPERADAS` igual); 15 ajustes del grupo `conocimiento` que escribe
  `org.administrar`; la búsqueda de imágenes usa el mismo predicado de lectura que la de texto, antes de ordenar.
- **RGPD:** detección de datos personales antes de indexar (`detectar` por defecto: solo conteos por tipo y lo que los
  lleva no sale a una IA externa; `enmascarar`: el índice no guarda el dato). Las descripciones de imágenes son
  fragmentos del índice (misma retención, bloqueo legal y supresión). La instrucción de visión no identifica personas.
- **D6 / gasto de IA:** lo confidencial solo a un proveedor local (`proveedores.para_clasificacion`), también el resumen
  con IA; la visión cuenta para el tope diario de gasto (`vision_tope_de_gasto`).
- **Multitenant:** `conocimiento_indexados.analisis` en tabla con `organization_id` y RLS.
- **BPM:** proceso nuevo `document_image_analysis` (módulo `conocimiento`).

## 7.4 Grabación y transcripción en el servidor de las llamadas del portal (PENDIENTE 51, 09-12-2026; migración 286)

Detalle: [portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md) §12.1.

- **Auditoría:** cadena HMAC (`portal_recording.server_*`, recurso `portal_call_recording`): arranque, fallo (con el
  paso), petición de parada con su motivo, guardado (documento, bytes, SHA-256, clasificación), transcripción hecha
  (proveedor y si fue local), sin STT permitido, fallida, y las dos descargas. El aviso de LiveKit queda además en los
  webhooks entrantes (D-17).
- **Privilegios:** 3 rutas GET con `clientes.gestionar` (listado y descargas) y 1 POST anónima firmada
  (`/webhooks/livekit-egress/{empresa}`, JWT HS256 con las credenciales de la empresa, `sesion_de_sistema`):
  `RUTAS_ESPERADAS` igual (ninguna escritura nueva con guarda). Credenciales `livekit_egress` por empresa (secretos
  cifrados, sin respaldo global) que escribe quien administra integraciones; 5 ajustes nuevos del grupo `portal_chat`
  (`org.administrar`).
- **RGPD:** solo con el consentimiento de todos y sin limitación (409 `rgpd_grabacion_limitada`); retirar el
  consentimiento para el egress; copia con el texto de la transcripción y la huella del audio; supresión con bloqueo
  legal por delante.
- **Retención y bloqueo legal:** tipo nuevo `portal_call_server_recordings` (documentos del módulo `grabacion_portal`),
  días del grupo `portal_chat`.
- **D6:** clasificación por ajuste (`confidencial` por defecto); por encima del tope de IA externa, solo STT local.
- **Multitenant:** `portal_call_server_recordings` con `organization_id` NOT NULL y RLS; el aviso se aplica en el
  contexto de la empresa de la ruta.
- **BPM:** paso nuevo en `portal_conversation` (es/en/zh).

## 7.5 Actualizaciones de la plataforma (PENDIENTE 53, 09-12-2026; sin migración)

Detalle: [DESPLIEGUE.md «I»](DESPLIEGUE.md) y [BPM.md §16](BPM.md).

- **Auditoría:** cadena HMAC de la plataforma (`audit_logs` con `organization_id` NULL, recurso
  `actualizacion_de_plataforma`): `ACTUALIZACION_CONSULTA` (cada consulta real al origen, también fallida),
  `_PROPUESTA`, `_APROBADA`, `_RECHAZADA`, `_PASO` (cada paso del ejecutor, desde su diario) y `_RESULTADO`. Es el
  registro de versiones y el historial de solicitudes (no hay tabla suelta).
- **Privilegios:** 5 rutas bajo `/plataforma/actualizaciones` con `require_superadmin` (3 escrituras:
  `RUTAS_ESPERADAS` +3 con motivo); capacidad `plataforma.actualizaciones` (`NADIE` por empresa). **SoD**: quien
  propone no aprueba (API `403 act_sod` y otra vez el ejecutor en la orden firmada con HMAC).
- **CAB opcional:** `ACTUALIZACIONES_EXIGIR_CAB=true` obliga a una referencia del CAB al proponer.
- **Integridad:** firma SSH ed25519 del manifiesto contra los firmantes permitidos **locales** y SHA-256 del paquete;
  paquete con rutas fuera de la instalación, rechazado.
- **RGPD:** solo nombres de quien propone y aprueba (cadena de la plataforma, sin datos de clientes). La copia previa
  contiene la base entera: va a `ACTUALIZACIONES_DIR` (dentro de `backups`, fuera de git) y se conservan
  `ACTUALIZACIONES_COPIAS_CONSERVAR`.
- **Retención y bloqueo legal:** sin purga nueva (las copias previas rotan por número, no por antigüedad).
- **Multitenant:** la versión es de la instalación; ninguna empresa la ve ni decide; lecturas de la cadena con
  `fila_de_plataforma`. `audit_tenant_isolation.py --strict`: 0 nuevas.
- **BPM:** proceso nuevo `platform_update` (8 pasos, es/en/zh) en el módulo `plataforma`.
- **13-12-2026 (integridad y disponibilidad):** la actualización para la aplicación antes de la copia previa y la
  restauración en Docker se hace sobre una base nueva: la vuelta atrás no pierde datos ni deja restos de la migración.
- **23-12-2026 (PENDIENTE 160):** **privilegios**: superadministradores solo desde la consola del servidor
  (`scripts/superadmin.py`; sin ruta nueva), con `SUPERADMIN_NOMBRADO`/`SUPERADMIN_RETIRADO` en la cadena de la
  plataforma (usuario y equipo del servidor) y sin poder retirar al último. **Disponibilidad**: carpeta compartida
  dueño/grupo (antes el ejecutor no podía escribir), salud en Docker con la web publicada (antes toda actualización
  volvía atrás), servicio `vigilar` con latido. **Integridad**: firmante real en `versiones/firmantes_permitidos`
  (clave ed25519 `~/.ssh/contecflow_versiones` del equipo de publicación; la privada nunca va a git) y publicación sin
  revisión independiente solo como riesgo aceptado y anotado (manifiesto, etiqueta y notas). **SoD**: la pantalla
  avisa si hay un solo superadministrador. RGPD y retención: sin cambios. BPM `platform_update`: paso 0 «puesta en
  marcha» en BPM.md §16.
## 7.6 Almacenamiento S3 por empresa (PENDIENTE 52, 09-12-2026; migración 284)

Detalle: [ALMACENAMIENTO.md](ALMACENAMIENTO.md).

- **Auditoría** (cadena HMAC): `TEST almacen_de_empresa` (resultado y pasos de la prueba), `UPDATE almacen_de_empresa`
  (modo y cifrado antes/después), `CREATE almacen_migracion`, un `UPDATE almacen_migracion` por lote (recuentos,
  cursor y versiones renombradas) y otro con el resultado; las credenciales, con el rastro de `set_credential`.
- **Privilegios:** 5 rutas en `/settings/almacen` con `org.administrar` (`RUTAS_ESPERADAS` +4, 1561 → 1565, las de escritura); las
  credenciales, con la ruta de siempre del registro (`/settings/integrations/almacen_empresa/{campo}`).
- **Multitenant:** `almacenes_de_empresa` y `almacen_migraciones` con `organization_id` NOT NULL y RLS; el proveedor
  `almacen_empresa` sin respaldo global ni del entorno (`_SIN_RESPALDO_GLOBAL`); un cliente S3 por destino, nunca el de
  otra empresa; la empresa de cada fichero va en su clave.
- **RGPD:** el borrado (supresión, retención, papelera, baja de módulo) alcanza a los dos destinos; la migración borra
  el origen tras copiar y comprobar (ninguna copia olvidada). **Bloqueo legal:** lo retenido no se migra
  (`bloqueo_legal.documento_retenido`). **Cifrado en reposo:** SSE-S3 o SSE-KMS por empresa (y de la plataforma).
- **BPM:** proceso nuevo `storage_destination_change` (capacidad `org`).

## 7.6.1 La IA propone respuestas en la PIR y en auditorías (PENDIENTE 49, 09-12-2026; migración 281)

Detalle: [AUDITORIAS.md](AUDITORIAS.md) §16.9 y [PIR.md](PIR.md) §11.

- **Auditoría** (cadena HMAC, recurso `pir` o `auditorias`): `IA_PROPUESTA` (qué propuso: por pregunta, valor si es
  cerrada y siempre la huella; clasificación, proveedor y si fue local) e `IA_DECISION` al guardar (qué se aceptó tal
  cual y qué se editó). El interruptor de la PIR, en el `UPDATE pir_configuracion` de siempre. Cada llamada deja su
  fila en `AIUsageLog` (funciones `pir` y `auditorias`).
- **Privilegios:** +2 rutas de escritura (`RUTAS_ESPERADAS` 1559 → 1561): `POST /pir/{id}/ia/respuestas`
  (`pir.ver` + poder editar la PIR) y `POST /auditorias/{id}/ia/respuestas` (`auditorias.ejecutar` + ser el auditor
  que la ejecuta). La IA no aprueba ni envía: la SoD de cada módulo se aplica al enviar, aprobar o revisar.
- **Bloqueo explícito:** nunca en evaluaciones de desempeño, actas ni formularios públicos (403 `frm_ia_prohibida`,
  vigilante en `tests/test_ia_propone_respuestas_2026_12_09.py`).
- **RGPD:** finalidad IA (`rgpd_tratamiento`): auditoría de una persona con limitación o sin consentimiento → no se
  manda (409 `frm_ia_rgpd`); incidencias de la PIR de esas personas, fuera (contadas en la cadena); sin nombres de
  personas. Lo aceptado es una respuesta más del módulo (su retención, bloqueo legal y copia de siempre).
- **D6 / gasto de IA:** lo confidencial solo a IA local (`proveedores.para_clasificacion`), sin ella no sale; tope de
  gasto diario de la empresa.
- **Multitenant:** `pir_configuracion` ya tenía `organization_id` y RLS; las fichas se cargan por la empresa activa.
- **BPM:** proceso nuevo `form_ai_answers` (módulos `pir` y `auditorias`).

## 7.6.2 Certificar contecflow (PENDIENTE 54, 09-12-2026; migraciones 288-289)

Detalle: documentos de cada bloque y [BPM.md §17](BPM.md).

- **Elevación temporal (JIT):** auditoría `REQUEST`, `APPROVE`/`REJECT`, `CANCEL`/`REVOKE`, `EXPIRE` y
  `ELEVATED_ACCESS` (cada petición atendida con una capacidad elevada, lecturas incluidas, en sesión aparte que se
  confirma aunque la petición falle) en `pam_elevaciones`; `elevation` en los metadatos de todo lo auditado durante la
  petición. **SoD:** quien pide no aprueba; `pam.aprobar` por rol, nunca elevable; la recertificación mira solo el rol.
  **Privilegios:** `pam.pedir` (internos), `pam.aprobar` (admin). **RGPD:** persona, motivo y quién decide (dato
  laboral, art. 6.1.f); filas en cascada con la persona; la evidencia es la cadena.
- **Clasificación:** auditoría `CREATE`/`UPDATE`/`DELETE` del catálogo, `CLASSIFY` en proyectos y tickets,
  `READ_PROTOTYPE` (cada lectura de lo marcado como prototipo, TISAX) y `EXPORT` de proyectos con las filas excluidas.
  **Privilegios:** `clasificacion.administrar` (admin), `clasificacion.asignar` (admin, PM, jefe de equipo).
  **RGPD:** sin datos personales nuevos. Efectos con la base D6 (exportación e IA externa, regla única).
- **Cierre de periodos:** auditoría `CLOSE`, `REQUEST`, `APPROVE`/`REJECT`, `REOPEN`, `EXPIRE` en
  `periodos_cerrados`; bloqueo por `before_flush` (`app/db/periodos_cerrados.py`). **SoD:** quien pide la reapertura no
  la aprueba; la aprobación va por rol (no se eleva). **Privilegios:** `cierre.gestionar` (admin, PM, RRHH),
  `cierre.aprobar` (admin). **RGPD:** sin datos personales nuevos.
- **Zonas y conductos:** auditoría `CREATE`/`UPDATE`/`DELETE` de zonas y conductos y `ZONE_ASSIGN` de CI.
  **Privilegios:** `cmdb.zonas` (admin, PM). **RGPD:** solo el responsable de la zona.
- **Modelado de amenazas e intrusión:** STRIDE de los flujos reales (docs/seguridad/modelado_de_amenazas.md) revisado
  en cada versión; plan y lista de la prueba de intrusión del tercero (docs/seguridad/plan_de_pruebas_de_intrusion.md),
  sus hallazgos como CAPA en Certificaciones.
- **Cifrado en reposo:** auditoría `CREATE`, `ROTATE`, `REENCRYPT`, `VERIFY` y `GENERATE` en `claves_de_cifrado` (nunca
  la clave de datos, su sobre ni la clave maestra; referencia enmascarada). **Privilegios:** `cifrado.administrar`
  (admin). **RGPD:** sin datos personales nuevos; borrar las claves es borrado criptográfico (aviso en el CHANGELOG).
  Informe firmado Ed25519 como evidencia de ISO 27001 A.8.24, TISAX 5.1.1 e IEC 62443-4-2 CR 4.1/4.3.
- **Multitenant:** tablas con empresa NOT NULL y RLS; sobres atados a empresa y versión (un criptograma de otra
  empresa no se abre). `audit_tenant_isolation.py --strict`: 0 nuevas.
- **BPM:** procesos `pam_elevacion`, `information_classification`, `encryption_key_rotation`, `period_close` y
  `cmdb_zones_conduits` (es/en/zh).
- **Pruebas de intrusión automáticas** ([seguridad/pruebas_de_intrusion.md](seguridad/pruebas_de_intrusion.md)):
  `setup pruebas-intrusion <url>` con ZAP y nuclei en Docker; informe con huella y hallazgos como CAPA del control
  `pruebas-intrusion`. **Auditoría:** el informe es la evidencia; las CAPA dejan su rastro en Certificaciones.
  **RGPD:** sin datos personales (URLs y reglas). **Privilegios:** lo lanza el operador con permiso sobre el objetivo;
  sin ruta de API. **Multitenant:** no toca datos. **BPM:** `pentest_automatico`.
- **Prueba de recuperación (DR)** ([seguridad/plan_de_dr.md](seguridad/plan_de_dr.md)): `setup prueba-recuperacion`
  restaura la copia en un entorno desechable y deja un acta con huella (RTO/RPO medidos, filas, ficheros y cadena HMAC
  verificada) como evidencia de `preparacion-tic-continuidad`. **Auditoría:** no escribe en ninguna base (el entorno
  se borra); verifica la cadena de cada empresa con `cadena_auditoria.verificar`. **RGPD:** la copia restaurada
  contiene datos personales: vive solo en el contenedor desechable (datos en tmpfs) y el acta lleva solo recuentos,
  ni datos ni identificadores. Desde el 14-12-2026, si la prueba se corta de golpe y el contenedor queda vivo
  (se encontró uno de 22 h), la siguiente lo borra con sus volúmenes al pasar `DR_RESTOS_TRAS_HORAS` (6 h): la copia
  con datos personales ya no se queda indefinidamente. **Privilegios:** lo ejecuta el operador del servidor (acceso a Docker y a las
  copias); no hay ruta de API. **Multitenant:** la cadena se verifica empresa a empresa. **BPM:** `dr_drill`.

## 7.7 Rendimiento con volumen real: auditoría y listados (PENDIENTE 60, 09-12-2026; migración 287)

Detalle: [propuestas/RENDIMIENTO.md](propuestas/RENDIMIENTO.md) («Resultado del punto 60»).

- **Auditoría:** sin cambios de lo que se escribe. La verificación de la cadena sigue recorriéndola entera (mismo orden
  y mismas roturas que antes: primero las filas sin encadenar, luego por `seq`); la exportación firmada verifica y
  exporta en la misma pasada (mismas filas y mismo `truncated`). Las estadísticas cuentan en SQL; los empates del top
  10 salen por nombre. Índice nuevo `ix_audit_logs_org_resource_created` (migración 287, ida y vuelta probada en
  PostgreSQL y SQLite).
- **Multitenant:** las consultas nuevas van por la sesión de la petición (filtro de empresa y RLS), igual que las que
  sustituyen (línea base de `audit_tenant_isolation.py` con su motivo); la verificación y la exportación siguen
  acotadas a la empresa de quien las pide. Medido con tres empresas: cada una solo cuenta lo suyo.
- **RGPD y retención:** sin datos personales nuevos ni cambios de retención o bloqueo legal. El script de volumen
  (`scripts/datos_de_volumen.py`) solo siembra datos inventados y se niega con `ENVIRONMENT=production`.
- **Privilegios:** sin rutas nuevas ni cambios de guardas.
- **BPM:** sin procesos nuevos (no cambia ningún flujo).

## 7.8 «Del ticket al PR» con GitLab y repositorios grandes (PENDIENTE 45, 09-12-2026; migración 300)

Detalle: [integraciones/TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §13.

- **Auditoría:** la configuración de descarga de cada repositorio (modo y rutas) entra en `CREATE/UPDATE
  ticket_pr_repo` con antes y después; la de la empresa (`download_mode`, `limits.clone_timeout_s`), en `UPDATE
  ticket_pr_config`. Lo que llega por webhook (MR/PR fusionado o cerrado) queda como `TICKET_PR_CAB_SYNC` con `canal:
  webhook`, y la recepción, en la cadena común (`webhook.entrante`). Lo medido de cada descarga, en el log de la
  ejecución.
- **Multitenant:** `desde_webhook` solo busca ejecuciones de la empresa del webhook (`organization_id` explícito,
  además de la sesión de esa empresa); probado con una ejecución igual en otra empresa que no se toca. Columnas nuevas
  en tablas que ya tienen `organization_id` y RLS. `audit_tenant_isolation.py --strict`: 0 entradas nuevas.
- **RGPD y retención:** sin datos personales nuevos (rutas del repositorio, modo y un estado de CI); se retienen y se
  bloquean con la ejecución y el repositorio (`ticket_pr_runs`). El comentario en el PR/MR es el texto del estado,
  sin nombres. El clonado no deja nada en disco (directorio temporal borrado siempre) y su proceso no recibe
  secretos de la plataforma.
- **Privilegios:** sin rutas ni capacidades nuevas: repositorios y configuración con `ticket_pr.config`; los webhooks,
  con el secreto de la empresa de siempre. El token de GitLab sigue cifrado por empresa sin respaldo global y nunca
  va en la URL ni en los argumentos de `git`.
- **BPM:** el proceso `ticket_to_pr` no cambia de pasos; [BPM.md](BPM.md) §10 explica cómo se cumplen en GitLab.

## 7.9 Integraciones probadas sin credenciales (PENDIENTE 47, 09-12-2026; sin migración)

Detalle: [integraciones/INTEGRACIONES_SIN_CREDENCIALES.md](integraciones/INTEGRACIONES_SIN_CREDENCIALES.md). Emuladores
en `tests/docker/` (Alertmanager, GreenMail, OpenSSH, k3s y Whisper) y dobles HTTP fieles para el resto.

- **Auditoría:** los tokens que Xero y QuickBooks rotan al renovarse se guardan con `guardar_secreto_de_conexion`, así
  que cada renovación deja rastro en la cadena HMAC, sin el valor. La prueba de conexión nueva de los proveedores
  de descubrimiento no guarda nada. Las alertas que entran con `Authorization: Bearer` se anotan igual que antes en
  la cadena común de webhooks (`procesar_de_proveedor`).
- **Multitenant:**
  - El descubrimiento de Kubernetes usa un cliente propio por empresa. Antes cambiaba la configuración global del
    paquete, y dos empresas a la vez podían cruzarse.
  - Twilio envía con la credencial de la empresa. Antes usaba la del `.env` para todas.
  - La ruta de prueba exige que el proveedor sea de la empresa (404 si es de otra; hay test).
  - `audit_tenant_isolation.py --strict`: ninguna entrada nueva en los ficheros tocados. Las que salen hoy son de
    otros puntos en curso.
- **RGPD y retención:** no hay datos personales nuevos. Los SMS siguen enmascarando el teléfono en los logs. Las
  pruebas de conexión devuelven la clase o el estado HTTP, nunca el cuerpo remoto. Los datos de prueba del compose
  son inventados.
- **Privilegios:** una sola ruta nueva, `POST /sd/cmdb/discovery/providers/{id}/test`, con `cmdb.administrar`
  (`RUTAS_ESPERADAS` +1, con su motivo). Las credenciales siguen cifradas por empresa.
- **BPM:** ningún proceso cambia de pasos; [BPM.md](BPM.md) no cambia.

## 7.10 «Del ticket al PR» detrás de un proxy con inspección TLS y en un anfitrión dedicado (PENDIENTE 44 y 46, 09-12-2026)

Detalle: [integraciones/TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §14 y §15; despliegue: [DESPLIEGUE.md](DESPLIEGUE.md) §J.
Sin migración, sin rutas, sin capacidades y sin tablas nuevas.

- **Auditoría:** los fallos nuevos (`ticket_pr_tls_no_confiable`, `ticket_pr_anfitrion_no_dedicado`,
  `ticket_pr_ca_no_valida`) quedan en la ejecución con su código y en la cadena HMAC como `TICKET_PR_FAILED`, como
  los demás. Los ajustes nuevos son de la plataforma (`.env`), no de la empresa: no pasan por `settings_audit`.
- **Multitenant:** el anfitrión es de la plataforma y los contenedores no llevan datos de otra empresa (uno por fase y
  ejecución, destruido al terminar); la limpieza periódica solo borra lo que tiene la etiqueta del agente y es más
  viejo que el límite. `audit_tenant_isolation.py --strict`: sin entradas nuevas.
- **RGPD:** sin datos personales nuevos. El proxy corporativo ve el tráfico descifrado (es su función); la instrucción
  ya va sin datos personales. La salud del anfitrión no devuelve direcciones ni rutas.
- **Privilegios:** el worker y la API no reciben el socket de Docker en producción (TLS mutuo con certificado de cliente
  de solo lectura); el proxy de la lista blanca arranca sin capacidades, como usuario sin privilegios y con la raíz de
  solo lectura (antes con `SETUID/SETGID`), y no conecta con redes privadas. El demonio dedicado es `privileged`
  (Docker dentro de Docker), aislado en sus propias redes; la alternativa es otra máquina (§J.3).
- **BPM:** `ticket_to_pr` no cambia de pasos; [BPM.md](BPM.md) §10 explica dónde se ejecutan y el nuevo fallo.

**14-12-2026, imagen real de OpenCode 1.2.10 sin red (PENDIENTE 44; TICKET_A_PR.md §11.2).** Sin migración, rutas,
capacidades ni tablas. **Privilegios y seguridad:** OpenCode cargaba el `opencode.json` del repositorio y uno con
`"plugin"` instalaba y ejecutaba código de npm dentro del contenedor, con la clave del modelo en el entorno; ahora
`ENTORNO_FIJO` lo apaga siempre (`OPENCODE_DISABLE_PROJECT_CONFIG`) junto con las descargas al arrancar, y la lista
blanca por defecto queda vacía (solo el host del modelo): menos salida a internet. **Auditoría, multitenant, RGPD y
retención:** sin cambios. **BPM:** `ticket_to_pr` no cambia de pasos. Mismo día, detrás de un proxy con
inspección TLS: el agente real confía en la CA montada; sin ella, su mensaje no se reconocía y ahora da
`ticket_pr_tls_no_confiable` (el fallo queda en la cadena HMAC como `TICKET_PR_FAILED` con ese código, como antes).

## 7.10.1 Rendimiento a fondo (PENDIENTE 55 [A1], 09-12-2026; migración 304)

Detalle medido: [auditoria/55_RENDIMIENTO.md](auditoria/55_RENDIMIENTO.md).

- **Auditoría y alertas de seguridad:** la migración 304 añade al enum `notificationtype` los siete tipos de aviso que
  el código ya mandaba (`security_alert`, `alm_onboarding`, `alm_offboarding`, `aviso_seguridad`, `cierre_reapertura`,
  `info`, `pam_elevacion`). En PostgreSQL la alerta de seguridad de «IP nueva» fallaba y tumbaba el login (500): el
  control de alertas de seguridad no funcionaba en producción. Vigilante `tests/test_tipos_de_aviso_en_el_enum.py`.
  Las listas en lote no escriben nada (no cambia lo que va a la cadena HMAC). La verificación completa de la cadena en
  el informe de cumplimiento se mantiene (evidencia «verificada ahora»); su coste lineal queda medido y la alternativa,
  propuesta a decisión del usuario (decidida y aplicada el 10-12-2026: PENDIENTE 71, §7.16).
- **Multitenant:** las consultas agrupadas van por la sesión de la petición (filtro de empresa y RLS), como las que
  sustituyen; el riesgo de proyectos en lote valida la empresa de cada proyecto igual que de uno en uno (un proyecto
  ajeno sale como «no se puede predecir», con test). `application_name` por servicio no lleva datos de empresa.
- **RGPD y retención:** sin datos personales nuevos ni cambios de retención o bloqueo legal.
- **Privilegios:** sin rutas nuevas (el lote usa la misma ruta y la misma capacidad `analitica.usar`). Los routers de
  dominio pasan a ser agregadores (`RouterAgregado`): mismas 3.241 rutas con las mismas guardas globales y en el mismo
  orden, OpenAPI idéntica byte a byte; `test_rutas_tapadas` y `test_guardas_deniegan` en verde sin recontar.
- **BPM:** sin procesos nuevos ni cambiados.

## 7.11 Pruebas de extremo a extremo y lo que sacaron (PENDIENTE 48, 09-12-2026; sin migración)

Los E2E (`tests_e2e/`, Playwright) se pasaron contra `./setup.sh demo` en Docker con un vigilante de consola y de
respuestas 4xx/5xx en cada pantalla. Lo que tocó procesos, GRC o privilegios:

- **Flujos de aprobación (BPM `approval_workflow`).** Crear un flujo desde Configuración daba 500: el formulario manda
  `chain_on_approval_workflow_id: ""` y violaba la clave foránea. Ahora vacío = sin encadenar; un flujo encadenado que
  no existe en la empresa o el propio flujo, 404 `no_encontrado`. La consulta va con el contexto de la empresa, así que
  no se puede encadenar con un flujo de otra. Auditoría: la de siempre del alta/edición del flujo.
- **Enlaces firmados de colaboración.** Autocontenidos (Fernet con clave derivada de `SECRET_KEY`): valen en cualquier
  worker, no revelan la ruta interna del fichero y no hay caché en memoria que purgar (sale de `bloqueo_legal.py` la
  purga técnica `_purge_expired_signed_tokens`; no guardaba datos de negocio). La descarga sigue en la auditoría de
  colaboración (`registrar_descarga_por_token`).
- **Motor analítico.** Las vistas `ana_v_*` (solo lectura, sin datos propios) faltaban en las instalaciones nuevas;
  `scripts/migrar.py` las crea y las recupera. Mismo filtro por empresa y rol de solo lectura que en las migraciones.
- **Accesibilidad.** `<html lang>` sigue al idioma de la interfaz.
- RGPD: sin datos personales nuevos ni retención nueva. Privilegios: sin capacidades nuevas ni guardas cambiadas.

## 7.12 Calidad y deuda menor (PENDIENTE 55 [A3], 09-12-2026; migración 306)

Informe: [auditoria/55_CALIDAD_Y_DEUDA.md](auditoria/55_CALIDAD_Y_DEUDA.md). Lo que toca procesos, GRC o privilegios:

- **Diseñador de flujos del SD (BPM `workflow_common_core`).** La versión ya no guarda `rules_json` (migración 306):
  el motor ejecuta el grafo (`graph_json`), que sigue siendo la fuente única y lo que se audita al publicar.
- **Correo del CAB y automatizaciones.** El registro de envíos dice `simulated` cuando no hay SMTP (antes `sent`): la
  evidencia de comunicación de un cambio ya no afirma un envío que no hubo.
- **Informes y KPI.** Un fallo de la consulta da error con código (503 / `meta.error`), no una lista vacía: un informe
  programado no sale vacío como si no hubiera datos, y no se cachea.
- **Exportación CSV.** Separador y coma decimal por idioma (`CSV_SEPARADOR`); la neutralización de fórmulas se mantiene
  en servidor y navegador. Los CSV de interfaz con el ERP no cambian.
- RGPD: sin datos personales nuevos ni retención nueva. Privilegios: sin rutas ni capacidades nuevas
  (`RUTAS_ESPERADAS` igual); dos parámetros de consulta ignorados, retirados.

## 7.13 Seguridad y arquitectura (PENDIENTE 55 [A2], 09-12-2026; sin migración)

Informe: [auditoria/55_SEGURIDAD_Y_ARQUITECTURA.md](auditoria/55_SEGURIDAD_Y_ARQUITECTURA.md). Lo que toca procesos,
GRC, RGPD o privilegios:

- **Alta y datos de la persona (BPM `user_onboarding`).** El correo propio ya no cambia al guardar el perfil: paso
  nuevo «confirmar el correo nuevo» con enlace firmado de un solo uso al buzón nuevo, aviso al antiguo, auditoría
  (`cambio_de_correo_solicitado` y `campos_sensibles` con `verificado`) y cierre de las demás sesiones. El de otra
  persona lo sigue cambiando un administrador (auditado); el suyo propio, solo por enlace.
- **Ciclo del ticket (`ciclo_ticket`).** Toda transición automática (pausa de SLA, fusión, CSAT, asignación
  automática, primera respuesta, respuesta del cliente, cierre automático de la IA, automatizaciones) pasa por la
  máquina de estados: historial, ciclo de vida, SLA y entrada en la cadena con su `origen`.
- **Auditoría.** Nuevas entradas encadenadas: caducidad de solicitudes de seguridad, sincronización de la matriz GRC
  global con las rutas, clientes importados de Xero.
- **Privilegios.** `RUTAS_ESPERADAS` 1587 → 1590: `POST /sd/predictive/scan` (`sd.gestionar`; era GET sin
  capacidad), `POST /accounting/xero/contacts/import` (`finanzas.responsables`), `POST /analytics/narrative/refresh`
  (`analitica.gestionar`). `GET /currency/convert` pide `divisas.usar`; el estado de rotación de secretos,
  `integraciones.administrar`. `POST /users/me/confirmar-correo` es de la propia persona.
- **RGPD.** Sin datos personales nuevos fuera de la cadena; el enlace solo lleva la huella del correo actual; los logs
  de correo no llevan direcciones (también el modo simulado del CAB). Retención y bloqueo legal sin cambios.
- **Proveedores.** SMTP de la empresa (respaldo de plataforma) en informes, BI, resumen del chat y CAB.

## 7.14 Entrada con Entra ID en la aplicación y el portal (PENDIENTE 63 [M4], 09-12-2026; migración 308)

Detalle y guía: [integraciones/SSO_ENTRA_ID.md](integraciones/SSO_ENTRA_ID.md).

- **BPM.** Proceso nuevo `sso_federated_access` («Entrada y alta por SSO (Entra ID)», 6 pasos, lineal, es/en/zh):
  configurar el proveedor, entrar, validar inquilino/emisor/audiencia/firma/dominio, alta automática o solo
  existentes, auditoría, baja. Ligado al módulo `auth`.
- **Auditoría (cadena HMAC).** `LOGIN` del portal por SSO (`metodo=sso`, proveedor, configuración) y `CREATE` de la
  cuenta del portal dada de alta por SSO (`via=sso_jit`, cliente asignado, huella no reversible de la identidad). Alta,
  edición y borrado del proveedor ya se auditaban; ahora la clave privada sale como «***» y el certificado como
  «(certificado)».
- **Privilegios.** Rutas nuevas públicas por diseño (login): `GET /portal/auth/sso/providers`,
  `GET /portal/auth/sso/{id}/authorize`, `POST /portal/auth/sso/{id}/callback`, `GET /portal/auth/sso/{id}/logout`,
  `GET /auth/sso/{id}/logout`, con `SSO_RATE_LIMIT`. Configurar sigue con `empresa.administrar` + ABAC. Ámbitos `app` y
  `portal` separados (un proveedor no abre la sesión del otro). Superadmin nunca por SSO de empresa.
- **Multitenant.** Proveedor por empresa; `tid` obligatorio; la asignación de clientes solo admite clientes de la empresa
  del proveedor; la cuenta del portal se busca solo en esa empresa.
- **RGPD.** Datos nuevos: `client_users.sso_subject`/`sso_config_id` (seudónimo por aplicación). No se guardan tokens,
  grupos, `oid` ni `tid`. La supresión (personas y contactos del portal) los borra. Retención y bloqueo legal sin cambios.
- **Proveedores.** Entra ID es encargado del tratamiento de la empresa cliente; sin credenciales nuevas de contecflow.

## 7.15 Testing y usabilidad (PENDIENTE 55 [A4], 09-12-2026; sin migración)

Informe: [auditoria/55_TESTING_Y_USABILIDAD.md](auditoria/55_TESTING_Y_USABILIDAD.md). Lo que toca procesos, GRC,
RGPD o privilegios:

- **Auditoría.** El alta de un cliente importado de Xero guarda el identificador de Xero en los metadatos de su
  entrada de la cadena (`xero_id`) y ya no en la nota visible del cliente («Importado desde Xero»).
- **Pruebas de los controles.** Ningún vigilante de seguridad, multitenant, privilegios o auditoría se ha retirado: los
  587 tests por modelo del filtro de tenant repetían el test agregado, que sigue y nombra a cada culpable. La
  cobertura de `app/` de los ficheros tocados es la misma (0 líneas perdidas). La contraseña de prueba cumple siempre la
  política (antes, el 44 % de las sesiones fallaba al azar el test del historial de contraseñas).
- **Diseño.** El aviso de versión nueva (BPM de actualizaciones, PENDIENTE 53) lleva a Configuración con
  `AvisoDeConfiguracion`: sin permiso de la sección no enseña el enlace.
- RGPD: sin datos personales nuevos ni cambios de retención o bloqueo legal. Privilegios: sin rutas ni capacidades
  nuevas (`RUTAS_ESPERADAS` igual). BPM: sin procesos nuevos ni cambiados.

## 7.16 Informe de cumplimiento con punto de control de la cadena (PENDIENTE 71, 10-12-2026; migración 309)

Decisión del usuario: [DECISIONES.md §11](DECISIONES.md). Servicio `app/services/punto_de_control_de_la_cadena.py`;
medida en [auditoria/55_RENDIMIENTO.md](auditoria/55_RENDIMIENTO.md) §3.

- **Control `audit_chain` del informe** (`/grc/compliance-report`, `/governance/compliance/controls/status`,
  Certificaciones): ya no verifica la cadena HMAC entera en cada apertura. La verificación completa programada (beat,
  `auditoria_verificar_cadena`, a diario a `AUDIT_CHAIN_CHECKPOINT_HOUR`:`AUDIT_CHAIN_CHECKPOINT_MINUTE`) deja por
  empresa hasta qué fila y con qué huella quedó verificada (`audit_chain_checkpoints`); el informe verifica solo el
  tramo posterior enlazándolo con esa huella y la evidencia lo dice («cadena verificada hasta la fila X (fecha) por la
  verificación completa programada, y tramo nuevo (N filas) verificado ahora», es/en/zh). Sin punto de control, con su
  firma inválida o con la última verificación completa más vieja que `AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS` (48 h),
  verifica entera como antes y lo dice.
- **Lo que no tapa:** una cadena más corta que el punto de control (borrado del final) o la fila del punto cambiada es
  rotura (`checkpoint_missing`/`checkpoint_mismatch`), tanto en el informe como en la verificación programada. Si la
  programada encuentra roturas el punto **no avanza**, queda `ultima_ok = False` con cuántas y la primera, el informe
  sale en «atención» aunque el tramo nuevo esté bien, y se avisa a los administradores con la alerta de seguridad de
  siempre (`security_alert`, `seguridad.alerta.cadena_rota`). Riesgo aceptado por la decisión: una fila ANTERIOR al
  punto cambiada entre dos verificaciones programadas se ve en la siguiente (como mucho un día), no al abrir el informe.
- **Integridad del propio punto:** la fila va firmada con HMAC con la clave del llavero (`AUDIT_CHAIN_KEYS`,
  `chain_key_id`); quien solo tiene la base no puede adelantarlo (un punto cambiado no se usa, se avisa con
  `seguridad.alerta.cadena_punto_no_valido` y se rehace en la siguiente verificación sin roturas). Rotar el llavero
  dejando la clave anterior detrás no lo invalida.
- **Auditoría:** cada verificación programada deja `VERIFY audit_chain` en la cadena de la empresa (resultado, filas,
  roturas, punto anterior y nuevo).
- **Multitenant:** una fila por empresa (`organization_id` NOT NULL, único, en cascada; RLS por `env.py`); la tarea va
  empresa a empresa con `en_cada_organizacion`. La cadena de la plataforma (`organization_id` NULL) no entra en el
  informe y no tiene punto de control.
- **RGPD:** sin datos personales nuevos (números de fila, huellas y fechas). Retención y bloqueo legal sin cambios.
- **Privilegios:** sin rutas ni capacidades nuevas (`RUTAS_ESPERADAS` igual).
- **BPM:** tarea programada nueva de control (docs/BPM.md §22); sin procesos de negocio nuevos.

## 7.17 Todo texto de entrada con tope de longitud (PENDIENTE 68, 10-12-2026; sin migración)

Detalle: [seguridad/entrada_y_salida.md](seguridad/entrada_y_salida.md) §14. 1.755 campos `str` de los cuerpos de
petición sin `max_length` → 0 (861 con la longitud de su columna vía `largo_de_columna`, el resto con los tipos de
`app/core/topes_de_texto.py`); un texto más largo que la columna da 422 (`validacion`, `longitud_maxima`) en vez de
un 500 de PostgreSQL. Ajuste nuevo `MAX_TEXT_FIELD_CHARS`. Vigilante `tests/test_esquemas_con_max_length.py`.

- **Auditoría:** sin cambios; el 422 se produce antes de escribir nada y no registra el valor enviado.
- **RGPD:** sin datos nuevos; la respuesta de error nunca devuelve el texto recibido (puede llevar datos personales).
- **Retención y bloqueo legal:** sin cambios.
- **Privilegios:** sin rutas ni capacidades nuevas (`RUTAS_ESPERADAS` igual).
- **BPM:** sin procesos nuevos ni cambiados (validación de entrada transversal).

## 7.18 Dinero en decimal, nunca en coma flotante (PENDIENTE 69, 10-12-2026; migración 310)

Detalle: [seguridad/entrada_y_salida.md](seguridad/entrada_y_salida.md) §15. Las 14 columnas de dinero que quedaban
en `Float` pasan a `Money` (NUMERIC(18, 2)); los 88 campos de dinero de los esquemas, a `Dinero`/`Tarifa`
(`app/schemas/_dinero.py`: decimal exacto, redondeo a la escala de la columna, NaN/infinito y desbordes → 422).
Vigilante `tests/test_dinero_sin_float.py`.

- **Auditoría:** sin cambios; los importes que ya se registraban se registran igual (número).
- **RGPD:** sin datos nuevos (`budget_lines.salario_anual` ya existía: vacante sin persona, mismo acceso).
- **Retención y bloqueo legal:** sin cambios.
- **Privilegios:** sin rutas ni capacidades nuevas (`RUTAS_ESPERADAS` igual).
- **BPM:** sin procesos nuevos ni cambiados (tipo de dato transversal).

## 7.19 Instalación nueva en PostgreSQL y paridad del esquema (PENDIENTE 62, 10-12-2026; migración 311)

Medido con `./setup.sh test-postgres`: una instalación nueva en PostgreSQL no llegaba a migrar (la 080 y la 189
dependían de los modelos de hoy). Arreglado en la 080 (lista medida de 37 tablas retiradas que tenían
`organization_id`), la 089 y la 189 (`app/db/crear_desde_modelo.py`: crean desde el modelo sin las columnas cuya
clave ajena llega más tarde). La 311 cierra las 31 diferencias reales de esquema que quedaban (ver DESPLIEGUE).

- **Auditoría:** la 311 pone a NULL referencias a filas inexistentes (lo que hace la propia clave `SET NULL` al
  borrar); es corrección de integridad de esquema, sin fila en `audit_logs` (como el resto de migraciones).
- **RGPD:** sin datos nuevos. Las claves de empresa en `CASCADE` hacen que borrar una empresa borre también sus
  atributos ABAC, políticas y eventos de seguridad, como ya declaraban los modelos.
- **Retención y bloqueo legal:** sin cambios.
- **Privilegios:** sin rutas ni capacidades nuevas.
- **BPM:** sin procesos nuevos ni cambiados. `bot_for_my_calendar` con defecto `true` aplica la decisión del
  19-11-2026 (proceso del asistente de reuniones sin cambios).

## 7.20 Orden de la línea de tiempo de las ausencias (PENDIENTE 62, 12-12-2026; migración 312)

- **Proceso:** ausencias (pedir, aprobar, ampliar, rechazar la ampliación, lista de espera). La decisión sobre una
  ampliación dependía del orden de los eventos, que podía salir al azar: un rechazo de la ampliación podía dejar la
  ausencia entera rechazada. Ahora cada evento tiene su número de orden por ausencia.
- **Auditoría:** la línea de tiempo (`eventos_de_ausencia`) conserva todos los eventos; solo gana un orden fiable. Sin
  cambios en la cadena HMAC.
- **RGPD y retención:** sin datos personales nuevos; misma retención que la ausencia (se borra con ella, `CASCADE`).
- **Privilegios:** sin cambios.

## 7.21 Demo con 10 años de uso (PENDIENTE 74, 13-12-2026; sin migración)

- **Proceso:** ninguno nuevo. `setup demo` (`python -m app.db.seed`) siembra además la historia de 10 años
  (`app/db/seed_parts/historia/`, contrato en su `LEEME.md`): módulos por dominio, completar huecos por proyecto,
  cliente y persona (`p90_completar`) y relleno genérico de cada tabla (`zz_relleno`). Los flujos y aprobaciones de la
  demo quedan con instancias de cada tipo registrado (medido por `scripts/medir_siembra_demo.py`).
- **Auditoría:** una entrada `SEED_HISTORIA` por módulo en la cadena HMAC (`audit_logs`, recurso
  `historia.<módulo>`, recuento por tabla): rastro de qué se sembró y cuándo, sin una entrada falsa por fila (como la
  siembra base). Exentos del relleno, con motivo: llavero de cifrado, puntos de control de la cadena y permisos de
  purga (inventarlos rompería la verificación o abriría la purga).
- **RGPD y retención:** datos 100 % ficticios (nombres y empresas combinados de listas, correos `@example.com`), solo
  fuera de producción (`exigir_entorno_no_productivo` en la siembra y en `sembrar_historia`). Políticas de retención,
  retenciones legales y purgas sembradas **desactivadas** (no borran ni bloquean la historia).
- **Privilegios:** sin rutas ni guardas nuevas. El relleno no crea superadministradores: las personas que inventa son
  bajas antiguas, inactivas y sin contraseña; las elevaciones (PAM) van caducadas o rechazadas; SSO, claves de API,
  OAuth, webhooks, integraciones, políticas ABAC y reglas SoD, sembradas apagadas o revocadas; las passkeys, exentas.
- **Service desk, conocimiento, CMDB, colaboración y ML (`p63`-`p67`):** los eventos de ticket (bandeja de salida) se
  siembran ya procesados (el trabajador no manda avisos ni webhooks); reglas de escalado y enrutado, bloqueos de
  cambios, automatismos, proveedores de descubrimiento y planes de auditoría, **apagados**; ningún proveedor de IA
  creado (IA agnóstica: el uso cita modelos del catálogo); nada con fecha futura. Los ficheros del gestor documental
  van por `s3_service.file_storage` (almacén de la empresa), ligeros y ficticios. Las transcripciones de reuniones de
  más de un año salen purgadas, como manda su retención.

## 7.22 Contecflow para FDE (PENDIENTE 75, 13-12-2026; migración 313)

Módulo `fde` (docs/FDE.md): el eje de la cuenta desplegada. Cinco procesos lineales nuevos en el catálogo BPM
(`proyectos`), enlazados al módulo y a las capacidades `fde` en `app/core/procesos_de_modulo.py`:

| Proceso | Control | Responsable |
|---|---|---|
| `fde_deployment_onboarding` (alta de despliegue) | credenciales solo como referencia al PAM (422 si parecen un secreto, también en URL y configuración); cada cambio de versión en la cadena (`DEPLOY`) o desde Git | FDE de la cuenta; gestión asigna |
| `fde_value_tracking` (seguimiento de valor) | resultado con responsable del cliente y evidencia enlazada; foto mensual de salud en la cadena (`FDE_SALUD`); alerta `fde_account_red` al líder y a su responsable | FDE líder; responsable del líder |
| `fde_data_onboarding` (incorporación de datos) | fases en orden (422 fuera de orden); la validación la firma un contacto del cliente; cada fase en la cadena (`PHASE`) | FDE; contacto del cliente firma |
| `fde_field_to_product` (del campo al producto) | agrupar y decidir solo con `fde.gestionar`; aceptar enlaza una épica; parches por cliente medidos como deuda de fork | FDE propone; dirección/PM decide |
| `fde_client_stay` (estancias en cliente) | sin solape por persona (409); solo la persona o gestión la cambian; gastos por el código de la estancia | FDE; gestión |

- **Auditoría:** toda escritura en la cadena HMAC (`CREATE/UPDATE/DELETE`, `ASSIGN`, `DEPLOY`, `PHASE`, `FDE_SALUD`);
  sin tablas de historial.
- **RGPD y retención:** `estancias_en_cliente` (persona, fechas y lugar) es tipo de retención y bloqueo legal
  (`app/db/bloqueo_legal.py`, desde `hasta`; bloqueo por estancia, persona o cliente); estancias y asignaciones salen
  en la copia de «mis datos» por su `user_id` (`rgpd_cobertura`). El responsable del cliente es un `client_contacts`
  (su retención, bloqueo y copia de siempre). Las credenciales nunca se guardan.
- **Privilegios:** `fde.trabajo` (internos, solo sus cuentas: 403 `fde_sin_acceso_cuenta`) y `fde.gestionar`
  (dirección y PM: asignaciones, necesidades, validar activos, preparar el perfil); el rol «FDE» y su menú, solo con
  `org.administrar`. 25 rutas de escritura nuevas con guarda (`RUTAS_ESPERADAS` 1604 → 1629).

## 7.23 La IA y las herramientas como coste; tipos de cambio del BCE (PENDIENTE 77, 13-12-2026; migración 320)

Detalle: [PRESUPUESTOS_Y_DIVISAS.md](PRESUPUESTOS_Y_DIVISAS.md) y [BPM.md §24](BPM.md). Sin proceso nuevo: los pasos
van en `budget_management` (`budgets`) y la actualización de divisas sigue en `SIN_PROCESO` con su rutina.

| Control | Cómo se cumple |
|---|---|
| **Coste de IA controlado por proyecto** | `ai_usage_logs.project_id`/`task_id` (migración 320); el real de la partida `ia` es su suma al tipo de su día; lo no atribuido se reparte por horas (`BUDGET_AI_UNATTRIBUTED_RULE`) o no se reparte; el tope diario de gasto de IA (`AI_DAILY_BUDGET_USD`) sigue igual |
| **Coste de herramientas controlado** | licencias, contratos y renting de ALM del ámbito: real en los meses pasados, comprometido en los que quedan, nunca dos veces un mes pagado con un gasto; cada licencia en su `partida_presupuesto` |
| **Semáforo y previsión** | umbral `presupuesto` de Ajustes › Umbrales (una sola fuente); previsión de la IA al ritmo real |
| **Tipos de cambio al día** | BCE diario (trabajo de las 16:30) e histórico; aviso si pasan `EXCHANGE_RATES_STALE_DAYS` días; cada conversión al tipo de su fecha (los meses del plan, al tipo de su mes) |

- **Auditoría:** «Actualizar ahora» y «Cargar histórico» dejan entrada `SYNC` en la cadena HMAC (antes la
  sincronización del BCE no dejaba rastro propio); las plantillas de presupuesto se auditan al crearlas o editarlas
  (`CREATE/UPDATE budget_templates`; antes no); partidas y presupuestos, como siempre. Los tipos del BCE son filas
  globales (sin empresa) que solo escribe el administrador de divisas.
- **RGPD y retención:** sin datos personales nuevos. `ai_usage_logs` ya tenía `user_id` (su retención y copia de
  siempre); `project_id`/`task_id` no identifican a nadie. El proyecto de ejemplo de la demo no contiene personas
  reales (perfiles inventados, correos `@example.com`; vigilado en `tests/test_proyecto_contecflow_demo.py`).
- **Privilegios:** `GET /currency/estado` y `GET /currency/tipos` con `divisas.usar`; `POST /currency/cargar-historico`
  con `divisas.administrar` (como `sync-ecb`); la sección Configuración → Divisas solo con `divisas.administrar`.
  3 rutas nuevas (una de escritura con guarda).

## 7.24 Portal de valor del cliente (PENDIENTE 76 bloques 1-4, 13-12-2026; migración 330)

Detalle: [portal/PORTAL_DE_VALOR.md](portal/PORTAL_DE_VALOR.md) y [BPM.md §25](BPM.md). Tablas nuevas:
`portal_informes_ejecutivos`, `portal_informe_destinatarios`, `portal_aprobaciones`, `portal_pagos`, `portal_votos`
(todas con `organization_id` y RLS). Procesos `portal_client_approval`, `portal_online_payment`,
`portal_executive_report` y `portal_request_voting` en `app/core/procesos_de_modulo.py` (módulos `portal` y `portal-valor`).

| Control | Cómo se cumple |
|---|---|
| **Aprobación del cliente con firma** | motor común (`approval_engine`, aprobador externo «cliente»); firma con nombre, cargo, aceptación, IP e instante (esign); la decisión cierra el paso del motor; sin `can_approve_deliverables` → 403 |
| **Pago online** | pasarela configurable por empresa (`PORTAL_PASARELA_DE_PAGO`), nunca credenciales en código; el doble de pruebas se niega en producción; cada pago con su factura y su usuario |
| **Informe ejecutivo** | IA del catálogo (ruta `portal_valor`, agnóstica, `rgpd_tratamiento.bloqueado` antes); solo se envía lo publicado por el FDE; enlace firmado (JWT con `kid`, empresa e informe) con caducidad `PORTAL_INFORME_ENLACE_DIAS`; PDF vía `s3_service` |
| **Votación** | un voto por usuario y petición; alimenta `fde` necesidades de producto con su peso. Ficha de cada petición (14-12-2026, `GET …/votaciones/{codigo}`, solo lectura): mismo alcance que la lista; horas y coste estimados solo para quien la pidió; nunca quién la pidió ni quién votó |

- **Auditoría:** toda escritura (pedir, firmar, rechazar, pagar, publicar, enviar, votar, ajustes de visibilidad) y la
  descarga del PDF de factura dejan entrada en la cadena HMAC con su actor (interno o del portal); sin tablas de historial.
- **RGPD y retención:** votos, destinatarios, pagos y firmas son datos de usuarios del cliente; entran en la copia de
  «mis datos» por sus columnas de persona (`rgpd_cobertura`) y en la supresión de siempre. Retención
  (`PORTAL_VOTOS_RETENCION_DIAS`, `PORTAL_DESTINATARIOS_RETENCION_DIAS`) y bloqueo legal (`app/db/bloqueo_legal.py`:
  tipos `portal_votos` y `portal_informe_destinatarios`).
- **Privilegios:** el cliente solo ve su empresa y lo que abren `can_view_budget` / `can_approve_deliverables` (404/403);
  el equipo, solo sus cuentas (`fde.trabajo`; todas con `fde.gestionar`). 10 rutas de escritura nuevas del equipo
  con guarda (`RUTAS_ESPERADAS` 1630 → 1646, que suma también 6 de P74); superficie del portal 56 → 65.

## 7.25 Cobros, pagos y conciliación (PENDIENTE 74, 13-12-2026; migración 350)

Detalle: [FACTURACION_COBROS.md](FACTURACION_COBROS.md) y [BPM.md §26](BPM.md). Tablas nuevas `cobros` y `pagos` (con
`organization_id` y RLS); columnas `invoices.importe_cobrado`, `invoices.estado_cobro` y
`subcontractor_invoices.importe_pagado`. Procesos: los de siempre (`invoice_workflow`, `subcontractor_invoice`).

- **Auditoría:** alta, conciliación, deshacer la conciliación y baja de cada cobro o pago en la cadena HMAC (recurso
  `cobros` / `pagos`, nombre = número de factura, importe y medio), además del cambio de estado de la factura.
- **RGPD y retención:** sin datos personales nuevos (solo quién registra o concilia); se conservan con su factura
  (borrado en cascada, conservación fiscal y bloqueo legal de las facturas).
- **Privilegios:** `facturacion.gestionar` (cobros) y `empresa.gestionar` (pagos); segregación de funciones en el pago
  (`factura_subcontrata_misma_persona`, y desde el 25-12-2026 `factura_subcontrata_aprobador_no_paga`); 6 escrituras nuevas contadas en `RUTAS_ESPERADAS`.
- **Demo (sin proceso nuevo):** `historia/p40_finanzas.py` (cobros y pagos de 10 años) y `historia/p986_cobros.py`;
  `historia/p985_ficheros.py` da fichero real a todo documento sembrado, justificantes a gastos y ausencias y enlaza
  tickets con la KB (ver `historia/LEEME.md`).

## 7.26 Portal de servicio: autoservicio, alertas y formación (PENDIENTE 76 bloques 5-7, 13-12-2026; migración 340)

Detalle: [portal/PORTAL_SERVICIO.md](portal/PORTAL_SERVICIO.md), [portal/FORMACION_DEL_PORTAL.md](portal/FORMACION_DEL_PORTAL.md),
[ALMACENAMIENTO.md §5 bis](ALMACENAMIENTO.md) y [BPM.md §27](BPM.md). Tablas nuevas (con `organization_id` y RLS):
`portal_alertas`, `portal_alerta_acuses`, `portal_formacion_asignaciones`, `portal_formacion_reglas`, `portal_papeles`,
`portal_peticiones`, `portal_reservas`, `portal_doc_comentarios`, `portal_integraciones`, `portal_api_claves`,
`portal_primer_acceso`, `portal_push`; columnas nuevas en `training_courses`, `training_enrollments` y
`user_certifications`. Procesos `portal_security_alert`, `portal_training_assignment`, `portal_self_service` y
`local_storage_migration` (módulos `portal`, `portal-alertas`, `formacion-portal`, `portal-autoservicio` y `org`).

| Control | Cómo se cumple |
|---|---|
| **Alerta con aprobación previa (SoD)** | motor común (`approval_engine`, tipo `portal_alerta`) o, sin flujo, `portal.alertas.aprobar`; quien redacta o envía no aprueba (`exigir_que_no_sea_suyo`); sin aprobar no se publica (409); las fuentes CVE/CERT solo crean borradores |
| **Formación publicada con aprobación (SoD)** | quien crea el curso no lo aprueba; sin aprobar no se publica (409) |
| **Aprobación interna del cliente** | pedidos de alta, baja, servicio, horas y bolsas los aprueba otro administrador del cliente (403 `portal_aprueba_otro` a quien pidió) |
| **Integraciones y API** | URL validada (SSRF), webhook firmado con HMAC, secreto cifrado (`TextoCifrado`); claves de API solo con huella, revocables, usan contexto de sistema solo para encontrar la clave |
| **Evidencias** | certificado de SLA con huella SHA-256 auditada; evidencias de alertas y formación descargables por el cliente |
| **Almacenamiento** | todo fichero por `s3_service` con URL firmada; respaldo local con cuota y límites (413/507); migración a S3 verificada por SHA-256 antes de borrar |

- **Auditoría:** cada escritura del equipo y del cliente (acuses, peticiones, decisiones, papeles, reservas,
  comentarios, integraciones, claves, exportaciones, certificados, sesión de demostración) en la cadena HMAC; la
  migración del almacén deja una entrada por empresa.
- **RGPD y retención:** copia y supresión en `cab_service/gdpr.py` vía `portal_servicio/rgpd.py`; retención por ajuste y
  bloqueo legal con los tipos `portal_alerta_acuses`, `portal_formacion`, `portal_formacion_certificados` y
  `portal_doc_comentarios` (registrados en `RETENCIONES`).
- **Privilegios:** `portal.alertas.gestionar` (admin, PM, jefe), `portal.alertas.aprobar` (admin), `formacion.gestionar`
  (admin, RRHH; ya existía) y `clientes.gestionar`; 24 escrituras nuevas con guarda (`RUTAS_ESPERADAS` 1646 → 1670).
  En el portal, papeles `administrador` y `responsable_formacion`.
  Revisión del 14-12-2026 (punto 62): la clave de API del cliente (`X-Api-Key`) autentica como dependencia
  (`get_portal_api_key`, visible en OpenAPI y en `test_route_auth_coverage`); `GET /portal/valor/informe-firmado` es
  ruta pública a propósito (enlace firmado con empresa, informe y huella del PDF; caduca) — rutas anónimas 124 → 126;
  `/fde`, `/formacion-portal`, `/portal-alertas`, `/portal-autoservicio` y `/portal-valor` exentos de ABAC con su
  motivo (capacidad por ruta, SoD en el servicio, acotado por organización y cliente); las 6 decisiones del FDE y los
  portales y la lectura de salud de cuenta FDE clasificadas con su motivo en `scripts/privilegios_clasificados.py`
  (ninguna necesitaba SoD nueva: la petición del portal ya la tenía en el servicio y el resto decide un tercero o el
  propio interesado). El contenido de un curso se sube con tope y tipo real (`app/core/uploads.py`).
- **Demo:** `historia/p72_portal_alertas_formacion.py` (alertas de 10 años con su circuito de aprobación —aprobadas,
  pendientes y una rechazada— y acuses, catálogo de formación con asignaciones en los 4 niveles, avance y
  certificados, papeles, peticiones en todos los estados, reservas, comentarios, integraciones apagadas).

## 7.27 Prueba de volumen ×N (PENDIENTE 79 pieza 1, 13-12-2026; sin migración)

Herramienta de medida, no proceso de negocio: `scripts/datos_de_volumen.py demo|preparar|presupuesto|limpiar` y
`docs/rendimiento/presupuesto.json` (detalle en [RENDIMIENTO.md](RENDIMIENTO.md#prueba-de-volumen-20-años-y-cliente-10-pendiente-79)).

- **Auditoría:** la historia copiada de `audit_logs` se encadena con la misma huella HMAC que la aplicación
  (`cadena_auditoria.encadenar_existentes`); verificada tras multiplicar (`verificar`: 0 roturas en las dos cadenas).
- **RGPD y retención:** trabaja solo sobre una copia en un contenedor propio que borra al acabar; pensado para el
  volcado de la **demo** (personas inventadas). No debe usarse con un volcado de producción: copiaría datos personales
  a un equipo local. Credenciales de la base aleatorias por pasada, en `logs/` (fuera de git).
- **Privilegios:** la API se mide con un rol sin superusuario ni BYPASSRLS (`python -m app.db.rls`), como en
  producción; la contraseña de la persona medida se cambia solo en la copia. Sin rutas nuevas.
- **BPM:** sin procesos nuevos.

## 7.28 Resumen mensual de imputaciones (PENDIENTE 79 pieza 2, 13-12-2026; migración 371)

Rendimiento a 20 años: el panel de dirección (`dashboard/kpis`, `dashboard/projects-health`) y la lista de proyectos
leen los meses cerrados de `resumen_imputaciones_mes`/`_total` (por empresa, proyecto, persona, tarea y mes: horas,
coste, nº de imputaciones y coste convertido a la moneda de la empresa) y suman en vivo solo desde la frontera
(`resumen_imputaciones_estado.hasta`, el mes en curso). Detalle en [RENDIMIENTO.md](RENDIMIENTO.md).

- **Auditoría:** el resumen es un **dato derivado**, no un dato de negocio: se rehace entero desde `imputations` y
  `exchange_rates` (`python -m app.services.resumen_de_imputaciones reconstruir`) y nadie lo edita. Por eso sus
  escrituras **no van a la cadena `audit_logs`**: el rastro está en el cambio de la imputación o del tipo de cambio que
  lo provoca, que ya se audita. La tarea nocturna deja su paso en el registro de trabajos de fondo
  (`trabajos_de_fondo.en_cada_organizacion`, tarea `resumen_imputaciones`).
- **RGPD y retención:** guarda horas y costes por persona (dato personal ya presente en `imputations`), sin texto
  libre. Se borra con la persona, el proyecto o la empresa (`ON DELETE CASCADE`) y se rehace tras cualquier cambio de
  las imputaciones de un mes cerrado (incluido el borrado o la anonimización), en el mismo guardado
  (`app/db/resumen_de_imputaciones.py`). No alarga ningún plazo de retención; el bloqueo legal sigue en `imputations`.
- **Multitenant y privilegios:** las tres tablas llevan `organization_id` y la política RLS `aislamiento_por_empresa`
  (`python -m app.db.rls`); la lectura va por `TenantSession`. Sin rutas ni permisos nuevos. Interruptor
  `RESUMEN_IMPUTACIONES_ACTIVO` (False = todo en vivo, como antes).
- **BPM:** sin procesos nuevos (tarea técnica `resumen_imputaciones_actualizar` del worker, docs/WORKER_TASKS.md).
- **Migración 375 (14-12-2026):** `coste` y `coste_convertido` pasan a decimal exacto (`Rate`, NUMERIC(18,6)), como
  `imputations`; la migración vacía las tablas derivadas y la tarea nocturna o `reconstruir` las rehacen. Sin cambios
  de auditoría, RGPD ni privilegios.

## 7.29 Particionado por tiempo de `security_events` y `ai_usage_logs` (PENDIENTE 79 pieza 3, 14-12-2026; migración 372)

En PostgreSQL las dos tablas pasan a particionadas por año (`app/db/particiones.py`); la decisión tabla a tabla, con
lo medido, en [RENDIMIENTO.md](RENDIMIENTO.md) («particionar / no particionar y por qué»). `audit_logs` **no** se
particiona.

- **Retención:** misma regla que la retención fila a fila (`app/services/retencion.py`), aplicada a una partición
  entera: se separa y se borra (`DETACH` + `DROP`) solo si **todas** sus filas las borraría ya la política activa de su
  empresa (tipos `security_events` por `occurred_at` y `ai_usage_logs` por `created_at`, `RETENTION_MIN_DAYS` como
  siempre). Si una sola fila no vence o la retiene un bloqueo, la partición no se toca y la pasada fila a fila sigue
  como antes. No alarga ni acorta ningún plazo.
- **Bloqueo legal:** se comprueba con `legal_holds` bloqueada en modo `SHARE` en la misma transacción que el `DROP`
  (nadie puede crear un bloqueo entre la comprobación y el borrado); con un bloqueo activo que coincida con una sola
  fila, no se borra la partición (probado a ×10: bloqueo por persona → nada borrado; sin él → borrada).
- **Auditoría:** cada partición borrada deja `RETENTION_PARTITION_DROP` (recurso `retention`, nombre de la partición,
  tabla, filas, rango) en la cadena HMAC de cada empresa afectada, además de la entrada `RETENTION_PURGE` de la pasada
  fila a fila. Los cambios de esquema los hace el dueño de las tablas (`DATABASE_MIGRATIONS_URL`); el rol de la
  aplicación no puede separar ni borrar particiones (probado: «must be owner»). `audit_logs` sigue igual: disparadores
  de inmutabilidad, permisos de purga por empresa y cadena sin tocar.
- **RGPD:** sin datos personales nuevos (IP, agente de usuario y persona de los eventos de seguridad; persona del uso
  de la IA, como antes). La supresión y la anonimización siguen igual (por la tabla madre). Borrar por particiones
  hace que lo vencido desaparezca entero y a tiempo (antes, fila a fila).
- **Multitenant:** la política RLS `aislamiento_por_empresa` de la madre se copia a cada partición (también a las que
  se crean después): leer una partición directamente tampoco se salta el aislamiento (probado con el rol sin
  privilegios: empresa ajena → 0 filas en la madre y en la histórica). Sin rutas ni permisos nuevos.
- **BPM:** sin procesos nuevos (la pasada diaria `app.worker.aplicar_retencion` hace antes el mantenimiento de las
  particiones: crear las futuras y borrar las vencidas).

## 7.30 Auditoría inmutable en bases creadas desde cero (PENDIENTE 79, 14-12-2026)

- **Hallazgo:** las bases nuevas («modelos + `stamp head`», desde el 01-12-2026) nacían sin los disparadores de inmutabilidad de `audit_logs` (migración 199). El informe de cumplimiento (`seguridad_de_cuentas/cumplimiento.py`, `auditoria_inmutable.instalados`) lo habría marcado como no cumplido.
- **Control:** `scripts/migrar.py::_asegurar_lo_que_solo_crean_migraciones` los instala si faltan en cada setup/migrate; si falla, el setup se para. En una base nueva aplica además el particionado de la 372.
- **Auditoría, RGPD y privilegios:** sin datos personales nuevos; se instalan con el dueño del esquema (`DATABASE_MIGRATIONS_URL`).

## 7.31 Migraciones seguras con volumen y mantenimiento de la base (PENDIENTE 79 piezas 6 y 7, 14-12-2026; migración 374)

Vigilante de migraciones (`tests/test_migraciones_seguras_con_volumen.py`), `lock_timeout` con reintentos en
`scripts/migrar.py`, autovacuum por tabla grande (migración 374), `ANALYZE` tras cargas masivas (histórico del BCE y
resumen de imputaciones), reindexado concurrente semanal (`mantenimiento_reindexar`) y tamaño por tabla con aviso de
crecimiento en Ajustes → Estado del sistema. Detalle y medidas en [RENDIMIENTO.md](RENDIMIENTO.md). Solo PostgreSQL;
en SQLite nada de esto hace nada.

- **Auditoría:** nada de esto cambia datos de negocio: parámetros de tablas, estadísticas e índices (estructuras
  derivadas que PostgreSQL rehace igual). Por eso no deja entradas en la cadena `audit_logs`; el reindexado deja su
  resultado (índices, tamaños antes y después, fallos) en el registro del worker, y la 374 queda en `alembic_version`.
- **RGPD y retención:** sin datos personales nuevos; el panel muestra tamaños y filas aproximadas por tabla, no
  contenido. El aviso de crecimiento sirve para revisar la retención o el archivado de la tabla que crece; no borra
  nada. El bloqueo legal no se toca.
- **Privilegios:** `GET /settings/db-growth` solo para el superadmin de plataforma (`require_superadmin`, con empresa
  elegida como cualquier ruta de datos): la base es de todas las empresas y su tamaño por tabla dice cuánto trabajan
  todas; un administrador de empresa recibe 403 y no ve el bloque. El reindexado y el autovacuum usan el dueño del
  esquema (`DATABASE_MIGRATIONS_URL`); el rol de la aplicación no puede hacerlo.
- **Multitenant:** tarea global (`TAREAS_GLOBALES`: mantenimiento de la base entera); sin tablas nuevas.
- **BPM:** sin procesos nuevos (tarea técnica, docs/WORKER_TASKS.md).

## 7.32 Réplica de lectura para BI, informes y exportaciones (PENDIENTE 79 pieza 8, 14-12-2026; sin migración)

`DATABASE_READ_URL` opcional (`app/db/lectura.py`): las rutas pesadas de lectura (panel, OLAP y margen,
rentabilidad, exportaciones de imputaciones, proyectos y recursos) y el motor analítico leen de una réplica de
PostgreSQL si está al día; si no, de la principal. Perfil `replica` en `docker-compose.yml`. Detalle y medidas en
[RENDIMIENTO.md](RENDIMIENTO.md) y [DESPLIEGUE.md](DESPLIEGUE.md) §H.

- **Auditoría:** sin cambios. Lo que estas rutas escriben (la auditoría de la exportación de proyectos, el filtro RGPD
  de la de recursos, los recibos y la auditoría del motor analítico) sigue yendo por la sesión de la petición a la
  principal; la sesión de lectura es `SET TRANSACTION READ ONLY` y corta en el flush (`tests/test_replica_de_lectura_p79.py`
  vigila además que en esas rutas no se audite ni se escriba por ella). En la réplica toda escritura falla.
- **RGPD y retención:** la réplica es una copia física de la misma base: mismos datos personales, misma retención y
  bloqueo legal (un borrado o anonimización en la principal llega a la réplica en segundos; si va atrasada más de
  `DATABASE_READ_MAX_LAG_S` no se lee de ella). Su volumen (`contecflow_postgres_replica_data`) contiene datos
  personales: mismas medidas que el de la principal (acceso, cifrado de disco); no hace falta copiarlo en las copias
  de seguridad (se regenera desde la principal).
- **Privilegios:** la aplicación lee de la réplica con **el mismo rol de aplicación** (`APP_DB_USER`, sin
  superusuario ni `BYPASSRLS`) y la misma empresa en `app.tenant` (las tres capas del filtro de empresa y RLS, con
  el contexto de la petición copiado). Roles y políticas viajan con la replicación física: comprobado en la réplica
  del perfil (626 tablas con RLS y 626 políticas, igual que la principal; la empresa ninguna ve 0 filas). La copia
  inicial (`pg_basebackup`) usa el superusuario de la base (`POSTGRES_USER`) solo por 127.0.0.1 dentro de la red del
  servicio `postgres`, con la regla de replicación que la imagen trae de serie; en otra máquina, un rol aparte con
  solo `REPLICATION` (DESPLIEGUE.md §H). Sin rutas ni permisos nuevos.
- **Multitenant:** misma `TenantSession`; el vigilante `tests/test_multitenant_estructura_2026_11_29.py` no cambia
  (sin SQL a mano: el retraso se mide con `exec_driver_sql` sobre funciones del sistema, sin filas de empresa).
- **BPM:** sin procesos nuevos ni cambiados.

## 7.33 Caliente y frío y reglas de consulta (PENDIENTE 79 piezas 4 y 5, 14-12-2026; migración 373)

Lo terminado hace más de `ARCHIVADO_TRAS_ANIOS` años (proyectos, tareas, tickets y avisos leídos) sale de las listas
por defecto y se ve con el filtro «Archivado» del kit (`app/core/archivo.py`, `FiltroArchivado`). Índices parciales
sobre lo abierto (migración `373_indices_parciales_de_lo_activo`). Toda ruta GET de lista paginada lleva tope de
tamaño (vigilante `tests/test_listas_con_tope.py`). Medidas en [RENDIMIENTO.md](RENDIMIENTO.md), «Caliente y frío».

- **Auditoría:** sin cambios. Archivar es un filtro de lectura: no cambia, mueve ni borra filas, así que no hay nada
  que encadenar; la migración solo crea índices.
- **RGPD y retención:** sin cambios. Lo archivado sigue en la base con la misma retención y bloqueo legal
  (`app/db/bloqueo_legal.py`); los derechos del interesado (acceso, exportación, olvido) lo siguen encontrando porque
  no usan estas listas. «Archivado» no es borrado ni anonimización.
- **Privilegios:** sin rutas ni permisos nuevos. `archivo=archivados|todos` aplica después del ámbito de siempre
  (empresa, RLS, permisos por proyecto, ABAC): no deja ver nada que no se viera antes
  (`tests/test_archivo_caliente_frio.py::test_otra_empresa_no_ve_lo_archivado_ajeno`). Los topes de `page_size` /
  `limit` nuevos solo rechazan (422) tamaños por encima de 200 (o de `LIST_MAX_ROWS` en `/clients`).
- **Multitenant:** las condiciones de los índices parciales son SQL de esquema en los modelos (añadidos a
  `SQL_A_MANO_PERMITIDO` con su motivo); no leen filas de empresa.
- **BPM:** sin procesos nuevos ni cambiados.

## 7.34 Plataforma de rendimiento con la demo de 10 años (PENDIENTE 78, 13-12-2026; sin migración)

Detalle medido: [RENDIMIENTO.md](RENDIMIENTO.md).

- **Auditoría:** sin escrituras nuevas (parámetros de PostgreSQL, compresión, cabeceras, valores de react-query); el
  `ANALYZE` tras la siembra no cambia datos.
- **Multitenant:** la caché común (`app/core/cache_compartida.py`) lleva siempre la empresa en la clave (`None` solo
  para datos de plataforma) y se invalida por empresa; con test que comprueba que no se cruzan empresas.
- **RGPD y retención:** `Cache-Control: no-store` por defecto en `/api/` (antes sin cabecera: un proxy o la caché del
  navegador podían guardar datos personales). La caché común es una copia temporal con TTL obligatorio de lo que la
  persona ya puede leer; lo que dependa de permisos va en la clave. Sin datos ni plazos nuevos de retención.
- **Privilegios:** sin rutas ni permisos nuevos.
- **BPM:** sin procesos nuevos ni cambiados.
- **14-12-2026, export de imputaciones** (`get_imputations_for_export`): carga anticipada de persona, proyecto y
  tarea; mismas filas, mismo alcance (admin/hr todas, el resto las suyas; RLS de la empresa) y mismas columnas de
  coste solo para admin/hr. Sin escrituras, datos ni retención nuevos; sin rutas ni permisos nuevos.
- **14-12-2026, rentabilidad de la cartera** (`evm_service.precargar`, `/profitability/summary` y `/projects`, panel
  de finanzas): lectura en bloque de lo mismo que antes se leía por proyecto, con la sesión de lectura (RLS de la
  empresa) y la misma guarda (`finanzas.gestionar`). Sin escrituras, datos, retención, rutas ni permisos nuevos.
- **14-12-2026, demo:** las peticiones de campo (FDE) se siembran con explicación, justificación y área; datos
  ficticios, solo con `setup demo`.

## 7.35 «Del ticket al PR»: solo el proveedor de IA de la propia empresa (revisión multitenant, 15-12-2026; sin migración)

- **Multitenant:** revisión de aislamiento del módulo y de los últimos cambios (precarga de rentabilidad, export de
  imputaciones, `consultas_lentas`). Hallazgo corregido: la clave del proveedor global o del `.env` (de todas las
  empresas) podía entrar en el contenedor del agente, cuya imagen y salidas elige la empresa. Ahora solo el de la
  empresa (`ticket_pr_modelo_compartido`), salvo `TICKET_PR_ALLOW_SHARED_AI_PROVIDER`. Sin fugas en rutas por id,
  repositorios, credenciales Git, segundo plano ni sandbox; la precarga y el export van por la sesión con RLS;
  `pg_stat_statements` solo lo lee el operador (script), no ninguna ruta de empresa.
- **Auditoría:** el rechazo queda como fallo de la ejecución con su código, como el resto (`TICKET_PR_FAILED`).
- **RGPD y retención:** sin datos ni plazos nuevos.
- **Privilegios:** sin rutas ni permisos nuevos; un ajuste de plataforma nuevo (`.env`).
- **BPM:** `ticket_to_pr` no cambia de pasos (nota en BPM.md).
- **Los dos bajos, cerrados el mismo día:** la prueba de conexión enseña a la empresa solo sus ejecuciones activas
  (antes, los agentes de todas en el anfitrión común), y cada ejecución tiene su propia red de salida (antes, la
  `bridge` común a los proxies de todas las empresas); con una red fijada por el operador se respeta la suya.

## 7.36 UAT completo, pruebas extremo a extremo y enlaces de S3 por la API (15-12-2026; sin migración)

- **UAT** (`docs/uat/`) y **pruebas extremo a extremo** (`e2e/`, `scripts/e2e.py`, `scripts/uat_cobertura.py`): solo
  documentación y herramientas de prueba, sin rutas ni datos de la aplicación. La copia de las pruebas es efímera
  (contenedor con datos en tmpfs, borrado al terminar), con datos ficticios de la demo y sin claves de IA, Redis ni
  almacén de la instalación: no trata datos personales reales. Los informes van fuera de git (`e2e/resultados/`).
  La API de la copia entra con el rol sin privilegios, así que las pruebas ejercen RLS y las guardas reales.
- **Privilegios:** la matriz rol × pantalla del UAT se genera de `navegacion.ts` + `capacidades.py` (las mismas
  fuentes que aplican el permiso); el flujo `test_01_accesos_por_rol` comprueba en el navegador que cada rol abre lo
  suyo y recibe «Acceso denegado» en lo ajeno.
- **Documentos con S3:** `GET/HEAD /documents/file/{clave}` sirve ahora también ficheros de S3 (antes solo de disco).
  Sin permiso nuevo: token corto de un fichero o sesión con acceso al documento, marca de agua por clasificación y
  `log_document_download` en la cadena común, como antes. Mejora: el navegador ya no recibe enlaces firmados del
  almacén (que saltaban esas comprobaciones durante su vigencia de `S3_URL_EXPIRATION_HOURS`), salvo
  `AWS_S3_DESCARGA_DIRECTA`. CSP: `frame-src 'self' blob:` (solo el propio origen y objetos creados por la página).
- **Gantt, paneles y textos:** sin datos ni permisos nuevos (menos datos por petición en el Gantt de todos los
  proyectos). Dos textos dejaban ver nombres técnicos (regla «nunca identificadores en pantalla»): corregidos.
- **RGPD (formación):** `GET /training/enrollments` exponía a cualquier empleado las inscripciones de toda la
  empresa (nota y resultado son datos personales). Ahora, sin `formacion.responsables`, se acota a las propias
  (`test_un_empleado_solo_ve_sus_inscripciones`). La exportación del UAT deja fuera las notas internas de los casos.
- **Ficha de aprobaciones** (`GET /approvals/requests/{id}/detail`): solo lectura, sin datos nuevos. Privilegios:
  la ve quien la pidió, quien interviene en algún paso (también por delegación) y `aprobaciones.administrar`; al resto
  404 (no revela que existe). Muestra nombres de personas (los mismos que ya enseña la bandeja) y datos de la entidad
  que quien aprueba necesita para decidir; ningún identificador. Decidir desde la ficha usa el mismo
  `POST /requests/{id}/decide` (SoD, auditoría en la cadena y rastro financiero, como antes).
- **Ficha de procesos** (`GET /bpmn-instances/{id}`, Bandeja de entrada → «Procesos»): solo lectura, sin tablas ni
  datos nuevos. Privilegios: el detalle y el listado de instancias, que cualquier interno con `bpm.usar` veía enteros
  (variables incluidas, que pueden llevar datos personales), ya solo los ven `bpm.gestionar`, quien la inició y quien
  tiene, hizo o puede completar uno de sus pasos (`bpmn_engine.puede_ver`); al resto 404. Las variables se muestran
  legibles y sin identificadores (personas por su nombre; ids sin persona y claves `*_id` fuera). Completar desde la
  ficha usa el mismo `POST /bpmn-instances/{id}/steps/{step}/complete` (segregación y auditoría `COMPLETE` en la
  cadena, como antes). RGPD y retención: las mismas variables de siempre (copia y supresión en `bpmn_gobierno`).
- **Demanda (mínimo privilegio):** lista, métricas, ficha y verificación del historial se acotan con una sola regla
  (`app/services/demanda/visibilidad.py`): `demanda.gestionar`, quien la pidió o registró, y quien es o fue responsable
  de un paso; al resto 404. Antes, cualquier interno veía todas (pueden llevar datos personales e importes). Consultas
  fijas, no por expediente (`test_las_consultas_no_dependen_del_numero_de_expedientes`).
- **Privilegios en pantalla:** ocho pantallas ofrecían acciones que la API rechazaba; ahora usan la misma capacidad que
  su ruta. La guarda sigue en la API: esto no cambia quién puede hacer qué. El resumen de firma electrónica
  (`GET /esign/summary/stats`) deja de revelar el volumen de solicitudes ajenas.
- **Wiki** (`PATCH /epics/wiki/pages/{id}/task`, `proyectos.dirigir`): guarda una casilla; rastro en la auditoría común
  de escrituras; no crea versión porque el texto no cambia. **Riesgos** (`GET /risks/all/scale`): solo la escala, sin datos.
- **360°:** el umbral de anonimización (protección de quien evalúa) se aplica tal como se fijó, entre 1 y 20.
- **Retención y bloqueo legal:** sin cambios.
- **BPM:** sin procesos nuevos de negocio; el proceso de aprobación es el mismo, ahora con su circuito visible al
  decidir (`docs/APPROVAL_ENGINE.md`, «Ficha de una solicitud»). La aceptación de una versión (UAT) es parte del proceso de versión
  (`docs/seguridad/ciclo_de_desarrollo_seguro.md` §2), no un proceso de la aplicación.
- **Integridad de la demanda:** en PostgreSQL el bloqueo de la fila descartaba los cambios pendientes (datos de la
  solicitud y estado al ponerla en espera, pedir información, resolverla o ejecutarla), aunque la transición sí
  quedaba en el log: expediente y log podían no coincidir. Corregido en `app/db/bloqueo_de_fila.py`, único sitio
  permitido para bloquear filas (vigilante `tests/test_bloqueo_de_fila.py`). Sin cambio en el proceso ni en permisos.
- **Carpetas sin herencia:** al cortar la herencia, quien la corta recibe una concesión de administración explícita
  (auditada, `GRANT` con motivo `corta_la_herencia`) si se quedaba sin acceso; nadie más gana nada. Se puede quitar.
- **Disponibilidad:** con la cola caída, el primer intento falla en 1 s y no se repite hasta pasado el plazo
  (`CELERY_SEGUNDOS_SIN_COLA`). Las bandejas (`automations`, tickets) no pierden eventos; los webhooks que no se
  pueden encolar se registran en el log, como antes.
- **Reglas de auditoría de la empresa** (`PATCH /auditorias/configuracion/planificacion`, `auditorias.administrar`,
  misma ruta): eficacia diferida, firma, independencia y segregación de formularios. Aflojar una segregación es
  una decisión de control: cada cambio queda en la cadena de auditoría con el antes y el después. El proyecto de las
  acciones se comprueba que es de la empresa. Sin datos personales nuevos ni cambios de retención.
- **Exactitud del coste (control):** el resumen mensual de imputaciones podía quedar incompleto con una frontera que no
  era suya y el panel daba menos coste que la rentabilidad. `descuadre` compara imputaciones, horas e importe con el
  resumen en cada actualización (arranque y tarea periódica), lo deja en el log y lo rehace. Es un dato derivado: no se
  toca ninguna imputación ni la auditoría.
- **Caché del margen, los KPIs del BI y el valor ganado:** por empresa y día, con la guarda de la ruta siempre antes; solo
  cifras de proyectos y clientes, sin datos de personas.
- **Riesgo, valor ganado, agentes, procesos y margen:** mismas cifras, mismas guardas y mismo filtro de empresa; solo
  cambia cuántas consultas hacen. Las alertas de riesgo leen la misma fuente única, en bloque.
- **Arranque y selector del superadministrador:** sin datos, permisos ni retención nuevos. La API sigue respondiendo 409
  sin empresa elegida; solo deja de abrirse la ventana por peticiones que nadie ha hecho.
- **Informes programados (facturación):** los destinatarios se validan al crear y al editar (un solo criterio,
  `topes_de_texto.es_correo`). A quién se puede enviar no cambia.
- **Fechas de las tareas programadas:** `en_cada_organizacion` publica la zona de cada empresa, así que plazos, avisos
  y vencimientos se calculan con su día y coinciden con lo que ve en pantalla. Sin datos, permisos ni retención nuevos.
- **Almacén local:** mientras no acaba la primera medida de la carpeta, la cuota total no se puede comprobar y el
  fichero entra; el límite por fichero se aplica siempre. Solo afecta a instalaciones sin S3 (pruebas y demo).


## 7.37 Rendimiento de pantallas y ticket automático por versión (PENDIENTE 81, 16-12-2026; sin migración)

- **Vulnerabilidades (ticket automático):** un ticket por producto y versión. **Auditoría:** un registro por hallazgo en
  la cadena común, como antes; el comentario en un ticket reutilizado es interno (no lo ve el cliente). **BPM:**
  `software_vulnerability_management`, [BPM.md](BPM.md) §29. **Riesgo:** 20 853 tickets en una noche tapaban los
  importantes y retrasaban los avisos; ese riesgo operativo queda tratado.
- **`GET /planning/gantt`** (nueva, lectura): mismo permiso que leer tareas (ABAC) y mismo alcance que la lista; con
  proyecto, 404 si la persona no lo ve. Datos que ya daba `/tasks`, en menos campos. Sin identificadores en pantalla.
- **Plan de un proyecto:** mismas fechas; solo se escriben las filas que cambian (dato derivado, sin auditoría por tarea).
- **Mi departamento, reuniones, lecciones y avisos:** mismos datos, permisos y cifras con menos consultas.
- **RGPD y retención:** sin datos personales nuevos ni plazos distintos.

## 7.38 Manual de usuario y formularios con campos en blanco (PENDIENTE 82, 16-12-2026; sin migración)

- **Manual (`/ayuda`):** contenido estático del frontend; sin rutas de API, tablas ni escrituras, así que no añade
  auditoría ni proceso. **Privilegios:** cada página sigue la capacidad de su pantalla; el texto no contiene datos.
  **RGPD:** las capturas salen de la demo (personas ficticias). La traducción envía al proveedor elegido solo el texto
  del manual; sin datos personales, clientes ni secretos.
- **Manual del cliente (`/portal/ayuda`):** se abre sin sesión a propósito. Solo enseña las páginas escritas para el
  cliente; las internas no se listan ni se abren por su dirección. No llama a la API.
- **Facturable por defecto:** decide el proyecto y la persona puede cambiarlo; la corrección posterior se audita como
  antes. **Riesgo tratado:** trabajo de cliente sin facturar por un olvido. Un cliente interno nunca nace facturable.
- **Referencias opcionales en blanco** (`app/db/referencias_vacias.py`): se guardan como «sin referencia» en todos los
  modelos. No relaja ninguna regla: las obligatorias siguen fallando y las que no existen dan 409.
- **Horas:** se guarda lo escrito (centésimas). **Riesgo tratado:** horas perdidas o no registradas sin saberlo, con
  efecto en nómina, coste y factura. Los controles (tope diario y semanal, cierre de periodo, horas extra, aprobación por
  otra persona) no cambian; la auditoría del alta, tampoco.
- **Privacidad corregida:** la persona evaluada recibía de la API el nombre y las respuestas de sus compañeros (evaluación
  360) y borradores sin enviar; ahora lo de compañeros y equipo le llega anónimo y sin nota. La encuesta del portal decía
  ser anónima y guarda el contacto: el texto dice ahora la verdad en los 8 idiomas. Sin cambios en retención.
- **Privilegios:** ninguna guarda del servidor se relaja, salvo `GET /expenses/export`, que pasa de los responsables a
  toda persona con gastos y **solo entrega los suyos** a quien no es responsable. `/performance-reviews` se abre a la
  plantilla (no a externos), acotada a lo propio en el servidor; `/automations` pide `automatizacion.gestionar`. Los
  botones de casos de prueba, proyectos, cambios, problemas y artículos siguen la capacidad de su ruta.
- **Cifras veraces:** el resumen ejecutivo sin IA no cuenta como cero una métrica sin certificar. **Riesgo tratado:**
  decidir con un dato falso.
- **Auditoría:** reabrir desde el portal deja el mismo historial y rastro que por correo; rechazar una aprobación lleva
  siempre motivo; rehacer un informe ejecutivo retirado queda como `generate` sobre el mismo código; el inicio y el fin
  de las llamadas, como antes (registro propio del chat). El aviso de llamada respeta el silencio de cada persona.
- **Segregación y control:** `/meet` se saltaba la cuota de llamadas y el permiso de llamar a clientes; ya no.
- **BPM:** [BPM.md](BPM.md) §30.

## 7.39 Pantallas lentas con 10 años de datos (PENDIENTE 86, 16-12-2026; sin migración)

- **Cifras:** las mismas, comprobadas respuesta a respuesta; en el desglose del margen, hasta 1 céntimo en importes acabados en
  medio céntimo exacto. **Riesgo tratado:** decisiones sin datos porque la pantalla no llegaba a abrirse.
- **Datos guardados un rato:** las listas de presupuestos y la rentabilidad de la cartera van a la caché común con la
  empresa en la clave y 60 s de vida (`PANEL_CACHE_TTL_S`); no salen de la empresa. Sin datos personales nuevos; la
  retención no cambia.
- **Privilegios:** las mismas guardas, antes de mirar la caché. `GET /skills/users` (lectura nueva) pide
  `competencias.usar` y da, de cada persona, habilidad y nivel: lo que la pantalla ya pedía persona a persona.
  `GET /budgets/names` pide `presupuestos.gestionar`, como la lista, y da menos campos.
- **Multitenant:** las lecturas en lote siguen con el filtro de empresa y RLS; el vigilante, en verde.
- **Auditoría y BPM:** solo lectura, sin escrituras ni pasos nuevos ([BPM.md](BPM.md) §31).

## 7.40 Todo se abre, se edita y se enlaza (PENDIENTE 88, 17-12-2026; sin migración)

Fichas y edición en pantalla de lo que ya se guardaba. Rutas nuevas (`/api/v1`), todas acotadas a la empresa activa:

| Ruta | Guarda | Auditoría |
|---|---|---|
| `PATCH /portal/uat/{uat_id}`, `PATCH /portal/documents/{doc_id}` | `clientes.gestionar` | Sí. De las credenciales de prueba consta que cambiaron, no su valor |
| `PATCH /enterprise/subcontractors/assignments/{id}`, `PATCH /enterprise/subcontractors/{sub}/timelogs/{log}` | `empresa.gestionar` | Sí, antes y después |
| `PATCH /suppliers/usage/{uid}` | `proveedores.gestionar` | Sí |
| `PATCH` y `DELETE /supplier-portal/reports/{rid}` | `proveedores.portal`, solo informes de su proveedor | Sí, marcada como hecha desde el portal |
| `GET /expenses/{expense_id}` | `gastos.trabajar`: el propio, o cualquiera si se gestionan | Lectura |
| `PATCH /projects/{id}/phases/{phase_id}`, `PATCH /templates/{id}`, `PATCH /epic-dependencies/{id}` | `proyectos.dirigir` | Sí |
| `GET /risks/all/one/{id}`, `GET /changes/all/one/{id}`, `GET /deliverables/all/one/{id}` | Sesión y proyecto visible | Lectura |
| `PATCH` y `DELETE /cab/windows/{id}` | `cab.administrar` | Sí; con cambios programados no se borra (409) |
| `GET /epics/wiki/pages/{id}/versions/{n}` | Sesión y página visible | Lectura |
| `PATCH /performance/cycles/{id}` | `evaluaciones.gestionar` | Sí |
| `PATCH /certificaciones/evidencias/{id}` | `certificaciones.gestionar` | Sí; las medidas por la plataforma no se editan (409) |
| `GET /sd/status-page/components/{id}/incidents` | `sd.gestionar` | Lectura |
| `GET` y `PATCH /sd/major-incidents/{id}` | Leer, sesión con su alcance de tickets; cambiar, `sd.administrar` | Sí, antes y después |
| `DELETE /sd/problems/{pid}/link-ticket/{tid}` | `sd.administrar` | Sí |
| `GET /sd/tickets/{id}/time-logs`; `PATCH` y `DELETE …/{log}` | `sd.trabajar` y ver el ticket; corregir, el autor o `sd.administrar` | Sí; lo pasado a partes no se toca (409) |
| `PUT /sd/kb/corrections/{id}` | `sd.completo` y poder publicar | Sí |
| `GET /sd/cmdb/{id}/detail`, `GET /cmdb/zonas/{codigo}/cis` | El alcance de la lista de CI; `cmdb.zonas` | Lectura |
| `POST /sd/cmdb/{id}/merge` | `cmdb.administrar` | Sí, en los dos elementos |
| `DELETE /currency/rates/{id}` | Solo los propios de la empresa; los comunes, 403 | Sí, con el valor borrado |
| `PATCH /formacion-portal/asignaciones/{clave}` | `formacion.gestionar` | Sí, con el plazo anterior |
| `POST` y `PATCH /sd/problems` al pasar a error conocido | `sd.administrar`, como antes | Sí, también el error conocido que se publica |
| `GET /pir?cerrado_desde=` | `pir.ver`, con el alcance de siempre | Lectura |
| `PATCH /git/pull-requests/{id}`, `PATCH /git/deployments/{id}` | `tareas.gestionar` | Sí: la tarea de antes y la de ahora |
| `PATCH /scenarios/{id}` | `recursos.gestionar` | Sí; borra el resultado calculado |
| `PATCH /bi/alerts/custom-metrics/{key}` | `bi.usar` | Sí |
| `DELETE /bi/governance/field-sensitivity/{id}` | `bi.administrar` | Sí; los campos del catálogo no se quitan |
| `GET /governance/prompts/de-serie` | `ia.administrar` | Lectura |
| `PATCH` y `DELETE /email/templates/{id}` | `cab.gestionar` | Sí |
| `PATCH` y `DELETE /collaboration/retention/{id}` y `/collaboration/webhooks/{id}` | `colaboracion.administrar` | Sí, en el registro del chat |
| `PATCH /collaboration/integrations/{id}` | `colaboracion.usar` | Sí, en el registro del chat; nunca el token |

- **Auditoría añadida a lo que ya existía:** hitos, contratos y obligaciones de ingresos, miembros del proyecto, estado de
  las incidencias de prueba, canales del chat, campos personalizados e instrucciones del asistente. Corregir o borrar una
  versión del **coste de una persona** guarda quién, de quién y qué campos, **no los importes**: son salarios.
- **Controles nuevos:** el importe o porcentaje de un hito no cambia con la aprobación pedida, aprobado o facturado (400);
  el cliente, el tipo y el inicio de un contrato, solo en borrador (409); una sesión de prueba o un documento firmado por
  el cliente no se toca (409); un consumo no se corrige con su estado de cuenta cerrado; un parte de subcontrata, ni si se
  facturó ni si no es manual. **Riesgo tratado:** cambiar lo aprobado o firmado sin que nadie lo vuelva a ver.
- **Privacidad:** el portal del cliente recibe ahora la **descripción de los entregables**; la de los hitos no se envía,
  porque puede ser texto interno. En sus solicitudes el cliente ve quién las pidió y quién las aprobó. Las incidencias de otras
  personas quedan en texto. La evaluación 360 se abre con el mismo anonimato. Sin datos personales nuevos.
- **Enlaces de seguimiento** (públicos): ya existían por API; ahora se crean, copian y revocan en el portal de clientes con
  `clientes.gestionar`. Mismo alcance y caducidad.
- **Retención:** una política del chat por equipo o canal exige elegir cuál. **Defecto corregido:** se guardaba sin destino y no
  borraba nada. El alcance de un bloqueo legal se ve y no se modifica.
- **Secretos:** guardar una integración sin escribir el token conserva el guardado (antes lo borraba).
- **Alcance que cambia:** los **problemas** los ve toda la empresa; antes, solo si tenían responsable, proyecto o elemento de la
  empresa. Ninguno sale de ella y cambiarlos sigue en `sd.administrar`. No pongas en un problema datos que no pueda leer toda
  la empresa.
- **Fusión de CI:** no se deshace. El duplicado queda retirado y los dos historiales lo dicen, así que se puede reconstruir a mano.
- **Privilegios:** ninguna guarda se relaja. Quien puede ver y no gestionar abre la ficha en solo lectura. Los enlaces
  solo salen a quien puede abrir el destino.
- **BPM:** [BPM.md](BPM.md) §32.

## 7.41 Paneles al instante mientras nada cambie (PENDIENTE 87, 17-12-2026; migración 376)

- **Cifras:** las mismas, comparadas respuesta a respuesta. **Riesgo tratado:** decidir con un dato viejo. Lo guardado solo
  pasa del minuto si nadie ha escrito en ninguna de las tablas que leyó, y nunca de una hora.
- **Datos guardados:** en Redis, con la empresa en la clave: la respuesta del panel (como antes) y la hora del último cambio
  de cada tabla (nombre de tabla y hora, sin datos ni personas; caduca en dos días). La previsión de recursos lleva nombre,
  departamento y carga de cada persona; caduca en una hora como mucho. Sin datos personales nuevos.
- **Derechos de las personas:** quien limita o retira el consentimiento para la analítica se quita al responder, después de
  leer la caché: el efecto es inmediato.
- **Privilegios y multitenant:** las mismas guardas, antes de mirar la caché. El cambio de una empresa no toca lo guardado de otra.
- **Automatizaciones:** el aviso lleva el código y el nombre de lo que disparó la regla, a los mismos destinatarios.
- **Migración 376:** vacía y rehace datos derivados; no toca imputaciones. Reversible.
- **Auditoría, retención y BPM:** sin escrituras de negocio, plazos ni pasos nuevos.

## 7.42 Facturas rectificativas (PENDIENTE 85, 17-12-2026; migración 377)

- **Proceso:** pasos 6 y 7 de [BPM.md §26](BPM.md), dentro de `invoice_workflow`. Detalle: [FACTURACION_COBROS.md](FACTURACION_COBROS.md).
- **Control:** una factura emitida no se toca; se corrige con otro documento enlazado, con motivo y serie propia. No se
  rectifica más de lo facturado, ni dos veces a la vez, ni con fecha de un mes cerrado.
- **Privilegios:** `facturacion.gestionar`, como el resto de la factura. La aprobación de facturas se aplica también aquí.
- **Auditoría:** alta, cambios, emisión, compensación y devolución en la cadena HMAC.
- **RGPD y retención:** copia los datos del cliente que ya están en la original, sin datos nuevos; misma conservación fiscal.
- **Terceros:** a Xero y QuickBooks, los mismos datos que una factura, como nota de abono.
- **Riesgo abierto:** la validez fiscal en cada país la confirma la asesoría; no hay envío a la Agencia Tributaria.
- **Cierre de periodos:** apuntar cobros y rectificar no exige reabrir el mes; importes, fechas y líneas siguen cerrados.

## 7.43 Restos del manual (PENDIENTE 84, 17-12-2026; sin migración)

- **Grupos de Entra (`GET /enterprise/sso/{id}/groups`):** lee de Microsoft Graph solo el identificador y el nombre de
  los grupos, con las credenciales del propio proveedor SSO; no guarda nada ni lee miembros. Necesita en Entra el
  permiso de aplicación `GroupMember.Read.All` (el mínimo para listar grupos). Privilegio: `empresa.administrar`, como el
  resto del SSO. El cambio del mapeo de roles se audita como hasta ahora (`sso_configs`, UPDATE).
- **Explicar acceso por permiso:** misma decisión que la guarda (`capacidades.tiene`, elevaciones incluidas) y, en la
  llamada que abre el permiso, políticas ABAC y matriz GRC. Privilegio: `gobierno.administrar`; solo gente de su empresa.
  Lectura: no escribe ni audita.
- **Entornos de CI:** una sola clave por entorno (`production`, `staging`, `test`, `development`, `dr`); los de la
  empresa se quedan como están. Las filas antiguas se normalizan en la migración 378 (PENDIENTE 90).
- **Formación:** no se inscribe dos veces a la misma persona en un curso sin terminar (409). Repetir uno terminado sí.
- **RGPD y retención:** sin datos personales nuevos. Los nombres de los grupos de Microsoft se leen al abrir la
  pantalla y no se guardan.

## 7.44 Ediciones del servidor con su pantalla (PENDIENTE 90, 18-12-2026; migración 378)

Cada ruta que el servidor dejaba editar sin pantalla tiene ahora pantalla, o se explica por qué no la necesita
(`tests/test_todo_lo_editable_tiene_pantalla_2026_12.py`, sin ningún hueco). Lo que cambia en control y auditoría:

- **Tareas recurrentes (`/activity/recurring-tasks`):** la lista enseñaba las reglas de toda la empresa a cualquier
  sesión, también a subcontratados. Ahora la lista exige `colaboracion.usar`; crear, editar y borrar
  `colaboracion.gestionar`, y editar pasa por ABAC como borrar. Las tres escrituras se auditan (antes, ninguna).
  Proyecto y responsable tienen que ser de la empresa.
- **Facturas recurrentes (`/bookings/recurring`):** pasan de `reservas.*` a `facturacion.gestionar`, porque emiten
  facturas. Nueva baja (las facturas ya emitidas se quedan). Alta, cambio y baja se auditan, con importe, IVA, moneda
  y fechas validados.
- **Orden del sprint:** la ruta no comprobaba que el sprint fuera del proyecto ni de la empresa. Ahora responde que no
  existe.
- **Permisos por proyecto:** un nivel desconocido da 400 y el cambio de nivel se audita (`UPDATE_PERMISSION`).
- **Chat:** el espacio de trabajo pasa a `colaboracion.administrar`. Los ajustes de retención se validan (los meses
  por defecto no superan el tope) y se auditan. El borrador se guarda por conversación y persona, y se borra al enviar.
- **Multicanal:** la configuración ya no devuelve el secreto de la entrada de correo.
- **Aprovisionamiento del catálogo:** solo para un servicio de la empresa y con pasos conocidos. Se audita. El paso
  «asignar grupo» solo asigna grupos de la empresa del ticket. Ejecutarlo a mano sobre un ticket (`sd.administrar`)
  exige que el ticket venga de ese servicio (422 si no) y se audita como `EXECUTE` con el tipo y el resultado de cada
  paso, sin su configuración (puede llevar credenciales).
- **Flujos de automatización de facturación y reintentos por paso:** estados y topes validados; auditados. La lista
  de todos los flujos (Enterprise → Webhooks) ejecuta, enseña el historial y borra solo flujos de la empresa (404 si
  no); ejecutar (`EXECUTE`) y borrar (`DELETE`) quedan en la auditoría. Antes, ninguna de las dos dejaba rastro y el
  historial de un flujo ajeno devolvía una lista vacía.
- **BI:** las entregas programadas ya no devuelven las URL de webhook. La incrustación valida los orígenes, para que no
  se cuele nada en la cabecera CSP; el secreto del SSO externo no se vuelve a enseñar; los cambios se auditan.
- **Análisis de contrato con IA:** se enlaza con un contrato de la empresa (422 si es ajeno). El enlace se audita y
  queda vacío si se borra el contrato (`ON DELETE SET NULL`).
- **BPM:** sin procesos nuevos. Las facturas que emiten las facturas recurrentes siguen `invoice_workflow`.
- **RGPD y retención:** sin datos personales nuevos. El borrador del chat es texto de la propia persona: se borra al
  enviarlo.

## 7.45 Asistente único del portal (PENDIENTE 91, 21-12-2026; sin migración)

Los tres asistentes del portal («Pregunta a tu cuenta», la pestaña «Asistente» de Soporte y la burbuja de IA) pasan a
ser uno: icono en la barra superior y `POST /portal/asistente` (detalle en
[portal/PORTAL_DE_VALOR.md §8](portal/PORTAL_DE_VALOR.md)). Se retiran 10 rutas (`/portal/valor/asistente*`,
`/sd/portal-assistant/*`, `/portal/ai-chat*` y `/portal-ai/chat`) y sus entradas de catálogo GRC, ABAC, auditoría de
escrituras y procesos de módulo.

- **Privilegios:** solo la sesión del portal (`get_current_client`); nada del equipo. Datos solo de su empresa y de sus
  proyectos asignados: sesión, propuesta o respuesta ajena = 404 (o conversación nueva). Herramientas de la cuenta con
  política en `POLITICAS_DEL_PORTAL` (falla cerrado; la nueva `cuenta_proyectos` no necesita permiso especial). Sin
  `can_view_budget` no hay gasto ni facturas; sin `can_request_changes`, no se propone petición. Nada se crea sin que
  el cliente confirme (`sd_portal_assistant_actions`, con caducidad); confirmar dos veces da 409. Gobierno de IA:
  el módulo `portal_ai` apagado deja el asistente en 403. `privilegios_clasificados.py`: la confirmación nueva sustituye
  a las dos antiguas (no hay solicitante humano).
- **Auditoría (cadena HMAC, `audit_log`):** `ASK` por pregunta y `RATE` por valoración, recurso `portal_asistente`,
  actor el usuario del portal. Se guarda el motor, la intención, las herramientas, el tipo de propuesta y cuántas citas
  y artículos hubo (PENDIENTE 93: antes «fuentes»); **ni la pregunta ni el comentario**. Proponer, confirmar y descartar se auditan como antes
  (`PORTAL_ASSISTANT` y `portal_asistente_cuenta`). Las solicitudes y peticiones creadas siguen su proceso.
- **RGPD:** la conversación (texto de preguntas y respuestas, fecha) está en `ai_client_chat_sessions` y
  `ai_client_chat_messages` (antes las usaba solo la burbuja y **no entraban** en la copia ni en la supresión del
  usuario del portal: hueco cerrado). Ahora `cab_service/gdpr.py` las incluye en la copia (`portal_assistant`) y las
  borra en la supresión, salvo las retenidas por bloqueo legal (tipo `ai_client_chats`). Las valoraciones van a
  `ai_answer_feedback`. PENDIENTE 93: el asistente hace UNA llamada a la IA por pregunta (ruta `portal_valor`, con
  `rgpd_tratamiento.bloqueado` y el proveedor de la propia empresa) y la IA ya **no recibe datos** del cliente (ni de
  su cuenta, ni tickets, ni artículos): solo la pregunta, los últimos turnos y el catálogo de servicios visible; los
  datos los enseña el servidor. La documentación se consulta solo como búsqueda (sin IA), así que esas preguntas ya no
  dejan fila en `conocimiento_preguntas` (la pantalla «Preguntas» del portal sigue igual).
- **Retención:** la de «Retención de datos» de tipo `ai_client_chats` (bloqueo legal incluido); las propuestas caducan
  con `SD_PORTAL_ASSISTANT_ACTION_TTL_MINUTES`. En el navegador solo se guarda la conversación en curso
  (`sessionStorage`, se borra al cerrar la pestaña).
- **BPM:** sin procesos nuevos. Las peticiones (`FR-`) y los tickets del catálogo que crea siguen sus procesos de
  siempre; «Hablar con una persona» entra en el chat en vivo de Soporte.
- **Multitenant:** las consultas nuevas llevan filtro explícito de empresa además del de la sesión y RLS.

## 7.46 Detalle de los playbooks y Gantt (21-12-2026; sin migración)

- **Playbooks del agente autónomo:** el detalle es de solo lectura con los datos que ya trae la lista
  (`GET /sd/autonomous/playbooks`); no cambia quién los ve ni quién los edita (`sd.administrar`, solo los propios).
  Sin datos personales ni nada que se guarde.
- **Gantt:** solo pantalla. Sin cambios de datos, privilegios ni procesos.

## 7.47 Trucos y puntos ciegos (PENDIENTE 94, 21-12-2026; sin migración)

- **Privilegios:** la salud compuesta del cliente (`/clients|customers/{id}/health-composite`) pide `clientes.dirigir`
  (antes bastaba la sesión: cualquier empleado veía presupuesto, NPS y tickets de cualquier cliente) y filtra por la
  empresa de quien pregunta. Se retira `POST /automations/test-trigger`, que solo existía para un test.
- **Multitenant:** crear un proyecto con código repetido ya no reintenta perdiendo la empresa: código propio repetido →
  409 `proyecto_codigo_repetido`; la numeración automática reintenta en un savepoint con los mismos datos. El vigilante
  (`tests/test_multitenant_estructura_2026_11_29.py`) ve también `exec_driver_sql`, `raw_connection` y `execute("…")`;
  el motor analítico pasa de una exención de carpeta a excepciones por fichero, revisadas una a una.
- **Auditoría (cadena HMAC):** nuevas entradas en reservas de recursos (alta, edición y baja: `resource_bookings`) y en
  políticas y sus tablas (alta, edición, publicación, retirada, borrado y filas), que no dejaban rastro.
- **Controles:** gastos con importe ≤ 0 (sin km) rechazados; campo personalizado obligatorio vacío rechazado (servidor y
  formulario); reglas SoD duplicadas (también en orden inverso) → 409 `sod_regla_repetida`; eventos de webhook contra el
  catálogo real (38, vigilado por un test) → 422 `webhook_evento_no_valido`; entidades de Salesforce/QuickBooks solo del
  catálogo; un .xlsx dañado en la importación de tablas → 422 `fichero_ilegible` (antes 500).
- **Operación:** la autorresolución diaria ya no se traga los errores: cada ticket que falla queda en el log con su
  traza y en `failed_tickets`; un fallo general queda como `failed`.
- **RGPD:** sin datos personales nuevos. Se retira el asistente antiguo del portal (código y ajuste
  `SD_PORTAL_ASSISTANT_MAX_TOKENS`); la copia y supresión de sus conversaciones siguen en el asistente único (§7.45).
- **BPM:** sin procesos nuevos ni cambiados.

## 7.48 Reglas SoD con código y nombre (PENDIENTE 95a, 21-12-2026; migración 379)

- **Datos:** `grc_sod_rules.code` («SOD-001», serie común `sod_rule` en `numbering_sequences`, única por empresa,
  solo lectura), `name` (obligatorio) y `nombre_clave` (nombre de serie por clave `sod_nombre.*`, es/en/zh, pintado al
  leer como la descripción de la migración 200). La migración numera las existentes por empresa en orden de alta y
  les da nombre (las de serie, su clave; las propias, «módulo · acción / módulo · acción»).
- **API:** `name` obligatorio al crear (422 si falta o va vacío) y editable; `code` no se envía. Lista, comprobación
  SoD (`rule_code`, `rule_name`) e infracciones (`rule_code`, `rule_name`) nombran la regla: la pantalla dice
  «SOD-001 · Nombre», nunca un id. La lista sale por código.
- **Auditoría:** alta, edición y retirada llevan el código en el evento GRC; la infracción (`sod_violation_detected`)
  también (`rule_code`). La migración no escribe en `audit_logs`.
- **Privilegios y RGPD:** sin cambios (mismas guardas `gobierno.gestionar` / `gobierno.administrar`; sin datos
  personales). **BPM:** sin procesos nuevos ni cambiados.

## 7.49 Idiomas del portal por empresa (PENDIENTE 97, 21-12-2026; sin migración)

Cada empresa elige cuáles de los 8 idiomas del portal de clientes ofrece (al menos uno) y el de por defecto (uno de los
activos), en Configuración › Idiomas › Portal (docs/DECISIONES.md §14). Los idiomas de operador (es/en/zh) no se tocan.
Servicio: `app/services/idiomas_del_portal.py`.

- **Datos:** dos ajustes por empresa en `app_settings` (grupo `portal_idiomas`): `PORTAL_LANGUAGES` (CSV; vacío = los
  8) y `PORTAL_DEFAULT_LANGUAGE` (vacío = el `DEFAULT_LANGUAGE` de la empresa si está activo; si no, el primero
  activo). Sin migración ni tablas nuevas.
- **Privilegios:** `GET` y `PUT /settings/portal-languages` con `org.administrar`, la misma guarda que el resto de
  ajustes de la empresa (`/settings/runtime/*`) y que la sección Idiomas. Solo la empresa de quien guarda
  (`current_user.organization_id`); otra empresa no se ve ni se toca.
- **Controles:** el servidor valida los dos juntos: ninguno activo → 422 `portal_idiomas_sin_activos`; el de por
  defecto fuera de los activos → 422 `portal_idioma_por_defecto_inactivo`; un idioma que el portal no tiene → 422
  `portal_idioma_no_admitido`. La ruta genérica de un ajuste suelto aplica la misma regla contra el otro.
- **Auditoría (cadena HMAC, `audit_log`):** `UPDATE` sobre el recurso `portal_idiomas`, con los activos y el de por
  defecto de antes y de después, quién, IP y agente. Los dos ajustes se guardan en la misma transacción que el rastro.
- **RGPD:** sin datos personales nuevos. El idioma que eligió cada usuario del portal (`client_users.language`) no se
  borra al desactivarlo: se sigue guardando y, mientras esté inactivo, se usa el de por defecto (si se reactiva, vuelve
  el suyo). Sin cambios de retención ni de bloqueo legal.
- **Rendimiento:** la ficha de idiomas sale de la caché de ajustes (foto por empresa, 60 s): ninguna consulta extra por
  petición del portal; el eslabón de la empresa ya no consulta `organizations.locale`.
- **BPM:** sin procesos nuevos. Los avisos del portal (campana), la invitación y el restablecimiento de contraseña del
  portal salen en el idioma del cliente si está activo; si no, en el de por defecto.

## 7.50 Logotipo de cada empresa (PENDIENTE 96, 21-12-2026; migración 380)

Cada empresa sube su logotipo en Configuración › Empresa › Marca y sale en la cabecera de la aplicación, en los PDF y
en el portal de clientes (docs/DECISIONES.md §14). Servicio: `app/services/logotipo_de_empresa.py`.

- **Datos:** `org_brandings.logo_clave` (migración 380): la clave del fichero en el almacén de la empresa
  (`documents/<empresa>/marca/v1/<uuid>.<ext>`, `clave_de_documento`, destino activo de la empresa). La clave nunca
  sale en las respuestas: la API da una ruta con versión (`?v=`). `logo_url` (enlace externo) no cambia; si hay los
  dos, manda el subido. Al cambiarlo o quitarlo, y al restablecer la marca, el fichero anterior se borra del almacén.
- **Privilegios:** subir y quitar con `org.administrar` (la misma guarda que el resto de la marca) y
  `assert_org_id_is_own` antes de leer el fichero; ver la imagen, con sesión de la empresa (`/orgs/{org}/branding/
  logotipo`; otra empresa: 404, igual que sin logotipo) o con la del portal (`/portal/servicio/marca/logotipo`: la
  empresa sale de la sesión del cliente, nunca de la URL). Inventario de rutas con `org_id` y recuento de guardas al día.
- **Controles:** tipo real por bytes (PNG, JPEG o WebP) y la imagen se abre con Pillow (rota o bomba de
  descompresión: fuera); SVG rechazado (XSS) igual que un SVG renombrado; tamaño máximo `MARCA_LOGOTIPO_MAX_MB` por
  empresa, nunca por encima de `MAX_FILE_SIZE_MB`, leído por trozos (corta al pasarse). La imagen se sirve con
  `X-Content-Type-Options: nosniff` y caché privada.
- **Auditoría (cadena HMAC, `audit_log`):** `UPDATE` (subir o cambiar) y `DELETE` (quitar) sobre `org_branding`,
  nombre «logotipo», con nombre del fichero, tipo, tamaño y huella SHA-256; quién, IP y agente.
- **RGPD y retención:** el logotipo es un dato de empresa, no personal: sin plazo de retención propio ni bloqueo legal.
  Se borra del almacén al quitarlo, al cambiarlo o al restablecer la marca. En la baja de una empresa se borra con el
  resto de sus ficheros (PENDIENTE 99, §7.52: `org_brandings.logo_clave` está en `COLUMNAS_CON_FICHERO`).
- **Rendimiento:** la ruta del logotipo viaja en la marca que la cabecera ya pedía (misma consulta de React Query): 0
  peticiones y 0 consultas más por pantalla. Los bytes, en la caché común (Redis o memoria, por empresa y clave) para
  los PDF y la imagen; el navegador la guarda `MARCA_LOGOTIPO_CACHE_S`.
- **BPM:** sin procesos nuevos. Los documentos que se mandan al cliente (factura, informes, certificados) llevan el
  logotipo de la empresa emisora cuando lo tiene.

## 7.51 Importar desde Excel (PENDIENTE 98 y 99, 21-12-2026; sin migración)

Clientes y contactos, personas, proyectos y tareas y activos de la CMDB se dan de alta desde un Excel
(docs/DECISIONES.md §14). Motor común y cuatro definiciones en `app/services/importacion/`; rutas en
`app/api/v1/endpoints/importar.py`; detalle en docs/IMPORTAR_DESDE_EXCEL.md.

- **Datos:** sin tablas ni columnas nuevas. Las altas van por los servicios de siempre (`create_client_record`,
  `add_contact`, `create_user_record` + `set_manager_record`, `save_new_project`, `create_task_record`,
  `enforce_ci_org_constraints` + `build_ci`): mismas validaciones, numeración (PRJ, TSK, CI), cupos del plan
  (`exigir_cupo` de usuarios y proyectos) y efectos (ficha del portal, kit de alta de ALM, equipo y canal del proyecto,
  planificador, historial del CI). Nada se inserta por debajo.
- **Privilegios:** cada tipo exige la misma capacidad que su alta a mano: `clientes.dirigir` (admin y PM; hasta el 99,
  `clientes.gestionar`), `personas.administrar` (+ `enforce_abac` `user`/`create`, como `POST /users`), `proyectos.dirigir` (la tarea,
  además, la pertenencia al proyecto de `create_task_record`) y `cmdb.gestionar`. La plantilla, con la misma capacidad.
  Recuento de guardas de escritura: +8 (`RUTAS_ESPERADAS`).
- **Multiempresa:** la sesión filtra por empresa (RLS); las referencias (cliente por nombre o NIF, personas por correo,
  proyecto por código) y las repetidas solo ven la empresa de la sesión: lo de otra empresa «no existe». Un correo de
  persona que ya usa otra empresa sale al confirmar como 409 `email_ya_registrado` sin decir de quién (PENDIENTE 99).
- **Controles:** tamaño (`IMPORTAR_MAX_MB`, leído por trozos) y filas (`IMPORTAR_MAX_FILAS`); solo .xlsx y el control
  de tipo de las importaciones de datos (`UploadProfile.DATA_IMPORT`); fichero dañado → 422 `fichero_ilegible` (lector
  común con las tablas de las políticas, `importacion/lector.py`); columnas obligatorias que faltan → 422
  `importar_faltan_columnas`. Cada celda se valida (correo, fecha, número, opción, largo de la columna) y cada error
  sale con su código traducible y su columna. Fórmulas: se lee su resultado, nunca se evalúa nada.
- **Transacción:** confirmar rehace la vista previa; con alguna fila con errores no se importa nada (422
  `importar_hay_errores`). Las altas se hacen en UNA transacción (los `commit` de los servicios pasan a `flush`): si
  una falla, se deshace todo y el error lleva su fila (`params.fila`).
- **Auditoría (cadena HMAC, `audit_log`):** `CREATE` por cada cliente, persona, proyecto y tarea con
  `metadata.origen = "importacion"` y su fila; los contactos y los activos dejan el suyo en su servicio (contacto y
  historial del CI); y un `IMPORT` sobre `importacion` con el tipo, las filas nuevas, repetidas y con errores y lo
  creado de cada clase. Sin el fichero ni su nombre.
- **RGPD:** el fichero de personas lleva datos personales (nombre, correo, departamento, puesto, responsable). **No se
  guarda**: se lee en la memoria de la petición y se descarta (ni disco, ni base de datos, ni registro). Lo dado de alta
  sigue la retención y el bloqueo legal de cada ficha, como si se hubiera dado de alta a mano. La pantalla lo avisa.
- **Rendimiento:** las referencias y las repetidas se resuelven en lote: una consulta por tipo de referencia para todo
  el fichero (clientes, personas, proyectos, tareas, contactos, activos), nunca una por fila.
- **BPM:** proceso nuevo «Importación desde Excel» (docs/BPM.md): plantilla → vista previa → confirmación todo o nada.
- **Ampliación (PENDIENTE 99 del encargo de importación, 21-12-2026):**
  - **Imputaciones y gastos** (`importacion/imputaciones.py`, `importacion/gastos.py`; rutas `/imputations/import/*` y
    `/expenses/import/*`). Siempre de quien importa, como el alta a mano. Imputaciones: la vista previa aplica
    `regla_de_fecha` (periodo cerrado, fecha futura) y `comprobar_proyecto_y_tarea` (pertenencia, estado), extraídas de
    `imputation_service/alta.py` sin cambiar su comportamiento; al confirmar, `crear_imputacion_validada` (topes diario y
    semanal). Gastos: en borrador por `create_expense_record`, con `acotar_gasto_del_externo` y
    `comprobar_proyecto_del_gasto` (extraída de `expense_service`); políticas y aprobación al enviarlos. Auditoría:
    `CREATE` de `imputation`/`expense` con origen importación y el `IMPORT`.
  - **Privilegios:** imputaciones solo con sesión (como `POST /imputations`; `EXENTAS_REVISADAS` de
    `tests/test_guardas_de_rol.py` y `scripts/privilegios_clasificados.py`); gastos `gastos.trabajar`. **Clientes pasa
    de `clientes.gestionar` a `clientes.dirigir`** (admin y pm, lo mismo que exige el alta): hr y team_lead veían el
    botón y fallaban al confirmar; no se amplía ni se recorta a nadie lo que podía dar de alta. Botones con la misma
    capacidad (`frontend/src/components/importar/permisos.ts`).
  - **Historial:** cada importación confirmada deja una fila en `import_jobs` (tipo, filas, altas por tipo, repetidas,
    quién y cuándo) en la misma transacción; las rechazadas, aparte, como `failed` con hasta
    `IMPORTAR_ERRORES_EN_HISTORIAL` errores (fila, columna, motivo). Sin nombre de fichero (RGPD: el historial no lleva
    datos personales de las filas, solo códigos y motivos). Lo ven quienes tienen `integraciones.importar`
    (`GET /billing-reports/import/jobs`). Retención: la de `import_jobs`, la de siempre.
  - **Retirada la importación CSV antigua** (`/billing-reports/import/template|validate|execute`,
    `billing_reports_service/importacion.py`, perfil `CSV_IMPORT`): insertaba por debajo de los servicios de alta, sin
    sus validaciones ni su auditoría. Recuento de guardas de escritura −2 (`RUTAS_ESPERADAS` 1714).
  - `/settings/import` pasa a ser el lanzador de los seis tipos y el historial; misma ruta y capacidad en el catálogo.

## 7.52 La baja de una empresa borra también sus ficheros (PENDIENTE 99, 21-12-2026; sin migración)

La purga tras la cuarentena (`baja_de_empresa_service.purgar`) borraba todas las filas de la empresa pero no sus
ficheros: documentos y versiones, adjuntos del chat, logotipo, actas, justificantes de gastos, informes y certificados
del portal y audio de reuniones se quedaban en los almacenes de una empresa ya borrada. Código:
`app/services/ficheros_de_empresa.py`.

- **Lista única de columnas con claves** (`COLUMNAS_CON_FICHERO`): `document_versions.file_key` (almacén según su
  columna `almacen`: `documentos` o `chat`), `org_brandings.logo_clave`, `portal_informes_ejecutivos.pdf_clave`,
  `training_courses.contenido_clave`, `user_certifications.pdf_clave`, `collaboration_recordings.storage_key` (chat) y
  `ai_meeting_audio.storage_key` (reuniones). Vigilante `tests/test_ficheros_de_empresa_99.py`: falla si aparece una
  columna con nombre de clave de almacén sin declarar o un fichero de `app/` que escribe en un almacén
  (`upload_file`, `put_bytes`, `save_bytes`, `almacen.guardar`) sin decir en qué columna guarda la clave.
- **Orden:** antes de borrar las filas se recogen las claves (una consulta por tabla, solo filas de la empresa) y sus
  destinos, también su S3 propio (PENDIENTE 52; después ya no se sabría: su configuración se borra con ella). Tras el
  `commit`, cada clave se borra en todos sus destinos y se barren sus carpetas (`documents/<empresa>/`,
  `portal_valor/<empresa>/`, `<empresa>/`, `portal-chat/<empresa>/` y `livechat/<empresa>/` del chat, `<empresa>/` de
  reuniones) con `delete_prefix` (disco: la carpeta, nunca fuera de la raíz ni un prefijo vacío o con `..`; S3:
  `list_objects_v2` paginado y `delete_objects` de 1.000 en 1.000): también miniaturas y restos sin fila.
- **Aislamiento:** solo se leen filas de la empresa; una clave que también apunta una fila de otra empresa no se borra,
  ni la carpeta que la contiene.
- **Fallos:** un fichero que no se puede borrar no deshace la purga (las filas ya no están): queda en el registro con
  su clave (para borrarlo a mano), se cuenta, y la tarea diaria termina con `FalloEnOrganizaciones` (no en SUCCESS).
- **Auditoría:** el resumen queda donde quedaba el de filas: registro de la aplicación («Empresa … borrada tras su
  cuarentena: N filas; ficheros: borrados, en sus carpetas, fallidos, carpetas fallidas») y resultado de la tarea
  (`rows` y `files`). La cadena `audit_logs` de la empresa se borra con ella (permiso de purga, migración 199).
- **RGPD, retención y bloqueo legal:** cumple la supresión al final del plazo (art. 17 y 5.1.e): de la empresa no queda
  ni fila ni fichero. Con un bloqueo legal activo la purga se niega antes de tocar nada (ni filas ni ficheros). Las
  grabaciones del portal guardadas en el servidor llevan ya la empresa en la clave (antes `documents/<doc>/…`).
- **Privilegios:** sin rutas ni permisos nuevos (la purga es la tarea diaria de la plataforma).
- **Pendiente conocido:** las empresas purgadas antes de este cambio dejaron sus ficheros; sus carpetas
  `documents/<id>/` se pueden borrar a mano. El almacén intermedio del egress de grabaciones (externo) no se toca.
- **BPM:** sin procesos nuevos; la baja de empresa (tarea de plataforma, README §7.6 «Baja de una empresa con cuarentena») termina ahora
  con el borrado de sus ficheros. UAT-PLA-015 lo comprueba.

## 7.53 Correo o usuario de otra empresa: 409 sin decir de quién (PENDIENTE 99, 21-12-2026; migración 381)

- **Qué cambia:** el alta de personas (pantalla, SCIM, externos, importación) y el cambio de correo escriben con
  `user_service.guardar_usuario`, que hace la escritura en un punto de guardado y traduce el índice único a 409
  `email_ya_registrado` / `usuario_ya_existe`. Antes, el correo de alguien de otra empresa (invisible por RLS) acababa
  en `IntegrityError` (500).
- **Privacidad:** la respuesta no dice a qué empresa ni a qué persona pertenece el correo (no revela existencia más allá
  de «ya registrado», igual que dentro de la empresa).
- **Auditoría:** sin cambios; el alta fallida no escribe nada.
- **Migración 381:** dos índices (`portal_api_claves.creado_por`, `portal_integraciones.creado_por`) que el modelo
  declaraba y la 340 no creaba; sin datos.
- **Pruebas:** `tests/test_correo_de_otra_empresa_99.py`.

## 7.54 Vulnerabilidades de dependencias aceptadas con motivo (PENDIENTE 103, 22-12-2026; sin migración)

- **Control:** ninguna versión sale con una vulnerabilidad conocida de una dependencia salvo que esté **aceptada**
  en `docs/seguridad/vulnerabilidades_aceptadas.json` con motivo, código vulnerable que no se usa (`sin_uso`), versión
  del lock y caducidad (`revisar_antes`, máx. 90 días). Dueño: quien publica la versión (`scripts/release.py`).
  Frecuencia: en cada versión y en `scripts/ci_local.sh`; la caducidad obliga a revisarla como mucho cada 90 días.
- **Evidencia:** el informe de la versión (`auditoria-pip.json` y el resumen con `aceptadas`/`detalle_aceptadas`) y
  `tests/test_vulnerabilidades_aceptadas_103.py` (falla si se usa el código vulnerable, si cambia la versión del lock
  o si la caducidad pasa de 90 días).
- **Primera aceptada:** CVE-2026-137940 (Pillow 13.0.0, `ImageMath` con INT32_MIN/-1 → SIGFPE). contecflow no usa
  `ImageMath`; sin versión corregida publicada el 22-12-2026. Caduca el 22-03-2027.
- **Sin cambios** de datos, auditoría de la aplicación, RGPD ni privilegios.

## 7.55 Tiempos límite en la base y control de admisión (PENDIENTE 100 y 101, 22-12-2026; sin migración)

- **Control (disponibilidad, ISO 27001 A.8.6 gestión de la capacidad):** ninguna consulta ni transacción retiene una
  conexión sin límite (`statement_timeout` e `idle_in_transaction_session_timeout` por conexión: API 30 s y 5 min,
  worker 15 min y 1 h; `app/db/tiempos_limite.py`) y, bajo carga, cada proceso de la API admite como mucho tantas
  peticiones como conexiones tiene; el resto recibe 503 `servidor_ocupado` con `Retry-After` (`app/core/admision.py`).
  Dueño: operación de la plataforma. Frecuencia: continua (en cada conexión y petición); los valores se revisan con
  cada prueba de carga (docs/RENDIMIENTO.md §8).
- **Evidencia:** la métrica `contecflow_peticiones_rechazadas_por_carga_total{motivo=admision|pool|tiempo_limite}`, el
  aviso agrupado en el log de la API, `SHOW statement_timeout` en una conexión de la aplicación
  (`pg_stat_activity.application_name`) y `tests/test_tiempos_y_admision_100_101.py`.
- **Auditoría:** sin cambios. Una petición rechazada con 503 no llegó a ejecutarse (nada que auditar); una consulta
  cortada por `statement_timeout` revierte su transacción entera, así que no deja datos ni rastro a medias en
  `audit_logs`.
- **RGPD:** sin datos personales nuevos. El aviso del log lleva la ruta (sin parámetros ni usuario) y el 503 no
  incluye el texto de la base de datos.
- **Privilegios:** sin cambios: el control actúa antes de la autenticación y no la sustituye; `/health`, `/ready`,
  `/metrics` y estáticos quedan fuera (siguen con sus propias protecciones).
- **BPM:** sin proceso de negocio nuevo; afecta a todos como degradación controlada (docs/uat/02_seguridad.md).

## 7.56 Certificación de las métricas de serie por el producto (PENDIENTE 102, 22-12-2026; sin migración)

- **Hallazgo:** todas las métricas de serie se sembraban en borrador y quien no gestiona el catálogo (empleado, RR. HH.)
  recibía 403 «no certificada» en su panel (25×403 en el e2e; 8 bloques de `exec_kpi_summary` sin servir).
- **Control:** una métrica de serie con la **definición de fábrica tal cual** (misma huella) y servible (compila con
  todas sus dimensiones o su cálculo está registrado) la certifica **el producto**, sin persona
  (`certificada_por` vacío). Lo que define la empresa (creada o editada, `origen='empresa'`) sigue con D9: ensayo y
  certificación por un administrador **distinto** de quien la creó (separación de funciones). Una versión nueva de la
  semilla que cambia la definición hace caducar la certificación anterior y certifica la nueva; las retiradas no se
  tocan. Dueño: el producto (la revisión de cada versión y el vigilante); la empresa, para las suyas. Frecuencia: en
  cada arranque y en la primera siembra de cada empresa (`analitica/catalogo/semilla.py`).
- **Evidencia:** cadena HMAC `audit_logs`: un `APPROVE` por empresa y sincronización con `evento:
  analitica.certificar.sistema`, motivo y la lista de claves y huellas; la caducidad, `UPDATE` con
  `analitica.descertificar.semilla`. Informe de cumplimiento, control `analytics_metric_certification_sod`: nueva
  evidencia `certified_by_product` (las de la empresa sin certificador siguen dando «atención»). Vigilante:
  `tests/test_metricas_de_serie_certificadas_102.py` (las 287 de serie compilan o tienen su cálculo; la propia nace en
  borrador; la editada vuelve a borrador y la siembra no la toca; la retirada se respeta; el empleado consulta con 200).
- **Privilegios:** sin capacidades nuevas. El 403 «no certificada» sigue para las métricas en borrador de la empresa;
  en el panel, quien no tiene `analitica.catalogo` ve solo «Dato del panel» y quien la tiene, el motivo y el enlace a
  la ficha. «Preguntar a los datos» ya no ofrece al modelo métricas con una `capacidad_requerida` que quien pregunta
  no tiene (salariales, personales, auditorías).
- **RGPD y retención:** sin datos personales nuevos (el evento no lleva persona); retención de `audit_logs` la de
  siempre. Bloqueo legal: no aplica.
- **BPM:** `metric_certification` sin cambio de pasos: se aplica a las métricas de la empresa; las de serie llegan
  certificadas por el producto (docs/BPM.md).
- **Decisión del usuario (22-12-2026, DECISIONES §15):** las de serie, sin autor, las certifica el producto; D9 («solo
  un administrador certifica, nunca quien la creó») rige para las métricas creadas o editadas por la empresa
  (docs/MOTOR_ANALITICO.md §22).

## 7.57 Dinero exacto y moneda de la empresa (PENDIENTE 105 y 114, 22-12-2026; sin migración)

- **Hallazgo:** facturas, IVA, cobros, rectificativas y pasarela calculaban en `float` con `round(…, 2)` (al par y con
  error binario: el IVA del 21 % de 12,50 € salía 2,62; ¥1234,50 se cobraba en Stripe como ¥1234); cuatro `or "EUR"` (y tres en la demo)
  ponían euros a cobros y pagos de facturas sin moneda; doce `datetime.now()` sin zona tomaban el año, el mes o la
  hora del servidor.
- **Control:** todo importe de facturación se calcula con `app/core/dinero.py` (`Decimal`, mitad hacia arriba, un
  redondeo por importe) y las columnas de importe de `invoices`/`invoice_lines` se leen como `Decimal`
  (`MoneyExact`), así que mezclar con `float` falla en vez de perder céntimos. La moneda que falta es la de la empresa
  (`moneda_de_empresa`); las fechas «de hoy», de `app/core/timeutil`. Dueño: desarrollo. Frecuencia: en cada cambio.
- **Evidencia:** `tests/test_dinero_decimal_105.py` (céntimos, API en número, servicios de facturación y cobro sin
  `float(` sobre importes, cuota en el resto de `app/`), `tests/test_sin_hardcode.py`
  (`test_sin_moneda_eur_de_respaldo`, `test_sin_datetime_now_sin_zona`), `tests/test_dinero_sin_float.py`.
- **Auditoría:** la cadena HMAC sigue recibiendo los importes como número (`dinero.a_float`), no como texto; sin
  eventos nuevos.
- **RGPD y retención:** sin datos personales nuevos; la conservación fiscal y el bloqueo legal de las facturas, los
  de siempre.
- **Privilegios:** sin rutas ni capacidades nuevas.
- **BPM:** `invoice_workflow` sin cambio de pasos (cambia cómo se calcula el importe, no el flujo).
- **Queda:** el resto de columnas `Money` (gastos, presupuestos, contratos, hitos, subcontratas, proveedores,
  rentabilidad, EVM) se leen aún como `float` (fila 105 de PENDIENTE).

## 7.58 Rutas con sesión de sistema, auditoría inmutable y proyectos del cliente (PENDIENTE 106-108, 22-12-2026; migración 383)

- **Hallazgo:** 88 rutas sin usuario abrían la base sin empresa y algunas no la publicaban al resolver la credencial
  (filtraban a mano); el token de BI embebido no se cruzaba con la empresa pedida; el rol de la aplicación podía
  abrirse un permiso de purga y borrar el registro de auditoría de cualquier empresa; `client_user_projects` sin
  empresa ni RLS y con alta proyecto a proyecto sin mirar la empresa.
- **Control:** cada ruta publica la empresa de su credencial y busca los ids dentro de ella (tabla
  `docs/seguridad/rutas_con_sesion_de_sistema.md`, vigilante que exige fila por uso); la purga del registro solo por
  la función del dueño `purgar_auditoria_de_empresa` (cuarentena vencida, sin bloqueo legal); el rol de la aplicación
  sin DELETE/TRUNCATE en `audit_logs` ni escritura en `audit_log_purge_permits`; `client_user_projects` con empresa,
  FK, índice y política. Dueño: seguridad de plataforma. Frecuencia: en cada cambio (vigilantes) y en cada despliegue
  (`python -m app.db.rls` aplica los REVOKE).
- **Evidencia:** vigilantes `tests/test_rutas_con_sesion_de_sistema_106.py` y `tests/test_auditoria_sin_borrado_107.py`;
  la purga sigue registrando lo borrado en el resultado de `purgar_caducadas`; la migración 383 deja en su registro
  cuántos enlaces del portal a proyectos ajenos borra.
- **Privilegios:** el rol de la aplicación pierde DELETE/TRUNCATE en `audit_logs` y INSERT/UPDATE/DELETE/TRUNCATE en
  `audit_log_purge_permits`; gana EXECUTE sobre la función de purga. Sin capacidades nuevas.
- **RGPD y retención:** la purga RGPD de una empresa (supresión al darse de baja) no cambia de plazo: tras la
  cuarentena y sin bloqueo legal. `purgar_registro_de_empresa` en `bloqueo_legal.RETENCIONES`. Los enlaces del portal
  a proyectos de otra empresa eran accesos indebidos: se borran.
- **BPM:** la baja de empresa (`baja_de_empresa_service`, sin diagrama propio) no cambia de pasos: la purga final la
  hace ahora la función del dueño; alta de
  usuarios del portal: un proyecto de otra empresa se rechaza en vez de ignorarse.

## 7.59 Pantallas: avisos que no se tragan, contraste vigilado y peticiones al entrar (PENDIENTE 109-111, 131, 132, 152, 153, 22-12-2026; sin migración)

- **Control (153):** la subida de auditorías hechas sin conexión que falla avisa a la persona («N auditorías … siguen
  guardadas en este navegador») y queda en la consola; antes el error se tragaba y la evidencia parecía subida. Lo
  accesorio que falla queda registrado (`utils/registrarFallo`). Dueño: desarrollo. Frecuencia: en cada cambio
  (vigilante `src/__tests__/sinCatchVacios153.test.ts`: ningún `.catch(() => {})` en `src`).
- **Control (111, accesibilidad WCAG 2.x AA):** contraste ≥ 4,5:1 de los pares de texto de los 6 temas, calculado desde
  `index.css` en cada cambio (`src/__tests__/contrasteDeTemas111.test.ts`), y `--text-4` prohibido como color de texto.
- **Mínimo privilegio (132):** el superadmin sin empresa elegida no pide datos de empresa de fondo; el 409
  `empresa_requerida` de las rutas de datos no cambia (multitenant §5.1). Quien no tiene `demanda.config` no pide el
  catálogo del configurador. Sin rutas ni permisos nuevos.
- **Gestión de proyectos (109):** un solo riesgo por proyecto (el declarado, que dispara las reglas de BPM «riesgo
  alto»); la previsión del modelo es informativa y va en la ficha. Las cifras de cartera solo cuentan proyectos en marcha.
- **Auditoría y RGPD:** sin cambios en la cadena ni en datos personales. «Eliminar» una persona (152) pide la misma
  confirmación y deja el mismo rastro; solo cambia de sitio (menú «…» de la fila).

## 7.60 Errores sin texto interno (PENDIENTE 112, 22-12-2026; sin migración)

- **Control:** ningún resultado (API, pantalla, IA, historial de flujos y automatizaciones, registro de conectores)
  lleva el texto crudo de una excepción; va el del catálogo con `code`/`params` y, de un tercero, como mucho su estado
  HTTP. Dueño: desarrollo. Frecuencia: en cada cambio (vigilante `test_sin_error_con_texto_de_excepcion`).
- **Riesgo que cubre:** fuga de información interna (URLs, cuerpos de terceros con tokens, mensajes de la base) y
  textos sin traducir. **Evidencia:** `tests/test_resumen_de_error_112.py`, vigilante en `tests/test_sin_hardcode.py`.
- **Auditoría y RGPD:** sin cambios en la cadena; el detalle técnico queda solo en el registro de la aplicación.

## 7.61 Antivirus en todas las subidas, SSRF único, conectores que no prometen y WebSocket con plazo (PENDIENTE 121, 133, 134 y 135, 22-12-2026; sin migración)

- **Control (121):** todo fichero subido (documentos, portal de clientes y de proveedores, gastos y recibos, base de
  conocimiento, cuaderno, auditorías, importaciones, adjuntos de chat y de canales) pasa por el antivirus
  (`app/core/antivirus.py`, clamd; servicio `clamav` del compose con perfil `antivirus`). Infectado → 422
  `antivirus_bloqueado`; clamd sin veredicto → `CLAMAV_SI_NO_RESPONDE` (por defecto rechazar, 503
  `antivirus_no_disponible`). Dueño: seguridad y operación. Frecuencia: en cada subida; vigilante AST en cada cambio
  (`tests/test_antivirus_en_subidas_121.py`: las 59 rutas con `UploadFile` medidas llegan al escáner, sin excepciones).
- **Control (134):** toda salida HTTP pasa por el validador SSRF único (`app/core/outbound_url.py`) salvo 18 ficheros
  revisados, cada uno con su motivo (host fijo de la plataforma o acotado). Los conectores de reuniones seguían URLs de
  las respuestas de Graph y Zoom sin validar: ahora por `cliente_httpx`. Vigilante `tests/test_ssrf_validador_unico.py`.
- **Control (133):** el catálogo del marketplace no ofrece HubSpot, Zendesk ni ServiceNow (sin código detrás: ni se
  listan ni se instalan); se retira la ruta `POST /m365/teams/webhooks/incoming`, que se presentaba como bot de Teams
  y solo contestaba textos fijos con sesión de usuario (el bot real es `/integrations/teams/commands`).
- **Control (135):** el WebSocket de avisos envía con plazo (`WS_ENVIO_PLAZO_S`) y desconecta al cliente lento; el
  suscriptor de Redis se reinicia solo con espera creciente acotada. Test `tests/test_ws_manager_plazo_y_suscriptor_135.py`.
- **Riesgo que cubre:** malware almacenado y redistribuido a otros usuarios o clientes; SSRF hacia la red interna o
  metadatos de nube con URLs de terceros; integraciones que se pueden «instalar» y no hacen nada (falsa sensación de
  control); avisos perdidos o retenidos por un cliente lento o una caída de Redis.
- **Auditoría:** el bloqueo del antivirus queda en la cadena `audit_logs` (`UPLOAD_BLOCKED`, recurso `upload`, con la
  ruta, el veredicto y la firma; sin el contenido) desde la auditoría común de la API; los módulos que ya auditaban su
  bloqueo con el recurso concreto (ausencias, demanda, proveedores, adjuntos de canal) siguen igual.
- **RGPD:** el contenido de los ficheros se envía al clamd propio del despliegue (red local, sin terceros); no se
  guarda nada del fichero bloqueado. Sin cambios en retención. **Privilegios:** sin rutas nuevas; una ruta menos
  (la del falso bot, `integraciones.administrar`).

## 7.62 Límites de peticiones, plazos de negocio y topes de listas en ajustes (PENDIENTE 122, 123 y 141, 22-12-2026; sin migración)

- **Control:** los límites de peticiones por tipo de operación (21 `RATE_LIMIT_*`), 37 plazos y ventanas de negocio y los
  topes de las consultas grandes salen de ajustes y constantes con nombre, no de números escritos en el código.
  Los listados simples que llegan a su tope lo dejan en el registro (`avisar_si_tope`). Dueño: desarrollo y
  seguridad. Frecuencia: en cada cambio (vigilantes `test_sin_limite_de_peticiones_literal`, `test_sin_limit_grande_literal`
  y `test_sin_timedelta_de_negocio_literal`, con cuota medida).
- **Riesgo que cubre:** fuerza bruta y abuso sin poder ajustar el límite de cada tipo de ruta sin tocar código; plazos
  de caducidad y ventanas de detección que no se podían adaptar a la política de cada despliegue; listas que se cortan
  en silencio.
- **Auditoría y RGPD:** sin cambios en la cadena `audit_logs`; los defectos son los de antes, por lo que ni la
  retención ni los plazos legales cambian. Los límites de RGPD (`RATE_LIMIT_RGPD_*`) y de acceso (`RATE_LIMIT_LOGIN`,
  `_VERIFICACION`, `_PASSKEY`, `_ENVIO_CODIGO`) son privilegios de seguridad: bajarlos endurece, subirlos los relaja.
  **Evidencia:** `docs/REFERENCIA_DE_AJUSTES.md`, `.env.example` y los tres vigilantes de `tests/test_sin_hardcode.py`.

## 7.63 Listas por páginas en el servidor, cifras agregadas y contadores en vivo (PENDIENTE 138, 139 y 154, 22-12-2026; sin migración)

- **Control (138):** las listas de tareas y proyectos piden página a página con filtros, orden (lista cerrada de claves,
  `sort` con patrón) y búsqueda en el servidor; las cifras de cabecera (total, activos, en riesgo, sobre presupuesto,
  recuento por estado y vencidas) salen de `GET /projects/summary` y `GET /tasks/summary`, agregadas en SQL sobre TODAS
  las filas con esos filtros. Los selectores de proyecto usan `GET /projects/opciones` (lista ligera). Fuera
  `todasLasPaginas` de tareas y proyectos. Dueño: desarrollo. Frecuencia: en cada cambio.
- **Control (154):** la tabla de tareas y la de proyectos están virtualizadas (`VirtualList` del kit, solo lo visible);
  los saldos por persona (`GET /absences/balances?page_size=`) calculan solo los de la página (antes, hasta 500
  personas con un tope fijo en el código).
- **Control (139):** avisos, alertas, aprobaciones pendientes y menciones llegan por el WebSocket de avisos (mensaje
  `contadores`, oyente `after_flush` en `app/services/contadores_en_vivo.py`, enviado al confirmar); el chat recupera su
  contador al reconectar. El sondeo queda de respaldo, cada `POLL_CONTADORES_RESPALDO_MS`, solo con el socket caído.
- **Riesgo que cubre:** cifras que no cuadraban con la realidad (contaban lo cargado), listas que tardaban o se
  cortaban, orden inestable entre páginas (sin `ORDER BY`), carga continua del servidor por sondeos sin cambios.
- **Privilegios:** sin rutas de escritura nuevas. Las tres nuevas son de lectura con la misma visibilidad que su lista
  (`scope_projects_query`, `build_task_list_query` con ABAC `task.read`); `/absences/balances` sigue con
  `ausencias.responsables` y la política de visibilidad de personas. El mensaje `contadores` solo lleva nombres de
  claves, nunca datos: cada navegador vuelve a pedir su contador con su sesión y sus permisos. Las alertas de empresa
  avisan a admin, pm y rr. hh. (los de `alertas.ver`); a quien no ve alertas no le llega el aviso.
- **Auditoría y RGPD:** sin cambios en la cadena `audit_logs` (solo lecturas y avisos de transporte). Sin datos
  personales nuevos ni cambios de retención; el WebSocket no transporta contenido.
  **Evidencia:** `tests/test_listas_paginadas_138.py`, `tests/test_contadores_en_vivo_139.py`,
  `frontend/src/__tests__/listasPaginadas138.test.tsx`, `listasVirtualizadas154.test.tsx` y `contadoresEnVivo139.test.tsx`.

## 7.64 Plataforma bajo carga: tareas, conexiones, enrutado y cachés (PENDIENTE 117-120 y 130, 22-12-2026; sin migración)

- **Control:** toda tarea en segundo plano tiene tope de tiempo y no se pierde si el worker muere (`acks_late`); lo
  pesado va en su cola y su worker. Las conexiones de la API a PostgreSQL pueden pasar por PgBouncer (modo
  transaction) sin estado de sesión. El enrutado prueba solo las rutas candidatas y los middlewares de cada petición
  son ASGI puros. La caché tiene su Redis (puede expulsar) y el broker no comparte memoria con ella. El exportador de
  métricas de PostgreSQL usa un rol `pg_monitor` con topes, no el superusuario. Dueño: desarrollo y operación.
  Frecuencia: en cada cambio (vigilantes) y en cada prueba de carga (`make carga`).
- **Riesgo que cubre:** caída por saturación (tareas colgadas, conexiones agotadas, CPU en el enrutado), pérdida de
  tareas en Redis lleno, privilegio excesivo del exportador (leía con superusuario).
- **Evidencia:** `tests/test_celery_fiable_117.py`, `tests/test_pgbouncer_y_preload_118_119.py`,
  `tests/test_indice_de_rutas_120.py`, `tests/test_redis_cache_y_exportador_130.py`, `tests/test_presupuesto_de_conexiones.py`;
  prueba de PgBouncer con contenedores desechables (DESPLIEGUE §H).
- **Auditoría, RGPD y privilegios:** el rol de monitorización solo lee estadísticas (`pg_monitor`), sin datos de
  negocio; la entrega de tareas pasa a «al menos una vez» (un correo o webhook a medias puede repetirse tras una
  caída). Sin cambios en retención ni en la cadena de auditoría.
- **Cadena de auditoría (PENDIENTE 128):** la fila se encadena justo antes del commit (`AUDITORIA_ENCADENAR`);
  mismas garantías (HMAC, `seq` sin huecos, disparador de solo añadir), candado por empresa solo en ese instante.
  Evidencia: `tests/test_auditoria_al_confirmar_128.py`.
- **Cifrado de campos (PENDIENTE 140):** llavero propio `FIELD_ENCRYPTION_KEYS`, separado de `SECRET_KEY` (separación
  de funciones de las claves); recifrado con `scripts/recifrar_campos.py`. Evidencia: `tests/test_llavero_de_campos_140.py`.
- **Endurecimiento web (PENDIENTE 150):** HSTS sobre HTTPS, sin datos personales del portal en `localStorage`
  (minimización, RGPD art. 5.1.c), sin documentación de la API en staging. Evidencia: `tests/test_endurecimiento_150.py`.
- **Métricas que ve el modelo (PENDIENTE 157):** a cada pregunta solo van las métricas certificadas pertinentes (tope
  `ANALITICA_METRICAS_AL_MODELO`), nunca las que exigen una capacidad que la persona no tiene; menos texto enviado al
  proveedor de IA (minimización). Evidencia: `tests/test_metricas_pertinentes_157.py`.
- **Calidad verificable (PENDIENTE 146):** tipos estrictos del frontend y mypy gradual en la prueba final; un único
  reloj (`app/core/timeutil.py`), lo que permite fijar la hora en las pruebas en un solo punto. Evidencia:
  `tests/test_tipos_graduales_146.py`, `mypy.ini`.

## 7.65 Excepciones que no se tragan, `noqa` vigilados y código muerto fuera (PENDIENTE 124 y 137, 22-12-2026; sin migración)

- **Control:** un `except` que solo registra en debug o hace `pass` debe llevar `# motivo: …`; en módulos críticos
  (cobro y facturas, cadena de auditoría, seguridad, ABAC, credenciales, ticket→PR, CSRF, antivirus) no puede haber
  ninguno: se registra en `warning`/`exception` o se propaga. Dueño: desarrollo y seguridad. Frecuencia: en cada cambio
  (vigilante `tests/test_excepciones_no_silenciadas_124.py`, cuota medida de 4, solo puede bajar). `ruff check app`
  limpio sin `noqa` inútiles (`--extend-select RUF100`).
- **Riesgo que cubre:** fallos de auditoría, de invalidación de cachés de credenciales, de desbloqueo de cuentas o de
  borrado de ficheros con secretos que pasaban sin dejar rastro a operación; directivas `noqa` que ocultaban avisos
  futuros; funciones muertas con lógica de seguridad o dinero sin dueño.
- **Auditoría y RGPD:** sin cambios en la cadena `audit_logs`; los avisos nuevos no llevan datos personales ni
  identificadores sensibles (solo el nombre de la operación; el detalle técnico va en `exc_info`). No cambian plazos de
  retención ni privilegios. **Evidencia:** el vigilante citado y `docs/auditoria/PENDIENTE.md` (filas 124 y 137, con las
  13 funciones dudosas pendientes de decisión).

## 7.66 Menú por rol más corto y puntos de corte como escala única (PENDIENTE 143 y 144, 22-12-2026; sin migración)

- **Control (144):** el menú lateral de fábrica de cada rol (`frontend/src/permisos/menuPorRol.ts`) enseña a primer
  nivel como mucho 15 entradas: «Lo esencial» del rol (≤ 10 pantallas), sus 1-3 categorías principales y «Más» con el
  resto de categorías. Medido con el catálogo de capacidades: admin 94 pestañas en 10 categorías → 14 entradas a primer
  nivel; pm 91/10 → 14; jefe de equipo 52/10 → 14; RR. HH. 56/10 → 13; empleado 41/8 → 13; externo 13/4 → 7. Dueño:
  producto y desarrollo. Frecuencia: en cada cambio del menú (vigilante `frontend/src/__tests__/menuPorRol144.test.ts`:
  tope por rol, esenciales que existen y que el rol puede abrir, ninguna pantalla permitida inalcanzable).
- **Control (143):** los anchos a los que cambia la maquetación son una escala de 6 (480, 640, 768, 900, 1024, 1280;
  `frontend/src/components/ui/puntosDeCorte.ts`, GUIA_DE_DISENO §5.6). Antes, 19 distintos. Vigilante
  `frontend/src/__tests__/puntosDeCorte143.test.ts`. El e2e admite pasada en teléfono (`python scripts/e2e.py --movil`,
  360×740 táctil) con los mismos flujos.
- **Privilegios:** sin cambios. El menú solo ordena lo que la matriz de permisos ya deja ver (`navegacion.ts`): no da
  ni quita capacidades; lo que queda en «Más» se sigue abriendo por la búsqueda (⌘K), los atajos y su dirección. El
  menú por defecto que fija el administrador por rol y el propio de cada persona (orden y pestañas ocultas) se
  respetan: lo oculto tampoco sale en «Lo esencial».
- **Auditoría y RGPD:** sin datos nuevos ni cambios de retención; no se guarda nada nuevo (el reparto en niveles se
  calcula en el navegador). Los cambios del menú por defecto de un rol siguen en `audit_log` (`menu_por_defecto`).
  **Evidencia:** los dos vigilantes citados, `docs/uat/03_transversales.md` (UAT-TRV-080 a 082) y `docs/auditoria/PENDIENTE.md` (filas 143 y 144).

## 7.67 Una sola implementación en los módulos es/en: tipos de cambio, caché de analítica, ausencias (PENDIENTE 129, 22-12-2026; sin migración)

- **Control:** los tipos de cambio salen de un solo resolutor (`currency_rates_service.tipo_exacto`, `Decimal`;
  `tipo_de_cambio` en `float` para agregados), con la misma regla en todos los cálculos (último tipo ≤ fecha, propio de
  la empresa antes que el global, directo → inverso → cruzado por EUR). La caché de analítica es la común
  (`app.core.cache_compartida`, con tope en memoria y clave por empresa). Dueño: desarrollo y finanzas. Frecuencia: en
  cada cambio (vigilante `tests/test_modulos_unicos_129.py`).
- **Riesgo que cubre:** el mismo importe convertido con reglas distintas según la pantalla (facturas y política de
  gastos no cruzaban por EUR y daban «sin tipo» donde el resto convertía); cifras de dinero en `float` donde el resto
  usa `Decimal`; una caché en memoria sin tope que crecía con cada consulta; funciones muertas que repetían otras.
- **Auditoría y RGPD:** sin cambios en la cadena `audit_logs` ni en retención. La caché de analítica sigue llevando la
  empresa y el idioma en la clave (aislamiento multitenant intacto) y sin datos fuera de lo que ya devolvía la API.
- **Privilegios:** sin cambios (no cambian rutas, guardas ni capacidades). **Evidencia:** el vigilante citado,
  `CHANGELOG.md` (22-12-2026, PENDIENTE 129, con avisos) y `docs/auditoria/PENDIENTE.md` (fila 129).

## 7.68 Esquemas de respuesta y forma única de paginar (PENDIENTE 149, 22-12-2026; sin migración)

- **Control:** las rutas GET más usadas (tickets, clientes, gastos, aprobaciones, personas, proyectos, cobros, kanban,
  avisos) declaran `response_model` con esquemas `Salida` (`app/schemas/salida.py`, `app/schemas/salidas.py`): la
  forma queda documentada en OpenAPI y validada (si un servicio deja de dar un campo obligatorio, la respuesta falla en
  vez de llegar incompleta), sin cambiar el JSON. Medido con `app.routes`: 273 → 336 de 3.490 rutas por método. Toda
  ruta nueva pagina con `page`/`page_size` (`Depends(paginacion)`), responde con `APIListResponse` y `X-Total-Count`;
  `paginacion_compatible` traduce `skip`/`offset`/`limit`/`per_page` para migrar rutas antiguas sin romper clientes.
  Dueño: desarrollo. Frecuencia: en cada cambio (vigilante `tests/test_response_model_149.py`: cuota AST de rutas sin
  esquema 3.071, solo baja; parámetros de paginación antiguos congelados en las 9 rutas que ya los tenían).
- **Riesgo que cubre:** respuestas sin contrato que cambian en silencio y rompen al frontend o a integraciones; formas
  de paginar distintas por ruta (totales que mienten, clientes que repiten páginas).
- **Privilegios:** sin cambios; los esquemas no añaden ni quitan campos (lo que recorta `politica_de_visibilidad` sigue
  recortado: el esquema deja pasar exactamente lo que da el servicio).
- **Auditoría y RGPD:** sin datos nuevos, sin cambios de retención ni en `audit_logs`; no hay escrituras.
  **Evidencia:** el vigilante citado, `README.md` §16.3 y `docs/auditoria/PENDIENTE.md` (fila 149).

## 7.69 Resúmenes precalculados de presupuestos, rentabilidad y cumplimiento (PENDIENTE 147, 22-12-2026; migración 385)

- **Control:** la lista, el resumen y el cuadro de presupuestos, la rentabilidad de la cartera y el informe de
  cumplimiento en pantalla salen de `resumenes_precalculados` (respuesta ya calculada por empresa, tipo y parámetros,
  con `calculado_en`) mientras valga: mismo día, misma versión del cálculo, menos de
  `RESUMENES_PRECALCULADOS_MAX_EDAD_S` y sin escrituras en las tablas que leyó (marcas de Redis). Si no, se calcula en
  vivo como antes. La hora del cálculo va en `X-Calculado-En` y en `calculado_en`. El **informe de cumplimiento
  firmado** (`/grc/compliance-report?signed=true`, el que se entrega al auditor) se mide siempre en el momento; el de
  pantalla dice en `generated_at` cuándo se midió. Dueño: desarrollo (código) y finanzas/GRC (lectura). Frecuencia:
  tarea `app.worker.resumenes_precalculados_recalcular` cada `RESUMENES_PRECALCULADOS_CADA_MIN` (cola pesada).
- **Riesgo que cubre:** pantallas de 1-9 s que agotan conexiones del pool con varias personas a la vez. **Riesgo que
  introduce:** cifras con retraso. Acotado: un cambio en presupuestos, partidas, gastos, facturas, proyectos, hitos,
  tarifas, ajustes, usuarios… invalida al confirmar; las imputaciones, tareas, partes y la auditoría (continuas) se ven
  como mucho a `MAX_EDAD_S` (30 min por defecto) y la pantalla tiene la hora. Para el control de cumplimiento, un
  cambio en MFA, SSO, claves de API, SoD o RGPD invalida al confirmar; la verificación de la cadena de auditoría del
  informe de pantalla puede ir hasta `MAX_EDAD_S` por detrás (la nocturna y el informe firmado no).
- **Privilegios:** sin cambios. Las rutas mantienen sus guardas (`presupuestos.gestionar`, `finanzas.gestionar`,
  `gobierno.administrar`); el resumen es por empresa (la de la sesión) y solo se usa si coincide con la empresa que
  pediría el cálculo; los cálculos no dependen de la persona (los acotan el filtro de empresa y RLS). La vista de
  plataforma del superadministrador (sin empresa elegida) no usa resúmenes.
- **Multitenant:** `organization_id` obligatorio (clave primaria con la empresa), política RLS de `env.py` como el
  resto; la tarea trabaja empresa a empresa con `en_cada_organizacion` (contexto, zona y `app.tenant` de cada una).
- **Auditoría:** no es un cambio de datos de negocio: la tabla es derivada (se puede vaciar y se recalcula). No deja
  entrada en `audit_logs`, como `resumen_imputaciones_*`.
- **RGPD y retención:** sin columnas de persona; `datos` repite lo que la pantalla enseña a quien tiene el permiso
  (nombres de proyectos, presupuestos, responsables, y en cumplimiento recuentos y la cabeza de la cadena), copia
  derivada de datos que ya están en sus tablas de origen. **Retención:** se rehace cada `REFRESCO_S`; lo que no lee
  nadie en `RESUMENES_PRECALCULADOS_SIN_USO_DIAS` (7) lo borra la tarea; la baja de una empresa lo borra en cascada.
  No entra en la copia RGPD genérica (no es dato de la persona: el origen sí entra) ni en el bloqueo legal (un
  resumen borrado se recalcula del origen, que es lo que se conserva). La demo no lo siembra (`EXENTAS`).
  **Evidencia:** `tests/test_resumenes_precalculados_147.py`, `docs/RENDIMIENTO.md` §11 y `docs/auditoria/PENDIENTE.md`
  (fila 147).

## 7.70 Particionado de la cadena de auditoría, los avisos y las imputaciones (PENDIENTE 148, 22-12-2026; migración 386)

`audit_logs`, `notifications` e `imputations` pasan a tablas particionadas por año en PostgreSQL (`app/db/particiones.py`,
docs/RENDIMIENTO.md). Lo que toca a GRC:

- **Integridad de la cadena (control de auditoría).** Nada cambia en la huella ni en la verificación: las filas se
  copian tal cual (comprobado: recuento, suma de `id`, suma de `seq` y `md5` de las huellas idénticos antes y después).
  El índice único `ux_audit_logs_cadena`, que PostgreSQL no admite en una particionada, se sustituye por
  `audit_log_chain_heads` y su disparador (`SECURITY DEFINER`, mismo candado por empresa que la aplicación): un `seq`
  que no sea mayor que la cabeza de su cadena se rechaza, así que tampoco puede repetirse. Los disparadores de solo
  añadir siguen en la madre (PostgreSQL los copia a cada partición) y el de `TRUNCATE` se pone en cada partición. El
  rol de la aplicación no tiene DELETE ni TRUNCATE en ninguna partición, ni escritura en `audit_log_chain_heads` (solo
  lectura; la tabla no tiene datos personales: empresa, número y huella).
- **Retención por partición.** Solo `notifications` (tipo `notifications` de `bloqueo_legal.TIPOS`): una partición
  anual se separa y se borra entera solo si la retención fila a fila borraría todas sus filas (política activa de cada
  empresa con filas en ella, fecha vencida, **ningún bloqueo legal** que retenga alguna; `legal_holds` bloqueada durante
  la comprobación y el borrado). Cada partición borrada deja `RETENTION_PARTITION_DROP` en la cadena de cada empresa
  afectada. `audit_logs` (la evidencia) e `imputations` (registro contable y fiscal) **no tienen retención**: sus
  particiones nunca se separan ni se borran.
- **RGPD.** Supresión y purga de empresa sin cambios: `purgar_auditoria_de_empresa` (dueño) borra el registro de la
  empresa en todas las particiones y también su cabeza; la retención fila a fila y los borrados por persona siguen
  igual. RLS: la política de la madre está en cada partición (leer una partición directamente tampoco se salta el
  aislamiento; probado con el rol de la aplicación). La migración borra la tabla anterior tras comprobar la copia; con
  `PARTICIONES_CONSERVAR_TABLA_ANTERIOR=1` queda una copia (`<tabla>_antes_386`) **fuera de la retención y de la
  purga**: debe borrarse a mano en cuanto se compruebe.
- **Privilegios.** Sin permisos ni pantallas nuevas. Las funciones de los disparadores son del dueño del esquema
  (`SECURITY DEFINER`, `search_path` fijo) y no se pueden ejecutar directamente.
- **Continuidad.** La migración necesita ventana de mantenimiento (escrituras bloqueadas; 15-25 s por millón de filas
  medido) y hace copia previa automática (`scripts/migrar.py`, destructiva). Vuelta atrás sin pérdida
  (`downgrade`, probado).
- **BPM / UAT:** sin cambio visible ni de proceso (mismo comportamiento y mismos errores); sin casos UAT nuevos.

## 7.71 Mantenibilidad: ficheros más cortos e imports en la cabecera (PENDIENTE 156, 22-12-2026; sin migración)

- **Qué cambia:** solo la organización del código. `bpmn_engine.py` se parte en `app/services/bpmn_motor/` (reexportado
  entero desde la ruta antigua) y 7.360 imports pasan de dentro de las funciones a la cabecera; los que deben seguir
  dentro llevan `# import tardío: <motivo>`.
- **Auditoría, RGPD y retención:** sin cambios: ninguna ruta, permiso, dato ni registro en la cadena cambia. Los
  registros (`logger`) del motor BPMN conservan el nombre `app.services.bpmn_engine`.
- **Privilegios:** sin cambios (guardas y permisos intactos; `app.main` arranca con sus 3.501 rutas).
- **BPM:** sin procesos nuevos ni cambiados; los códigos de problema del motor siguen vigilados (`test_bpm_i18n_codigos`
  lee también `bpmn_motor/`).
- **Vigilante:** `tests/test_ficheros_y_imports_156.py` (tope de líneas y cuota de imports tardíos sin motivo).

## 7.72 Pruebas con reloj fijo, hora del cálculo en pantalla y código de error sin uso (PENDIENTE 158, 159 y 161, 23-12-2026; sin migración)

- **158 (fiabilidad de la evidencia):** 79 ficheros de pruebas pasan a fecha fija (`reloj_fijo` y `timeutil`); 10
  más pasan con el PENDIENTE 162, que deja su código con un solo reloj (también la hora de cada entrada de la cadena de auditoría, que en
  producción es la misma); el enlace firmado del portal de valor
  compara su caducidad con el reloj único sin dejar de verificar la firma; los tokens de sesión siguen con el reloj
  del sistema. 1 queda con motivo
  (`test_bi_metrics_equivalencia.py`, código antiguo congelado). Esas
  pruebas que sirven de evidencia de controles ya no cambian de resultado según el día. **Control de acceso:**
  `seguridad_de_cuentas` (gracia del MFA, caducidad de la contraseña, horario de acceso, diario, alertas y controles
  del informe de cumplimiento) mide ahora con el mismo reloj con el que anota (`timeutil`); antes mezclaba
  `timeutil` y el reloj del sistema. Mismo comportamiento en producción (los dos dan la misma hora); deja de haber dos
  fuentes de «ahora» en un control de seguridad.
- **159 (transparencia del dato):** presupuestos, seguimiento de presupuesto, rentabilidad y evidencias de
  cumplimiento enseñan «Calculado el … (hace …)» con la hora de `X-Calculado-En`/`calculado_en` (§7.69): quien decide con
  cifras precalculadas sabe de cuándo son. Solo lectura de una cabecera que ya existía.
- **161:** se quita el código de error `vacaciones_insuficientes` (sin uso; el real es `saldo_insuficiente`).
- **Auditoría, privilegios, RGPD y retención:** sin cambios (ninguna ruta, permiso, dato ni registro nuevo).
- **BPM:** sin procesos nuevos ni cambiados. **UAT:** UAT-CLI-158 y UAT-CFG-307. **Manual:** «Presupuestos y
  rentabilidad» (es/en/zh). **Vigilantes:** `tests/test_reloj_fijo_155.py` (cuota) y
  `frontend/src/__tests__/CalculadoEn.test.tsx`.

## 7.73 Copias fuera de la imagen y errores del worker (PENDIENTE 164 y 165, 24-12-2026; sin migración)

- **RGPD (art. 32) y confidencialidad.** La imagen de la API contenía las copias de la base que hubiera en `backups/`
  (comprobado en una instalación de demostración: 112 MB, con `base.dump`). `.dockerignore` excluye copias, `.env`, claves
  privadas y volcados. Las imágenes anteriores se borran a mano en cada equipo (CHANGELOG, «Avisos al actualizar»). Si
  alguna con datos reales salió del equipo, se valora como posible brecha. Control: `tests/test_construccion_docker_164.py`.
- **Disponibilidad e integridad.** `setup demo` no vacía la base hasta tener las imágenes construidas, y `setup` no crea
  claves nuevas sobre una base con datos cifrados.
- **Vigilancia de SLA (`sla_monitoring`).** `sla_breach_scan` ya no falla en su primera pasada tras arrancar el worker.
- **Webhooks (`integration_connection`).** Ya no se pierden envíos porque la clave de la cuota no cupiera en la columna.
  Control: `tests/test_errores_de_arranque_165.py`.
- **Listas y logotipo (PENDIENTE 166).** Solo presentación: sin cambios en permisos, datos ni auditoría.
- **BPM.** Sin procesos nuevos ni cambios en los existentes.

## 8. Descartado (no es proceso de negocio)

Ver `SIN_PROCESO` y `SIN_PROCESO_CAPACIDAD` en `app/core/procesos_de_modulo.py` (cada uno con su motivo): búsqueda,
paneles y widgets, catálogo i18n, traducción al vuelo, WebSocket, avisos, errores del navegador, configuración
(campos personalizados, tipos de incidencia, marca, ajustes, ABAC), datos maestros (tipos de cambio, tarifas, coste
por persona), utilidades (periodo de informes, PDF, exportaciones), simulación de escenarios, «Mi cuaderno» y un stub.
`period_close` no se creó: `/periodo` es una utilidad de rangos de fechas, no un cierre.

## 9. Detalle por módulo de la API

«Auditoría de escrituras (medida)» es lo que había antes del arreglo; desde ahora todo módulo tiene, además, la
entrada común si nadie más audita.

| Módulo (`/api/v1/…`) | Escrituras | Proceso(s) BPM | ¿Tenía proceso? | Auditoría de escrituras (medida) |
|---|---:|---|---|---|
| `abac` | 9 | — (sin proceso: configuración de políticas de acceso por atributos; sus cambios se auditan y los accesos se revisan en access_review_campaign) | — | en la ruta (+ común) |
| `absences` | 36 | `absence_request` | sí, corregido | en servicios (+ común) |
| `accounting` | 4 | `invoice_workflow`, `expense_approval` | sí, corregido | en servicios (+ común) |
| `activity` | 11 | — (sin proceso: feed de actividad: registro de lo que pasa en otros módulos, no un flujo) | — | **hueco** → auditoría común |
| `advanced-config` | 28 | `user_onboarding` | **no** (nuevo) | **hueco** → auditoría común |
| `ai` | 9 | `ai_assistant_action` | **no** (nuevo) | en servicios (+ común) |
| `ai-chat` | 12 | `ai_assistant_action` | **no** (nuevo) | en servicios (+ común) |
| `ai-governance` | 5 | `ai_governance` | **no** (nuevo) | en la ruta (+ común) |
| `ai-modules` | 16 | `ai_governance` | **no** (nuevo) | **hueco** → auditoría común |
| `ai-planning` | 4 | `ai_assistant_action`, `project_lifecycle` | sí | **hueco** → auditoría común |
| `ai-providers` | 13 | `ai_governance` | **no** (nuevo) | en servicios (+ común) |
| `alerts` | 3 | `project_overrun_ml` | sí | **hueco** → auditoría común |
| `alm` | 75 | `asset_lifecycle`, `software_license_compliance` | **no** (nuevo) | en servicios (+ común) |
| `analitica` | 32 | `metric_certification`, `analytics_question_review` | sí | en servicios (+ común) |
| `analytics` | 3 | `data_governance_review` | sí | en servicios (+ común) |
| `approval-workflows` | 1 | `multi_level_approval`, `flujo:aprobacion` | sí | **hueco** → auditoría común |
| `approvals` | 21 | `multi_level_approval`, `flujo:aprobacion` | sí | en la ruta (+ común) |
| `auditorias` | 65 (medido 09-12-2026) + 1 (PENDIENTE 49: `POST /auditorias/{id}/ia/respuestas`) | `audit_execution`, `audit_nonconformity_capa`, `audit_template_publication`, `audit_program`, `layered_process_audit`, `lpa_escalation`, `form_ai_answers` | sí | en servicios (+ común) |
| `auth` | 27 | `user_onboarding`, `anomaly_detection` | sí, corregido | **hueco** → auditoría común |
| `automation-workflows` | 6 | `automation_workflow`, `flujo:automatizacion_flujo` | sí | **hueco** → auditoría común |
| `automations` | 6 | `automation_workflow`, `flujo:automatizacion_regla` | sí | **hueco** → auditoría común |
| `bi` | 65 | `data_governance_review`, `etl_pipeline`, `metric_certification` | sí | **hueco** → auditoría común |
| `billing-reports` | 18 | `invoice_workflow`, `milestone_billing`, `data_import` | sí, corregido | en servicios (+ común) |
| `bookings` | 16 | `resource_forecast` | sí | en servicios (+ común) |
| `bpmn-instances` | 9 | `workflow_blueprint` | sí | en servicios (+ común) |
| `bpmn-processes` | 11 | `workflow_blueprint` | sí | en servicios (+ común) |
| `budget-campaigns` | 2 | `budget_management` | **no** (nuevo) | **hueco** → auditoría común |
| `budget-commitments` | 1 | `budget_management` | **no** (nuevo) | **hueco** → auditoría común |
| `budget-templates` | 3 | `budget_management` | **no** (nuevo) | **hueco** → auditoría común |
| `budget-transfers` | 1 | `budget_management` | **no** (nuevo) | **hueco** → auditoría común |
| `budgets` | 17 | `budget_management` | **no** (nuevo) | **hueco** → auditoría común |
| `cab` | 4 | `cab_review`, `change_management` | sí, corregido | en la ruta (+ común) |
| `capacity` | 3 | `resource_forecast` | sí | **hueco** → auditoría común |
| `certificaciones` | 51 | `cert_program`, `cert_audit_capa`, `nis2_incident` | sí | en la ruta (+ común) |
| `changes` | 6 | `scope_change` | **no** (nuevo) | en servicios (+ común) |
| `client-errors` | 1 | — (sin proceso: registro de errores de render del navegador en el log; público y sin datos de negocio) | — | **hueco** → auditoría común |
| `clients` | 15 | `churn_prediction` | sí | en servicios (+ común) |
| `cmdb` | 76 | `change_impact_analysis`, `software_vulnerability_management`, `software_license_compliance` | sí | **hueco** → auditoría común |
| `collaboration` | 57 | `legal_hold_ediscovery` | **no** (nuevo) | en servicios (+ común) |
| `conocimiento` | 4 | `portal_knowledge_question`, `document_media_transcription`, `document_image_analysis` | sí | en la ruta (+ común) |
| `contracts` | 6 | `contract_management` | **no** (nuevo) | **hueco** → auditoría común |
| `contracts-ai` | 2 | `contract_management` | **no** (nuevo) | **hueco** → auditoría común |
| `currency` | 5 | — (sin proceso: dato maestro de tipos de cambio (alta, sincronización e histórico del BCE, PENDIENTE 77), sin ciclo de vida) | — | en la ruta (`SYNC`) (+ común) |
| `custom-fields` | 4 | — (sin proceso: configuración de campos personalizados por proyecto) | — | **hueco** → auditoría común |
| `customers` | 0 | `churn_prediction` | sí | sin escrituras |
| `dashboard` | 2 | — (sin proceso: vista y disposición personal del panel) | — | en servicios (+ común) |
| `dashboard-widgets` | 2 | — (sin proceso: disposición personal de los widgets del panel) | — | en la ruta (+ común) |
| `deliverables` | 6 | `uat_acceptance`, `milestone_billing` | sí | **hueco** → auditoría común |
| `demand` | 21 | `flujo:demanda` | sí | en servicios (+ común) |
| `developer` | 6 | `integration_connection` | **no** (nuevo) | en la ruta (+ común) |
| `documents` | 41 | `document_approval`, `document_periodic_review`, `document_retention_disposition`, `esign_workflow` | sí | en servicios (+ común) |
| `email` | 2 | `multichannel_intake` | sí | en la ruta (+ común) |
| `enterprise` | 32 | `governance_compliance` | sí | en la ruta (+ común) |
| `epic-dependencies` | 2 | `sprint_planning` | sí | **hueco** → auditoría común |
| `epics` | 27 | `sprint_planning` | sí | **hueco** → auditoría común |
| `esign` | 9 | `esign_workflow` | sí | en servicios (+ común) |
| `events` | 1 | — (sin proceso: ruta técnica de prueba del bus de eventos (fuera del esquema)) | — | **hueco** → auditoría común |
| `expenses` | 13 | `expense_approval` | sí, corregido | en servicios (+ común) |
| `forms` | 4 | `public_form_intake` | **no** (nuevo) | **hueco** → auditoría común |
| `formularios` | 17 | `audit_template_publication` | sí | en servicios (+ común) |
| `fts` | 2 | — (sin proceso: búsqueda de texto completo (solo lectura)) | — | **hueco** → auditoría común |
| `gdpr` | 3 | `gdpr_request` | sí, corregido | en la ruta (+ común) |
| `git` | 5 | `ticket_to_pr`, `product_release` | sí | **hueco** → auditoría común |
| `global-search` | 0 | — (sin proceso: búsqueda global (solo lectura)) | — | sin escrituras |
| `governance` | 10 | `legal_hold_ediscovery`, `data_governance_review`, `ai_governance` | sí | en servicios (+ común) |
| `grc` | 6 | `grc_audit`, `governance_compliance` | sí | en la ruta (+ común) |
| `identidad-externa` | 6 | `bot_identity_link` | sí | en servicios (+ común) |
| `imputations` | 11 | `timesheet_approval` | sí, corregido | en servicios (+ común) |
| `integrations` | 9 | `integration_connection`, `jira_sync` | sí | **hueco** → auditoría común |
| `integrations-hub` | 12 | `integration_connection` | **no** (nuevo) | en la ruta (+ común) |
| `internal-clients` | 16 | `internal_chargeback` | **no** (nuevo) | en servicios (+ común) |
| `internal-portal` | 4 (+4 GET de fichas 15-12-2026: sin notas internas de tickets ni credenciales de UAT) | `flujo:demanda`, `internal_chargeback` | sí | en servicios (+ común) |
| `invoices` | 6 | `invoice_workflow` | sí, corregido | en servicios (+ común) |
| `issue-types` | 4 | — (sin proceso: configuración de tipos de incidencia) | — | **hueco** → auditoría común |
| `jira` | 5 | `jira_sync` | sí | en la ruta (+ común) |
| `kb` | 4 | `kb_authoring` | sí, corregido | **hueco** → auditoría común |
| `lessons` | 8 | `lessons_learned` | **no** (nuevo) | en servicios (+ común) |
| `m365` | 11 | `integration_connection` | **no** (nuevo) | **hueco** → auditoría común |
| `mcp` | 5 | `ai_assistant_action` | **no** (nuevo) | en la ruta (+ común) |
| `meeting-assistant` | 27 | `meeting_followup` | **no** (nuevo) | en la ruta (+ común) |
| `meetings` | 2 | `meeting_followup` | **no** (nuevo) | **hueco** → auditoría común |
| `mis-datos-rgpd` | 1 | `gdpr_request` | **no** (enlazado el 10-12-2026, PENDIENTE 62) | en el servicio (+ común) |
| `milestones` | 8 | `milestone_billing` | sí | **hueco** → auditoría común |
| `notebook` | 34 | — (sin proceso: «Mi cuaderno», herramienta personal sin flujo de negocio; su RGPD, retención y bloqueo legal están en docs/CUADERNO.md) | — | en servicios (+ común) |
| `notifications` | 1 | — (sin proceso: infraestructura de avisos (leer, marcar, reglas), no un flujo) | — | en servicios (+ común) |
| `nps` | 3 | `churn_prediction` | sí | en servicios (+ común) |
| `oauth-integrations` | 3 | `integration_connection` | **no** (nuevo) | en la ruta (+ común) |
| `okrs` | 8 | `okr_cycle` | **no** (nuevo) | **hueco** → auditoría común |
| `onboarding` | 2 | — (sin proceso: guía de primeros pasos de la interfaz (ocultar)) | — | en la ruta (+ común) |
| `oracle` | 2 | `ai_governance` | **no** (nuevo) | **hueco** → auditoría común |
| `organizations` | 8 | `tenant_lifecycle` | **no** (nuevo) | en la ruta (+ común) |
| `orgs` | 2 | — (sin proceso: marca de la empresa (logo y colores)) | — | **hueco** → auditoría común |
| `overrun-prediction` | 1 | `project_overrun_ml` | sí | **hueco** → auditoría común |
| `overtime` | 11 | `overtime_request` | **no** (nuevo) | en servicios (+ común) |
| `pdf` | 1 | — (sin proceso: exportación a PDF de lo que ya existe (solo lectura)) | — | **hueco** → auditoría común |
| `performance` | 19 | `performance_review`, `review_360` | sí | **hueco** → auditoría común |
| `periodo` | 0 | — (sin proceso: utilidad de rangos de fechas para informes (solo lectura)) | — | sin escrituras |
| `permissions` | 3 | — (sin proceso: configuración de permisos de campos personalizados) | — | **hueco** → auditoría común |
| `pipeline` | 15 | `sales_process` | **no** (nuevo) | **hueco** → auditoría común |
| `pir` | 16 + 1 (PENDIENTE 49: `POST /pir/{id}/ia/respuestas`) | `post_implementation_review`, `form_ai_answers` | **no** (nuevo) | en servicios (+ común) |
| `planning` | 6 | `project_lifecycle`, `resource_forecast` | sí | en servicios (+ común) |
| `plataforma` | 2 | `superadmin_company_access` | sí | en servicios (+ común) |
| `policies` | 18 | `flujo:politica` | sí | **hueco** → auditoría común |
| `portal` | 90 (medido 09-12-2026) | `portal_conversation`, `portal_knowledge_question`, `service_request`, `portal_user_access` | sí | en servicios (+ común) |
| `portal-ai` | 1 | `portal_knowledge_question` | sí | **hueco** → auditoría común |
| `portal-call-recording` | 4 | `portal_conversation` | sí | en servicios (+ común) |
| `portfolio-intake` | 9 | `portfolio_review` | **no** (nuevo) | en servicios (+ común) |
| `portfolios` | 6 | `portfolio_review` | **no** (nuevo) | en servicios (+ común) |
| `predictions` | 2 | `incident_predictions`, `project_overrun_ml` | sí | **hueco** → auditoría común |
| `profitability` | 3 | `revenue_forecast` | sí | en servicios (+ común) |
| `project-workflows` | 8 | `flujo:estados_proyecto` | sí | **hueco** → auditoría común |
| `projects` | 21 | `project_lifecycle`, `project_phase` | sí | **hueco** → auditoría común |
| `rate-cards` | 9 | — (sin proceso: dato maestro de tarifas; su uso está en la facturación (invoice_workflow)) | — | **hueco** → auditoría común |
| `resource-demand` | 0 | `resource_forecast` | sí | sin escrituras |
| `resource-forecast` | 0 | `resource_forecast` | sí | sin escrituras |
| `resources` | 2 | `resource_forecast` | sí | **hueco** → auditoría común |
| `revenue-forecast` | 1 | `revenue_forecast` | sí | **hueco** → auditoría común |
| `revenue-recognition` | 10 | `revenue_recognition` | sí | en servicios (+ común) |
| `risk-scores` | 0 | `risk_management` | **no** (nuevo) | sin escrituras |
| `risks` | 3 | `risk_management` | **no** (nuevo) | **hueco** → auditoría común |
| `salesforce-sync` | 2 | `integration_connection` | **no** (nuevo) | **hueco** → auditoría común |
| `scenarios` | 3 | — (sin proceso: simulación de escenarios sin efectos sobre los datos reales) | — | **hueco** → auditoría común |
| `scim` | 6 | `user_onboarding`, `user_offboarding` | **no** (nuevo) | en la ruta (+ común) |
| `sd` | 266 | `incident_management`, `service_request`, `major_incident`, `problem_management`, `change_management`, `kb_authoring`, `sla_monitoring`, `ticket_assignment_ml`, `auto_resolution`, `alert_correlation`, `escalation_routing`, `oncall_scheduling`, `change_rollout`, `rca_wizard`, `kedb_lookup`, `smart_catalog`, `flujo:ciclo_ticket`, `flujo:disenador_sd` | sí, corregido | **hueco** → auditoría común |
| `security` | 15 | `access_review_campaign`, `security_change_request` | **no** (nuevo) | en la ruta (+ común) |
| `security-observability` | 5 | `anomaly_detection`, `security_incident` | sí, corregido | **hueco** → auditoría común |
| `semantic` | 11 | `semantic_feedback` | sí | en servicios (+ común) |
| `settings` | 28 | — (sin proceso: configuración de la empresa; cada cambio queda en la auditoría de ajustes) | — | en la ruta (+ común) |
| `skills` | 6 | `training_plan` | sí | **hueco** → auditoría común |
| `slack` | 3 | `integration_connection` | **no** (nuevo) | **hueco** → auditoría común |
| `smart-schedule` | 1 | `task_auto_assignment` | sí | **hueco** → auditoría común |
| `sprints` | 7 | `sprint_planning` | sí | **hueco** → auditoría común |
| `supplier-portal` | 10 (medido 09-12-2026) | `subcontractor_onboarding`, `subcontractor_invoice` | **no** (nuevo) | en servicios (+ común) |
| `suppliers` | 45 | `subcontractor_onboarding`, `subcontractor_invoice` | **no** (nuevo) | en servicios (+ común) |
| `tasks` | 11 | `task_workflow`, `task_auto_assignment` | sí | en servicios (+ común) |
| `templates` | 8 | — (sin proceso: plantillas de proyecto (configuración); el proyecto que nace de ellas sigue project_lifecycle) | — | en servicios (+ común) |
| `ticket-pr` | 10 | `ticket_to_pr` | sí | en la ruta (+ común) |
| `timesheets` | 3 | `timesheet_approval` | sí, corregido | **hueco** → auditoría común |
| `training` | 9 | `training_plan` | sí | **hueco** → auditoría común |
| `translation` | 15 | — (sin proceso: traducción al vuelo de textos (utilidad con caché técnica)) | — | en servicios (+ común) |
| `translations` | 0 | — (sin proceso: catálogo i18n que necesita la propia interfaz) | — | sin escrituras |
| `user-costs` | 8 | — (sin proceso: dato maestro de coste por persona (solo dirección y RR. HH.); se usa en rentabilidad) | — | **hueco** → auditoría común |
| `users` | 9 | `user_onboarding`, `user_offboarding` | **no** (nuevo) | en servicios (+ común) |
| `voice` | 2 | `voice_agent_ivr` | sí | **hueco** → auditoría común |
| `webhooks` | 7 | `integration_connection` | **no** (nuevo) | en la ruta (+ común) |
| `ws` | 0 | — (sin proceso: WebSocket: transporte en tiempo real) | — | sin escrituras |

