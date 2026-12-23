# PENDIENTE 55 [A2] — Auditoría de seguridad y arquitectura (09-12-2026)

Parte A2 del PENDIENTE 55 (A1 rendimiento, A2 seguridad y arquitectura, A3 calidad/código muerto/hardcode, A4
testing y usabilidad). Todo lo de abajo está **medido** con la orden que se indica; las correcciones llevan test y,
donde cabe, vigilante para que no vuelva. Commits `PENDIENTE 55 [A2]: …` en `main`.

Gravedad: **alta** (explotable por un usuario o un tercero con impacto en datos de otra empresa, identidad o
coste), **media** (explotable con condiciones o con impacto limitado), **baja** (defensa en profundidad o
higiene).

## 1. Deuda medida de la fila 55 (asignada a A2)

| # | Hallazgo | Gravedad | Evidencia | Corrección | Test / vigilante |
|---|---|---|---|---|---|
| 1 | `issue_type_service` e `ilike` sin escapar | baja | `grep 'ilike(f"%{'` → 46 sitios; con `like` y prefijos con f-string sin `escape=`, 68 en 37 ficheros. No es inyección (parámetro ligado) pero `%`/`_` del usuario eran comodines: buscar «_» devolvía todo, un patrón `%_%_%…` fuerza retroceso en la base, el filtro SCIM `userName sw` casaba cualquier carácter y la papelera/los ámbitos tomaban «/a_b» como prefijo de «/aXb» | `app/db/buscar_texto.py` (`contiene`, `empieza_por`, `escapar_like`) en los 68 sitios; las 3 copias previas (`alm_service._contiene`, `epics_service._esc`, `ticket_query_service.escapar_like`) delegan en él | `tests/test_buscar_texto_p55.py` (vigilante: ningún `like/ilike` con f-string sin `escape=`) |
| 2 | Sprints sin empresa en `cab_service/integraciones.py:150` | media | `sync_calendar` leía `Sprint` sin `organization_id` (en una sesión sin contexto, los de toda la instalación) y creaba `CalendarEvent` sin empresa (500 `fila_sin_empresa` en esa sesión); el id de calendario iba sin escapar en la ruta de la URL | Filtro por `config.organization_id` en sprints y eventos, `organization_id` en el alta, `quote(calendar_id)`; «Sprint: …» a `textos_de_salida` (es/en/zh) | `test_calendario_solo_publica_los_sprints_de_su_empresa` |
| 3 | Commit en un GET | media | Análisis AST de 3 niveles (`scratchpad/get_commit2.py`): **62** GET llegan a un `commit`. Clasificados uno a uno (§2) | 2 con efecto de negocio a POST (escaneo predictivo, importación de Xero), regenerar la narrativa IA a POST, 4 efectos auditados o acotados; el resto aceptado con motivo (§2) | `tests/test_get_sin_efectos_p55.py` |
| 4 | Cambio de correo sin verificar | alta | `user_service.update_self_profile`: medida provisional del 23-11 (solo un admin cambiaba el correo, y el suyo sin verificar). El SSO casa por correo: quien cambia su correo al de otro hereda su identidad | `seguridad_de_cuentas/cambio_de_correo.py`: enlace firmado de un solo uso al correo nuevo (con el SMTP de la empresa), aviso al antiguo, confirmación con la sesión de la misma persona (`POST /users/me/confirmar-correo`), auditoría encadenada, cierre de las demás sesiones. El admin ya no cambia el suyo sin enlace (`403 correo_propio_por_enlace`); el de otros sí, auditado | `tests/test_cambio_de_correo_p55.py` (flujo, un solo uso, enlace ajeno, correo ocupado, admin) |
| 5 | `max_age` de la cookie | baja | `cookies_de_sesion.set_auth_cookies`: con `ACCESS_TOKEN_EXPIRE_MINUTES` > `ACCESS_TOKEN_MAX_MINUTES` la cookie vivía más que el token | `max_age` = vida efectiva del token | `test_la_cookie_de_acceso_no_sobrevive_al_tope` |
| 6 | URLs sin validar http(s) (SSRF/XSS) | media | Escaneo AST de esquemas de entrada (`scratchpad/urls.py`): **41** campos `*_url`/`*link*`/`webhook` de texto libre; 34 son URLs reales (7 son ids, tipos o salida). Las que se pintan (`href`/`src`: marca, logo, favicon, privacidad, ayuda, web de proveedor, cursos, adjuntos, iconos, menciones) admitían `javascript:`/`data:` | `EnlaceSeguro` (http(s) o ruta propia) en los que se pintan; `UrlHttp`/`UrlHttpOpcional` (http(s) con servidor) en los destinos (webhooks, Slack, Teams, Jira, DocuSign, Adobe Sign, reuniones, BI). La comprobación SSRF completa sigue en `app/core/outbound_url.py` al llamar (IP global, sin credenciales, cada redirección) | `tests/test_urls_validadas_p55.py` (vigilante AST + `javascript:`, `java\tscript:`, `data:`, `file:`) |
| 7 | SMTP/Twilio globales | media | `grep 'del_entorno()\|settings.SMTP_\|TWILIO_'`: informes programados, entregas BI, resumen del chat y correo del CAB salían siempre por el SMTP del `.env`; el estado del canal SMS miraba solo `TWILIO_ACCOUNT_SID` global. El envío de SMS ya era por empresa (PENDIENTE 47) | `ServidorSmtp.de_organizacion` (empresa con la plataforma de respaldo campo a campo) en los 4 caminos; estado SMS con `_get_twilio_config(db, org)`. Quedan con el `.env` solo los envíos sin empresa (restablecimiento sin sesión de BD) | `test_estado_de_sms_mira_la_credencial_de_la_empresa`; suites de correo, BI e informes |
| 8 | 12 escrituras directas de `ticket.status` | media | `grep -E '(ticket\|duplicate)\.status\s*='`: 12 (pausa de SLA, fusión, CSAT, asignación automática, primera respuesta, respuesta del cliente ×2, cierre automático IA, automatizaciones, alta, deshacer espera). Sin historial, ciclo de vida ni auditoría | 10 por `cambiar_estado_por_automatismo` (historial, ciclo de vida, SLA y `audit_log` con `origen`); 2 aceptadas con motivo: el alta (estado inicial, sin transición) y deshacer una espera (`ticket_ops_service`, restaura la instantánea, reconcilia el SLA y deja historial) | `tests/test_estado_de_ticket_por_la_maquina_p55.py`; 566 tests de Service Desk en verde |

## 2. GET que confirman cambios (62, clasificados)

Clasificación verificada abriendo cada cadena (agente de lectura + comprobación). A = auditoría de lectura (26),
B = siembra idempotente (15), C = protocolo: OAuth/enlace/descarga con token (3), D = caché o derivado (5),
E = efecto de negocio (6), F = falso positivo del análisis (5, `resource_forecast._precargar`), y 2 ya corregidos.

| Endpoint | Clase | Decisión |
|---|---|---|
| `GET /sd/predictive/scan` | E | **Corregido**: `POST` y `sd.gestionar` (antes cualquier usuario reescribía las predicciones de todos los tickets) |
| `GET /accounting/xero/contacts?import_to_contecflow=true` | E | **Corregido**: importación en `POST /accounting/xero/contacts/import`, cada cliente auditado |
| `GET /analytics/narrative?force_refresh=true` | D con coste | **Corregido**: el GET solo usa caché; regenerar es `POST /analytics/narrative/refresh` (un enlace gastaba IA) |
| Mensajes del portal (equipo y cliente) | E | Marcar leído al abrir se **acepta** (estándar, sin efecto explotable); **corregido** el fallo: el hilo antiguo del cliente marcaba leídos los mensajes de todos sus proyectos, ahora solo los del hilo |
| Solicitudes de seguridad (`_caducar`) | E | **Corregido**: la caducidad (pending→expired) deja rastro en la cadena |
| Llamadas del chat en vivo (`ringing`→`missed`) | E | **Aceptado**: depende solo del tiempo y ya se audita (`call_missed`) |
| `get_critical_path`, `get_schedule` (`calcular_plan(guardar=True)`) | D | **Aceptado con motivo**: guarda el plan calculado (no mueve fechas; mover es `aplicar_plan`, POST). Mejora anotada: `guardar=False` cuando se verifique que la pantalla no lo necesita |
| `get_document` (URL prefirmada en caché) | D | **Aceptado**: caché técnica, no dato de negocio |
| `integration_rotation_status` | D | **Corregido** además: dato de plataforma, ahora con `integraciones.administrar` (antes cualquier usuario con empresa) |
| `GET /currency/convert` | A | **Corregido** además: `divisas.usar` como su POST |
| Matriz GRC global (`get_permissions`, `sod_check`) | B | **Corregido**: la sincronización con las rutas (crea y retira casillas globales) deja rastro |
| Resto A, B, C | — | **Aceptados**: auditoría de lecturas exigida (RGPD, prototipos, exportaciones), siembras idempotentes, callbacks OAuth con `state` de un solo uso |

## 3. Revisión completa

| Área | Medida | Resultado |
|---|---|---|
| Aislamiento multitenant | `tests/test_multitenant_estructura_2026_11_29.py` (9) y 32 ficheros de tenant/RLS/IDOR | ver §5 |
| Guardas y capacidades | `tests/test_guardas_deniegan.py` (`RUTAS_ESPERADAS` 1587 → **1590**, recontado con motivo) y `test_rutas_tapadas.py` | en verde; +3 rutas POST con capacidad |
| IDOR | Los servicios tocados resuelven por empresa (sprints, eventos, conversaciones, solicitudes); enlace de correo ligado a `sub` de la persona | `test_el_enlace_de_otra_persona_no_vale` |
| Inyección SQL | `grep -E '(text\|exec_driver_sql\|execute)\(f'` → 29: identificadores del propio código (tablas de metadatos, GUC, vistas del catálogo, rol de la `.env` en el arranque) y el `EXPLAIN` del motor analítico (SQL validada, rol restringido + RLS, sin `ANALYZE`) | sin hallazgo |
| Inyección LIKE | §1.1 | corregido |
| Subida de ficheros | `tests/test_subidas_validador_central.py` y `test_upload_security.py` (52 ficheros con `UploadFile`) | 53 en verde; todos leen con tope y validan tipo real |
| Secretos en logs/respuestas | `grep logger.*(token\|password\|secret\|api_key\|authorization)` → 19, ninguno con el valor; el modo simulado del CAB ya no escribe destinatarios ni asunto; el login deja el token solo en cookie `HttpOnly` | corregido el del CAB |
| Cabeceras | `curl -D -` a `/health`: CSP sin `unsafe-inline` en scripts, `X-Frame-Options DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP/CORP; HSTS en producción (`app/main.py:952`) | sin hallazgo |
| CSRF | POST con cookie: origen ajeno → 403, sin origen → 403, propio → pasa (401 del token de prueba). Los GET no pasan la comprobación: de ahí §2 | GET con efectos corregidos |
| Límites de tasa | 155 usos de limitador en `app/api`; login, restablecimiento y portal con límite propio | sin hallazgo nuevo |
| Dependencias con CVE | `pip-audit -r` de `requirements.lock`, `-documentos`, `-ml`, `-release`: **0**; `npm audit` (todo y `--omit=dev`): **0** | sin hallazgo. **22-12-2026:** apareció CVE-2026-137940 (Pillow 13.0.0, `ImageMath`, sin versión corregida); contecflow no usa `ImageMath`: aceptada con motivo y caducidad en `docs/seguridad/vulnerabilidades_aceptadas.json` (PENDIENTE 103) |
| Auditoría HMAC | `app/core/auditoria_de_escrituras.py` deja `API_WRITE` en toda escritura HTTP sin auditar; quedaban caminos fuera de HTTP o cambios internos: caducidad de solicitudes, matriz GRC global, importación de Xero, 10 transiciones de ticket | corregidos |
| RGPD | El cambio de correo deja el correo anterior y el nuevo en la cadena (igual que el cambio por administrador, `campos_sensibles`); el enlace no lleva datos legibles (JWT firmado con huella del correo); los logs del correo no llevan direcciones | sin dato nuevo fuera de la cadena |
| Arquitectura: capas | `grep` en `app/api`: 2 `db.query`, 0 `db.add`, 1 `commit` | endpoints sin acceso a datos salvo 3 líneas heredadas |
| Arquitectura: ciclos | Grafo de importaciones de primer nivel (`scratchpad/ciclos.py`): 1 594 módulos, 6 187 aristas, **0 ciclos** (Tarjan) | sin hallazgo |
| Arquitectura: duplicados | 3 escapes de LIKE → 1; vía única de cambio de estado de ticket | corregido |

## 4. Escaneo autenticado con ZAP (Docker)

Detalle en [`docs/seguridad/pruebas_de_intrusion.md`](../seguridad/pruebas_de_intrusion.md) §3.2. Script:
`INTRUSION_TOKEN` (cabecera `Authorization` por el entorno) y exclusión de las rutas de sesión
(`INTRUSION_EXCLUIR_AUTENTICADO`). Medido:

| Pasada | Peticiones | 200 | 401 | 500 | ZAP |
|---|---:|---:|---:|---:|---|
| 1 (sin exclusión) | 99 128 | 54 | 41 981 | 1 | el escaneo llamó a `POST /auth/sessions/revoke-all` a los 2 s: revocación inmediata correcta, escaneo inútil |
| 2 (con exclusión) | 80 711 | 2 815 | 217 | 132 | 0 críticas, 0 altas, 2 medias, 4 bajas: **superada** |

| Hallazgo | Gravedad | Corrección |
|---|---|---|
| 65 × 500 por `IntegrityError` (ids inexistentes en el cuerpo) | baja | 409 `datos_relacionados_no_validos` sin texto de la base, manejador común en `app/main.py` |
| 15 × 500 por enum sin validar (`PresenceIn.status`, `SkillIn.category`); una categoría basura guardada rompía `GET /skills/matrix` | baja | enums en los esquemas (422) |
| 1 × 500 por zona horaria de 300 caracteres (`OSError` de `ZoneInfo`) | baja | `OSError` en las 4 validaciones de zona |
| Traza completa en `warning` por cada token mal formado | baja | `debug` sin traza (inundación del log) |
| 48 × 500 Celery sin Redis; 2 × 500 multiparte con texto (FastAPI) | — | aceptados: entorno de la prueba y librería |
| CORS `*` en la página de estado pública, CSP `style-src 'unsafe-inline'`, Content-Type de SSE/OAuth | media/baja | aceptados con motivo |

Tests: `tests/test_errores_de_entrada_p55.py`, `tests/test_pruebas_intrusion_p54.py` (exclusión y token por entorno).

## 5. Tests ejecutados (solo lo tocado) y fallos ajenos encontrados

Medido con 15 GB libres y 4 CPU (`-n 4`). Todo lo tocado en verde. Fallos que **ya fallaban sin estos cambios**
(comprobado con `git stash`) y no son de A2:

- `test_ip_de_accesos_externos.py::test_migracion_260_unica_cabeza_autonoma_y_aditiva` y
  `test_ticket_a_pr_gitlab.py::test_migracion_300_cabeza_unica`: aparecen cabezas nuevas (261, 304, 306) de otros agentes.
- `test_rutas_del_frontend.py` (2): el frontend llama a `GET /sd/assignment/stats`, que no existe.
- `test_incidencias_usuarios_2026_11_23.py::test_9_…azure_ad…`: `SSOConfig.provider` de 8 caracteres en `String(6)`.
- `test_textos_de_salida_sin_frases_fijas.py`: frases fijas en `actualizaciones/ejecutor.py`, `pir/ia.py`, `conocimiento/vision.py`, `client_portal_service/peticiones.py`.
- `test_revision_grc_2026_11_16.py` (3), `test_seguridad_de_cuentas_2026_11_23.py::test_historial_impide_reutilizar`, `test_vigilantes_grc_bpm_2026_11_30.py` (2).
- `test_errores_sin_codigo.py`: `analitica_ocupada` en `analitica/sql/sesion.py` sin catálogo.
- Arreglados aquí por ser de seguridad: `test_organization_tenant_isolation.py` (ruta nueva
  `POST /webhooks/livekit-egress/{org_id}` del PENDIENTE 51 sin revisar: firmada con el secreto de esa empresa, se
  registra como `machine`) y `test_tenant_filter_fail_closed.py` (`FlujoMotorViejo` exento desde el 09-12 sin
  anotar: estado de la instalación, solo lo escribe el reloj de sistema; registrado con motivo).
- Aviso: un `.env` en la raíz (el que crea `preparar_local.py env` para levantar la API) hace fallar 6 tests del
  portal en otros idiomas; sin él pasan (33/33). El de esta ejecución se retiró.
- `test_auditoria_2026_11_arquitectura_c2.py::test_37…` (`except Exception` en `app/worker.py:1154`),
  `test_informes_unicos.py::test_la_identidad_de_sistema…` (`rgpd_tratamiento` con `db=None`),
  `test_motor_analitico_f5.py::test_el_data_explorer_se_retiro…`, `test_multitenant_abiertos_2026_11_29.py::test_el_tenant_declarado…`.

Quedan para el 62 (suite completa).

## 6. Avisos al actualizar

En `CHANGELOG.md` (sección PENDIENTE 55 [A2]): búsquedas con `%`/`_` literales; correo propio solo por enlace;
`GET /sd/predictive/scan` y la importación de Xero por GET ya no escriben; `force_refresh` del GET de la narrativa
ignorado; `*_url` con esquema distinto de http(s) → 422.
