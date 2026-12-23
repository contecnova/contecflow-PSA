# Tareas del worker

Referencia de las tareas de fondo. Fuente de verdad: `app/worker.py`
(`celery_app`, `beat_schedule` y las tareas `@celery_app.task`). Revisado contra
el código el 2026-11-23 (59 entradas de `beat_schedule`, 63 tareas `@celery_app.task`; **medido de nuevo el 09-12-2026 importando `app.worker`: 74 entradas y 83 tareas** (PENDIENTE 54: +2 y +2 con `pam-caducar` y `cierre-caducar`); **10-12-2026: +1 y +1 con `auditoria-verificar-cadena` (PENDIENTE 71)**; **el 01-12-2026: 71 entradas y 81 tareas, todas en esta página**; 30-11-2026: -1 y -1 con la retirada de `purgar-registro-de-conectores`; 30-11-2026: +2 y +2 con `auditorias-planificar` y `auditorias-escalar`, Auditorías F3); si algo de aquí no coincide con `app/worker.py`, manda
el código.

## Cómo se ejecutan

- **Celery**: broker y backend de resultados = `REDIS_URL`; todas las tareas
  viven en `app.worker` (`include=["app.worker"]`). Zona horaria del calendario:
  `DEFAULT_TIMEZONE` (por defecto `Europe/Madrid`), no UTC.
- **Dos planificadores, uno solo activo**:
  - `ENABLE_APSCHEDULER=1` (por defecto): APScheduler dentro del proceso de la
    API. `_replicar_celery_beat` (`app/main.py`) registra cada entrada de
    `beat_schedule` con la misma cadencia (id `beat_<clave>`,
    `max_instances=1`, `coalesce=True`) y ejecuta el cuerpo de la tarea en el
    propio proceso. Job store SQLAlchemy sobre `DATABASE_URL`; no da bloqueo
    distribuido entre varios procesos de API.
  - `ENABLE_CELERY_BEAT=1` (alias heredado `CELERY_BEAT`): proceso `celery beat`
    aparte (servicio `beat` de `docker-compose.yml`, singleton) más el servicio
    `worker` (`--concurrency=${WORKER_CONCURRENCY:-4}`). Recomendado en
    producción con más de una réplica de la API.
  - Los dos a la vez: el arranque aborta (`_enforce_scheduler_mode_safety`)
    salvo `FAIL_ON_DUAL_SCHEDULER=0`.
- **Contexto de organización**: cada tarea está en una de cuatro formas,
  declaradas en `app/worker.py` y comprobadas por
  `tests/test_auditoria_2026_11_arquitectura_c2.py`:
  - *por organización*: `en_cada_organizacion` (`app/services/trabajos_de_fondo.py`)
    corre el trabajo una vez por organización activa, con su sesión, su tenant y su zona
    horaria (`timeutil.today()` es el día de la empresa, no el UTC; 16-12-2026);
  - *por sujeto* (`TAREAS_POR_SUJETO`): el contexto sale del argumento;
  - *por fila* (`TAREAS_POR_FILA`): el servicio publica la organización de cada
    fila que procesa;
  - *global* (`TAREAS_GLOBALES`): mantenimiento de plataforma.

  Auditoría 22-11-2026: toda tarea corre como **trabajo de sistema declarado**
  (`app.worker.TareaDeSistema` → `trabajo_de_sistema("tarea:<nombre>")`, también
  cuando APScheduler la llama directamente), así que una sesión del worker sin
  empresa ya no pasa en silencio por el filtro (`app/db/contexto_de_tenant.py`).
  Para trabajar en una empresa, `con_empresa(db, org)` por iteración (lo usa
  `en_cada_organizacion`; no admite `None`). Fuera de una tarea (scripts), una
  sesión sin contexto falla (`TENANT_SESION_SIN_CONTEXTO=cerrar`, defecto desde
  el 23-11-2026): decláralo con `declarar_sistema(db, "motivo")` o
  `fijar_contexto(db, org, "motivo")`. `segundo_plano.encolar` sin Celery corre
  la función dentro de `trabajo_de_sistema("segundo plano: <función>")`.

- **Errores**: un fallo se registra con traza y se relanza (Celery lo marca
  FAILURE); no se devuelve `{"error": ...}`.
- **Métricas**: con APScheduler, `attach_apscheduler_metrics` mide cada trabajo
  (ver `docs/OBSERVABILIDAD.md`).

## Tareas bajo demanda (sin calendario)

| Tarea (nombre Celery) | Forma | Qué hace |
|---|---|---|
| `app.worker.deliver_webhook` (`deliver_webhook_task`) | sujeto | Entrega un webhook; `max_retries=3`, reintentos a 60 s, 300 s y 1800 s |
| `app.worker.ejecutar_en_segundo_plano` | sujeto | Ejecuta lo encolado con `app.core.segundo_plano.encolar` |
| `app.worker.run_agent_task` | sujeto | NexusAgent en segundo plano; `max_retries=0`, `time_limit=CELERY_AGENT_TASK_TIME_LIMIT` (300 s), `soft_time_limit=CELERY_AGENT_TASK_SOFT_TIME_LIMIT` (280 s) |
| `app.worker.sync_connector_data` | sujeto | Sincroniza un conector ETL de BI de una organización (lo encola `sincronizar_conectores_etl`) |

## Calendario (`beat_schedule`)

Horas en `DEFAULT_TIMEZONE`. Día de la semana en notación Celery (0 = domingo).

| Clave beat | Tarea | Cadencia | Forma | Qué hace |
|---|---|---|---|---|
| `perf-reminders-daily` | `run_perf_reminders` | cada 15 min; cada empresa a su `NOTIFICATIONS_PERF_REMINDERS_TIME` local (09:00) | organización | Recordatorios de evaluaciones de desempeño pendientes |
| `run-alert-engine-daily` | `run_alert_engine` | cada 15 min; cada empresa a su `NOTIFICATIONS_ALERTS_TIME` local (08:00) | organización | Motor de alertas |
| `budget-campaign-reminder` | `recordar_campana_de_presupuestos` | cada 15 min; cada empresa a su `NOTIFICATIONS_BUDGET_CAMPAIGN_TIME` local (08:30) | organización | Aviso a responsables con presupuestos sin enviar al cerrar la campaña |
| `check-missing-imputations` | `check_missing_imputations` | cada 15 min; cada empresa a su `NOTIFICATIONS_MISSING_IMPUTATIONS_TIME` local (18:00), a quien ese día trabaja según su horario | organización | Quién no ha imputado horas hoy |
| `generate-retainer-invoices` | `generate_retainer_invoices` | diaria 07:00 | organización | Facturas de proyectos `recurring_retainer` en su día |
| `run-scheduled-reports` | `run_scheduled_reports` | cada hora :00 | organización | Único motor de envíos programados (F5, 29-11-2026) y, desde la migración 221 (24-11-2026), una sola tabla: `scheduled_reports` guarda los informes con tipo y los programas del generador único (`report_type = "informe"`, antes entregas de BI en `app_settings`) (`scheduled_reports.ejecutar_programados_vencidos`) |
| `run-key-rotation` | `run_scheduled_rotation` | diaria `KEY_ROTATION_RUN_HOUR`:17 (por defecto 02:17) | global | Rotación del material de claves |
| `jira-periodic-sync` | `jira_periodic_sync` | cada 30 min | organización | Trae incidencias de Jira de las organizaciones con Jira configurado |
| `process-approval-timeouts` | `process_approval_timeouts` | cada hora :00 | fila | Acciones de vencimiento de pasos de aprobación caducados (`app.services.approval_engine`) **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano). |
| `revenue-monthly-recognition` | `revenue_monthly_recognition` | diaria 02:00 | organización | ASC 606: reconoce el mes anterior donde es día 1 en su zona (idempotente) |
| `ml-model-retrain` | `ml_model_retrain` | día 1, 03:00 | organización | Reentreno del modelo de sobrecoste |
| `semantic-retrain-profiles` | `semantic_reentrenar` | cada hora :23 | organización | Asignación por IA: reconstruye los perfiles (texto desde el historial + embeddings) cuando la hora UTC es múltiplo de `SEMANTIC_RETRAIN_INTERVAL_HOURS` de la empresa (24 por defecto; 0 lo apaga). 23-11-2026 |
| `analitica-carga-almacen` | `analitica_cargar_almacenes` | cada hora, :07 | por empresa | Motor analítico: carga incremental (o completa cuando toca) del almacén DuckDB de cada empresa con el almacén activo (`docs/MOTOR_ANALITICO.md` §6) |
| `sla-breach-scan` | `sla_breach_scan` | cada 5 min | organización | Estado de SLA, avisos de riesgo/incumplimiento y escalado |
| `sd-leer-buzones` | `sd_leer_buzones` | cada 2 min | fila | Buzón de soporte de cada organización (IMAP o Microsoft 365) |
| `sd-ticket-events` | `sd_procesar_eventos_de_ticket` | cada minuto (y al confirmar) | fila | Bandeja de eventos de ticket: avisos, correo, webhooks, flujos |
| `automations-events` | `automations_procesar_eventos` | cada minuto | fila | Reglas de automatización de los eventos anotados |
| `automations-scan` | `automations_escanear` | cada `AUTOMATIONS_SCAN_MINUTES` (15) | fila | Disparadores de fecha y umbral |
| `flujos-reloj` | `flujos_reloj` | cada minuto | organización (y fila) | **UN reloj para todos los flujos** (D-01, [propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md) P1): recorre `flujos_comunes.reloj.RELOJES` y despierta cada motor en su cadencia de siempre — temporizadores BPMN y esperas del diseñador del SD y de los flujos de automatización cada minuto, vencimientos de aprobaciones a las :00, plazos de la demanda a las :10 (por empresa) y, a las :20, la retirada del motor viejo de los flujos de automatización y del diseñador del SD cuando ya no le queda nada en curso (`flujos_comunes.retirada.retirar_si_vacio`, FLUJOS_EN_BPM P6). Desde la P4 (30-11-2026) los disparos nuevos de la cola de flujos de automatización arrancan instancias BPMN y sus esperas las despierta el temporizador BPMN. Un motor que falla no para a los demás. |
| `bpmn-timers` | `bpmn_vencer_temporizadores` | cada minuto | fila | Temporizadores BPMN vencidos **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano). |
| `sd-flujos-esperas` | `sd_flujos_despertar_esperas` | cada minuto | fila | Despierta las ejecuciones del diseñador de flujos del SD cuyo `wait` venció (`workflow_engine.tick_waiting`). D-24 (30-11-2026): antes lo hacía un bucle en cada proceso de la API (`collaboration/_scheduler.py`), doble con varias réplicas **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano). **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano; medido el 01-12-2026 en `flujos_comunes.reloj.RELOJES`). |
| `automatizaciones-cola-de-flujos` | `automatizaciones_procesar_cola_de_flujos` | cada minuto | fila | Elementos vencidos de `workflow_queue`: el paso siguiente a un `wait` de los flujos de automatización y los reintentos (`cola_de_flujos.process_workflow_queue_record`). D-24: antes solo avanzaban al pulsar «procesar cola» **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano). **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano; medido el 01-12-2026 en `flujos_comunes.reloj.RELOJES`). |
| `colaboracion-purgar-suscripciones-push` | `colaboracion_purgar_suscripciones_push` | diaria 04:10 | global | Retención: borra las suscripciones push inactivas de más de 30 días. D-24: antes en el bucle de la API |
| `webhooks-entrantes-reintentar` | `webhooks_entrantes_reintentar` | cada minuto | fila | D-17 (01-12-2026, [integraciones/WEBHOOKS_ENTRANTES.md](integraciones/WEBHOOKS_ENTRANTES.md)): reintenta las llamadas entrantes cuyo proceso falló y ya toca; cada recepción en su empresa (`webhooks_entrantes.recepciones`) |
| `cuaderno-avisos` | `cuaderno_avisos` | cada 5 min | organización | Mi cuaderno: avisa de las casillas con aviso vencido y sin marcar (una vez por aviso) |
| `cuaderno-papelera` | `cuaderno_papelera` | diaria 03:55 | organización | Mi cuaderno: borra lo que lleva en la papelera más de `trash_days` (respeta el bloqueo legal, tipo `notebooks`) |
| `ticket-pr-sincronizar` | `ticket_pr_sincronizar` | cada 5 min | organización | Del ticket al PR (migración 203): lleva el estado del cambio (CAB) al PR y cierra ejecuciones colgadas. Nunca fusiona |
| `bpm-flujos-reconciliar` | `bpm_flujos_reconciliar` | diaria 03:40 | organización | Flujos de los editores en el BPM: crea, versiona (huella) o archiva lo que el enganche tras confirmar no vio (migración 227, docs/BPM.md §12) |
| `problem-auto-detect` | `problem_auto_detect` | cada hora :05 | organización | Crea Problems por incidentes repetidos |
| `cmdb-discovery` | `cmdb_discovery_run` | cada 15 min | organización | Discovery de CMDB de los proveedores cuya ventana venció |
| `cmdb-software-diario` | `cmdb_software_diario` | diario 04:20 | organización | CMDB de software: avisos (si `auto_sync`), reevaluación de hallazgos y SLA, caducidad de excepciones, ticket automático (uno por producto y versión, PENDIENTE 81) (docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md) |
| `change-impact-batch-score` | `change_impact_batch_score` | cada 10 min | organización | Puntúa cambios pendientes de CAB |
| `routing-outcome-scan` | `routing_outcome_scan` | cada hora :20 | organización | Resultado de asignaciones de tickets cerrados |
| `predictive-scan` | `predictive_scan` | cada 30 min | organización | Predicciones sobre tickets abiertos |
| `predictive-model-eval-retrain` | `predictive_model_eval_retrain` | cada 6 h, :10 | organización | Salud de modelos predictivos y reentreno condicional |
| `asset-expiry-scan` | `asset_expiry_scan` | diaria 07:05 | organización | Ticket de renovación de activos que vencen (`SD_ASSET_REFRESH_DAYS`) |
| `analytics-snapshot` | `analytics_snapshot` | cada hora :50 | organización | Instantánea de KPIs ITSM |
| `compliance-check` | `compliance_check` | lunes 06:00 | organización | Informe ITIL/ISO 20000 |
| ~~`bi-scheduled-delivery`~~ | `bi_scheduled_delivery_run` | retirada del beat (F5) | — | Las entregas de BI las despacha `run-scheduled-reports`; la tarea (alias una versión) se retiró el 08-12-2026 (PENDIENTE 33) |
| `bi-kpi-push` | `bi_kpi_push` | cada 5 min | organización | KPIs de BI al canal de Redis |
| `bi-ml-retrain` | `bi_ml_retrain` | domingo 03:30 | organización | Precalienta modelos de anomalías de BI |
| `purgar-empresas-caducadas` | `purgar_empresas_caducadas` | diaria 02:40 | global | Borra empresas cuya cuarentena de baja venció |
| `actualizar-tipos-de-cambio` | `actualizar_tipos_de_cambio` | diaria 16:30 | global | Tipos del BCE si `EXCHANGE_RATES_AUTO_UPDATE` está activo |
| `aplicar-retencion` | `aplicar_retencion` | diaria 02:55 | organización | Políticas de retención (respetan el bloqueo legal); además, copias RGPD caducadas, retención del chat y de las grabaciones del portal y, desde el 01-12-2026 (migración 260), las IP de las consultas de externos por enlace de más de `EXTERNAL_ACCESS_IP_RETENTION_DAYS` (salvo bloqueo legal; [seguridad/ip_de_accesos_externos.md](seguridad/ip_de_accesos_externos.md)). Desde el 14-12-2026 (PENDIENTE 79, migración 372), antes de todo y una vez para todas las empresas: crea las particiones futuras de `security_events` y `ai_usage_logs` y borra enteras las que vencen del todo sin bloqueo legal (`app/db/particiones.py`) |
| `ausencias-pasada-diaria` | `ausencias_pasada_diaria` | diaria 07:10 | organización | Ausencias: repetir, recordar, vencer, escalar, lista de espera |
| `purgar-cache-de-traducciones` | `purgar_cache_de_traducciones` | diaria 03:25 | por empresa | Borra la caché de traducciones sin usar más de `TRANSLATION_CACHE_RETENTION_DAYS` (180; 0: nunca) |
| `purgar-caducados-de-seguridad` | `purgar_caducados_de_seguridad` | diaria 03:45 | por empresa | Borra tokens de BI embebido, enlaces públicos de estado de proyecto y códigos de verificación caducados o usados hace más de 30 días (`app/services/caducados_de_seguridad.py`; 29-11-2026, docs/seguridad/multitenant.md §6.5) |
| `volcar-lecturas-de-superadmin` | `volcar_lecturas_de_superadmin` | cada 15 min | por empresa | Vuelca en la auditoría de la empresa una entrada `SUPERADMIN_READ` por contador de franja cerrada del registro agregado de lecturas del superadmin; cierra (auditado) los accesos a empresa caducados y borra los cerrados hace más de `SUPERADMIN_ACCESS_RETENTION_DAYS` (`app/services/lecturas_de_superadmin.py`; 30-11-2026, docs/seguridad/multitenant.md §7) |
| `resumen-diario-de-avisos` | `resumen_diario_de_avisos` | cada hora :05 | organización | Resumen diario de avisos (una vez al día por usuario desde `NOTIFICATIONS_DIGEST_HOUR`) |
| `kb-calidad` | `kb_pasada_de_calidad` | diaria 03:10 | fila | Artículos sin revisar y pares contradictorios de la KB |
| `autonomous-agent-scan` | `autonomous_agent_scan` | cada 5 min | organización | Agente autónomo sobre tickets nuevos |
| `kedb-expiry-scan` | `kedb_expiry_scan` | diaria 06:30 | organización | Errores conocidos caducados vuelven a investigación |
| `kedb-effectiveness-scan` | `kedb_effectiveness_scan` | diaria 07:00 | organización | Efectividad de cada error conocido |
| `alert-correlation-scan` | `alert_correlation_scan` | cada 30 min | organización | Agrupa alertas abiertas y crea Problems |
| `bi-connector-sync` | `sincronizar_conectores_etl` | cada hora :01 | global | Encola `sync_connector_data` por cada conector ETL activo |
| `evm-curva-s-diaria` | `guardar_puntos_de_curva_s` | diaria 02:25 | organización | Un punto diario de la curva S (PV, EV, AC) de cada proyecto activo (migración 173) |
| `externos-caducidad` | `externos_caducidad` | diaria 06:30 | organización | Externos: aviso de fin de acceso, accesos caducados y asignaciones vencidas (migración 178) |
| `seguridad-de-cuentas-diario` | `seguridad_de_cuentas_diario` | diaria 06:40 | organización | Políticas de cuenta (migración 199): desactiva cuentas inactivas, avisa de la caducidad de contraseñas y caduca dispositivos de confianza |
| `alm-altas-y-bajas` | `alm_altas_y_bajas` | diaria 06:50 | organización | Licencias y hardware, fase 4: bajas programadas y fines de contrato, licencias tras la baja y devoluciones |
| `alm-daily` | `alm_daily` | diaria 07:10 | organización | Licencias y hardware: asignaciones vencidas, renovaciones (`auto_renew`, decisiones), preavisos y préstamos |
| `alm-uso-sincronizar` | `alm_uso_sincronizar` | cada hora :35 | organización | Licencias, fase 2: lee cada fuente de uso activa cuyo intervalo (`ALM_USAGE_SYNC_INTERVAL_HOURS`) venció |
| `alm-uso-pasada-diaria` | `alm_uso_pasada_diaria` | diaria 07:40 | organización | Licencias, fase 2: software no controlado en gastos y recuperación de licencias sin uso |
| `reuniones-sondeo` | `reuniones_sondeo` | cada 15 min | organización | Asistente de reuniones: recoge Teams/Meet terminadas, manda bots de calendario y renueva la suscripción de Graph |
| `reuniones-retencion` | `reuniones_retencion` | diaria 03:40 | organización | Asistente de reuniones: borra audio y transcripciones caducados (respeta el bloqueo legal) |
| `demanda-plazos` | `demanda_plazos` | cada hora :10 | organización | Flujo de demanda: avisa al acercarse y al vencer el plazo de cada fase (migración 195) **D-01 (30-11-2026): ya no tiene entrada propia en beat; la despierta `flujos-reloj` en la misma cadencia** (la tarea sigue registrada para lanzarla a mano). |
| `cert-vencimientos` | `cert_vencimientos` | diaria 07:35 | organización | Certificaciones (migración 212, docs/CERTIFICACIONES.md): avisos de certificados por vencer y auditoría del ciclo, evidencias que caducan y CAPA vencidas (una vez cada uno); evidencia de las tareas enlazadas cerradas |
| `cert-nis2-relojes` | `cert_nis2_relojes` | cada 15 min | organización | Certificaciones: avisos de los relojes NIS2 (6 h antes y al vencer la alerta de 24 h, la notificación de 72 h y el informe final), una vez cada uno |
| `pir-vencidas` | `pir_vencidas` | diaria 07:20 | organización | PIR (migración 206, docs/PIR.md): aviso previo (`aviso_dias_antes`) y aviso de vencida, una vez cada uno, al responsable y al dueño del cambio o PM |
| `documentos-disposicion` | `documentos_disposicion` | diaria 02:45 | organización | Gestor documental (migración 222, docs/DOCUMENTOS.md §7): documentos con la retención vencida (la mayor de su tipo y su carpeta, desde su último cambio; `conservar_hasta` la aplaza) → a la papelera, decisión pendiente con aviso al autor (tipo con disposición «aprobar») o nada («conservar»). Lo que coincide con un bloqueo legal (también por carpeta y toda su rama) no se toca |
| `documentos-purgar-papelera` | `documentos_purgar_papelera` | diaria 03:15 | organización | Gestor documental: borra (filas y ficheros) lo que lleva más de `DOCUMENTOS_PAPELERA_DIAS` (30) en la papelera, salvo lo bloqueado (queda auditado `PURGE_HELD`); después, las carpetas de la papelera vencidas y vacías |
| `documentos-purgar-adjuntos-huerfanos` | `documentos_purgar_adjuntos_huerfanos` | diaria 03:35 | organización | D-27 (migración 257, [DOCUMENTOS.md](DOCUMENTOS.md) §28): borra (filas y ficheros, de su almacén) los documentos propiedad de un módulo cuya ficha dueña ya no existe (gasto, página o dueña del cuaderno, conversación o mensaje de un chat, proyecto, proveedor) cuando se borró fuera del ORM; lo hacían las claves ajenas en cascada de las tablas de adjuntos. Respeta el bloqueo legal del tipo de cada módulo (`expense_attachments`, `notebook_attachments`, …) |
| `documentos-revision-periodica` | `documentos_revision_periodica` | diaria 07:25 | organización | Gestor documental: avisa al autor de cada documento vigente cuya revisión periódica (meses del tipo) ha vencido, una vez por plazo (`REVIEW_DUE` en la auditoría) |
| `conocimiento-reintentar` | `conocimiento_reintentar` | cada 15 min | organización | Índice de documentos (F2, migración 224, docs/DOCUMENTOS.md §16): indexa lo pendiente (documentos con `estado_indice` vacío o `pendiente`, también la primera vez tras actualizar) y reintenta lo que falló, `CONOCIMIENTO_LOTE_REINDEXADO` por pasada; tras `CONOCIMIENTO_REINTENTOS_MAX` intentos, `fallido` |
| `conocimiento-salud` | `conocimiento_salud` | diaria 04:40 | organización | Índice de documentos: fuentes «indexadas» sin fragmentos y vectores de otro modelo → pendientes; fragmentos huérfanos → fuera (lo bloqueado se retira sin borrar) |
| `documentos-transcribir` | `documentos_transcribir` | cada 5 min | organización | F5 del gestor documental: transcribe los vídeos y audios pendientes (o sin proveedor, por si ya lo hay) con el STT propio; lo confidencial solo en local (docs/DOCUMENTOS.md §27.2). Cola `documentos`; sin Redis, ejecutor propio «documentos» de APScheduler. También va a la cola `documentos`: `documentos-*` y `conocimiento-*` |
| `auditorias-planificar` | `auditorias_planificar` | diaria 06:15 | organización | Auditorías F3 (migración 231, docs/AUDITORIAS.md §12.6): genera las auditorías de los planes activos (programa aprobado o en curso) hasta su antelación, con la recurrencia RRULE, la asignación (fija, rotación, aleatoria, por carga; sin ausentes ni el auditado si el tipo exige independencia) y, en LPA, las preguntas del banco; idempotente por la clave de ocurrencia (único por empresa, dos planificadores no duplican); después, el aviso previo al auditor (una vez). Interruptor `aud_configuracion.planificador_activo` |
| `auditorias-escalar` | `auditorias_escalar` | cada hora :25 | organización | Auditorías F3: reglas de escalado de la empresa (`aud_reglas_escalado`: auditoría vencida, acción vencida, NC mayor, nota roja, tras N horas) → aviso por el sistema común, registro en `aud_escalados` (una vez por regla y objeto), proceso BPM si la empresa lo tiene publicado; resuelve lo que ya no cumple. Interruptor `aud_configuracion.escalado_activo` |
| `pam-caducar` | `pam_caducar` | cada 5 min | organización | PENDIENTE 54 (docs/seguridad/elevacion_temporal.md): marca `caducada` las elevaciones temporales activas pasadas de su ventana y las peticiones sin decidir a tiempo, con `EXPIRE` en la cadena de auditoría (fuera de la ventana nunca cuentan, aunque esta tarea no haya pasado). Ajuste `PAM_SOLICITUD_CADUCA_HORAS` |
| `cierre-caducar` | `cierre_caducar` | cada hora :35 | organización | PENDIENTE 54 (docs/CIERRE_DE_PERIODOS.md): marca `caducada` las peticiones de reapertura de periodo sin decidir en `CIERRE_REAPERTURA_CADUCA_HORAS`, con `EXPIRE` en la cadena de auditoría |
| `auditoria-verificar-cadena` | `auditoria_verificar_cadena` | diaria `AUDIT_CHAIN_CHECKPOINT_HOUR`:`AUDIT_CHAIN_CHECKPOINT_MINUTE` (por defecto 03:05) | organización | PENDIENTE 71 (DECISIONES §11): verifica entera la cadena `audit_logs` de cada empresa (`punto_de_control_de_la_cadena.verificar_y_avanzar`) y, sin roturas, avanza el punto de control (`audit_chain_checkpoints`) que usa el informe de cumplimiento para verificar solo el tramo nuevo. Con roturas (o la cadena más corta que el punto: truncamiento) el punto no avanza y avisa a los administradores (`security_alert`). Deja `VERIFY audit_chain` en la cadena |
| `resumen-imputaciones` | `resumen_imputaciones_actualizar` | diaria 02:45 | organización | PENDIENTE 79, pieza 2 (docs/RENDIMIENTO.md): avanza la frontera del resumen mensual de imputaciones (`resumen_imputaciones_mes`/`_total`/`_estado`) de cada empresa hasta el mes en curso: solo los meses nuevos y lo que falte convertir de moneda. Derivado (sin cadena de auditoría: se rehace entero con `python -m app.services.resumen_de_imputaciones reconstruir`). Interruptor `RESUMEN_IMPUTACIONES_ACTIVO` |
| `resumenes-precalculados` | `resumenes_precalculados_recalcular` | cada `RESUMENES_PRECALCULADOS_CADA_MIN` min (10) | organización | PENDIENTE 147: rehace los resúmenes de presupuestos, rentabilidad y cumplimiento que ya no valen o pasan de `RESUMENES_PRECALCULADOS_REFRESCO_S`; crea los de por defecto y borra los que nadie lee en 7 días. Cola pesada. Derivado (se rehace entero). Interruptor `RESUMENES_PRECALCULADOS_ACTIVO` |
| `mantenimiento-reindexar` | `mantenimiento_reindexar` | semanal, `REINDEX_DIA_SEMANA` `REINDEX_HORA`:`REINDEX_MINUTO` (por defecto domingo 04:30) | global | PENDIENTE 79, pieza 7 (docs/RENDIMIENTO.md «Mantenimiento de la base», `app/db/mantenimiento.py`): solo PostgreSQL, con el dueño del esquema (`DATABASE_MIGRATIONS_URL`). `REINDEX INDEX CONCURRENTLY` (no bloquea escrituras) de los índices inválidos y de los B-tree con hinchazón estimada ≥ `REINDEX_HINCHAZON_MIN_PCT` y tamaño ≥ `REINDEX_TAMANO_MIN_MB`, como mucho `REINDEX_MAX_INDICES`; uno que falla no para los demás. Deja en el registro el aviso de crecimiento si alguna tabla pasa de `CRECIMIENTO_UMBRAL_TABLA_MB`. No cambia datos (sin cadena de auditoría). Interruptor `REINDEX_ACTIVO`; a mano: `python -m app.db.mantenimiento reindexar` |

## Límites y reintentos

Solo los declarados en cada tarea: `deliver_webhook` (3 reintentos) y
`run_agent_task` (límites de tiempo de arriba, sin reintentos). El resto no
fija `time_limit` ni `max_retries`: usa los valores por defecto de Celery. No hay
configuración global de `result_expires`, prefetch ni pool en `app/worker.py`.

## Uso manual

```python
from app.worker import run_alert_engine
run_alert_engine.delay()   # por Celery (requiere worker)
run_alert_engine()         # en el propio proceso
```

```bash
celery -A app.worker.celery_app inspect active
celery -A app.worker.celery_app inspect scheduled
```

Añadir una tarea periódica: definirla en `app/worker.py` en una de las cuatro
formas, añadir su entrada en `beat_schedule` y, si es por sujeto, por fila o
global, registrarla en su diccionario (`TAREAS_*`); APScheduler la replica sin tocar `app/main.py`.
