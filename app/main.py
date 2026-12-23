from typing import Optional

from fastapi import Depends, FastAPI, Request, HTTPException, Query
from sqlalchemy.orm import Session
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import importlib
import logging
import time
from pathlib import Path
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import NullPool
from app.core.config import settings
from app.core.error_sanitizer import sanitize_http_detail

# ── Logging rico ──────────────────────────────────────────────────────────────
_log_level_name = (settings.LOG_LEVEL or "INFO").upper()
_log_level = getattr(logging, _log_level_name, logging.INFO)
logging.basicConfig(
    level=_log_level,
    # PENDIENTE 67: el pid identifica el worker; uvicorn avisa «Child process [pid] died».
    format="%(asctime)s [%(levelname)s] [%(process)d] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
    force=True,
)
logger = logging.getLogger("contecflow")
logging.getLogger().setLevel(_log_level)
logging.getLogger("contecflow").setLevel(_log_level)
logging.getLogger("uvicorn").setLevel(_log_level)
logging.getLogger("uvicorn.error").setLevel(_log_level)

# Silenciar uvicorn access log estándar (lo reemplazamos con el nuestro)
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

from app.api.v1.router import api_router
# Registra la bandeja de eventos de ticket en la sesion (avisos, webhooks...).
import app.services.service_desk.ticket_events  # noqa: F401,E402
import app.services.automation_events  # noqa: F401,E402
import app.services.preferencias_de_aviso  # noqa: F401,E402  (filtro de avisos por preferencia)
import app.services.traduccion.deteccion  # noqa: F401,E402  (idioma de los mensajes al guardar)
import app.services.externos.horas  # noqa: F401,E402  (hours_logged de externos al imputar)
import app.services.proveedores.asignabilidad  # noqa: F401,E402  (quien recibe trabajo: rev. 189)


def _connect_src() -> str:
    """`connect-src` de la CSP (PENDIENTE 54, CAPA del ZAP 10055, docs/seguridad/pruebas_de_intrusion.md).

    Antes era `'self' ws: wss:`: WebSocket a CUALQUIER host. Ahora solo el propio origen ('self' cubre ws/wss del mismo
    host en CSP 3) y, si la API se publica en otro host (`BACKEND_URL`, lo que usa VITE_API_URL/VITE_WS_URL), ese
    origen en http(s) y ws(s). Nada fijo: sale del ajuste.
    """
    from urllib.parse import urlsplit
    partes = urlsplit(settings.BACKEND_URL or "")
    if partes.scheme not in ("http", "https") or not partes.netloc:
        return "'self'"
    ws = "wss" if partes.scheme == "https" else "ws"
    return f"'self' {partes.scheme}://{partes.netloc} {ws}://{partes.netloc}"


def _read_alembic_revisions(database_url: str) -> set[str] | None:
    """Read current Alembic revision set from DB without mutating schema."""
    is_sqlite = database_url.startswith("sqlite")
    retries = 3 if is_sqlite else 1
    last_exc: Exception | None = None

    for attempt in range(1, retries + 1):
        engine = create_engine(database_url, poolclass=NullPool)
        try:
            inspector = inspect(engine)
            if not inspector.has_table("alembic_version"):
                return None
            with engine.connect() as conn:
                rows = conn.execute(text("SELECT version_num FROM alembic_version")).fetchall()
                revisions = {str(row[0]) for row in rows if row and row[0]}
                return revisions or None
        except OperationalError as exc:
            last_exc = exc
            msg = str(exc).lower()
            transient_sqlite_error = "disk i/o error" in msg or "database is locked" in msg
            if is_sqlite and transient_sqlite_error and attempt < retries:
                logger.warning(
                    "⚠️  SQLite preflight transient error (attempt %s/%s): %s",
                    attempt,
                    retries,
                    exc,
                )
                time.sleep(0.25 * attempt)
                continue
            raise
        finally:
            engine.dispose()

    if last_exc is not None:
        raise RuntimeError(f"Unable to read alembic revisions: {last_exc}")
    return None


def _read_alembic_heads() -> set[str] | None:
    """Read Alembic script heads from local migration repository."""
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        script = ScriptDirectory.from_config(cfg)
        heads = set(script.get_heads())
        return heads or None
    except Exception:
        logger.debug("_read_alembic_heads: excepcion ignorada", exc_info=True)
        return None


def _scheduler_flags() -> tuple[bool, bool]:
    """Return scheduler enablement flags (`settings.ENABLE_APSCHEDULER`, `ENABLE_CELERY_BEAT`/`CELERY_BEAT`)."""
    enable_apscheduler = bool(settings.ENABLE_APSCHEDULER)
    celery_beat_enabled = bool(settings.ENABLE_CELERY_BEAT or settings.CELERY_BEAT)
    return enable_apscheduler, celery_beat_enabled


def _scheduler_mode() -> str:
    """Resolve active scheduler mode for observability and readiness checks."""
    enable_apscheduler, celery_beat_enabled = _scheduler_flags()
    if enable_apscheduler and celery_beat_enabled:
        return "dual"
    if enable_apscheduler:
        return "apscheduler"
    if celery_beat_enabled:
        return "celery_beat"
    return "none"


def _enforce_scheduler_mode_safety() -> None:
    """Prevent unsafe dual scheduling in ALL environments unless explicitly overridden.

    In production/staging the default is to fail immediately.  In development the
    default is also to fail so that dual-scheduler bugs are caught early; the check
    can be bypassed by setting FAIL_ON_DUAL_SCHEDULER=0 explicitly.
    """
    if _scheduler_mode() != "dual":
        return
    # Default to fail in every environment — dev included.
    fail_on_dual = bool(settings.FAIL_ON_DUAL_SCHEDULER)
    if fail_on_dual:
        raise RuntimeError(
            "Dual scheduler mode detected (APScheduler + Celery Beat). "
            "Disable one scheduler (ENABLE_APSCHEDULER=0 or ENABLE_CELERY_BEAT=0). "
            f"[env={settings.ENVIRONMENT}]"
        )


def _enforce_superadmin_bypass_safety() -> None:
    """Audit #C3: refuse to boot if ENABLE_SUPERADMIN_BYPASS=1 outside development.

    The bypass path in auth_core has multiple defence-in-depth gates, but an
    early hard-fail at startup prevents a misconfigured env from silently
    allowing the bypass to take effect at request time.
    """
    if not settings.ENABLE_SUPERADMIN_BYPASS:
        return
    # 23-11-2026 (docs/seguridad/politicas_de_cuenta.md §8): encendido se avisa
    # siempre; cada uso queda en audit_log (`SUPERADMIN_BYPASS_LOGIN`).
    import logging as _logging
    _logging.getLogger("app.main").critical(
        "ENABLE_SUPERADMIN_BYPASS=1: el acceso de recuperacion del superadmin esta ENCENDIDO "
        "(solo desarrollo + SQLite). Apagalo cuando no lo necesites.")
    if settings.ENVIRONMENT != "development":
        raise RuntimeError(
            "ENABLE_SUPERADMIN_BYPASS=1 is only allowed when ENVIRONMENT=development "
            f"(current: {settings.ENVIRONMENT}). Refusing to boot."
        )
    if not (settings.DATABASE_URL or "").startswith("sqlite"):
        raise RuntimeError(
            "ENABLE_SUPERADMIN_BYPASS=1 requires a SQLite DATABASE_URL. "
            "Refusing to boot against a non-SQLite database."
        )


def _enforce_security_switches_safety() -> None:
    """Segunda auditoría 2026-11 (hallazgo 16): interruptores de seguridad en producción.

    `DISABLE_CSRF_MIDDLEWARE` en staging/producción no arranca (el bypass de
    superadmin ya lo impide `_enforce_superadmin_bypass_safety` fuera de
    development). Apagar el filtro o el sellado de tenant se deja arrancar —es
    la vía documentada para aislar un fallo— pero queda en CRITICAL.
    """
    if settings.ENVIRONMENT not in {"production", "staging"}:
        return
    if settings.DISABLE_CSRF_MIDDLEWARE:
        raise RuntimeError(
            f"DISABLE_CSRF_MIDDLEWARE=1 is not allowed when ENVIRONMENT={settings.ENVIRONMENT}. "
            "Refusing to boot."
        )
    for interruptor in ("TENANT_AUTO_FILTER_GLOBAL", "TENANT_AUTO_STAMP_ON_INSERT"):
        if not getattr(settings, interruptor):
            logger.critical("%s=0 in %s: tenant isolation relies on RLS and explicit filters only.",
                            interruptor, settings.ENVIRONMENT)


# ── Sentry (P1-3) ─────────────────────────────────────────────────────────────
if settings.SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.SENTRY_ENVIRONMENT,
        integrations=[FastApiIntegration(), SqlalchemyIntegration()],
        traces_sample_rate=0.1,
        profiles_sample_rate=0.05,
        send_default_pii=False,
    )
    logger.info(f"✅ Sentry inicializado (env={settings.SENTRY_ENVIRONMENT})")


# ── OpenTelemetry distributed tracing (optional) ──────────────────────────────
if settings.OTEL_ENABLED and settings.OTEL_EXPORTER_OTLP_ENDPOINT:
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

        resource = Resource.create({"service.name": settings.OTEL_SERVICE_NAME})
        provider = TracerProvider(resource=resource)
        exporter = OTLPSpanExporter(
            endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT,
            headers=settings.OTEL_EXPORTER_OTLP_HEADERS,
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        _OTEL_READY = True
    except Exception as exc:  # pragma: no cover
        _OTEL_READY = False
        logger.warning("⚠️ OpenTelemetry no inicializado: %s", exc)
else:
    _OTEL_READY = False


# ── Rate Limiter (P0-1) ────────────────────────────────────────────────────────
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.ratelimit import limiter


# ── Fases del arranque ───────────────────────────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 18). `lifespan` eran 216 lineas de complejidad 29
# en el ARRANQUE de la aplicacion y sin ningun test propio. Dos bloques se
# llevaban la mitad: la comprobacion de deriva de esquema (40 lineas) y el
# arranque del planificador (76).
#
# Los cuerpos se movieron verbatim. La red aqui no son tests propios sino la
# suite completa: el TestClient ejecuta `lifespan` en cada fixture, asi que un
# fallo en el arranque lo nota todo a la vez.


def _comprobar_deriva_de_esquema(_is_testing, _expected_rev, _enforce_drift) -> None:
    """Comprueba que el esquema de la base coincide con la revision esperada.

    En modo de pruebas se omite: la base de test la crea la propia fixture y no
    pasa por Alembic. Ver el hallazgo 11 para por que esta comprobacion existe —
    el esquema se construia por dos caminos y solo uno estaba completo.
    """
    if _is_testing:
        logger.info("⏭️  Schema preflight omitido en testing")
    else:
        try:
            _current_revs = _read_alembic_revisions(settings.DATABASE_URL)
            _heads = _read_alembic_heads()

            if _current_revs is None:
                _msg = (
                    "No existe tabla alembic_version. Ejecuta migraciones fuera del startup "
                    "(p.ej. `python -m alembic upgrade heads`) antes de arrancar."
                )
                if _enforce_drift:
                    raise RuntimeError(_msg)
                logger.warning("⚠️  %s", _msg)
            elif _expected_rev and _expected_rev not in _current_revs:
                _msg = (
                    f"Schema drift detectado: expected={_expected_rev} current={sorted(_current_revs)}. "
                    "Aplica migraciones fuera del proceso web."
                )
                if _enforce_drift:
                    raise RuntimeError(_msg)
                logger.warning("⚠️  %s", _msg)
            elif _heads and _current_revs != _heads:
                _missing = sorted(_heads - _current_revs)
                _extra = sorted(_current_revs - _heads)
                _msg = (
                    "Schema drift detectado entre revisiones aplicadas y heads de Alembic: "
                    f"current={sorted(_current_revs)} heads={sorted(_heads)} "
                    f"missing={_missing} extra={_extra}. "
                    "Aplica migraciones fuera del proceso web (p.ej. `python -m alembic upgrade heads`)."
                )
                if _enforce_drift:
                    raise RuntimeError(_msg)
                logger.warning("⚠️  %s", _msg)
            else:
                logger.info("✅ Schema preflight OK (alembic_revisions=%s)", sorted(_current_revs))
        except Exception as _schema_exc:
            logger.error("❌ Schema preflight failed: %s", _schema_exc)
            raise


# Ids de los `add_job` propios que duplicaban 7 entradas de beat (segunda
# auditoria 2026-11, #45). El job store es SQLAlchemy y persiste: sin retirarlos
# seguirian corriendo junto a su copia `beat_<clave>`.
_TRABAJOS_RETIRADOS = (
    "scheduled_reports", "scheduled_key_rotation", "scheduled_alert_engine",
    "scheduled_perf_reminders", "automations_events", "automations_scan", "bpmn_timers",
)
_DIAS_CELERY = {"0": "sun", "1": "mon", "2": "tue", "3": "wed", "4": "thu", "5": "fri", "6": "sat", "7": "sun"}


def _dias_de_celery(valor: str) -> str:
    """`day_of_week` de Celery (0 = domingo) a APScheduler (nombres de dia)."""
    import re as _re
    return _re.sub(r"\d", lambda m: _DIAS_CELERY[m.group(0)], str(valor))


def _replicar_celery_beat(scheduler) -> int:
    """Registra en APScheduler cada entrada de `beat_schedule` con la misma cadencia.

    La tarea de Celery se llama en el propio proceso (`task(*args, **kwargs)`
    ejecuta su cuerpo). Una sola fuente de verdad: lo que se anada a beat
    corre tambien aqui sin tocar este fichero.
    """
    from apscheduler.triggers.cron import CronTrigger
    from app.worker import TAREAS_DE_DOCUMENTOS, celery_app
    n = 0
    for clave, entrada in celery_app.conf.beat_schedule.items():
        c = entrada["schedule"]
        try:
            trigger = CronTrigger(
                minute=c._orig_minute, hour=c._orig_hour, day=c._orig_day_of_month,
                month=c._orig_month_of_year, day_of_week=_dias_de_celery(c._orig_day_of_week),
            )
        except (AttributeError, ValueError):
            logger.warning("Entrada de beat %s sin crontab convertible; no se replica", clave)
            continue
        tarea = entrada["task"].rsplit(".", 1)[-1]
        # Gestor documental F5 (§27.5): el equivalente sin Redis de la cola `documentos` es su
        # ejecutor propio (un hilo), para que indexar o transcribir no frene al resto.
        ejecutor = ("documentos" if entrada["task"] in TAREAS_DE_DOCUMENTOS
                    and "documentos" in getattr(scheduler, "_executors", {}) else "default")
        scheduler.add_job(
            f"app.worker:{tarea}", trigger, id=f"beat_{clave}", executor=ejecutor,
            args=list(entrada.get("args") or []), kwargs=dict(entrada.get("kwargs") or {}),
            replace_existing=True, misfire_grace_time=300, coalesce=True, max_instances=1,
        )
        n += 1
    return n


def _retirar_trabajos_duplicados(scheduler) -> list:
    """Quita del job store (ya arrancado) los ids de `_TRABAJOS_RETIRADOS`."""
    from apscheduler.jobstores.base import JobLookupError
    quitados = []
    for viejo in _TRABAJOS_RETIRADOS:
        try:
            scheduler.remove_job(viejo)
            quitados.append(viejo)
        except JobLookupError:  # motivo: la tarea ya no estaba programada: no hay nada que quitar
            pass
    return quitados


def _arrancar_planificador(_enable_apscheduler, _celery_beat_enabled):
    """Levanta APScheduler si `ENABLE_APSCHEDULER=1`. Devuelve el planificador o None.

    `_celery_beat_enabled` NO decide aqui: llegar con los dos activos ya lo
    impide `_enforce_scheduler_mode_safety()`, que aborta el arranque en modo
    dual en todos los entornos (levantar los dos ejecutaria cada tarea dos
    veces: informes enviados dos veces, rotacion de claves dos veces). Aqui solo
    sirve para elegir el aviso y el modo que se loguea.
    """
    _scheduler = None
    if _enable_apscheduler:
        # APScheduler in-process es adecuado para dev y para un despliegue de un solo
        # worker. En producción multi-worker, el SQLAlchemyJobStore compartido reduce
        # pero NO garantiza la ejecución única entre procesos (APScheduler no hace
        # locking distribuido como Celery Beat). Recomendación: en prod multi-worker,
        # ENABLE_APSCHEDULER=0 + ENABLE_CELERY_BEAT=1 (un único proceso beat).
        if settings.ENVIRONMENT == "production" and not _celery_beat_enabled:
            logger.warning(
                "⚠️  APScheduler activo en producción. Con >1 worker las tareas "
                "programadas pueden ejecutarse más de una vez. Usa Celery Beat "
                "(ENABLE_APSCHEDULER=0, ENABLE_CELERY_BEAT=1) para ejecución única."
            )
        logger.info("⏰ Iniciando scheduler de informes...")
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

            # Use a SQLAlchemy job store so that in multi-worker deployments only
            # one worker executes each job (the others see it already locked/run).
            jobstores = {
                "default": SQLAlchemyJobStore(url=settings.DATABASE_URL)
            }
            from apscheduler.executors.pool import ThreadPoolExecutor
            _scheduler = BackgroundScheduler(
                jobstores=jobstores,
                # F5 del gestor documental: ejecutor propio «documentos» (un hilo), equivalente de la
                # cola Celery `documentos` cuando no hay Redis (docs/DOCUMENTOS.md §27.5).
                executors={"default": ThreadPoolExecutor(10), "documentos": ThreadPoolExecutor(1)},
                timezone=settings.DEFAULT_TIMEZONE,
            )
            # Una sola fuente de verdad: el calendario de Celery beat, replicado
            # entero (segunda auditoria 2026-11, #45). Antes 7 entradas tenian
            # ademas su propio `add_job` aqui (y `automation_jobs.py` copiaba el
            # cuerpo de 3 tareas): dos definiciones que podian divergir.
            _replicar_celery_beat(_scheduler)
            try:
                from app.core.metrics import attach_apscheduler_metrics
                attach_apscheduler_metrics(_scheduler)
            except Exception as _metrics_exc:
                logger.warning("APScheduler metrics hook not attached: %s", _metrics_exc)
            # En pausa hasta retirar del job store persistente los ids viejos,
            # para que no lleguen a dispararse junto a su copia `beat_<clave>`.
            _scheduler.start(paused=True)
            if _scheduler.running:
                _retirar_trabajos_duplicados(_scheduler)
                _scheduler.resume()
            logger.info("   ✅ Scheduler activo (informes, rotación, alertas, recordatorios, automatizaciones, analítica y ML)")
            logger.info("✅ Modo scheduler: APScheduler")
        except Exception as e:
            logger.warning(f"   ⚠️  Scheduler no iniciado: {e}")
    elif _celery_beat_enabled:
        logger.info("✅ Modo scheduler: Celery Beat")
    else:
        logger.info("✅ Modo scheduler: Ninguno (modo manual)")
        logger.info("⏭️  APScheduler deshabilitado (ENABLE_APSCHEDULER=0)")
    return _scheduler



# ── Fases del arranque y la parada (continuacion) ────────────────────────────
#
# Segunda tanda del hallazgo 18. Tras sacar la deriva de esquema y el
# planificador, `lifespan` quedaba en complejidad 16: lo que sumaba eran cinco
# bloques try/except, cada uno con su propio manejo de errores porque un
# servicio de apoyo caido no debe impedir el arranque.


def _comprobar_dependencias_opcionales() -> None:
    """Avisa si faltan las dependencias del segundo factor.

    No aborta a proposito: sin ellas la aplicacion funciona y solo el MFA queda
    sin poder configurarse.
    """
    _missing_deps: list[str] = []
    for _dep in ("qrcode", "pyotp", "PIL"):
        try:
            __import__(_dep)
        except ImportError:
            _missing_deps.append(_dep)
    if _missing_deps:
        logger.warning(
            "⚠️  MFA dependencies missing — MFA setup will return HTTP 500: %s. "
            "Run: pip install qrcode[pil] pyotp",
            ", ".join(_missing_deps),
        )


def _arrancar_servicios_de_apoyo() -> None:
    """Arranca los servicios de apoyo del proceso web.

    Cada uno en su propio try a proposito: que falte uno no debe impedir que
    arranque la aplicacion. Un servicio de apoyo caido degrada una funcionalidad;
    un arranque abortado tumba el servicio entero.
    """
    try:
        from app.services.key_management import refresh_caches, rotate_due_materials
        rotate_due_materials()
        refresh_caches()
        logger.info("🔐 Key management inicializado")
    except Exception as _ke:
        logger.error(f"❌ Key management init failed: {_ke}", exc_info=True)
        if settings.ENVIRONMENT == "production":
            raise

    # Cross-worker settings cache invalidation (Redis pub/sub).
    # No-op if REDIS_URL is unset.
    try:
        from app.core.settings_pubsub import start_subscriber as _start_settings_sub
        if _start_settings_sub():
            logger.info("📡 Settings pub/sub subscriber iniciado")
    except Exception as _pse:
        logger.warning("⚠️  Settings pub/sub no inicializado: %s", _pse)


def _arrancar_planificador_de_colaboracion(_is_testing) -> None:
    """Levanta el planificador de sesiones de colaboracion.

    Se omite en la suite de pruebas: son tareas periodicas en hilo aparte que
    tocarian la base mientras cada test monta y desmonta la suya.
    """
    if not _is_testing:
        try:
            from app.services.collaboration._scheduler import start as _collab_start
            _collab_start()
        except Exception as _exc:
            logger.warning("Collab scheduler no inicializado: %s", _exc)


def _sembrar_una_vez(_is_testing) -> None:
    """Los catálogos sembrados de cada empresa los pone al día un solo proceso de los que arrancan a la vez."""
    if _is_testing:
        return
    from app.db.solo_uno import solo_uno
    try:
        with solo_uno("arranque: catálogos sembrados") as me_toca:
            if me_toca:
                _sincronizar_catalogo_bpm(_is_testing)
    except Exception:
        logger.warning("Arranque: no se pudieron poner al día los catálogos sembrados", exc_info=True)


def _sincronizar_catalogo_bpm(_is_testing) -> None:
    """24-11-2026: pone al día los procesos BPM sembrados sin editar (ver
    `bpmn_process_service.sincronizar_catalogo_sembrado`). Best-effort: un fallo
    aquí no impide arrancar."""
    if _is_testing:
        return
    try:
        from app.db.contexto_de_tenant import declarar_sistema
        from app.db.session import SessionLocal
        from app.services.bpmn_process_service import sincronizar_catalogo_sembrado
        db = SessionLocal()
        # 24-11-2026: sesión a mano de arranque; declara su contexto de sistema (lee
        # todas las empresas; cada una se trata luego con `con_empresa`).
        declarar_sistema(db, "arranque: sincronizar el catálogo BPM sembrado de cada empresa")
        try:
            n = sincronizar_catalogo_sembrado(db)
            if n:
                logger.info("   BPM: %s procesos sembrados puestos al día con el catálogo", n)
            # 24-11-2026: roles de sistema en todas las empresas (antes solo al abrir
            # la pantalla con una sesión con empresa: el superadmin la veía vacía).
            from app.services.advanced_config_service.semillas import sembrar_roles_de_sistema_en_todas
            sembrar_roles_de_sistema_en_todas(db)
        finally:
            db.close()
    except Exception:
        logger.warning("BPM: no se pudo sincronizar el catálogo sembrado", exc_info=True)
    # 30-11-2026 (migración 227): los flujos definidos en otros editores (aprobaciones, automatizaciones,
    # demanda, estados de proyecto, diseñador del service desk, políticas, ciclos de ticket) como procesos
    # del BPM en cada empresa. Idempotente (huella): solo crea, versiona o archiva lo que cambió
    # (docs/BPM.md §12).
    try:
        from app.db.contexto_de_tenant import declarar_sistema
        from app.db.session import SessionLocal
        from app.services.bpm.flujos import sincronizar_todas as sincronizar_flujos
        db = SessionLocal()
        declarar_sistema(db, "arranque: registrar en el BPM los flujos de los editores de cada empresa")
        try:
            r = sincronizar_flujos(db)
            if r:
                logger.info("   BPM: flujos de los editores puestos al día en %s empresas", len(r))
        finally:
            db.close()
    except Exception:
        logger.warning("BPM: no se pudieron registrar los flujos de los editores", exc_info=True)
    # 24-11-2026 (migración 212): lo mismo con la biblioteca de Certificaciones sembrada
    # (marcos, controles y correspondencias que nadie ha editado; docs/CERTIFICACIONES.md).
    _sincronizar_en_arranque(
        "app.services.certificaciones.catalogo", "sincronizar_sembrado",
        "arranque: sincronizar la biblioteca de Certificaciones sembrada de cada empresa",
        "   Certificaciones: %s elementos de la biblioteca puestos al día",
        "Certificaciones: no se pudo sincronizar la biblioteca sembrada")
    # 30-11-2026 (migración 225): tipos de auditoría, niveles LPA y biblioteca de plantillas de cada
    # empresa (semilla completa, D5; respeta lo editado; docs/AUDITORIAS.md §4).
    _sincronizar_en_arranque(
        "app.services.auditorias.catalogo", "sincronizar_todas",
        "arranque: sembrar el catálogo de auditorías de cada empresa",
        "   Auditorías: catálogo sembrado o puesto al día en %s empresas",
        "Auditorías: no se pudo sembrar el catálogo")
    # 29-11-2026 (migración 215): capa semántica y métricas de semilla del motor analítico en cada
    # empresa (respeta lo que la empresa cambió; docs/MOTOR_ANALITICO.md §3).
    _sincronizar_en_arranque(
        "app.services.analitica.catalogo.semilla", "sincronizar_todas",
        "arranque: sincronizar la capa semántica del motor analítico de cada empresa",
        "   Motor analítico: capa semántica puesta al día en %s empresas",
        "Motor analítico: no se pudo sincronizar la semilla")


def _sincronizar_en_arranque(modulo: str, funcion: str, motivo: str, aviso_hecho: str, aviso_fallo: str) -> None:
    """Llama a `modulo.funcion(db)` con una sesión de sistema de arranque (lee todas las empresas;
    cada una se trata luego con `con_empresa`). Si devuelve algo, lo anota con `aviso_hecho`.
    Best-effort: un fallo (también al importar) se anota con `aviso_fallo` y no impide arrancar."""
    try:
        from app.db.contexto_de_tenant import declarar_sistema
        from app.db.session import SessionLocal
        sincronizar = getattr(importlib.import_module(modulo), funcion)
        db = SessionLocal()
        declarar_sistema(db, motivo)
        try:
            n = sincronizar(db)
            if n:
                logger.info(aviso_hecho, n)
        finally:
            db.close()
    except Exception:
        logger.warning(aviso_fallo, exc_info=True)


def _arrancar_vigia_del_bucle(_is_testing):
    """PENDIENTE 67 (10-12-2026): congela el montón del arranque y vigila el bucle de este worker.

    Medido en el Docker: uvicorn mató dos workers (04:18 y 04:20) que retuvieron el GIL más de 5 s;
    la recolección completa del GC sobre lo cargado al arrancar costaba 1,5-2 s y tras `gc.freeze()`
    0,000 s. El vigía deja rastro (pila incluida) de cualquier bloqueo futuro del bucle. Fuera de la
    suite de pruebas: el TestClient monta y desmonta el lifespan en cada fixture.
    """
    from types import SimpleNamespace
    sin_vigia = SimpleNamespace(parar=lambda: None)
    if _is_testing:
        return sin_vigia
    from app.core import vigia_del_bucle as _vigia
    try:
        if settings.GC_CONGELAR_TRAS_ARRANQUE:
            congelado = _vigia.congelar_montón()
            logger.info("   🧊 GC: %s objetos del arranque congelados en %.2f s", congelado["congelados"],
                        congelado["segundos"])
        if not settings.VIGIA_BUCLE_ACTIVO:
            return sin_vigia
        vigia = _vigia.VigiaDelBucle.desde_ajustes()
        vigia.arrancar()
        return vigia
    except Exception as _exc:  # noqa: BLE001 - el vigía nunca impide arrancar
        logger.warning("Vigía del bucle no inicializado: %s", _exc)
        return sin_vigia


def _parar_planificador_de_colaboracion() -> None:
    """Detiene el planificador de colaboracion que levanto el arranque."""
    try:
        from app.services.collaboration._scheduler import stop as _collab_stop
        _collab_stop()
    except Exception:  # motivo: apagado: un servicio que no para no impide cerrar el resto
        logger.debug("lifespan: fallo best-effort ignorado", exc_info=True)


def _parar_servicios(_scheduler) -> None:
    """Para el planificador y cierra lo que quede abierto.

    Cada paso lleva su propio try: un fallo al parar un servicio no puede
    impedir que se paren los demas.
    """
    try:
        from app.core.settings_pubsub import stop_subscriber as _stop_settings_sub
        _stop_settings_sub()
    except Exception:  # motivo: apagado: un servicio que no para no impide cerrar el resto
        logger.debug("lifespan: fallo best-effort ignorado", exc_info=True)
    if _scheduler:
        try:
            if _scheduler.running:
                _scheduler.shutdown(wait=False)
            else:
                logger.info("   ⏭️  Scheduler ya detenido; se omite shutdown")
        except Exception as e:
            logger.warning(f"Scheduler shutdown error: {e}")
    # Segunda auditoría 2026-11: cada worker de uvicorn se da de baja en el
    # directorio multiproceso de Prometheus con su propio PID.
    from app.core.metrics import marcar_worker_terminado
    marcar_worker_terminado()
    logger.info("   ✅ Shutdown completo")


def _rls_exigido() -> bool:
    """`RLS_REQUIRED`; sin fijar, exigido en staging/production (auditoría 22-11-2026, A1)."""
    if settings.RLS_REQUIRED is not None:
        return bool(settings.RLS_REQUIRED)
    return settings.ENVIRONMENT in {"production", "staging"}


def _avisar_si_rls_desarmada() -> None:
    """Revisión 2026-11: se mide el rol de conexión, no solo que haya políticas.

    Auditoría 22-11-2026 (A1): en staging/production (o `RLS_REQUIRED=1`) un
    RLS desarmado en Postgres impide arrancar; antes solo se avisaba.
    """
    estado = None
    try:
        from app.db import rls
        from app.db.session import engine
        with engine.connect() as conexion:
            estado = rls.estado(conexion)
    except Exception:  # motivo: arranque: medir RLS es informativo; sin medida se avisa justo debajo
        logger.debug("lifespan: no se pudo medir RLS", exc_info=True)
    if estado is None:
        if _rls_exigido() and not settings.DATABASE_URL.startswith("sqlite"):
            raise RuntimeError("RLS_REQUIRED: no se pudo medir el aislamiento en la base (RLS)")
        return
    if estado.get("reason") and estado["reason"] != "no es Postgres":
        if _rls_exigido():
            raise RuntimeError(f"RLS_REQUIRED: aislamiento en la base (RLS) desarmado: {estado['reason']}. "
                               "Conecta con APP_DB_USER (setup.sh / setup.bat / scripts/docker_stack.py lo crean).")
        logger.warning("   ⚠️  Aislamiento en la base (RLS) desarmado: %s. Ver README, «Database isolation».",
                       estado["reason"])
    elif estado.get("armed"):
        logger.info("   🔒 RLS armado: %s tablas, rol %s", estado["tables_with_rls"], estado["role"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # ── Dependency preflight check ─────────────────────────────────────────
    _comprobar_dependencias_opcionales()
    # PENDIENTE 101: hilos de los endpoints `def` coherentes con el control de admisión (API_HILOS).
    from app.core.admision import ajustar_hilos
    ajustar_hilos()

    logger.info("━" * 54)
    logger.info("  ◈  CONTECFLOW PSA — Iniciando servidor")
    logger.info(f"     Versión : {settings.VERSION}")
    logger.info(f"     API Base: {settings.API_V1_STR}")
    logger.info(f"     BD      : {settings.DATABASE_URL.split('/')[-1]}")
    logger.info("━" * 54)

    # ── Schema preflight (no in-process migrations) ──────────────────────────
    # Migrations must run outside application startup (CI/CD, init-container, or
    # explicit operator action). Startup only checks for obvious schema drift.
    from app.core.entorno import en_pruebas
    _is_testing = en_pruebas()
    _expected_rev = (settings.EXPECTED_ALEMBIC_REVISION or "").strip() or None
    _enforce_drift = (
        settings.ENVIRONMENT in {"production", "staging"}
        if settings.FAIL_ON_SCHEMA_DRIFT is None else bool(settings.FAIL_ON_SCHEMA_DRIFT)
    )

    _comprobar_deriva_de_esquema(_is_testing, _expected_rev, _enforce_drift)
    _avisar_si_rls_desarmada()

    # Key management bootstrap (JWT keyring + integration secret rotation policy)
    _arrancar_servicios_de_apoyo()

    # Scheduler (optional): keep disabled when Celery beat is active in deployment.
    _scheduler = None
    _enable_apscheduler, _celery_beat_enabled = _scheduler_flags()
    try:
        _enforce_scheduler_mode_safety()
        _enforce_superadmin_bypass_safety()
        _enforce_security_switches_safety()
        # 19-11-2026: sin respaldos de desarrollo (localhost, *.local, DocuSign demo) en producción.
        from app.core.comprobacion_de_produccion import exigir as _exigir_config_de_produccion
        _exigir_config_de_produccion()
    except RuntimeError as _sched_exc:
        logger.error("❌ Startup safety check failed: %s", _sched_exc)
        raise
    _scheduler = _arrancar_planificador(_enable_apscheduler, _celery_beat_enabled)

    # Contar endpoints registrados
    total_routes = len([r for r in _app.routes if hasattr(r, 'methods')])
    logger.info("━" * 54)
    logger.info(f"🚀 Contecflow PSA listo — {total_routes} endpoints")
    logger.info(f"   📖 Docs: {settings.BACKEND_URL}{settings.API_V1_STR}/docs")
    logger.info(f"   🔍 Health: {settings.BACKEND_URL}/health")
    logger.info("━" * 54)

    # Collaboration: scheduled message dispatcher
    _arrancar_planificador_de_colaboracion(_is_testing)
    _sembrar_una_vez(_is_testing)

    # 23-11-2026: el modelo semántico (si es transformer) tarda minutos en cargar
    # la primera vez; se precarga en un hilo para que «Reconstruir vectores» y la
    # asignación no esperen. No retrasa el arranque.
    if not _is_testing:
        from app.services import ml_trainer
        from app.services.semantic_engine_service import precargar_en_segundo_plano
        precargar_en_segundo_plano()
        ml_trainer.precargar_en_segundo_plano()

    # PENDIENTE 67: lo último del arranque (congela lo ya cargado) y lo primero al apagar.
    _vigia_del_bucle = _arrancar_vigia_del_bucle(_is_testing)

    yield

    _vigia_del_bucle.parar()
    _parar_planificador_de_colaboracion()

    logger.info("🛑 Apagando Contecflow PSA...")
    _parar_servicios(_scheduler)



# ── Middleware global de manejo de errores ─────────────────────────────
import uuid as _uuid
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders

def _traza_saneada(exc: BaseException) -> str:
    """Traza para el log sin datos personales en el mensaje (auditoría 22-11-2026, 01 B14).

    Los marcos (fichero, línea, código) se conservan: es lo que hace falta para
    depurar. El mensaje de la excepción, que puede llevar correos, teléfonos o
    IBAN de los datos con los que falló, pasa por `redact_pii`; si eso falla,
    se omite.
    """
    import traceback
    marcos = "".join(traceback.format_tb(exc.__traceback__))
    try:
        from app.services.ai_governance import redact_pii
        # Las líneas de código de los marcos también pueden llevar datos (un
        # literal, un f-string con el valor): pasan por el mismo redactor.
        marcos = redact_pii(marcos)[0]
        mensaje = redact_pii(str(exc))[0]
    except Exception:  # noqa: BLE001 - sin redactor, sin mensaje ni código de los marcos
        logger.debug("traza saneada: redactor no disponible; se omiten mensaje y código")
        marcos = "".join(f'  File "{f.filename}", line {f.lineno}, in {f.name}' + chr(10)
                         for f in traceback.extract_tb(exc.__traceback__, limit=None))
        mensaje = "(mensaje omitido)"
    return "Traceback (most recent call last):" + chr(10) + f"{marcos}{type(exc).__name__}: {mensaje}"


class ExceptionHandlerMiddleware:
    """Excepción sin tratar → 500 con `request_id`, traza saneada en staging/producción.

    PENDIENTE 120: ASGI puro (antes `BaseHTTPMiddleware`: una tarea y un canal de memoria más por petición). Si la
    respuesta ya había empezado no se puede cambiar: se registra y se relanza, como hace el servidor.
    """

    def __init__(self, app_asgi):
        self.app = app_asgi

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        empezada = False

        async def enviar(mensaje):
            nonlocal empezada
            if mensaje["type"] == "http.response.start":
                empezada = True
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        except Exception as exc:
            req_id = str(_uuid.uuid4())
            if settings.ENVIRONMENT in {"production", "staging"}:
                # 01 B14: en staging/producción, la traza sin datos personales.
                logger.error("❌ Unhandled exception [req_id=%s] %s", req_id, _traza_saneada(exc))
            else:
                logger.error("❌ Unhandled exception [req_id=%s]", req_id, exc_info=True)
            if empezada:
                raise
            respuesta = JSONResponse(status_code=500, content={"detail": "Internal Server Error", "request_id": req_id})
            await respuesta(scope, receive, send)

# Audit #C2: API docs (Swagger/ReDoc/openapi.json) leak full surface area.
# Disabled in production unless EXPOSE_API_DOCS=1 is explicitly set.
# PENDIENTE 150 (22-12-2026): tampoco en staging (suele ser accesible desde fuera y con datos parecidos a los reales).
_expose_docs = (
    settings.ENVIRONMENT not in ("production", "staging")
    or settings.EXPOSE_API_DOCS
)
app = FastAPI(
    title=settings.PROJECT_NAME,
    redirect_slashes=False,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json" if _expose_docs else None,
    docs_url=f"{settings.API_V1_STR}/docs" if _expose_docs else None,
    redoc_url=f"{settings.API_V1_STR}/redoc" if _expose_docs else None,
    lifespan=lifespan,
)
if not _expose_docs:
    logger.info("🔒 API docs disabled (production). Set EXPOSE_API_DOCS=1 to override.")

# PENDIENTE 120: el router solo prueba las rutas que pueden casar (índice por prefijo, app/core/indice_de_rutas.py).
from app.core.indice_de_rutas import instalar_en_router as _instalar_indice_de_rutas  # noqa: E402
_instalar_indice_de_rutas(app.router)

if _OTEL_READY:
    try:
        FastAPIInstrumentor.instrument_app(app)
        SQLAlchemyInstrumentor().instrument()
        logger.info("✅ OpenTelemetry tracing activo")
    except Exception as exc:  # pragma: no cover
        logger.warning("⚠️ Error activando instrumentación OpenTelemetry: %s", exc)

# Registrar el middleware global de excepciones
app.add_middleware(ExceptionHandlerMiddleware)

# Rate limiter state + 429 handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# Revisión 2026-11: sin este middleware `RATE_LIMIT_DEFAULT` no se aplicaba a
# nada; sólo limitaban las rutas con su propio `@limiter.limit` (117 de ~2.000).
# PENDIENTE 72: el mismo middleware, pero recordando qué ruta casa (antes recorría todas en cada petición).
from app.core.rutas_resueltas import LimiteConRutasRecordadas  # noqa: E402
app.add_middleware(LimiteConRutasRecordadas)


# Revisión 2026-11: tope diario de gasto en IA de la empresa (AI_DAILY_BUDGET_USD).
from app.services.ai_provider_service import PresupuestoDeIAAgotado as _PresupuestoDeIAAgotado  # noqa: E402


@app.exception_handler(_PresupuestoDeIAAgotado)
async def _presupuesto_de_ia_agotado(_request, exc):
    from fastapi.responses import JSONResponse
    from app.core.metricas_empresa import anotar_codigo_de_error
    anotar_codigo_de_error(_request, getattr(exc, "codigo", None) or "ia_presupuesto_diario_agotado")
    # 19-11-2026: con su código (`ia_presupuesto_diario_agotado`) y el tope, para
    # que la pantalla lo diga en el idioma de quien lo lee.
    return JSONResponse(status_code=429, content={
        "detail": str(exc), "code": getattr(exc, "codigo", None) or "ia_presupuesto_diario_agotado",
        "params": getattr(exc, "params", None) or {}})


from app.core.errores import ErrorDeDominio  # noqa: E402


@app.exception_handler(HTTPException)
@app.exception_handler(ErrorDeDominio)  # auditoria 2026-11: los servicios ya no lanzan HTTPException
async def http_exception_sanitizer(_request: Request, exc: HTTPException):
    safe_detail = sanitize_http_detail(exc.status_code, exc.detail)
    if safe_detail != exc.detail:
        logger.warning("Sanitized HTTPException detail (status=%s)", exc.status_code)
    # Revisión 2026-11: las cabeceras de la excepción se perdían aquí (el
    # `WWW-Authenticate` de un 401).
    contenido = {"detail": safe_detail}
    # 16-11-2026: errores con codigo estable (`app/core/codigos_de_error.py`):
    # el portal de clientes los traduce al idioma del cliente.
    if getattr(exc, "code", None):
        contenido["code"] = exc.code
        contenido["params"] = getattr(exc, "params", None) or {}
        # Observabilidad (22-11-2026): el código del catálogo para las métricas de errores.
        from app.core.metricas_empresa import anotar_codigo_de_error
        anotar_codigo_de_error(_request, exc.code)
    return JSONResponse(status_code=exc.status_code, content=contenido,
                        headers=getattr(exc, "headers", None))


from sqlalchemy.exc import IntegrityError as _IntegrityError  # noqa: E402


@app.exception_handler(_IntegrityError)
async def integridad_de_datos(_request: Request, exc: _IntegrityError):
    """PENDIENTE 55 [A2]: el ZAP autenticado midió 36 respuestas 500 por claves ajenas inexistentes (ids que no
    existen en el cuerpo). Es un error del que pide, no del servidor: 409 con código traducible y sin el texto de la
    base de datos (tablas y restricciones)."""
    logger.warning("IntegrityError en %s %s: %s", _request.method, _request.url.path, type(exc.orig).__name__)
    from app.core.metricas_empresa import anotar_codigo_de_error
    anotar_codigo_de_error(_request, "datos_relacionados_no_validos")
    from app.core.codigos_de_error import MENSAJES_DEL_OPERADOR
    return JSONResponse(status_code=409, content={"detail": MENSAJES_DEL_OPERADOR["datos_relacionados_no_validos"],
                                                  "code": "datos_relacionados_no_validos", "params": {}})


# PENDIENTE 100 y 101 (22-12-2026): pool agotado → 503 `servidor_ocupado` con Retry-After; consulta cortada por
# statement_timeout (o sesión por transacción inactiva) → 503 `operacion_demasiado_larga`. Antes, 500 genérico.
from sqlalchemy.exc import TimeoutError as _PoolAgotado  # noqa: E402
from app.core import admision as _admision  # noqa: E402
app.add_exception_handler(_PoolAgotado, _admision.pool_agotado)
app.add_exception_handler(OperationalError, _admision.operacion_de_base)


@app.exception_handler(RequestValidationError)
async def validation_exception_sanitizer(_request: Request, exc: RequestValidationError):
    # 17-11-2026: con codigo traducible (`app/core/validacion.py`): `detail` en
    # castellano, `code="validacion"` y `params.errores` = [{campo, tipo, ...}]
    # con tipos normalizados, para que cada formulario pinte el error junto a su
    # campo en el idioma de quien lo ve. Ya no se devuelve el valor enviado
    # (`input`), que podia ser una contrasena.
    from app.core.validacion import cuerpo as _cuerpo_de_validacion
    return JSONResponse(status_code=422, content=jsonable_encoder(_cuerpo_de_validacion(exc.errors())))

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID", "X-Requested-With", "X-Idioma"],
    expose_headers=["Content-Disposition", "X-Marca-De-Agua", "X-Calculado-En"],  # F4 gestor documental: estado de la marca de agua
)

# Audit #C1: CSRF protection — Origin/Referer check (always on) + optional
# double-submit token via CSRF_DOUBLE_SUBMIT=1. Exempts third-party webhooks
# (HMAC-verified) and Authorization-header-only requests.
from app.core.csrf import CSRFMiddleware
app.add_middleware(CSRFMiddleware)
# Revisión 2026-11: la petición previa de las rutas públicas de los widgets,
# por fuera de CORS (ver app/core/cors_publico.py).
from app.core.cors_publico import CorsPublico  # noqa: E402
app.add_middleware(CorsPublico)

# ABACMiddleware retirado en la auditoría 2026-08 (hallazgo P1-5).
#
# Era un no-op absoluto: comprobaba `request.state.user` y se saltaba el chequeo
# cuando era None, pero NINGUNA línea del proyecto asignaba ese atributo. La
# autenticación vive en una dependencia de FastAPI (app/core/deps.py), que corre
# DESPUÉS del middleware, así que los 110 prefijos del registro nunca se
# comprobaron ni una vez.
#
# No se cableó, se borró, por dos razones de diseño:
#   1. Poblar request.state.user obligaría a decodificar el JWT en el middleware:
#      una segunda vía de autenticación en paralelo a la dependencia. Dos caminos
#      de auth es peor arquitectura que uno.
#   2. El registro mapeaba TODOS los prefijos a action="read", así que un DELETE
#      se habría comprobado como lectura. El permiso evaluado era el equivocado.
#
# El control real son los 233 `enforce_abac(...)` a nivel de endpoint, que sí
# reciben el resource_type y la action correctos. La cobertura de esos puntos la
# vigila tests/test_abac_coverage.py.

def _poner_cabeceras_de_seguridad(path: str, headers) -> None:
    """Cabeceras de seguridad de cada respuesta (`headers`: las del inicio de la respuesta, mutables)."""
    docs_base = settings.API_V1_STR
    is_docs_route = (
        path.startswith(f"{docs_base}/docs")
        or path.startswith(f"{docs_base}/redoc")
        or path.startswith(f"{docs_base}/openapi.json")
        or path.startswith("/docs/oauth2-redirect")
    )

    # --- API version header logic ---
    # En producción solo se expone el número major (v1/v2) sin patch — no se
    # revela el SemVer exacto para no facilitar el fingerprinting de versiones.
    # Revisión 2026-11: v1 es la API. Antes toda respuesta salía marcada como
    # obsoleta por un /api/v2 de tres rutas que nadie usaba; ahora sólo lleva
    # `Deprecation` la ruta que de verdad tiene sucesora (y la dice en `Link`).
    if path.startswith(settings.API_V1_STR):
        headers["x-api-version"] = "1"

    headers["X-Content-Type-Options"] = "nosniff"
    # Document file/preview endpoints need to render inside the SPA's iframe (same origin).
    # Everything else stays DENY for click-jacking protection.
    is_doc_file_route = (
        path.startswith(f"{docs_base}/documents/file/")
        or (path.startswith(f"{docs_base}/documents/") and path.endswith("/preview"))
    )
    # La página de incrustación de BI trae su propio `frame-ancestors` (los
    # dominios de la empresa, Teams, SharePoint…): aquí no se pisa.
    es_pagina_de_incrustacion = path == f"{settings.API_V1_STR}/bi/embed/view"
    if not es_pagina_de_incrustacion:
        headers["X-Frame-Options"] = "SAMEORIGIN" if is_doc_file_route else "DENY"
    headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.ENVIRONMENT == "production":
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
    # Permissions-Policy: el voice modal (Item I25) necesita el micrófono en
    # same-origin para grabar comandos. Cámara y geo siguen denegadas.
    headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
    # Cross-Origin isolation hardening (Spectre / side-channel mitigation).
    # COOP same-origin evita que ventanas abiertas con window.open compartan
    # browsing context con el origen actual. CORP same-origin restringe los
    # subresources a same-origin (los docs preview son same-origin igual).
    headers["Cross-Origin-Opener-Policy"] = "same-origin"
    # El widget de estado lo carga la web de un cliente: otro origen.
    headers["Cross-Origin-Resource-Policy"] = (
        "cross-origin" if path in ("/status/embed.js", "/widget/ticket.js") else "same-origin")
    # Legacy Flash/PDF cross-domain policy: ningún dominio puede leerlo.
    headers["X-Permitted-Cross-Domain-Policies"] = "none"
    if is_docs_route:
        # Swagger/ReDoc HTML uses CDN assets and an inline bootstrap script.
        headers["Content-Security-Policy"] = (
            "default-src 'self' https://cdn.jsdelivr.net https://fastapi.tiangolo.com; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "img-src 'self' data: blob: https://fastapi.tiangolo.com; "
            "media-src 'self' blob:; "
            "font-src 'self' data:; "
            f"connect-src {_connect_src()}; "
            "frame-ancestors 'none'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
    elif es_pagina_de_incrustacion:
        pass
    else:
        frame_ancestors = "'self'" if is_doc_file_route else "'none'"
        # Content-Security-Policy: the Vite production build emits a single
        # bundled script — no unsafe-inline or unsafe-eval needed for scripts.
        # Inline styles are still needed for dynamic CSS-in-JS (e.g. Tailwind).
        headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            # Item I25: media-src blob: necesario para preview de audio
            # grabado con MediaRecorder en el voice command modal.
            "media-src 'self' blob:; "
            # 15-12-2026: la vista previa de PDF e imágenes del gestor documental es un <iframe> con una URL `blob:`
            # (el fichero se pide con la sesión); sin frame-src manda default-src 'self' y el navegador lo bloquea.
            "frame-src 'self' blob:; "
            "font-src 'self' data:; "
            f"connect-src {_connect_src()}; "
            # Segunda auditoría 2026-11: DocumentsPage muestra el PDF en un
            # <iframe> con la URL de /documents/file/ (almacenamiento local). Con
            # 'none' el navegador lo bloqueaba aunque X-Frame-Options ya fuera
            # SAMEORIGIN: CSP manda. Solo esas rutas admiten el propio origen.
            f"frame-ancestors {frame_ancestors}; "
            "object-src 'none'; "
            "base-uri 'self'; "
            # PENDIENTE 54 (CAPA ZAP 10055): form-action no hereda de default-src; sin él un formulario inyectado
            # podría enviar a otro sitio.
            "form-action 'self';"
        )


class CabecerasDeSeguridad:
    """PENDIENTE 120: ASGI puro (antes el decorador `app.middleware` de HTTP, un `BaseHTTPMiddleware`: una tarea y un canal de
    memoria más por petición). Pone las cabeceras al empezar la respuesta, sin envolverla."""

    def __init__(self, app_asgi):
        self.app = app_asgi

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = Request(scope).url.path

        async def enviar(mensaje):
            if mensaje["type"] == "http.response.start":
                _poner_cabeceras_de_seguridad(path, MutableHeaders(scope=mensaje))
            await send(mensaje)

        await self.app(scope, receive, enviar)


app.add_middleware(CabecerasDeSeguridad)

# ABAC por ruta, vía dependencia (auditoría 2026-08, P1-5). Reemplaza al
# ABACMiddleware borrado: una dependencia se resuelve en la misma fase que
# get_current_user, así que el usuario autenticado sí está disponible — que es
# exactamente lo que el middleware nunca tuvo. Registrarla aquí hace que
# ABAC_COVERED_PREFIXES vuelva a ser configuración con efecto real, en vez de una
# lista de intenciones. Ver app/core/abac_dependency.py.
from app.core.abac_dependency import apply_abac_for_route

# Matriz de permisos GRC, ahora APLICADA (auditoría 2026-08, hallazgo 27). Era una
# pantalla de administración que escribía en una tabla que nadie leía:
# grc.check_permission() decía "Used by other API endpoints to enforce GRC" y
# tenía cero invocaciones. Es un control aditivo — sólo puede quitar permiso, no
# dar — y sus dos dimensiones se derivan de la ruta, así que cubre los 126
# dominios de la API sin ninguna lista que mantener.
# Ver app/core/grc_enforce.py y app/core/grc_catalog.py.
from app.core.grc_enforce import enforce_grc_matrix

# Zona horaria de la petición (auditoría 2026-08, P2-14). Publica
# `usuario → organización → UTC` en un ContextVar para que `timeutil.today()`
# devuelva el día de QUIEN pregunta y no el del servidor. Va primero a propósito:
# ABAC y GRC pueden evaluar condiciones con fecha, así que necesitan la zona ya
# resuelta. Ver app/core/timezone_context.py — tiene que ser `async def` o el
# ContextVar se pierde en el threadpool, en silencio.
from app.core.timezone_context import bind_request_timezone

# 30-11-2026 (inventario GRC/BPM): auditoría común de las escrituras. Si una petición confirma
# cambios y ningún servicio los audita, queda una entrada `API_WRITE` en la cadena de la empresa
# (app/core/auditoria_de_escrituras.py).
from app.core.auditoria_de_escrituras import auditar_escrituras  # noqa: E402

_ROUTER_GUARDS = [
    Depends(bind_request_timezone),
    Depends(apply_abac_for_route),
    Depends(enforce_grc_matrix),
    Depends(auditar_escrituras),
]

# PENDIENTE 55 (rendimiento): cada router de endpoint se incluye una sola vez (app/api/v1/routers/_agregado.py).
api_router.incluir_en(app, prefix=settings.API_V1_STR, dependencies=_ROUTER_GUARDS)

# ── Prometheus metrics (opt-in via METRICS_ENABLED) ────────────────────────
# Registers RED HTTP metrics + exposes /metrics. Must run after routers are
# included so the instrumentator can introspect templated paths.
from app.core.metrics import setup_metrics
setup_metrics(app)


from app.db.session import sesion_de_sistema as _sesion_de_sistema  # noqa: E402


@app.get("/status", response_class=HTMLResponse)
def public_status_page(org: Optional[str] = Query(None, max_length=100),
                       db: Session = Depends(_sesion_de_sistema("status page pública por slug"))):

    """Página de estado pública de una empresa (?org=<slug>), en su idioma."""
    from app.services.service_desk import pagina_de_estado_publica as pagina
    from app.services.service_desk.status_page_service import organizacion_de_la_pagina
    return HTMLResponse(pagina.pagina(pagina.idioma_de(db, organizacion_de_la_pagina(db, org))))


@app.get("/status/page.js")
def public_status_page_js():
    """El código de la página: aparte, porque la CSP no admite código en línea."""
    from app.services.service_desk.pagina_de_estado_publica import guion_de_pagina
    return Response(content=guion_de_pagina(settings.API_V1_STR), media_type="application/javascript; charset=utf-8")


@app.get("/status/embed.js")
def status_embed_js():
    """Widget de estado para la web de un cliente (se carga desde otro origen)."""
    from app.services.service_desk.pagina_de_estado_publica import guion_del_widget
    return Response(content=guion_del_widget(settings.API_V1_STR), media_type="application/javascript; charset=utf-8")


@app.get("/widget/ticket.js")
def ticket_widget_js():
    """Widget de solicitudes para la web de un cliente (va con el token de un formulario público)."""
    from app.services.widget_de_formulario import guion
    return Response(content=guion(settings.API_V1_STR), media_type="application/javascript; charset=utf-8")



# ── Middleware de logging de peticiones ───────────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 18): `request_logger` estaba en complejidad 11 y se
# ejecuta en CADA peticion. Las tres decisiones que tomaba —nivel de log, pista
# de usuario y saneado de la URL— salieron a funciones propias, y los dos
# conjuntos literales pasaron a constantes de modulo: antes se reconstruian en
# cada peticion.

# 401 que son normales y esperados en el uso corriente de la aplicacion, no un
# problema: el sondeo de sesion al arrancar, y las consultas que salen en
# paralelo mientras el interceptor renueva la cookie de acceso caducada. Se
# loguean como INFO para que un log a nivel WARNING no se llene de ruido.
_PETICIONES_CON_401_ESPERADO = frozenset({
    "/api/v1/auth/me",
    "/api/v1/users/me/preferences",
    "/api/v1/alerts",
    "/api/v1/approvals/requests/pending-my-action",
    "/api/v1/approvals/requests/pending-my-action/count",
    "/api/v1/activity/mentions/my",
    "/api/v1/imputations/timer/current",
    "/api/v1/settings/log-level",
    "/api/v1/sd/auto-resolution/stats",
    "/api/v1/sd/auto-resolution/config",
})

# Rutas que no se loguean: ruido de sondas y de assets.
_RUTAS_SIN_LOG = frozenset({"/health", "/ready", "/metrics", "/favicon.ico"})

# Parametros de query que nunca deben acabar en un fichero de log.
_PARAMETROS_SECRETOS = ("token", "access_token", "refresh_token", "code", "state", "id_token")


def _nivel_y_icono(status: int, path: str) -> tuple[int, str]:
    """Nivel de log e icono para un codigo de respuesta."""
    if status < 300:
        return logging.INFO, "✅"
    if status < 400:
        return logging.INFO, "↩️ "
    if status == 401 and path in _PETICIONES_CON_401_ESPERADO:
        return logging.INFO, "🔑"
    if status < 500:
        return logging.WARNING, "⚠️ "
    return logging.ERROR, "❌"


def _pista_de_usuario(request: Request) -> str:
    """Los 8 primeros caracteres del sujeto del token, si viene y es valido.

    Devuelve cadena vacia ante cualquier problema: un token ilegible no puede
    tumbar el logging de la peticion.
    """
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return ""
    try:
        from app.core.security import decode_token_de_peticion
        payload = decode_token_de_peticion(request, auth[7:])
    except Exception as e:
        logger.debug("JWT decode failed in request logging: %s", e)
        return ""
    if not payload:
        return ""
    return f" | user:{payload.get('sub','?')[:8]}"


def _url_sin_secretos(request: Request) -> str:
    """La URL de la peticion con los parametros sensibles tapados."""
    import re as _re
    safe_url = str(request.url)
    for _k in _PARAMETROS_SECRETOS:
        safe_url = _re.sub(rf"(?<=[?&]){_k}=[^&]*", f"{_k}=[REDACTED]", safe_url)
    return safe_url


def _registrar_peticion(request: Request, status: int, duration: int, consultas: int) -> None:
    """Línea de registro, consultas por ruta y aviso de bucle de una petición ya respondida."""
    path   = request.url.path
    method = request.method

    if path in _RUTAS_SIN_LOG or path.startswith("/static"):
        return

    level, icon = _nivel_y_icono(status, path)
    user_hint = _pista_de_usuario(request)
    texto_consultas = f" · {consultas} consultas" if consultas else ""
    logger.log(level, f"{icon} {method:6} {path:<45} {status} [{duration}ms]{texto_consultas}{user_hint}")
    # 02-12-2026: consultas por petición (métrica por ruta, sin ids; aviso si parece un bucle).
    ruta = getattr(request.scope.get("route"), "path", None) or "sin_ruta"
    try:
        from app.core.metrics import http_db_queries
        http_db_queries.labels(method=method, route=ruta).observe(consultas)
    except Exception:  # noqa: BLE001 — la métrica nunca tumba una petición
        logger.debug("http_db_queries: no observada", exc_info=True)
    umbral = int(getattr(settings, "DB_QUERIES_WARN_PER_REQUEST", 100) or 0)
    if umbral and consultas > umbral:
        logger.warning("⚠️  %s %s: %d consultas en una petición (umbral %d; ¿consultas en bucle?)",
                       method, ruta, consultas, umbral)

    if status >= 400:
        logger.log(level, f"   └─ {method} {_url_sin_secretos(request)}")


class RegistroDePeticiones:
    """PENDIENTE 120: ASGI puro (antes el decorador `app.middleware` de HTTP). La duración llega hasta el último byte enviado
    (antes, hasta la cabecera: en descargas y respuestas en flujo, ahora cuenta el envío entero)."""

    def __init__(self, app_asgi):
        self.app = app_asgi

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        from app.core import consultas_por_peticion as _cpp
        estado = {"status": 500}

        async def enviar(mensaje):
            if mensaje["type"] == "http.response.start":
                estado["status"] = mensaje["status"]
            await send(mensaje)

        start = time.time()
        token = _cpp.empezar()
        try:
            await self.app(scope, receive, enviar)
        finally:
            consultas = _cpp.terminar(token)
        _registrar_peticion(Request(scope), estado["status"], round((time.time() - start) * 1000), consultas)


app.add_middleware(RegistroDePeticiones)


# Segunda auditoría 2026-11 (#23): el esquema que vio el cliente (https) cuando
# la petición llega por un proxy de confianza. Se registra el último para ser el
# más externo: todo lo que hay debajo ve ya `request.url` con el esquema bueno.
from app.core.network import EsquemaDelProxyMiddleware  # noqa: E402
app.add_middleware(EsquemaDelProxyMiddleware)

# Auditoría 22-11-2026 (01 M4): tope global del cuerpo (MAX_REQUEST_BODY_MB),
# el más externo para que corte antes de que nada lea ni parsee el cuerpo.
from app.core.limite_de_cuerpo import LimiteDeCuerpoMiddleware  # noqa: E402
app.add_middleware(LimiteDeCuerpoMiddleware)

# PENDIENTE 101 (22-12-2026): control de admisión (app/core/admision.py). Fuera del límite de cuerpo y de todo lo que
# toca la base: lo que no cabe recibe 503 + Retry-After sin entrar. Dentro del idioma y la compresión.
app.add_middleware(_admision.ControlDeAdmision)

# 30-11-2026 (textos de salida): el idioma de la interfaz que pide (`X-Idioma` →
# `Accept-Language`) en un ContextVar; `textos_de_salida.texto(clave)` sin idioma
# explícito responde en él (docs/GUIA_DE_DISENO.md, «Textos que devuelve el servidor»).
from app.core.idioma_de_la_peticion import IdiomaDeLaPeticionMiddleware  # noqa: E402
app.add_middleware(IdiomaDeLaPeticionMiddleware)

# PENDIENTE 78 (13-12-2026): gzip de las respuestas de texto grandes (solo sin nginx delante; en Docker comprime
# nginx) y `Cache-Control: no-store` por defecto en /api/ (app/core/compresion.py, docs/RENDIMIENTO.md §2). El más
# externo: comprime el cuerpo final, también el de los errores de los middlewares de dentro.
from app.core.compresion import CompresionYCacheMiddleware  # noqa: E402
app.add_middleware(CompresionYCacheMiddleware)


@app.get("/health", tags=["Health"])
def health():
    from app.db.session import engine
    from sqlalchemy import text
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        # Auditoria 2026-11: /health es publico; el error (host, usuario de la
        # BD, ruta del fichero) va al log, no a la respuesta.
        logger.exception("health: la BD no responde")
        db_status = "error"
    # Auditoría 22-11-2026 (01 B1): /health es público (nginx lo publica). En
    # staging y producción no dice versión ni producto (ayudan a identificar el
    # sistema y buscarle fallos conocidos); en desarrollo sí, para depurar.
    if _health_detallado():
        return {"status": "ok", "version": settings.VERSION, "project": settings.PROJECT_NAME, "db": db_status}
    return {"status": "ok", "db": db_status}


def _health_detallado() -> bool:
    """¿Las sondas públicas dan detalle (versión, entorno, planificador)? Solo fuera de staging/producción."""
    return settings.ENVIRONMENT not in {"production", "staging"}


@app.get("/ready", tags=["Health"])
def readiness():
    """Readiness probe with orchestration dependencies visibility."""
    from app.db.session import engine
    from sqlalchemy import text

    checks: dict[str, dict] = {}
    http_status = 200

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["db"] = {"status": "ok"}
    except Exception:
        logger.exception("ready: la BD no responde")
        checks["db"] = {"status": "error", "detail": "unreachable"}
        http_status = 503

    redis_url = settings.REDIS_URL
    if redis_url:
        try:
            import redis  # type: ignore

            client = redis.from_url(redis_url, socket_connect_timeout=1, socket_timeout=1)
            client.ping()
            client.close()
            checks["redis"] = {"status": "ok"}
            checks["celery_broker"] = {"status": "ok"}
        except Exception:
            logger.exception("ready: Redis no responde")
            checks["redis"] = {"status": "error", "detail": "unreachable"}
            checks["celery_broker"] = {"status": "error", "detail": "unreachable"}
            http_status = 503
    else:
        checks["redis"] = {"status": "disabled", "detail": "REDIS_URL not configured"}
        checks["celery_broker"] = {"status": "disabled", "detail": "REDIS_URL not configured"}

    mode = _scheduler_mode()
    scheduler_status = "ok"
    scheduler_detail = None
    if mode == "dual":
        scheduler_status = "error"
        scheduler_detail = "APScheduler and Celery Beat are active simultaneously"
        if settings.ENVIRONMENT in {"production", "staging"}:
            http_status = 503
    checks["scheduler"] = {
        "status": scheduler_status,
        "mode": mode,
        "detail": scheduler_detail,
    }

    payload = {"status": "ok" if http_status == 200 else "error", "checks": checks}
    if _health_detallado():
        payload["environment"] = settings.ENVIRONMENT
    else:
        # 01 B1: en público, solo el estado de cada comprobación (sin el modo del
        # planificador ni los motivos, que describen la arquitectura).
        payload["checks"] = {k: {"status": v.get("status")} for k, v in checks.items()}
    return JSONResponse(status_code=http_status, content=payload)


# Escuchadores de sesión completos antes de la primera petición o tarea (app/db/flujos_en_bpm.py).
from app.db import flujos_en_bpm as _flujos_en_bpm  # noqa: E402
# PENDIENTE 139: el oyente de los contadores en vivo se registra al cargarse (se importa por su efecto).
from app.services import contadores_en_vivo as _contadores_en_vivo  # noqa: E402,F401

_flujos_en_bpm.precargar(__name__)
