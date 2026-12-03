# Lo que queda por hacer en contecflow — lista única (03-12-2026)

Única fuente de TODO lo pendiente: sustituye al antiguo estado y cola de encargos, a los informes de la auditoría del 22-11, a los
planes de `docs/propuestas/` y a lo hablado en las sesiones del 01 al 03-12. Las decisiones del usuario y las
especificaciones aprobadas están en [`docs/DECISIONES.md`](../DECISIONES.md). Regla: **lo que no está completo y
probado no está hecho**. Estado medido en el código el 03-12-2026 (barrido de docs, informes, CHANGELOG, marcas
`TODO`/`FIXME` y tests saltados). Último commit subido: `f936db22`.

Esfuerzo: S < 1 h · M 1–3 h · L 3–8 h · días = jornadas de ~8 h (conmigo y hasta 3 agentes; el límite de uso de 5 h
puede alargarlo en el calendario). Impacto: crítico / alto / medio / bajo. Las fases 4 y 5 las fijó el usuario al final.

## Fase 1 — Seguridad, fallos que se ven y lo que bloquea (primero)

| # | Tarea | Estado medido / prueba | Impacto | Esfuerzo |
|---|---|---|---|---|
| 1 | Cambiar los secretos que estuvieron en el `.env` del historial de GitHub (lo hace el usuario) | Pendiente | Crítico | S |
| 2 | **Edición de documentos por WebSocket sin permiso de edición**: quien solo puede leer reenvía cambios a los demás | `ws.py:868` exige solo «viewer»; `_bucle_de_documento` (`ws.py:806`) reenvía cualquier `update` | Crítico | S |
| 3 | **Pausa del SLA contada dos veces** en la ruta de facturación y sin auditoría (esconde incumplimientos) | `billing_reports_service/sla.py:186-190` suma la pausa y retrasa los vencimientos; `sla_service.vencimiento_efectivo` la vuelve a sumar | Alto | S |
| 4 | Pasar la **suite completa de tests** (621 ficheros, incluidos los de PostgreSQL con `setup test-postgres`) y corregir | No se pasa desde `174fe9fa`; ~20 commits después | Alto | 0,5–1 día |
| 5 | Comprobaciones a mano del usuario: Certificaciones desde la pantalla; cuaderno en Docker; certificar en Analítica › Catálogo `personas_activas` y las 14 métricas de auditorías | Sin hacer | Alto | S |
| 6 | **SoD (separación de funciones) en gran parte decorativa**: `roles_conflict` no se evalúa, borrar una regla la borra de verdad, falta `resolved_by`, severidad siempre «critical» | `grc_service.py:510` | Alto | M |
| 7 | **RGPD**: dos registros de solicitudes (`/gdpr/requests` y `/bi/gdpr/dsr`) y sin autoservicio del interesado en el portal (decisión del usuario pendiente) | `bi_gdpr.py:182`, `cab.py:370` | Alto | 1–2 días |
| 8 | **IA agnóstica en TODA la plataforma, como contecmind** (decisión del usuario 03-12; `DECISIONES.md` §5): cada empresa elige entre todos los proveedores que existan, en la nube o locales, para **chat/agentes, vectores, voz a texto, visión y del ticket al PR**; un solo catálogo y la lista de modelos pedida al proveedor; ningún proveedor ni modelo fijado en el código (los valores por defecto locales son una opción más). Incluye: (a) catálogo igual al de contecmind (~20: Anthropic, OpenAI, Gemini, Azure, Mistral, DeepSeek, Groq, xAI, Together, Fireworks, DeepInfra, OpenRouter, SiliconFlow, Cohere, Qwen, Kimi, NVIDIA…, cualquier compatible con OpenAI —vLLM, LM Studio— y locales: Ollama, FastEmbed); (b) vectores con todos los que los ofrecen, búsqueda «por significado» real (hoy TF-IDF), reindexado al cambiar de modelo, coste en `AIUsageLog`; (c) voz a texto con cualquier proveedor del catálogo y sin «openai» por defecto; la transcripción de colaboración, los bots de reuniones y el módulo de IA pasan por el selector común; (d) el agente del ticket al PR acepta todo el catálogo; (e) vigilante en la suite: ningún nombre de proveedor ni modelo fuera del catálogo; (f) prueba real con uno en la nube y uno local en cada uso | Medido 03-12: `AIProviderType` 8 tipos (`models/ai_providers.py:15`) frente a ~20 en contecmind; descubrimiento de modelos solo para 5 familias (`ai_provider_service/clientes.py:300-380`); vectores solo openai/azure/mistral/ollama (`conocimiento/vectores.py:48`), Gemini no; voz a texto: 4 proveedores y «openai» por defecto (`stt/__init__.py:33,65,89`, `reuniones/transcripcion.py:25`); solo OpenAI en `collaboration/_transcription.py:49`, `collaboration/bots.py:571`, `ai_modules/_base.py:352` y `endpoints/ai_modules.py:303`; modelo por defecto fijo `claude-haiku-4-5` (`config_groups/ai_config.py:117`); ticket al PR 8 tipos (`ticket_a_pr/opencode.py:39`) | Alto | 3–5 días |
| 9 | Avisos de npm abiertos y **dependencias de Python sin lockfile ni hashes** (`--require-hashes`) | npm sin medir (falta `npm audit` con red); Dockerfile instala `requirements.txt` tal cual | Alto | M |
| 10 | Borrar las copias temporales con datos personales de `backups/` (7 `.db` de antes de migrar, `contecflow-docker-20261202-060820`, `pg_antes_de_258.dump`) | Siguen en disco | Medio (GRC) | S |
| 11 | `scripts/asignar_filas_globales.py --aplicar` no se ha ejecutado nunca ni está en el setup | No aparece en setup.sh ni setup.bat | Medio | S |
| 12 | Aviso en la nota de versión: quien usa los `AZURE_*` globales se queda sin Graph (`M365_PLATFORM_CREDENTIALS_ENABLED`) | No está en el CHANGELOG | Medio (corte al actualizar) | S |
| 13 | Vigilancia de rendimiento: tope de consultas por ruta en un test, `pg_stat_statements` y panel de Grafana con `contecflow_http_db_queries`; levantar y verificar la pila de observabilidad | Solo el contador por petición (`e67468cf`) | Alto | M |
| 14 | Coste fijo de cada petición: una sesión por petición, `set_config` una vez por transacción, caché corta de rol/permisos; con los 764 tests de aislamiento | Mejoras sueltas; el plan del caso 1 no | Muy alto | L |
| 15 | Sondeo del navegador: avisos por WebSocket; fuera el temporizador de 5 s | `Layout.tsx:724` | Alto | M |

## Fase 2 — Fallos de negocio, lo que quedó a medias y rendimiento concreto

| # | Tarea | Estado medido / prueba | Impacto | Esfuerzo |
|---|---|---|---|---|
| 16 | Importar desde Salesforce falla al crear la oportunidad (`code` NOT NULL sin valor) | `salesforce_service.py:70` | Medio | S |
| 17 | Portal: rechazar una CR ya implementada la deja `rejected`; aprobación con `requested_by=None`; UAT con resultado no válido cuenta como `passed`; el panel enseña `budget_hours` sin `can_view_budget`; `test_credentials` en claro; el NPS divide entre encuestas sin puntuación | `peticiones.py:341,362`, `uat.py:43`, `panel.py:244-247,350` | Medio | M |
| 18 | Contratos: horas consumidas cuentan imputaciones borradas y se reparten entre contratos; `update_work_order` acepta cualquier campo | `contract_service.py:160,181` | Medio (dinero) | S–M |
| 19 | Las variables de Terraform (pueden ser secretas) vuelven en la respuesta | `bookings_service/aprovisionamiento.py:124` | Medio | S |
| 20 | El tipo de cambio no recibe la empresa: en el worker puede usar el de otra | `get_fx_rate`, `currency_rates_service` | Medio | M |
| 21 | Clave de la cadena de auditoría derivada de `SECRET_KEY` (rotarla deja filas `unknown_key`): llavero propio | `app/db/cadena_auditoria.py:10,57,203` | Medio | M |
| 22 | Alta en el portal manda la contraseña por correo: invitación de un solo uso | `client_portal_service/clientes.py:81-118` | Medio | M |
| 23 | Decidir y aplicar si `documentos.ver` cierra las rutas de siempre a los externos | `endpoints/documents.py` sin `requiere_capacidad` | Medio | S–M |
| 24 | Refresco OAuth de las integraciones de colaboración: al caducar el token deja de funcionar sin avisar | `_integrations_clients.py:34` | Medio | M |
| 25 | Retención y RGPD de los datos de uso de M365 por persona y de los bloques de negocio en `AppSetting` (~15 servicios `bi_*`) | `bi_o365_service.py:11` | Medio (RGPD) | S–M (o365); días (todo) |
| 26 | Clientes vinculados a contratos ALM (siempre vacíos: apunta a contratos del pipeline) | `alm_service.py:142` | Medio | 0,5 día |
| 27 | Documentos de demanda al gestor documental (como D-27) | `demand_documents` guarda su fichero | Medio | 0,5 día |
| 28 | Filtro por rol en la lista de Proveedores (la API ya admite `?role=`) | Sin `role=` en `pages/proveedores` | Medio | S–M |
| 29 | Datos no secretos de e-firma en una sola fuente (D-16) | Duplicados entre ajustes y credenciales | Medio | 0,5 día |
| 30 | Historiales fuera de la cadena común (escalados SD, `activity_events`, `project_changelog_entries`): a la cadena o justificación aceptada | Sin hacer | Medio (GRC) | 1 día |
| 31 | D-12: dos programadores de informes (`scheduled_reports.py` y `bi_report_delivery_service.py`, y `scheduled_reports_compat.py`) | Siguen los dos | Medio | S–M |
| 32 | D-33: `/documents` servido por 3 routers según el orden de registro | `routers/delivery.py:95-102` | Bajo–medio | M |
| 33 | Retirar lo que se mantiene por compatibilidad: 41 rutas `deprecated`, `POST /analytics/ask`, tarea `bi_scheduled_delivery_run`, redirecciones `/report-builder` y `/data-explorer`, claves `bi.phase3.versioning.*` (con fecha y aviso) | `docs/integraciones/RUTAS_OBSOLETAS.md` | Medio | M |
| 34 | Redirecciones de Ajustes y de BI con parámetro en la tabla común (D-40; el usuario debe confirmar si sigue siendo tarea: llevan lógica propia) | Fuera de `rutasAntiguas.ts` | Bajo | M |
| 35 | Estado de tarea propio sin catálogo sale con su código; rótulos de métricas fuera de una petición en castellano | Sin hacer | Medio | M |
| 36 | Columnas del ERP (exportación de asientos con columnas técnicas: formato de intercambio frente a legible) | Sin hacer | Bajo | 0,5 día |
| 37 | Auditorías: anotar fotos (difuminar caras), sin conexión para externos, leer el QR del ámbito con la cámara, comprimir el vídeo en el dispositivo, auditoría in situ desde la autoevaluación del proveedor, paneles predefinidos en `informes.yaml`; la sesión de la PWA sin red queda como decidió el usuario (no se guarda) | Sin código | Medio | 2–3 días |
| 38 | 29 plantillas BPM del frontend que el backend no siembra (sembrar con pasos reales o retirar) y plantillas BPM globales frente a `bpmn_process_versions` NOT NULL (decisión) | `docs/BPM.md` §13; `empresa_obligatoria.py:59` | Medio | 0,5–1 día |
| 39 | Certificaciones: importar el texto oficial desde fichero; editar agenda y muestras en pantalla | Sin subida ni edición | Bajo | M |
| 40 | Gestor documental: coste de los vectores en `AIUsageLog`; favoritos; fichas de enlace más allá de proyecto y cliente | `conocimiento/vectores.py` no registra uso | Bajo | M |
| 41 | Rendimiento casos 3, 4, 7, 8 y 5 (paneles del motor, pantallas pesadas, agregados por mes, capacidad en bucle, IA 1+N); método en `docs/propuestas/RENDIMIENTO.md` | Sin hacer | Alto en paneles y pantallas concretas | 1,5–2 días |
| 42 | Catálogo de conectores que promete lo que no existe: 7 del marketplace sin código (varios `is_certified`), sincronización bidireccional de Salesforce, `GET /labels` responde 501: marcar o retirar ya; hacerlos si se decide | `marketplace_service.py:73-103`, `salesforce_service.py:157`, `labels.py` | Medio | S (marcar); días (hacer) |
| 43 | Documentación desfasada: `MOTOR_ANALITICO.md:502` (sin_aclarar ya hecho) y su propuesta :754,775; `DOCUMENTOS.md` :1090-1092 (la imagen sí trae LibreOffice/whisper), :309/:485 (docling ya medido), :259/:725 (marca de agua hecha); `SERVICE_DESK.md:1058`; `NUMERACION.md:69-72`; `BPM.md:418`; `AUDITORIAS.md:389`; `README.md` :1998 (Auditorías «en construcción») y :2583 (búsqueda por significado aún no existe); `GUIA_DE_DISENO.md:1219` (enlace roto); `REFERENCIA_DE_AJUSTES.md:1423`; `pruebas_de_conexion.md:64` | Errores de documentación | Bajo | S–M |

## Fase 3 — Funcionalidad nueva aprobada y pruebas reales

| # | Tarea | Estado medido / prueba | Impacto | Esfuerzo |
|---|---|---|---|---|
| 44 | «Del ticket al PR»: ver salir el PR repitiendo la prueba fuera de la red con inspección TLS | Probado hasta el agente | Medio | S |
| 45 | «Del ticket al PR»: GitLab (MR en borrador, statuses, token) y repositorios grandes (los proveedores de modelo van en el punto 8) | Solo GitHub; probado con Gemini | Medio | M–L |
| 46 | Host Docker dedicado para los agentes en producción (necesita servidor) | Sin hacer | Medio | 0,5–1 día |
| 47 | Probar las integraciones con credenciales reales: Jira, Xero, QuickBooks, Qualys, Tenable, OpenExchangeRates/BCE, Salesforce, Graph/M365, IMAP, Alertmanager, Twilio, bots de Teams y reuniones, NVD/OSV/EPSS/KEV, SSH/WinRM/EDR, descubrimiento k8s/vSphere/Azure/GCP, STT | Solo tests con dobles (CHANGELOG:308) | Alto | días (según cuentas) |
| 48 | Pruebas de extremo a extremo (`tests_e2e/`, Playwright): pasarlas y ponerlas al día con los módulos nuevos | No se han pasado en esta ronda | Alto | 1 día |
| 49 | IA que propone respuestas en PIR y auditorías (nunca en desempeño, actas ni formularios públicos) | Sin hacer | Medio-alto | 1–2 días |
| 50 | Igualar contecmind, resto (con el catálogo agnóstico del punto 8; los modelos citados son la opción local por defecto, cambiable): IA local para lo confidencial (p. ej. Qwen2.5), visión de imágenes y fotogramas con cualquier proveedor con visión (local p. ej. Qwen2.5-VL), búsqueda de imágenes (CLIP o el proveedor elegido), tablas de PDF, detección de datos personales antes de indexar | Sin hacer | Alto | 2–3 días |
| 51 | Grabar y transcribir en el servidor las llamadas del portal (egress de LiveKit) | Solo se guarda el consentimiento | Medio | 1–2 días |
| 52 | S3 por empresa | `s3_service.py:131` | Medio | días |
| 53 | Sistema de actualizaciones en Configuración (especificación en DECISIONES): versiones publicadas, N-1 sin saltos, aceptación con SoD, firma, copia previa, migraciones, reinicio, salud y vuelta atrás automática; prueba con dos versiones reales | Sin hacer | Alto | 4–6 días |
| 54 | Certificar contecflow: elevación temporal (JIT), clasificación de la información y prototipos, cifrado en reposo con KMS, cierre de periodos común, zonas y conductos en la CMDB, modelado de amenazas, pruebas de intrusión, prueba de recuperación (DR) | `docs/seguridad/ciclo_de_desarrollo_seguro.md` §8 | Alto | 5–8 días |

## Fase 4 — Auditoría completa (al final, fijado por el usuario)

| # | Tarea | Estado medido / prueba | Impacto | Esfuerzo |
|---|---|---|---|---|
| 55 | Auditoría completa: código, código muerto, arquitectura, seguridad, usabilidad, valores fijos y diseño, con todo corregido e informe. Incluye la deuda menor medida: 19 `TODO #56` (relaciones sin inversa), 27 comentarios «TODO type» desfasados, `TODO #82` (claves de consulta), 2 tests con skip permanente a borrar, 25 `assert hasattr/callable`, `time.sleep`, umbral de cobertura (decisión), `issue_type_service` sin empresa y `ilike` sin escapar, CSV con coma, sprints sin empresa en `cab_service/integraciones.py:150`, correo «enviado» en simulado, commit en un GET, `rules_json` sin lector, `metrics`/`olap` sin distinguir error de vacío, esquemas sin `Decimal`/`max_length`, 12 escrituras directas de `ticket.status`, SMTP/Twilio globales, cambio de correo sin verificar, `max_age` de cookie, URLs sin validar http(s), claves i18n sin uso, idioma por defecto (decisión) | Sin hacer | Muy alto | 5–8 días |
| 56 | Deuda del kit de diseño: 73 incumplimientos en 55 ficheros con cupo y «lo que queda» de GUIA_DE_DISENO §15 | `frontend/kit-pendientes.json` | Medio | L |
| 57 | Revisar uno a uno los ~1 275 hallazgos de la línea base multitenant | Clasificados por tipo, no leídos | Muy alto | 3–5 días |
| 58 | Revisión de seguridad de `TenantSession.execute` / `_es_recarga` | Sin hacer | Muy alto | 0,5 día |
| 59 | Revisión completa de capacidades, privilegios y SoD de toda la herramienta | Solo vigilantes y rutas tocadas | Alto | 1–2 días |
| 60 | Rendimiento casos 6 y 10 con datos de volumen real | Sin hacer | Medio en producción | 0,5–1 día |

## Fase 5 — Lo último (fijado por el usuario)

| # | Tarea | Estado medido / prueba | Impacto | Esfuerzo |
|---|---|---|---|---|
| 61 | Refactorizar las 283 funciones complejas registradas hasta dejar la lista vacía | `tests/test_complejidad_no_empeora.py` | Alto | 5–8 días |
| 62 | Test completo final (toda la suite, PostgreSQL y extremo a extremo), corregir y subir | — | Obligatorio | 1–2 días |

**Total aproximado: 57–89 jornadas (unas 11–18 semanas).** Más incertidumbre en 47, 52, 54, 55, 57 y 61.

## Ya hecho y comprobado (no volver a ponerlo)
Traducciones (~72 000 revisadas, vigilante en la suite); vigilante de longitudes de columna; «Contesta igual» lee
`sin_aclarar`; setup.bat = setup.sh probados; docling medido y descartado; gestor documental F0–F5; Auditorías F0–F7 y
cierre; duplicados del inventario salvo D-12, D-33 y lo listado arriba; barrido de identificadores; textos del servidor
por idioma; IP del auditor externo aparte; firmas SSH obligatorias en producción; exportación a SIEM, registro del
superadmin, flujo NIS2 y aviso de vulnerabilidades; id del participante en la PIR tras RGPD; numeración común en
Auditorías; séptimo lenguaje de condiciones; FK con `ON DELETE`; `.env` fuera de git; renovación del token de Xero;
`bot_token` cifrado; adjuntos del correo entrante validados.
