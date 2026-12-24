from celery import Celery, Task
from celery.schedules import crontab
from celery.signals import worker_init
from app.core.config import settings
from app.core.resumen_de_error import resumen_de_error


class TareaDeSistema(Task):
    """Cada tarea corre como trabajo de sistema DECLARADO, con su nombre.

    Auditoría 22-11-2026 (informe 02, «causa de fondo»): una sesión del worker
    sin contexto pasaba sin filtro de empresa y en silencio. Ahora la tarea lo
    declara (`trabajo_de_sistema("tarea:<nombre>")`); las que trabajan por
    empresa lo acotan con `con_empresa`/`como_organizacion` por iteración
    (`trabajos_de_fondo.en_cada_organizacion`), que manda sobre esto. Vale en el
    worker y en las llamadas directas de APScheduler (`task(...)`).
    """

    def __call__(self, *args, **kwargs):
        from app.db.contexto_de_tenant import trabajo_de_sistema
        from app.db.tiempos_limite import como_tareas
        # PENDIENTE 100: llamada en la API (APScheduler, en línea), con los tiempos límite de tareas, no los de la API.
        with trabajo_de_sistema(f"tarea:{self.name}"), como_tareas():
            return super().__call__(*args, **kwargs)


@worker_init.connect
def _tiempos_limite_de_tareas(**_kwargs) -> None:
    """PENDIENTE 100: el worker de Celery abre sus conexiones con `DB_TAREAS_*` (antes de crear los procesos hijos)."""
    from app.db.tiempos_limite import TAREAS, fijar_perfil
    fijar_perfil(TAREAS)


celery_app = Celery(
    "contecflow",
    task_cls=TareaDeSistema,
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    # Todas las tareas @celery_app.task viven en este mismo módulo (app.worker),
    # no en "app.tasks" (que no existe). Apuntamos include al módulo real para que
    # el worker las descubra al arrancar. Ver beat_schedule ("app.worker.<task>").
    include=["app.worker"],
)

celery_app.conf.beat_schedule = {
    # Recordatorios de evaluaciones de desempeño — a NOTIFICATIONS_PERF_REMINDERS_TIME
    # local de cada empresa (09:00 por defecto; antes 09:00 fijas del worker, 19-11-2026)
    "perf-reminders-daily": {
        "task": "app.worker.run_perf_reminders",
        "schedule": crontab(minute="*/15"),
    },
    # 19-11-2026 (semana laboral): alertas, campaña de presupuestos e
    # imputaciones van a la hora LOCAL de cada empresa. La entrada corre cada
    # cuarto de hora y cada pasada procesa solo las empresas cuya hora (en su
    # DEFAULT_TIMEZONE) cae en el tramo de su ajuste NOTIFICATIONS_*_TIME
    # (08:00, 08:30 y 18:00 por defecto, las horas fijas de antes):
    # `trabajos_de_fondo.organizaciones_a_su_hora`.
    # Motor de alertas — a diario a NOTIFICATIONS_ALERTS_TIME
    "run-alert-engine-daily": {
        "task": "app.worker.run_alert_engine",
        "schedule": crontab(minute="*/15"),
    },
    # Recordatorio de la campaña de presupuestos (revisión 2026-11) — a NOTIFICATIONS_BUDGET_CAMPAIGN_TIME
    "budget-campaign-reminder": {
        "task": "app.worker.recordar_campana_de_presupuestos",
        "schedule": crontab(minute="*/15"),
    },
    # Imputaciones sin hacer — a NOTIFICATIONS_MISSING_IMPUTATIONS_TIME; solo a
    # quien ese día trabaja según su horario efectivo (antes, L-V fijo).
    "check-missing-imputations": {
        "task": "app.worker.check_missing_imputations",
        "schedule": crontab(minute="*/15"),
    },
    # Externos (migracion 178): aviso de fin de acceso y caducidad — a diario 06:30
    "externos-caducidad": {
        "task": "app.worker.externos_caducidad",
        "schedule": crontab(hour=6, minute=30),
    },
    # 23-11-2026: cuentas inactivas, avisos de caducidad de contraseña y
    # dispositivos de confianza caducados (docs/seguridad/politicas_de_cuenta.md).
    "seguridad-de-cuentas-diario": {
        "task": "app.worker.seguridad_de_cuentas_diario",
        "schedule": crontab(hour=6, minute=40),
    },
    # Recurring retainer invoices — runs daily at 07:00, checks retainer_day
    "generate-retainer-invoices": {
        "task": "app.worker.generate_retainer_invoices",
        "schedule": crontab(hour=7, minute=0),
    },
    # Informes programados — cada hora. F5 del motor analítico (29-11-2026): es el ÚNICO motor de
    # envíos programados; también despacha las entregas de BI (antes `bi-scheduled-delivery`, :45).
    "run-scheduled-reports": {
        "task": "app.worker.run_scheduled_reports",
        "schedule": crontab(minute=0),  # every hour at :00
    },
    # Key material rotation
    "run-key-rotation": {
        "task": "app.worker.run_scheduled_rotation",
        "schedule": crontab(hour=settings.KEY_ROTATION_RUN_HOUR, minute=17),
    },
    # Jira bidirectional sync — pull updated issues every 30 minutes
    "jira-periodic-sync": {
        "task": "app.worker.jira_periodic_sync",
        "schedule": crontab(minute="*/30"),
    },
    # Reconocimiento ASC 606: se COMPRUEBA a diario, no una vez al mes.
    #
    # Auditoría 2026-08. Antes era `crontab(day_of_month=1, hour=2)`, un único
    # disparo para todo el mundo, y eso desplazaba el periodo de las
    # organizaciones al oeste de UTC: a las 02:00 del día 1 en Madrid, en UTC−6 es
    # todavía el día 31 del mes anterior, así que su «mes anterior» salía un mes
    # antes de lo debido y el mes que de verdad acababa de cerrar no se reconocía
    # nunca. La tarea recorre ahora las organizaciones y sólo actúa sobre las que
    # están en su día 1, así que cada una recibe exactamente un cierre por mes.
    #
    # Correr a diario es seguro porque el lote es idempotente: la guarda de
    # `revenue_service._ya_reconocido` más el índice único de la revisión 091.
    # Antes de ese arreglo, repetirlo duplicaba ingresos.
    "revenue-monthly-recognition": {
        "task": "app.worker.revenue_monthly_recognition",
        "schedule": crontab(hour=2, minute=0),  # a diario a las 02:00 de DEFAULT_TIMEZONE
    },
    # ML model retraining — 1st of every month at 03:00 (after revenue recognition)
    "ml-model-retrain": {
        "task": "app.worker.ml_model_retrain",
        "schedule": crontab(day_of_month=1, hour=3, minute=0),
    },
    # 23-11-2026: perfiles del motor de asignación por IA. Corre cada hora y cada
    # empresa reentrena cuando le toca según SEMANTIC_RETRAIN_INTERVAL_HOURS
    # (por defecto 24; 0 lo apaga): `semantic_engine_service.reentrenar_empresa`.
    "semantic-retrain-profiles": {
        "task": "app.worker.semantic_reentrenar",
        "schedule": crontab(minute=23),
    },
    # (29-11-2026, F4 del motor analítico) Retirado `olap-nightly-etl`: el almacén OLAP
    # compartido entre empresas ya no existe; lo sustituye la carga por empresa de abajo.
    # Motor analítico (29-11-2026, docs/MOTOR_ANALITICO.md §6): carga incremental del almacén
    # DuckDB de cada empresa (fichero por empresa); completa cuando toca (ANALITICA_CARGA_COMPLETA_HORAS).
    "analitica-carga-almacen": {
        "task": "app.worker.analitica_cargar_almacenes",
        "schedule": crontab(minute=7),
    },
    # ── Fase 1 ITSM tasks ──────────────────────────────────────────────────────
    # SLA: estado, avisos y escalado — cada 5 minutos. Con 15, un P1 de una
    # hora podia pasar de «en riesgo» a incumplido sin aviso intermedio.
    "sla-breach-scan": {
        "task": "app.worker.sla_breach_scan",
        "schedule": crontab(minute="*/5"),
    },
    # Correo entrante: buzon de soporte de cada organizacion.
    "sd-leer-buzones": {
        "task": "app.worker.sd_leer_buzones",
        "schedule": crontab(minute="*/2"),
    },
    # Bandeja de eventos de ticket: red de seguridad del encolado al confirmar.
    "sd-ticket-events": {
        "task": "app.worker.sd_procesar_eventos_de_ticket",
        "schedule": crontab(minute="*"),
    },
    # Automatizaciones: bandeja de eventos (red del encolado al confirmar) y
    # barrido de fechas y umbrales cada AUTOMATIONS_SCAN_MINUTES.
    "automations-events": {
        "task": "app.worker.automations_procesar_eventos",
        "schedule": crontab(minute="*"),
    },
    "automations-scan": {
        "task": "app.worker.automations_escanear",
        "schedule": crontab(minute=f"*/{max(1, settings.AUTOMATIONS_SCAN_MINUTES)}"),
    },
    # D-01 / FLUJOS_EN_BPM P1 (30-11-2026): UN reloj para todos los flujos. Sustituye a las
    # cinco entradas sueltas de antes (`bpmn-timers`, `process-approval-timeouts` a las :00,
    # `sd-flujos-esperas` y `automatizaciones-cola-de-flujos` de D-24, `demanda-plazos` a las :10):
    # `flujos_comunes.reloj.RELOJES` despierta cada motor en su cadencia de siempre. Las tareas
    # sueltas siguen registradas para lanzarlas a mano.
    "flujos-reloj": {
        "task": "app.worker.flujos_reloj",
        "schedule": crontab(minute="*"),
    },
    # D-17 (01-12-2026): reintentos de los webhooks entrantes cuyo proceso falló.
    "webhooks-entrantes-reintentar": {
        "task": "app.worker.webhooks_entrantes_reintentar",
        "schedule": crontab(minute="*"),
    },
    # D-24: mantenimiento diario de colaboración (antes en el bucle de la API).
    "colaboracion-purgar-suscripciones-push": {
        "task": "app.worker.colaboracion_purgar_suscripciones_push",
        "schedule": crontab(hour=4, minute=10),
    },
    # BPM (migración 227): reconciliación diaria de los flujos de los editores con sus procesos
    # (lo que el enganche tras confirmar no ve: UPDATE masivos, SQL a mano, restauraciones).
    "bpm-flujos-reconciliar": {
        "task": "app.worker.bpm_flujos_reconciliar",
        "schedule": crontab(hour=3, minute=40),
    },
    # Problem auto-detection — every hour at :05
    "problem-auto-detect": {
        "task": "app.worker.problem_auto_detect",
        "schedule": crontab(minute=5),
    },
    # CMDB auto-discovery — every 15 min; per-provider cadence respected via next_run_at (ITSM-P04)
    "cmdb-discovery": {
        "task": "app.worker.cmdb_discovery_run",
        "schedule": crontab(minute="*/15"),
    },
    # ITSM-P05: Change Impact — batch-score pending changes every 10 minutes
    "change-impact-batch-score": {
        "task": "app.worker.change_impact_batch_score",
        "schedule": crontab(minute="*/10"),
    },
    # ITSM-P07: ML Routing outcome backfill — every hour at :20
    "routing-outcome-scan": {
        "task": "app.worker.routing_outcome_scan",
        "schedule": crontab(minute=20),
    },
    # Phase 2 — Predictive Intelligence scan — every 30 minutes
    "predictive-scan": {
        "task": "app.worker.predictive_scan",
        "schedule": crontab(minute="*/30"),
    },
    # Phase 2 — Predictive model evaluation/retraining trigger — every 6 hours
    "predictive-model-eval-retrain": {
        "task": "app.worker.predictive_model_eval_retrain",
        "schedule": crontab(minute=10, hour="*/6"),
    },
    # Phase 2 — Asset expiry scan — daily at 07:05
    # Licencias y hardware, fases 1 y 3: vence asignaciones, aplica renovaciones
    # (auto_renew y decisiones) y avisa de preavisos y prestamos. A diario.
    "alm-daily": {
        "task": "app.worker.alm_daily",
        "schedule": crontab(hour=7, minute=10),
    },
    "asset-expiry-scan": {
        "task": "app.worker.asset_expiry_scan",
        "schedule": crontab(hour=7, minute=5),
    },
    # Phase 3 — ITSM metric snapshot — every hour at :50
    "analytics-snapshot": {
        "task": "app.worker.analytics_snapshot",
        "schedule": crontab(minute=50),
    },
    # Phase 3 — Compliance check — weekly on Mondays at 06:00
    "compliance-check": {
        "task": "app.worker.compliance_check",
        "schedule": crontab(hour=6, minute=0, day_of_week=1),
    },
    # ── BI Phase 2 tasks ──────────────────────────────────────────────────────
    # BI KPI snapshot push via Redis — every 5 minutes
    "bi-kpi-push": {
        "task": "app.worker.bi_kpi_push",
        "schedule": crontab(minute="*/5"),
    },
    # BI ML model retrain (Prophet / LightGBM) — weekly on Sundays at 03:30
    "bi-ml-retrain": {
        "task": "app.worker.bi_ml_retrain",
        "schedule": crontab(hour=3, minute=30, day_of_week=0),
    },
    # Revision multitenant 2026-11: borra las empresas cuya cuarentena de baja vencio.
    "purgar-empresas-caducadas": {
        "task": "app.worker.purgar_empresas_caducadas",
        "schedule": crontab(hour=2, minute=40),
    },
    # Tipos de cambio del BCE (auditoria 2026-11: EXCHANGE_RATES_AUTO_UPDATE se
    # editaba en Ajustes y no habia ningun trabajo que lo leyera).
    "actualizar-tipos-de-cambio": {
        "task": "app.worker.actualizar_tipos_de_cambio",
        "schedule": crontab(hour=16, minute=30),  # el BCE publica hacia las 16:00 CET
    },
    # Retención y bloqueo legal (revisión 2026-11).
    "aplicar-retencion": {
        "task": "app.worker.aplicar_retencion",
        "schedule": crontab(hour=2, minute=55),
    },
    # Ausencias (tarea #25): partes que se repiten, recordatorios antes de
    # vencer, vencidos y escalado; y la lista de espera por si subió un cupo.
    "ausencias-pasada-diaria": {
        "task": "app.worker.ausencias_pasada_diaria",
        "schedule": crontab(hour=7, minute=10),
    },
    # Licencias y hardware, fase 2 (16-11-2026): uso real. Cada hora mira qué fuentes
    # tocan (cada una cada ALM_USAGE_SYNC_INTERVAL_HOURS); a diario, recuperación y gastos.
    "alm-uso-sincronizar": {
        "task": "app.worker.alm_uso_sincronizar",
        "schedule": crontab(minute=35),
    },
    "alm-uso-pasada-diaria": {
        "task": "app.worker.alm_uso_pasada_diaria",
        "schedule": crontab(hour=7, minute=40),
    },
    # PENDIENTE 42 (09-12-2026): conectores del marketplace con código. Cada hora, las
    # instalaciones cuya `sync_frequency` toca (hourly/realtime: 1 h; daily: 24 h; manual: nunca).
    "conectores-marketplace-programados": {
        "task": "app.worker.conectores_marketplace_programados",
        "schedule": crontab(minute=25),
    },
    # Licencias y hardware, fase 4: bajas programadas y fines de contrato,
    # licencias cuyo plazo tras la baja vence y devoluciones al día. A diario.
    "alm-altas-y-bajas": {
        "task": "app.worker.alm_altas_y_bajas",
        "schedule": crontab(hour=6, minute=50),
    },
    # Traduccion en tiempo real (16-11-2026): borra la cache sin usar mas de
    # TRANSLATION_CACHE_RETENTION_DAYS (por empresa; 0: nunca).
    "purgar-cache-de-traducciones": {
        "task": "app.worker.purgar_cache_de_traducciones",
        "schedule": crontab(hour=3, minute=25),
    },
    # Cierres multitenant (29-11-2026): tokens de BI embebido, enlaces públicos de estado
    # y códigos de verificación caducados hace más de 30 días (por empresa).
    "purgar-caducados-de-seguridad": {
        "task": "app.worker.purgar_caducados_de_seguridad",
        "schedule": crontab(hour=3, minute=45),
    },
    # Superadmin (30-11-2026, multitenant.md §5.1): vuelca en la auditoría de cada empresa las
    # franjas cerradas del registro agregado de lecturas, cierra los accesos caducados y purga
    # los cerrados antiguos (por empresa).
    "volcar-lecturas-de-superadmin": {
        "task": "app.worker.volcar_lecturas_de_superadmin",
        "schedule": crontab(minute="*/15"),
    },
    # Resumen diario de avisos: corre cada hora; cada usuario lo recibe una vez
    # al día a partir de NOTIFICATIONS_DIGEST_HOUR en su zona (revisión 2026-11).
    "resumen-diario-de-avisos": {
        "task": "app.worker.resumen_diario_de_avisos",
        "schedule": crontab(minute=5),
    },
    # Base de conocimiento: artículos caducados y contradictorios (revisión 2026-11).
    "kb-calidad": {
        "task": "app.worker.kb_pasada_de_calidad",
        "schedule": crontab(hour=3, minute=10),
    },
    # ── ITSM Fase 3 tasks ─────────────────────────────────────────────────────
    # Autonomous agent scan — every 5 minutes
    "autonomous-agent-scan": {
        "task": "app.worker.autonomous_agent_scan",
        "schedule": crontab(minute="*/5"),
    },
    # ITSM-P02 — KEDB expiry scan — daily at 06:30
    "kedb-expiry-scan": {
        "task": "app.worker.kedb_expiry_scan",
        "schedule": crontab(hour=6, minute=30),
    },
    # ITSM-P02 — KEDB effectiveness recompute — daily at 07:00
    "kedb-effectiveness-scan": {
        "task": "app.worker.kedb_effectiveness_scan",
        "schedule": crontab(hour=7, minute=0),
    },
    # ITSM-P03 — Alert correlation scan — every 30 minutes
    "alert-correlation-scan": {
        "task": "app.worker.alert_correlation_scan",
        "schedule": crontab(minute="*/30"),
    },
    # ── Conectores ETL de BI (revisión 2026-11) ───────────────────────────────
    # Una entrada que recorre lo activo de cada organización. Antes eran 21
    # fijas, una por proveedor, que no incluían las fuentes REST de nadie.
    "bi-connector-sync": {
        "task": "app.worker.sincronizar_conectores_etl",
        "schedule": crontab(minute=1),
    },
    # Proyectos — curva S del valor ganado (rev. 173): un punto por proyecto y día.
    "evm-curva-s-diaria": {
        "task": "app.worker.guardar_puntos_de_curva_s",
        "schedule": crontab(hour=2, minute=25),
    },
    # Asistente de reuniones (19-11-2026): Teams/Meet de quien lo activó, bots de
    # calendario y suscripción de Graph; y la retención corta de audio y transcripción.
    "reuniones-sondeo": {
        "task": "app.worker.reuniones_sondeo",
        "schedule": crontab(minute="*/15"),
    },
    "reuniones-retencion": {
        "task": "app.worker.reuniones_retencion",
        "schedule": crontab(hour=3, minute=40),
    },
    # CMDB de software (19-11-2026): avisos (si auto_sync), reevaluación, SLA,
    # caducidad de excepciones y ticket automático, por empresa.
    "cmdb-software-diario": {
        "task": "app.worker.cmdb_software_diario",
        "schedule": crontab(hour=4, minute=20),
    },
    # «Mi cuaderno» (migración 202): avisos de las casillas y purga de la papelera.
    "cuaderno-avisos": {
        "task": "app.worker.cuaderno_avisos",
        "schedule": crontab(minute="*/5"),
    },
    "cuaderno-papelera": {
        "task": "app.worker.cuaderno_papelera",
        "schedule": crontab(hour=3, minute=55),
    },
    # «Del ticket al PR» (migración 203): estado del cambio → estado del PR, y ejecuciones colgadas.
    "ticket-pr-sincronizar": {
        "task": "app.worker.ticket_pr_sincronizar",
        "schedule": crontab(minute="*/5"),
    },
    # PIR (migración 206, docs/PIR.md): vencidas y avisos previos, a diario.
    "pir-vencidas": {
        "task": "app.worker.pir_vencidas",
        "schedule": crontab(hour=7, minute=20),
    },
    # Certificaciones (migración 212, docs/CERTIFICACIONES.md): vencimientos a diario y relojes NIS2.
    "cert-vencimientos": {
        "task": "app.worker.cert_vencimientos",
        "schedule": crontab(hour=7, minute=35),
    },
    "cert-nis2-relojes": {
        "task": "app.worker.cert_nis2_relojes",
        "schedule": crontab(minute="*/15"),
    },
    # Gestor documental F1 (30-11-2026, docs/DOCUMENTOS.md §7): disposición al fin de la retención
    # (por tipo y carpeta), purga de la papelera y revisión periódica; todo respeta el bloqueo legal.
    "documentos-disposicion": {
        "task": "app.worker.documentos_disposicion",
        "schedule": crontab(hour=2, minute=45),
    },
    "documentos-purgar-papelera": {
        "task": "app.worker.documentos_purgar_papelera",
        "schedule": crontab(hour=3, minute=15),
    },
    "documentos-revision-periodica": {
        "task": "app.worker.documentos_revision_periodica",
        "schedule": crontab(hour=7, minute=25),
    },
    # D-27 (01-12-2026, migración 257, docs/DOCUMENTOS.md §28): documentos de módulo cuya ficha dueña ya no
    # existe (lo que hacían las claves ajenas en cascada de las tablas de adjuntos), salvo bloqueo legal.
    "documentos-purgar-adjuntos-huerfanos": {
        "task": "app.worker.documentos_purgar_adjuntos_huerfanos",
        "schedule": crontab(hour=3, minute=35),
    },
    # Índice de conocimiento F2 (30-11-2026, docs/DOCUMENTOS.md §16): lo pendiente y lo fallido por lotes
    # (también la primera indexación de los documentos existentes) y la salud diaria del índice.
    "conocimiento-reintentar": {
        "task": "app.worker.conocimiento_reintentar",
        "schedule": crontab(minute="*/15"),
    },
    "conocimiento-salud": {
        "task": "app.worker.conocimiento_salud",
        "schedule": crontab(hour=4, minute=40),
    },
    # Gestor documental F5 (30-11-2026, docs/DOCUMENTOS.md §27.2): transcripciones de vídeo y audio
    # pendientes (o sin proveedor, por si ya lo hay), por lotes y por empresa. Sin Redis la replica
    # APScheduler en su ejecutor propio «documentos» (un hilo: no frena al resto de trabajos).
    "documentos-transcribir": {
        "task": "app.worker.documentos_transcribir",
        "schedule": crontab(minute="*/5"),
    },
    # Auditorías F3 (30-11-2026, migración 231, docs/AUDITORIAS.md §12.6): generar las auditorías de los planes
    # recurrentes hasta su antelación y avisar antes (a diario) y escalar por reglas (cada hora).
    "auditorias-planificar": {
        "task": "app.worker.auditorias_planificar",
        "schedule": crontab(hour=6, minute=15),
    },
    "auditorias-escalar": {
        "task": "app.worker.auditorias_escalar",
        "schedule": crontab(minute=25),
    },
    # PENDIENTE 54 (09-12-2026, docs/seguridad/elevacion_temporal.md): marca caducadas las elevaciones temporales
    # pasadas de su ventana o sin decidir a tiempo (fuera de la ventana nunca cuentan: esto deja el rastro EXPIRE).
    "pam-caducar": {
        "task": "app.worker.pam_caducar",
        "schedule": crontab(minute="*/5"),
    },
    # PENDIENTE 54 (docs/CIERRE_DE_PERIODOS.md): peticiones de reapertura de periodo sin decidir a tiempo.
    "cierre-caducar": {
        "task": "app.worker.cierre_caducar",
        "schedule": crontab(minute=35),
    },
    # PENDIENTE 71 (10-12-2026, docs/DECISIONES.md §11): verificación completa de la cadena de auditoría de cada
    # empresa que deja el punto de control del informe de cumplimiento (horario por ajuste).
    "auditoria-verificar-cadena": {
        "task": "app.worker.auditoria_verificar_cadena",
        "schedule": crontab(hour=settings.AUDIT_CHAIN_CHECKPOINT_HOUR, minute=settings.AUDIT_CHAIN_CHECKPOINT_MINUTE),
    },
    # PENDIENTE 76 (portal de valor): cada hora prepara los borradores del informe ejecutivo del mes anterior (desde
    # el día PORTAL_INFORME_DIA_PREPARACION), envía los publicados llegada su hora, avisa a quien votó una petición
    # ya entregada y aplica la retención de votos y destinatarios (salvo bloqueo legal).
    "portal-valor": {
        "task": "app.worker.portal_valor",
        "schedule": crontab(minute=15),
    },
    # PENDIENTE 76, bloques 5-7 (docs/portal/PORTAL_SERVICIO.md): cada hora caduca alertas, reenvía una vez las
    # críticas sin leer y lee las fuentes CVE/CERT (solo borradores); a las 6:00 de la empresa, formación
    # (asignaciones nuevas, reglas, recordatorios, renovaciones) y retención (acuses, formación, comentarios).
    "portal-servicio": {
        "task": "app.worker.portal_servicio",
        "schedule": crontab(minute=25),
    },
    # PENDIENTE 79 (13-12-2026, pieza 2; docs/RENDIMIENTO.md): cada noche, el resumen mensual de imputaciones de
    # cada empresa avanza su frontera hasta el mes en curso (incremental: solo los meses nuevos y lo que falte
    # convertir). Lo de los meses cerrados que se toque entre medias lo rehace el propio guardado.
    "resumen-imputaciones": {
        "task": "app.worker.resumen_imputaciones_actualizar",
        "schedule": crontab(hour=2, minute=45),
    },
    # PENDIENTE 147 (22-12-2026): rehace los resúmenes precalculados (presupuestos, rentabilidad, cumplimiento)
    # que ya no valen o pasan de RESUMENES_PRECALCULADOS_REFRESCO_S; incremental, en la cola pesada.
    "resumenes-precalculados": {
        "task": "app.worker.resumenes_precalculados_recalcular",
        "schedule": crontab(minute=f"*/{settings.RESUMENES_PRECALCULADOS_CADA_MIN}"),
    },
    # PENDIENTE 79 (14-12-2026, pieza 7; docs/RENDIMIENTO.md «Mantenimiento de la base»): una vez por semana,
    # `REINDEX INDEX CONCURRENTLY` de los índices inválidos o con hinchazón medida (`REINDEX_*`) y aviso de
    # crecimiento al registro. En SQLite no hace nada.
    "mantenimiento-reindexar": {
        "task": "app.worker.mantenimiento_reindexar",
        "schedule": crontab(day_of_week=settings.REINDEX_DIA_SEMANA, hour=settings.REINDEX_HORA,
                            minute=settings.REINDEX_MINUTO),
    },
}

celery_app.conf.timezone = settings.DEFAULT_TIMEZONE

#: Gestor documental F5 (docs/DOCUMENTOS.md §27.5): cola propia `documentos` (`CELERY_COLA_DOCUMENTOS`)
#: para las tareas del gestor y del índice. El worker la consume con `-Q celery,documentos`
#: (docker-compose); vacío el ajuste, todo va a la cola general como antes.
TAREAS_DE_DOCUMENTOS = (
    "app.worker.documentos_purgar_papelera", "app.worker.documentos_revision_periodica",
    "app.worker.documentos_purgar_adjuntos_huerfanos",
    "app.worker.conocimiento_reintentar", "app.worker.conocimiento_salud", "app.worker.documentos_transcribir",
)
if (settings.CELERY_COLA_DOCUMENTOS or "").strip():
    celery_app.conf.task_routes = {
        **(celery_app.conf.task_routes or {}),
        **{t: {"queue": settings.CELERY_COLA_DOCUMENTOS.strip()} for t in TAREAS_DE_DOCUMENTOS},
    }

#: PENDIENTE 117 (22-12-2026): tareas que recorren todas las empresas o datos enteros (reindexar, purgar, entrenar,
#: cargar almacenes). Van a `CELERY_COLA_PESADAS` (worker propio en docker-compose, concurrencia 1) con el tope de
#: tiempo largo; las de documentos (transcribir) también tienen el largo.
TAREAS_PESADAS = (
    "app.worker.mantenimiento_reindexar", "app.worker.purgar_empresas_caducadas",
    "app.worker.resumen_imputaciones_actualizar", "app.worker.analitica_cargar_almacenes",
    "app.worker.ml_model_retrain", "app.worker.semantic_reentrenar", "app.worker.bi_ml_retrain",
    "app.worker.aplicar_retencion", "app.worker.reuniones_retencion",
    "app.worker.resumenes_precalculados_recalcular",
)
if (settings.CELERY_COLA_PESADAS or "").strip():
    celery_app.conf.task_routes = {
        **(celery_app.conf.task_routes or {}),
        **{t: {"queue": settings.CELERY_COLA_PESADAS.strip()} for t in TAREAS_PESADAS},
    }


def configuracion_de_fiabilidad() -> dict:
    """PENDIENTE 117: topes de tiempo, confirmación al terminar, prefetch y resultados (todo desde ajustes).

    - `acks_late` + `reject_on_worker_lost`: si el worker muere a mitad, la tarea vuelve a la cola en vez de
      perderse (entrega «al menos una vez»: tras una caída, la tarea a medias se repite entera; un envío de correo
      o webhook a medias puede repetirse, lo que es preferible a perderlo).
    - `visibility_timeout` del broker Redis por encima del tope más largo: si no, Redis reentregaría una tarea
      larga que aún corre (con `acks_late` se ejecutaría dos veces).
    - Nadie lee resultados (`AsyncResult`: 0 usos): no se guardan; si se activan, caducan.
    """
    largo = max(settings.CELERY_TAREA_LIMITE_S, settings.CELERY_TAREA_PESADA_LIMITE_S,
                settings.CELERY_AGENT_TASK_TIME_LIMIT)
    pesado = {"time_limit": settings.CELERY_TAREA_PESADA_LIMITE_S,
              "soft_time_limit": settings.CELERY_TAREA_PESADA_AVISO_S}
    return {
        "task_time_limit": settings.CELERY_TAREA_LIMITE_S,
        "task_soft_time_limit": settings.CELERY_TAREA_AVISO_S,
        "task_annotations": {t: pesado for t in (*TAREAS_PESADAS, *TAREAS_DE_DOCUMENTOS)},
        "task_acks_late": settings.CELERY_CONFIRMAR_AL_TERMINAR,
        "task_reject_on_worker_lost": settings.CELERY_CONFIRMAR_AL_TERMINAR,
        "worker_prefetch_multiplier": settings.CELERY_PREFETCH,
        "task_ignore_result": not settings.CELERY_GUARDAR_RESULTADOS,
        "result_expires": settings.CELERY_RESULTADOS_CADUCAN_S,
        "broker_transport_options": {**(celery_app.conf.broker_transport_options or {}),
                                     "visibility_timeout": largo + 600},
    }


celery_app.conf.update(**configuracion_de_fiabilidad())

# Métricas del worker y del beat (22-11-2026, docs/OBSERVABILIDAD.md): tareas,
# duración y fallos por nombre; servidor /metrics propio con CELERY_METRICS_PORT.
from app.core import metricas_celery as _metricas_celery  # noqa: E402
_metricas_celery.instalar()

import logging as _logging
_worker_logger = _logging.getLogger(__name__)

# Los cambios de ticket que hace el worker (escalado, flujos) tambien pasan por
# la bandeja de eventos: registra sus escuchadores en la sesion.
import app.services.service_desk.ticket_events  # noqa: F401,E402
import app.services.automation_events  # noqa: F401,E402
import app.services.preferencias_de_aviso  # noqa: F401,E402
import app.services.traduccion.deteccion  # noqa: F401,E402  (idioma de los mensajes al guardar)
import app.services.externos.horas  # noqa: F401,E402  (hours_logged de externos al imputar)
import app.services.proveedores.asignabilidad  # noqa: F401,E402  (quien recibe trabajo: rev. 189)


# ── Reglas de las tareas (segunda auditoria 2026-11, #33 y #37) ──────────────
#
# Cada tarea es un envoltorio: la logica vive en `app/services`. Y cada tarea
# esta en UNA de estas cuatro formas de tratar la organizacion (lo comprueba
# `tests/test_auditoria_2026_11_arquitectura_c2.py`):
#
#   · por organizacion: `en_cada_organizacion` corre el trabajo una vez por
#     organizacion activa, con su sesion y su contexto de tenant publicado;
#   · por sujeto: el contexto es el del usuario, webhook u organizacion que
#     llega como argumento;
#   · por fila: el servicio recorre filas de varias organizaciones y publica la
#     de cada fila (`como_organizacion`) antes de tocarla;
#   · global: mantenimiento de plataforma, entre organizaciones por diseño.
#
# Un fallo no se devuelve como `{"error": ...}` (Celery lo marcaba SUCCESS, sin
# reintento ni traza): se registra con su traza y se relanza.

#: Mantenimiento de plataforma: no hay una organizacion a la que pertenezca.
TAREAS_GLOBALES = {
    "app.worker.run_scheduled_rotation": "rota el material de claves de la plataforma",
    "app.worker.sincronizar_conectores_etl": "solo reparte: lee los pares (organizacion, conector) "
                                             "activos y encola `sync_connector_data` con su organizacion",
    "app.worker.purgar_empresas_caducadas": "borra organizaciones enteras cuya baja vencio",
    "app.worker.actualizar_tipos_de_cambio": "tipos del BCE: filas globales (sin organizacion) que ven todas",
    "app.worker.mantenimiento_reindexar": "reindexado de la base entera (indices de todas las organizaciones)",
    "app.worker.resumen_imputaciones_actualizar": "recorre las empresas con `actualizar_empresa`, que fija "
                                                  "`app.tenant` de cada una antes de su SQL (RLS)",
    "app.worker.colaboracion_purgar_suscripciones_push": "retencion: una sola sentencia que borra las "
                                                         "suscripciones push inactivas de mas de 30 dias "
                                                         "de todas las organizaciones (D-24)",
}

#: El contexto lo da el argumento de la tarea.
TAREAS_POR_SUJETO = {
    "app.worker.deliver_webhook": "la organizacion del webhook (`entrega_de_webhooks`)",
    "app.worker.ejecutar_en_segundo_plano": "la organizacion con la que se encolo "
                                            "(`segundo_plano._ejecutar_con_contexto`)",
    "app.worker.run_agent_task": "el usuario que pidio la ejecucion (`publicar_contexto_de_tenant`)",
    "app.worker.sync_connector_data": "la organizacion del conector (`como_organizacion`)",
}

#: El servicio publica la organizacion de cada fila que procesa.
TAREAS_POR_FILA = {
    "app.worker.process_approval_timeouts": "app.services.approval_engine.timeouts",
    "app.worker.sd_procesar_eventos_de_ticket": "app.services.service_desk.ticket_event_processor",
    "app.worker.automations_procesar_eventos": "app.services.automation_events",
    "app.worker.automations_escanear": "app.services.automations_service.disparo",
    "app.worker.bpmn_vencer_temporizadores": "app.services.bpmn_engine",
    "app.worker.sd_leer_buzones": "app.services.service_desk.inbound_mail",
    "app.worker.kb_pasada_de_calidad": "app.services.service_desk.kb_calidad",
    # D-24 (30-11-2026): relojes de espera de flujos, cada fila en su empresa.
    "app.worker.sd_flujos_despertar_esperas": "app.services.service_desk.workflow_engine",
    "app.worker.automatizaciones_procesar_cola_de_flujos": "app.services.bookings_service.cola_de_flujos",
    # D-17 (01-12-2026): reintentos de webhooks entrantes, cada recepción en su empresa.
    "app.worker.webhooks_entrantes_reintentar": "app.services.webhooks_entrantes.recepciones",
    # D-01 (FLUJOS_EN_BPM P1): el reloj común reparte; cada reloj de fila publica la empresa de cada
    # fila y el de alcance «organizacion» (demanda) va empresa a empresa con `en_cada_organizacion`.
    "app.worker.flujos_reloj": "app.services.flujos_comunes.reloj",
}


def _por_organizacion(tarea: str, trabajo, **kw):
    from app.services.trabajos_de_fondo import en_cada_organizacion
    return en_cada_organizacion(tarea, trabajo, **kw)


# ── Por sujeto ────────────────────────────────────────────────────────────────

@celery_app.task(bind=True, name="app.worker.deliver_webhook", max_retries=3)
def deliver_webhook_task(self, webhook_id: int, body: str, event: str):
    """Entrega un webhook; reintenta los fallos transitorios a los 60 s, 300 s y 1800 s."""
    from app.services.entrega_de_webhooks import entregar_webhook

    resultado = entregar_webhook(webhook_id, body, event, intento=self.request.retries)
    if "reintentar_en" in resultado:
        raise self.retry(exc=resultado.pop("motivo"), countdown=resultado["reintentar_en"])
    return resultado


@celery_app.task(name="app.worker.ejecutar_en_segundo_plano")
def ejecutar_en_segundo_plano(ruta: str, args: list, kwargs: dict):
    """Ejecuta lo que `app.core.segundo_plano.encolar` saco de una peticion."""
    from app.core.segundo_plano import resolver
    return resolver(ruta)(*args, **kwargs)


@celery_app.task(
    name="app.worker.run_agent_task",
    bind=True,
    max_retries=0,
    time_limit=settings.CELERY_AGENT_TASK_TIME_LIMIT,
    soft_time_limit=settings.CELERY_AGENT_TASK_SOFT_TIME_LIMIT,
)
def run_agent_task(self, execution_id: str, instruction: str, user_id: str, auto_approve: bool = False):
    """NexusAgent en segundo plano, en la empresa de quien lo pidio."""
    from app.services.ai_chat.agente_en_segundo_plano import ejecutar_agente
    return ejecutar_agente(execution_id, instruction, user_id, auto_approve)


@celery_app.task(name="app.worker.sync_connector_data")
def sync_connector_data(connector_id: str, org_id: str | None = None):
    """Sincroniza un conector ETL de BI de una organización.

    El resultado (registros o el error) queda en su estado y en su registro;
    la pantalla lo enseña tal cual.
    """
    from app.db.session import worker_db_session
    from app.services import bi_etl_service
    from app.services.service_desk.ticket_events import como_organizacion

    # 29-11-2026 (revisión multitenant): un conector siempre es de una empresa. Sin
    # ella, `como_organizacion(None)` no fijaba nada y la tarea corría sin filtro.
    if not org_id:
        _worker_logger.warning("Conector %s sin organización: no se sincroniza", connector_id)
        return {"connector_id": connector_id, "org_id": None, "ok": False, "error": "sin_organizacion"}
    with worker_db_session() as db, como_organizacion(db, org_id):
        try:
            r = bi_etl_service.sincronizar(db, org_id, connector_id)
        except (LookupError, ValueError) as exc:
            # Quitado o desactivado desde la ultima pasada: no es un fallo.
            _worker_logger.info("Conector %s de %s omitido: %s", connector_id, org_id, exc)
            return {"connector_id": connector_id, "org_id": org_id, "ok": False, **resumen_de_error(exc)}
        return {"org_id": org_id, **r}


# ── Por organizacion ─────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.run_alert_engine")
def run_alert_engine():
    """Motor de alertas en las empresas cuya hora local es NOTIFICATIONS_ALERTS_TIME (19-11-2026)."""
    from app.services.alert_service import run_alert_engine as _alertas
    from app.services.trabajos_de_fondo import organizaciones_a_su_hora
    return _por_organizacion("run_alert_engine", lambda db, org: _alertas(db),
                             organizaciones=organizaciones_a_su_hora("NOTIFICATIONS_ALERTS_TIME"))


@celery_app.task(name="app.worker.guardar_puntos_de_curva_s")
def guardar_puntos_de_curva_s():
    """Un punto diario de la curva S (PV, EV, AC) de cada proyecto activo (rev. 173)."""
    from app.services.evm_service import guardar_puntos_de_la_organizacion
    return _por_organizacion("guardar_puntos_de_curva_s", guardar_puntos_de_la_organizacion)


@celery_app.task(name="app.worker.run_perf_reminders")
def run_perf_reminders():
    """Recordatorios de evaluaciones de desempeño pendientes, en las empresas cuya
    hora local es NOTIFICATIONS_PERF_REMINDERS_TIME (19-11-2026)."""
    from app.services.perf_reminder_service import send_pending_review_reminders
    from app.services.trabajos_de_fondo import organizaciones_a_su_hora
    return _por_organizacion("run_perf_reminders", lambda db, org: send_pending_review_reminders(db),
                             organizaciones=organizaciones_a_su_hora("NOTIFICATIONS_PERF_REMINDERS_TIME"))


@celery_app.task(name="app.worker.check_missing_imputations")
def check_missing_imputations():
    """Quien no ha imputado sus horas de hoy (el «hoy» de cada empleado), en las
    empresas cuya hora local es NOTIFICATIONS_MISSING_IMPUTATIONS_TIME (19-11-2026)."""
    from app.services.trabajos_de_fondo import imputaciones_pendientes_de_hoy, organizaciones_a_su_hora
    return _por_organizacion("check_missing_imputations", imputaciones_pendientes_de_hoy,
                             organizaciones=organizaciones_a_su_hora("NOTIFICATIONS_MISSING_IMPUTATIONS_TIME"))


@celery_app.task(name="app.worker.externos_caducidad")
def externos_caducidad():
    """Externos: aviso de fin de acceso, accesos caducados y asignaciones vencidas."""
    from app.services.trabajos_de_fondo import externos_caducidad_y_asignaciones
    return _por_organizacion("externos_caducidad", externos_caducidad_y_asignaciones)


@celery_app.task(name="app.worker.seguridad_de_cuentas_diario")
def seguridad_de_cuentas_diario():
    """Políticas de cuenta: desactiva cuentas inactivas, avisa de la caducidad y caduca dispositivos."""
    from app.services.seguridad_de_cuentas.diario import por_empresa
    return _por_organizacion("seguridad_de_cuentas_diario", por_empresa)


@celery_app.task(name="app.worker.generate_retainer_invoices")
def generate_retainer_invoices():
    """Facturas mensuales de los proyectos `recurring_retainer` (dia en la zona del cliente)."""
    from app.services.trabajos_de_fondo import generar_facturas_de_retainer
    return _por_organizacion("generate_retainer_invoices", generar_facturas_de_retainer)


@celery_app.task(name="app.worker.run_scheduled_reports")
def run_scheduled_reports():
    """Informes programados vencidos (los de la tabla y las entregas de BI). Cada hora."""
    from app.services.scheduled_reports import ejecutar_programados_vencidos
    return _por_organizacion("run_scheduled_reports", lambda db, org: ejecutar_programados_vencidos(db))


@celery_app.task(name="app.worker.jira_periodic_sync")
def jira_periodic_sync():
    """Trae las incidencias de Jira actualizadas, organizacion a organizacion.

    Auditoria 2026-11 (#14): cada organizacion con su configuracion; la global
    (sin organizacion) no se sincroniza: no hay a que organizacion asignar sus
    tareas.
    """
    from app.db.session import worker_db_session
    from app.services import jira_service

    with worker_db_session() as db:
        organizaciones = jira_service.organizaciones_con_jira(db)
    if not organizaciones:
        return {"skipped": "Jira not configured for any organization"}
    r = _por_organizacion("jira_periodic_sync", jira_service.sincronizar_organizacion,
                          organizaciones=organizaciones)
    porg = r["por_organizacion"].values()
    return {"synced": sum(x.get("synced", 0) for x in porg),
            "errors": sum(x.get("errors", 0) for x in porg),
            "organizations": r["organizaciones"]}


@celery_app.task(name="app.worker.revenue_monthly_recognition")
def revenue_monthly_recognition():
    """ASC 606 / IFRS 15: a diario; reconoce el mes anterior donde es dia 1 en su zona."""
    from app.services.trabajos_de_fondo import reconocer_ingresos_si_es_dia_1
    return _por_organizacion("revenue_monthly_recognition", reconocer_ingresos_si_es_dia_1)


@celery_app.task(name="app.worker.ml_model_retrain")
def ml_model_retrain():
    """Reentrena el modelo de sobrecoste de cada organizacion (dia 1, 03:00)."""
    from app.services.ml_trainer import train_model
    return _por_organizacion("ml_model_retrain", train_model)


@celery_app.task(name="app.worker.semantic_reentrenar")
def semantic_reentrenar():
    """Reconstruye los perfiles del motor de asignacion de cada organizacion a su intervalo."""
    from app.services.semantic_engine_service import reentrenar_empresa
    return _por_organizacion("semantic_reentrenar", reentrenar_empresa)


@celery_app.task(name="app.worker.sla_breach_scan")
def sla_breach_scan():
    """Estado del SLA, avisos de riesgo e incumplimiento, y escalado."""
    from app.services.service_desk.sla_monitor_service import escanear
    return _por_organizacion("sla_breach_scan", lambda db, org: escanear(db))


@celery_app.task(name="app.worker.problem_auto_detect")
def problem_auto_detect():
    """Un Problem (con RCA de IA, gobernada por la organizacion) por grupo de incidentes repetidos."""
    from app.services.trabajos_de_fondo import crear_problemas_recurrentes
    return _por_organizacion("problem_auto_detect", crear_problemas_recurrentes)


@celery_app.task(name="app.worker.kedb_expiry_scan")
def kedb_expiry_scan():
    """ITSM-P02: los errores conocidos caducados vuelven a investigacion."""
    from app.services.service_desk.known_error_service import run_kedb_expiry_scan
    return _por_organizacion("kedb_expiry_scan", lambda db, org: run_kedb_expiry_scan(db))


@celery_app.task(name="app.worker.kedb_effectiveness_scan")
def kedb_effectiveness_scan():
    """ITSM-P02: recalcula la efectividad de cada error conocido."""
    from app.services.service_desk.known_error_service import run_kedb_effectiveness_scan
    return _por_organizacion("kedb_effectiveness_scan", lambda db, org: run_kedb_effectiveness_scan(db))


@celery_app.task(name="app.worker.alert_correlation_scan")
def alert_correlation_scan():
    """ITSM-P03: agrupa alertas abiertas y crea Problems para los grupos claros."""
    from app.services.service_desk.alert_correlation_service import run_correlation_scan_job
    return _por_organizacion("alert_correlation_scan",
                             lambda db, org: run_correlation_scan_job(db, organization_id=org))


@celery_app.task(name="app.worker.cmdb_discovery_run")
def cmdb_discovery_run():
    """ITSM-P04: discovery de la CMDB para los proveedores cuya ventana vencio."""
    from app.services.service_desk.cmdb_discovery_service import run_due_discoveries
    return _por_organizacion("cmdb_discovery_run", lambda db, org: run_due_discoveries(db))


@celery_app.task(name="app.worker.change_impact_batch_score")
def change_impact_batch_score():
    """ITSM-P05: puntua los cambios pendientes de CAB; aprueba los estandar de bajo riesgo."""
    from app.services.trabajos_de_fondo import puntuar_cambios_pendientes
    return _por_organizacion("change_impact_batch_score", puntuar_cambios_pendientes)


@celery_app.task(name="app.worker.routing_outcome_scan")
def routing_outcome_scan():
    """ITSM-P07: completa el resultado de las asignaciones de tickets cerrados."""
    from app.services.service_desk.ml_routing_service import run_outcome_scan
    return _por_organizacion("routing_outcome_scan", lambda db, org: run_outcome_scan(db))


@celery_app.task(name="app.worker.predictive_scan")
def predictive_scan():
    """Riesgo de escalado, severidad y tiempo de resolucion previsto de los tickets abiertos."""
    from app.services.service_desk.predictive_analytics_service import run_predictive_scan
    return _por_organizacion("predictive_scan", lambda db, org: run_predictive_scan(db))


@celery_app.task(name="app.worker.predictive_model_eval_retrain")
def predictive_model_eval_retrain():
    """Salud de los modelos predictivos y reentreno condicional; el resumen queda global."""
    from app.db.session import worker_db_session
    from app.services.predictive_retraining_service import (
        evaluar_y_reentrenar_organizacion, guardar_resumen_de_evaluacion,
    )
    r = _por_organizacion("predictive_model_eval_retrain", evaluar_y_reentrenar_organizacion)
    with worker_db_session() as db:
        resumen = guardar_resumen_de_evaluacion(db, list(r["por_organizacion"].values()))
    return {k: resumen[k] for k in ("organizations", "itsm_retrained", "bi_retrained")}


@celery_app.task(name="app.worker.asset_expiry_scan")
def asset_expiry_scan():
    """Un ticket de renovacion por activo de ALM que vence pronto (`SD_ASSET_REFRESH_DAYS`)."""
    from app.services.alm_ciclo_de_vida import escanear_vencimientos
    return _por_organizacion("asset_expiry_scan", lambda db, org: escanear_vencimientos(db))


@celery_app.task(name="app.worker.alm_daily")
def alm_daily():
    """Licencias y hardware: asignaciones vencidas, renovaciones, preavisos y prestamos (`alm_renovaciones.escanear`)."""
    from app.services.alm_renovaciones import escanear
    return _por_organizacion("alm_daily", lambda db, org: escanear(db))


@celery_app.task(name="app.worker.alm_uso_sincronizar")
def alm_uso_sincronizar():
    """Licencias fase 2: lee cada fuente de uso activa cuyo intervalo vencio (`ALM_USAGE_SYNC_INTERVAL_HOURS`)."""
    from app.services.alm_uso.sincronizacion import sincronizar_pendientes
    return _por_organizacion("alm_uso_sincronizar", lambda db, org: sincronizar_pendientes(db, org))


@celery_app.task(name="app.worker.conectores_marketplace_programados")
def conectores_marketplace_programados():
    """PENDIENTE 42: sincroniza las instalaciones del marketplace con código según su frecuencia."""
    from app.services.conectores_marketplace.sincronizacion import pasada_programada
    return _por_organizacion("conectores_marketplace_programados", lambda db, org: pasada_programada(db, org))


@celery_app.task(name="app.worker.alm_uso_pasada_diaria")
def alm_uso_pasada_diaria():
    """Licencias fase 2: software no controlado en gastos y recuperacion de licencias sin uso."""
    from app.services.alm_uso import pasada_diaria
    return _por_organizacion("alm_uso_pasada_diaria", lambda db, org: pasada_diaria(db, org))


@celery_app.task(name="app.worker.alm_altas_y_bajas")
def alm_altas_y_bajas():
    """Licencias fase 4: bajas programadas y fines de contrato, licencias tras la baja y devoluciones."""
    from app.services.alm_integracion.bajas import pasada_diaria
    return _por_organizacion("alm_altas_y_bajas", lambda db, org: pasada_diaria(db, org))


@celery_app.task(name="app.worker.analytics_snapshot")
def analytics_snapshot():
    """Instantanea horaria de KPIs ITSM de cada organizacion con tickets."""
    from app.services.trabajos_de_fondo import instantanea_itsm
    return _por_organizacion("analytics_snapshot", instantanea_itsm)


@celery_app.task(name="app.worker.compliance_check")
def compliance_check():
    """Auditoria ITIL/ISO 20000 semanal: un informe por organizacion, guardado en ella."""
    from app.services.service_desk.governance_compliance_service import schedule_compliance_check
    return _por_organizacion("compliance_check", lambda db, org: schedule_compliance_check(db))


@celery_app.task(name="app.worker.bi_kpi_push")
def bi_kpi_push():
    """KPIs de BI de cada organizacion al canal de Redis. Cada 5 minutos."""
    from app.services.trabajos_de_fondo import publicar_kpis_de_bi
    return _por_organizacion("bi_kpi_push", publicar_kpis_de_bi)


@celery_app.task(name="app.worker.aplicar_retencion")
def aplicar_retencion():
    """Politicas de retencion activas de cada empresa (respetan el bloqueo legal).

    Auditoría 22-11-2026 (A64): y borra las copias RGPD (acceso/portabilidad)
    caducadas (`COMPLIANCE_GDPR_EXPORT_TTL_DAYS`).

    PENDIENTE 79 (migración 372): antes, las tablas particionadas (`app/db/particiones.py`): crea las particiones de
    los próximos periodos y borra enteras las que la retención borraría fila a fila (nunca con un bloqueo legal).
    Lo que queda se borra fila a fila, como siempre. Un fallo de las particiones no para la retención.
    """
    from app.db.particiones import mantener
    from app.services.retencion import pasada_diaria
    particiones = mantener()
    if particiones.get("created") or particiones.get("dropped") or particiones.get("error"):
        _worker_logger.info("aplicar_retencion: particiones %s", particiones)
    return _por_organizacion("aplicar_retencion", pasada_diaria)


@celery_app.task(name="app.worker.ausencias_pasada_diaria")
def ausencias_pasada_diaria():
    """Documentos de ausencias (repetir, recordar, vencer, escalar), lista de espera y bolsa de horas, por empresa."""
    from app.services.ausencias.solicitudes import pasada_diaria
    return _por_organizacion("ausencias_pasada_diaria", pasada_diaria)


@celery_app.task(name="app.worker.resumen_diario_de_avisos")
def resumen_diario_de_avisos():
    """Un correo al dia con lo no leido, a quien lo tenga activado."""
    from app.services.resumen_de_avisos import enviar
    return _por_organizacion("resumen_diario_de_avisos", lambda db, org: {"enviados": enviar(db)})


@celery_app.task(name="app.worker.bi_ml_retrain")
def bi_ml_retrain():
    """Precalienta los modelos de anomalias de BI de cada organizacion (domingos 03:30)."""
    from app.services.trabajos_de_fondo import calentar_modelos_de_bi
    return _por_organizacion("bi_ml_retrain", calentar_modelos_de_bi)


@celery_app.task(name="app.worker.autonomous_agent_scan")
def autonomous_agent_scan():
    """Agente autonomo sobre los tickets nuevos: resuelve o deja una primera respuesta."""
    from app.services.service_desk.autonomous_agent_service import run_autonomous_scan
    return _por_organizacion("autonomous_agent_scan", lambda db, org: run_autonomous_scan(db, org_id=org))


@celery_app.task(name="app.worker.recordar_campana_de_presupuestos")
def recordar_campana_de_presupuestos():
    """Avisa a los responsables de presupuestos sin enviar cuando cierra su campaña,
    a la hora local de cada empresa (NOTIFICATIONS_BUDGET_CAMPAIGN_TIME, 19-11-2026)."""
    from app.services.presupuestos_preparar import recordar_campana
    from app.services.trabajos_de_fondo import organizaciones_a_su_hora
    return _por_organizacion("recordar_campana_de_presupuestos", lambda db, org: {"avisos": recordar_campana(db)},
                             organizaciones=organizaciones_a_su_hora("NOTIFICATIONS_BUDGET_CAMPAIGN_TIME"))


# ── Por fila (el servicio publica la organizacion de cada fila) ──────────────

def _en_sesion(funcion):
    from app.db.session import worker_db_session
    with worker_db_session() as db:
        return funcion(db)


@celery_app.task(name="app.worker.flujos_reloj")
def flujos_reloj():
    """UN reloj para todos los flujos (D-01, FLUJOS_EN_BPM P1): despierta las esperas vencidas de
    BPMN, aprobaciones, flujos de automatización, diseñador del SD y demanda, cada uno en su cadencia.

    Los de fila publican la empresa de cada fila; la demanda va empresa a empresa (`en_cada_organizacion`).
    """
    from app.services.flujos_comunes.reloj import latido
    return latido(en_sesion=_en_sesion, por_organizacion=_por_organizacion)


@celery_app.task(name="app.worker.process_approval_timeouts")
def process_approval_timeouts():
    """Acciones de vencimiento (escalar, aprobar, rechazar) de los pasos de aprobacion caducados."""
    from app.services.approval_engine import process_approval_timeouts as _vencer
    return _en_sesion(_vencer)


@celery_app.task(name="app.worker.sd_leer_buzones")
def sd_leer_buzones():
    """Lee el buzon de soporte de cada organizacion (IMAP o Microsoft 365)."""
    from app.services.service_desk.buzones import leer_todos
    # Un buzon que falla no para a los demas: `leer_todos` deja su traza
    # (`logger.exception`) y su error en el resultado de esa organizacion.
    return _en_sesion(leer_todos)


@celery_app.task(name="app.worker.sd_procesar_eventos_de_ticket")
def sd_procesar_eventos_de_ticket():
    """Bandeja de eventos de ticket: avisos, correo, webhooks y flujos (red del encolado al confirmar)."""
    from app.services.service_desk.ticket_event_processor import procesar_pendientes
    return _en_sesion(procesar_pendientes)


@celery_app.task(name="app.worker.automations_procesar_eventos")
def automations_procesar_eventos():
    """Ejecuta las reglas de los eventos anotados (`automation_events`)."""
    from app.services.automation_events import procesar_pendientes
    return _en_sesion(procesar_pendientes)


@celery_app.task(name="app.worker.automations_escanear")
def automations_escanear():
    """Disparadores de fecha y umbral: tareas vencidas o que vencen, presupuesto, partes."""
    from app.services.automations_service import escanear
    return _en_sesion(escanear)


@celery_app.task(name="app.worker.bpmn_vencer_temporizadores")
def bpmn_vencer_temporizadores():
    """Despierta los temporizadores BPMN vencidos y sigue cada instancia."""
    from app.services.bpmn_engine import vencer_temporizadores
    return _en_sesion(vencer_temporizadores)


@celery_app.task(name="app.worker.sd_flujos_despertar_esperas")
def sd_flujos_despertar_esperas():
    """Despierta las ejecuciones del diseñador de flujos del SD cuyo `wait` venció (D-24)."""
    from app.services.service_desk.workflow_engine import tick_waiting
    return _en_sesion(tick_waiting)


@celery_app.task(name="app.worker.automatizaciones_procesar_cola_de_flujos")
def automatizaciones_procesar_cola_de_flujos():
    """Ejecuta los elementos vencidos de `workflow_queue` (pasos tras un `wait`, reintentos) (D-24)."""
    from app.services.bookings_service.cola_de_flujos import process_workflow_queue_record
    return _en_sesion(process_workflow_queue_record)


@celery_app.task(name="app.worker.webhooks_entrantes_reintentar")
def webhooks_entrantes_reintentar():
    """Reintenta las llamadas entrantes cuyo proceso falló y ya toca (D-17, sitio común)."""
    from app.services.webhooks_entrantes import reintentar_pendientes
    return _en_sesion(reintentar_pendientes)


@celery_app.task(name="app.worker.colaboracion_purgar_suscripciones_push")
def colaboracion_purgar_suscripciones_push():
    """Borra las suscripciones push inactivas de más de 30 días (D-24; antes, bucle de la API)."""
    from app.services.collaboration._push import purge_stale_subscriptions
    return _en_sesion(lambda db: purge_stale_subscriptions(db, days=30))


@celery_app.task(name="app.worker.bpm_flujos_reconciliar")
def bpm_flujos_reconciliar():
    """Flujos de los editores en el BPM: crea, versiona o archiva lo que cambió (huella; docs/BPM.md §12)."""
    from app.services.bpm.flujos import sincronizar_empresa
    return _por_organizacion("bpm_flujos_reconciliar", sincronizar_empresa)


@celery_app.task(name="app.worker.kb_pasada_de_calidad")
def kb_pasada_de_calidad():
    """Avisa de articulos sin revisar y de pares que se contradicen."""
    from app.services.service_desk.kb_calidad import pasada_diaria
    return _en_sesion(pasada_diaria)


# ── Globales ──────────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.run_scheduled_rotation")
def run_scheduled_rotation():
    """Rotacion programada del material de claves."""
    from app.services.key_management import run_scheduled_rotation as _rotar
    _rotar()
    return {"ok": True}


@celery_app.task(name="app.worker.analitica_cargar_almacenes")
def analitica_cargar_almacenes():
    """Motor analítico: carga (incremental o completa) del almacén DuckDB de cada empresa que lo tiene activo.

    01-12-2026: empresa a empresa con `en_cada_organizacion` (sesión y contexto de cada una), como el
    resto de tareas por organización; antes recorría las empresas a mano con una sola sesión."""
    from app.services.analitica.motor.almacen import ajuste, cargar_empresa

    def _cargar(db, org):
        if not bool(ajuste(db, "ANALITICA_ALMACEN_ACTIVO", org)):
            return "apagado"
        return cargar_empresa(db, org).get("status")
    return _por_organizacion("analitica_cargar_almacenes", _cargar)


@celery_app.task(name="app.worker.sincronizar_conectores_etl")
def sincronizar_conectores_etl():
    """Lanza una sincronización por cada conector activo de cada organización."""
    from app.db.session import sin_filtro_de_tenant, worker_db_session
    from app.services import bi_etl_service

    with worker_db_session() as db, sin_filtro_de_tenant(db):
        pares = bi_etl_service.activos(db)
    for org_id, connector_id in pares:
        sync_connector_data.delay(connector_id, org_id)
    return {"lanzadas": len(pares)}


@celery_app.task(name="app.worker.purgar_empresas_caducadas")
def purgar_empresas_caducadas():
    """Borra los datos de las empresas cuya cuarentena de baja ha vencido."""
    from app.services.baja_de_empresa_service import purgar_caducadas_job
    return {"purgadas": purgar_caducadas_job()}


@celery_app.task(name="app.worker.actualizar_tipos_de_cambio")
def actualizar_tipos_de_cambio():
    """Descarga los tipos del BCE si EXCHANGE_RATES_AUTO_UPDATE esta activo."""
    from app.db.session import worker_db_session
    from app.services.exchange_rate_service import sync_ecb_rates
    from app.services.settings_service import get_runtime_bool
    with worker_db_session() as db:
        if not get_runtime_bool(db, "EXCHANGE_RATES_AUTO_UPDATE", default=False):
            return {"skipped": "EXCHANGE_RATES_AUTO_UPDATE desactivado"}
        resultado = sync_ecb_rates(db)
        if not resultado.get("ok"):
            raise RuntimeError(f"tipos de cambio BCE: {resultado}")
        return resultado


@celery_app.task(name="app.worker.purgar_cache_de_traducciones")
def purgar_cache_de_traducciones():
    """Borra las traducciones en cache sin usar mas de TRANSLATION_CACHE_RETENTION_DAYS, empresa a empresa."""
    from app.services.traduccion.cache import purgar
    resultado = _por_organizacion("purgar_cache_de_traducciones", purgar)
    _worker_logger.info("traduccion: %s entradas de cache borradas",
                        sum((resultado.get("por_organizacion") or {}).values()))
    return resultado


@celery_app.task(name="app.worker.purgar_caducados_de_seguridad")
def purgar_caducados_de_seguridad():
    """Borra tokens de BI embebido, enlaces de estado y códigos caducados hace más de 30 días, empresa a empresa."""
    from app.services.caducados_de_seguridad import purgar
    return _por_organizacion("purgar_caducados_de_seguridad", purgar)


@celery_app.task(name="app.worker.volcar_lecturas_de_superadmin")
def volcar_lecturas_de_superadmin():
    """Registro agregado de lecturas del superadmin y accesos caducados, empresa a empresa."""
    from app.services.lecturas_de_superadmin import tarea_por_empresa
    return _por_organizacion("volcar_lecturas_de_superadmin", tarea_por_empresa)


@celery_app.task(name="app.worker.reuniones_sondeo")
def reuniones_sondeo():
    """Asistente de reuniones: recoge Teams/Meet terminadas, manda bots de calendario, renueva Graph."""
    from app.services.reuniones.trabajos import sondeo
    return _por_organizacion("reuniones_sondeo", sondeo)


@celery_app.task(name="app.worker.reuniones_retencion")
def reuniones_retencion():
    """Asistente de reuniones: borra audio y transcripciones caducados (respeta el bloqueo legal)."""
    from app.services.reuniones.trabajos import retencion
    return _por_organizacion("reuniones_retencion", retencion)


@celery_app.task(name="app.worker.cmdb_software_diario")
def cmdb_software_diario():
    """CMDB de software: sincroniza avisos (auto_sync), reevalúa hallazgos y SLA, caduca excepciones."""
    from app.services.cmdb_software.trabajos import diario
    return _por_organizacion("cmdb_software_diario", diario)


@celery_app.task(name="app.worker.demanda_plazos")
def demanda_plazos():
    """Flujo de demanda: avisa al acercarse y al vencer el plazo de cada fase (una vez por fase y ronda)."""
    from app.services.demanda.trabajos import plazos
    return _por_organizacion("demanda_plazos", plazos)


@celery_app.task(name="app.worker.cuaderno_avisos")
def cuaderno_avisos():
    """Mi cuaderno: avisa de las casillas con aviso vencido y sin marcar (una vez por aviso)."""
    from app.services.cuaderno.trabajos import avisos
    return _por_organizacion("cuaderno_avisos", avisos)


@celery_app.task(name="app.worker.cuaderno_papelera")
def cuaderno_papelera():
    """Mi cuaderno: borra lo que lleva en la papelera más de `trash_days` (respeta el bloqueo legal)."""
    from app.services.cuaderno.trabajos import papelera
    return _por_organizacion("cuaderno_papelera", papelera)


@celery_app.task(name="app.worker.ticket_pr_sincronizar")
def ticket_pr_sincronizar():
    """Del ticket al PR: lleva el estado del cambio (CAB) al PR y cierra ejecuciones colgadas. Nunca fusiona.

    Antes, una vez para toda la plataforma, barre los restos del agente que dejó un worker caído a mitad
    (`sandbox.limpiar_huerfanos`, PENDIENTE 46); sin Docker no hace nada.
    """
    from app.services.ticket_a_pr import sandbox
    from app.services.ticket_a_pr.servicio import sincronizar_empresa
    sandbox.limpiar_huerfanos_si_hay_docker()
    return _por_organizacion("ticket_pr_sincronizar", sincronizar_empresa)


@celery_app.task(name="app.worker.pir_vencidas")
def pir_vencidas():
    """PIR (migración 206, docs/PIR.md): aviso previo y aviso de vencida, una vez cada uno, por empresa."""
    from app.services.pir.programacion import revisar_vencidas
    return _por_organizacion("pir_vencidas", revisar_vencidas)


@celery_app.task(name="app.worker.cert_vencimientos")
def cert_vencimientos():
    """Certificaciones (migración 212): certificados, auditorías, evidencias y CAPA por vencer; evidencia de tareas."""
    from app.services.certificaciones.trabajos import revisar_vencimientos
    return _por_organizacion("cert_vencimientos", revisar_vencimientos)


@celery_app.task(name="app.worker.cert_nis2_relojes")
def cert_nis2_relojes():
    """Certificaciones (migración 212): avisos de los relojes NIS2 (24 h, 72 h, 1 mes), una vez cada uno."""
    from app.services.certificaciones.trabajos import relojes_nis2
    return _por_organizacion("cert_nis2_relojes", relojes_nis2)


# ── Auditorías F3 (30-11-2026, migración 231, docs/AUDITORIAS.md §12.6) ──────

@celery_app.task(name="app.worker.auditorias_planificar")
def auditorias_planificar():
    """Auditorías: genera las de los planes activos hasta su antelación (idempotente) y manda el aviso previo."""
    from app.services.auditorias.planificador import planificar
    return _por_organizacion("auditorias_planificar", planificar)


@celery_app.task(name="app.worker.auditorias_escalar")
def auditorias_escalar():
    """Auditorías: escalado por reglas (vencidas, acciones vencidas, NC mayor, nota roja), una vez por regla y objeto."""
    from app.services.auditorias.planificador import escalar
    return _por_organizacion("auditorias_escalar", escalar)


# ── Gestor documental F1 (30-11-2026, migración 222, docs/DOCUMENTOS.md §7) ──

@celery_app.task(name="app.worker.documentos_disposicion")
def documentos_disposicion():
    """Documentos: retención vencida (tipo y carpeta) → papelera, decisión pendiente o conservar; respeta el bloqueo legal."""
    from app.services.documentos.trabajos import disposicion
    return _por_organizacion("documentos_disposicion", disposicion)


@celery_app.task(name="app.worker.documentos_purgar_papelera")
def documentos_purgar_papelera():
    """Documentos: purga lo que lleva más de DOCUMENTOS_PAPELERA_DIAS en la papelera (salvo bloqueo legal)."""
    from app.services.documentos.trabajos import purgar_papelera
    return _por_organizacion("documentos_purgar_papelera", purgar_papelera)


@celery_app.task(name="app.worker.documentos_purgar_adjuntos_huerfanos")
def documentos_purgar_adjuntos_huerfanos():
    """Documentos de módulo (D-27): borra los que se quedaron sin su ficha dueña (salvo bloqueo legal)."""
    from app.services.documentos.adjuntos import purgar_huerfanos
    return _por_organizacion("documentos_purgar_adjuntos_huerfanos", purgar_huerfanos)


@celery_app.task(name="app.worker.documentos_revision_periodica")
def documentos_revision_periodica():
    """Documentos: avisa al autor de los vigentes con la revisión periódica vencida (una vez por plazo)."""
    from app.services.documentos.trabajos import revision_periodica
    return _por_organizacion("documentos_revision_periodica", revision_periodica)


# ── Índice de conocimiento F2 (30-11-2026, migración 224, docs/DOCUMENTOS.md §16) ──

@celery_app.task(name="app.worker.conocimiento_reintentar")
def conocimiento_reintentar():
    """Índice de documentos: indexa lo pendiente (nuevo o marcado) y reintenta lo fallido, por lotes y por empresa."""
    from app.services.conocimiento.indice import reintentar
    return _por_organizacion("conocimiento_reintentar", reintentar)


@celery_app.task(name="app.worker.conocimiento_salud")
def conocimiento_salud():
    """Índice de documentos: fuentes sin fragmentos, fragmentos huérfanos y vectores de otro modelo → a reindexar."""
    from app.services.conocimiento.salud import revisar
    return _por_organizacion("conocimiento_salud", revisar)


@celery_app.task(name="app.worker.documentos_transcribir")
def documentos_transcribir():
    """Gestor documental F5: transcribe los vídeos y audios pendientes (STT propio; local si pasa del tope).

    PENDIENTE 51 (09-12-2026): y las llamadas del portal grabadas en el servidor que esperan transcripción (o no
    tenían STT permitido), con la misma regla D6."""
    from app.services.conocimiento.medios import transcribir_pendientes
    from app.services.portal_conversation_service import grabacion_en_servidor

    def _las_dos(db, org):
        return {"documentos": transcribir_pendientes(db, org),
                "llamadas_del_portal": grabacion_en_servidor.transcribir_pendientes(db, org)}
    return _por_organizacion("documentos_transcribir", _las_dos)


@celery_app.task(name="app.worker.pam_caducar")
def pam_caducar():
    """PENDIENTE 54: elevaciones temporales caducadas (ventana pasada o sin decidir a tiempo), con su rastro."""
    from app.services.pam import caducar
    return _por_organizacion("pam_caducar", caducar)


@celery_app.task(name="app.worker.cierre_caducar")
def cierre_caducar():
    """PENDIENTE 54: peticiones de reapertura de periodo sin decidir en CIERRE_REAPERTURA_CADUCA_HORAS, con su rastro."""
    from app.services.cierre_de_periodos import caducar
    return _por_organizacion("cierre_caducar", caducar)


@celery_app.task(name="app.worker.auditoria_verificar_cadena")
def auditoria_verificar_cadena():
    """PENDIENTE 71: verificación completa de la cadena de auditoría; avanza el punto de control si no hay roturas."""
    from app.services.punto_de_control_de_la_cadena import verificar_y_avanzar
    return _por_organizacion("auditoria_verificar_cadena", verificar_y_avanzar)


@celery_app.task(name="app.worker.portal_valor")
def portal_valor():
    """PENDIENTE 76: informe ejecutivo mensual, avisos de votos y retención del portal de valor."""
    from app.services.portal_valor.tareas import cada_hora
    return _por_organizacion("portal_valor", cada_hora)


@celery_app.task(name="app.worker.portal_servicio")
def portal_servicio():
    """PENDIENTE 76, bloques 5-7: alertas, fuentes automáticas, formación del portal y retención."""
    from app.services.portal_servicio.tareas import cada_hora
    return _por_organizacion("portal_servicio", cada_hora)


@celery_app.task(name="app.worker.resumen_imputaciones_actualizar")
def resumen_imputaciones_actualizar():
    """PENDIENTE 79, pieza 2: avanza el resumen mensual de imputaciones de cada empresa (incremental)."""
    from app.services.resumen_de_imputaciones import actualizar
    return actualizar()


@celery_app.task(name="app.worker.resumenes_precalculados_recalcular")
def resumenes_precalculados_recalcular():
    """PENDIENTE 147: rehace en cada empresa los resúmenes precalculados que ya no valen (incremental)."""
    from app.services.resumenes_precalculados import recalcular_empresa
    return _por_organizacion("resumenes_precalculados", recalcular_empresa)


@celery_app.task(name="app.worker.mantenimiento_reindexar")
def mantenimiento_reindexar():
    """PENDIENTE 79, pieza 7: rehace en concurrente los índices inválidos o hinchados (`app/db/mantenimiento.py`)."""
    from app.db.mantenimiento import reindexar
    return reindexar()


# El índice se entera de los cambios de documentos que hace el propio worker (purga, disposición).
from app.services.conocimiento import eventos as _eventos_del_indice  # noqa: E402

_eventos_del_indice.registrar()


# Escuchadores de sesión completos antes de la primera petición o tarea (app/db/flujos_en_bpm.py).
from app.db import flujos_en_bpm as _flujos_en_bpm  # noqa: E402
# PENDIENTE 139: el oyente de los contadores en vivo se registra al cargarse (se importa por su efecto).
from app.services import contadores_en_vivo as _contadores_en_vivo  # noqa: E402,F401
# PENDIENTE 165: `contadores_en_vivo` usa estos dos módulos dentro de un `after_flush`, y al cargarse registran otro
# `after_flush`: el primer guardado de cada proceso fallaba con «deque mutated during iteration».
from app.services import approval_engine as _approval_engine  # noqa: E402,F401
from app.services import notifications as _notifications  # noqa: E402,F401

_flujos_en_bpm.precargar(__name__)
