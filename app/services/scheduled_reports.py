"""scheduled_reports.py — Lógica de ejecución de informes programados BI.

Tipos de informe:
  executive_summary  KPIs OLAP + narrativa IA opcional
  utilization        Utilización por usuario (OLAP)
  pipeline           Funnel de pipeline (OLAP)
  portfolio          Salud del portfolio (OLAP)
  custom             Métrica analytics clásica (compatibilidad previa)

Canales de distribución:
  Email (SMTP)       — siempre intentado si recipients no vacío
  Slack              — si slack_webhook está configurado en el informe

Invocado por Celery beat cada hora: app.worker.run_scheduled_reports

F5 del motor analítico (29-11-2026): un solo motor de envíos programados
(`ejecutar_programados_vencidos`, beat `run-scheduled-reports`) despacha estos informes y las
entregas de BI; el beat `bi-scheduled-delivery` y la «entrega condicional» se retiraron.

Auditoria 2026-11 (#35) y cierre de F5 (24-11-2026, migración 221): una sola tabla para todos
los programas. Los de siempre llevan un tipo (KPI, utilización, pipeline, portfolio o una métrica
de Informes) y se maquetan en PDF por `report_pdf_service`; los de `report_type = "informe"` son
programas del generador único (`analitica/informes.py`) que `bi_report_delivery_service` exporta
como datos (xlsx/csv/json/pdf tabular), con «enviar solo si cambia» y diff entre envíos (antes, JSON
en `app_settings`). Comparten la entrega (`entrega_saliente`: Slack/Teams con URL validada y correo
por `notification_service`, un mensaje por destinatario).

18-11-2026 (auditoria de textos fijos): correo, asunto y resumen de Slack en el
idioma de la empresa (`textos_de_salida`), con su nombre (`OrgBranding`, o el
del producto) en vez de «ContecFlow» fijo, y la hora en su zona horaria con su
etiqueta: antes se escribia `datetime.now()` (hora del servidor) con «UTC».
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from app.models.billing_reports import ScheduledReport
# PENDIENTE 31 (07-12-2026, D-12): cuándo toca y por dónde sale, en un solo sitio para los dos tipos de programa.
from app.services import envios_programados as envios
from app.services.envios_programados import EnvioParcial, HORA_DE_ENVIO_POR_DEFECTO  # noqa: F401 (nombres de siempre)
from app.services.textos_de_salida import texto
from app.core.resumen_de_error import resumen_de_error
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.services.formato_regional import formatear_fecha, sello_de_hora
from app.services.service_desk.ticket_events import como_organizacion
from app.services.textos_de_salida import TEXTOS, nombre_de_marca
from collections import Counter
from html import escape
from sqlalchemy.orm import object_session
from sqlalchemy.orm.exc import UnmappedInstanceError

logger = logging.getLogger("contecflow.scheduled_reports")

#: Programas del generador único de informes (`bi_report_delivery_service`, migración 221).
TIPO_INFORME = "informe"

#: PENDIENTE 31 (D-12): el cálculo por frecuencia vive en `envios_programados` (un solo «¿toca?»).
_get_next_run = envios.siguiente_por_frecuencia


def proxima_ejecucion(report, desde: Optional[datetime] = None, zona=None) -> datetime:
    """Próxima ejecución en UTC, a la hora local de la empresa del informe.

    Sin `zona`, la de la empresa si el informe ya está en una sesión (los
    altos y ediciones de `billing_reports_service` y `cmdb_software` llaman sin
    zona); si no, UTC."""
    if zona is None:
        try:
            sesion = object_session(report)
        except UnmappedInstanceError:  # objeto no mapeado (p. ej. un informe en memoria): UTC
            sesion = None
        if sesion is not None:
            zona = _zona_del_informe(report, sesion)
    return envios.proxima_ejecucion(report, desde, zona=zona)


def _zona_del_informe(report, db):
    """Zona horaria de la empresa del informe (UTC si no se sabe)."""
    try:
        from app.services.formato_regional import zona_horaria
        return zona_horaria(db, _organizacion_del_informe(report, db))
    except Exception:
        logger.debug("_zona_del_informe: sin zona, UTC", exc_info=True)
        return None


# ── Resumen para Slack ────────────────────────────────────────────────────────

def _resumen_para_slack(kpis: dict, simbolo: Optional[str], idioma: Optional[str], cuando: Optional[str]) -> str:
    """Los KPIs del informe, en el idioma de la empresa, para `envios.por_slack` (D-12: un solo envío a Slack)."""
    # import tardío: los tests sustituyen `simbolo_de_moneda`
    from app.services.formato_regional import formatear_importe, sello_de_hora, simbolo_de_moneda
    simbolo = simbolo or simbolo_de_moneda()
    cuando = cuando or sello_de_hora(codigo_idioma=idioma)
    lineas = []
    for clave, etiqueta, valor in (
            ("active_projects", "informe.kpi.active_projects", lambda v: f"{v}"),
            ("avg_margin_pct", "programado.slack.margen", lambda v: f"{v}%"),
            ("pipeline_weighted", "informe.kpi.pipeline_weighted", lambda v: formatear_importe(v, simbolo)),
            ("hours_mtd", "informe.kpi.hours_mtd", lambda v: f"{v}h"),
            ("billability_pct", "informe.kpi.billability_pct", lambda v: f"{v}%")):
        if (kpis or {}).get(clave) is not None:
            lineas.append(f"• {texto(etiqueta, idioma)}: *{valor(kpis[clave])}*")
    lineas.append(f"_{texto('programado.slack.generado', idioma, cuando=cuando)}_")
    return "\n".join(lineas)


# ── HTML email body ───────────────────────────────────────────────────────────

def _build_html_body(report_name: str, report_type: str, frequency: str, next_run: datetime,
                     idioma: Optional[str] = None, marca: Optional[str] = None,
                     cuando: Optional[str] = None, zona=None) -> str:
    """Cuerpo del correo en `idioma`, firmado por `marca`, con la hora `cuando` (zona de la empresa)."""
    marca = marca or NOMBRE_DEL_PRODUCTO
    # Ronda 2 auditoría 2026-11-22: el nombre del informe y la marca los escribe
    # un usuario; sin escapar, metían HTML en el correo de todos los destinatarios.
    report_name = escape(str(report_name or ""))
    marca = escape(str(marca))
    cuando = cuando or sello_de_hora(codigo_idioma=idioma)
    clave_tipo = f"informe.tipo.{report_type}"
    type_label = texto(clave_tipo, idioma) if clave_tipo in TEXTOS else report_type
    clave_frecuencia = f"programado.frecuencia.{frequency}"
    frecuencia = texto(clave_frecuencia, idioma) if clave_frecuencia in TEXTOS else frequency

    return f"""
<div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;">
  <div style="background:#0f172a;padding:24px;border-radius:8px 8px 0 0;">
    <h1 style="color:#4f8ef7;margin:0;font-size:18px;">{texto("programado.cabecera", idioma, marca=marca)}</h1>
  </div>
  <div style="background:#f8fafc;padding:24px;border:1px solid #e2e8f0;border-top:none;border-radius:0 0 8px 8px;">
    <h2 style="color:#1e293b;margin:0 0 12px;">{report_name}</h2>
    <p style="color:#64748b;margin:0 0 8px;">{texto("programado.tipo", idioma)}: <strong>{type_label}</strong></p>
    <p style="color:#64748b;">
      {texto("programado.generado", idioma, cuando=cuando)}
    </p>
    <p style="color:#64748b;font-size:13px;">
      {texto("programado.frecuencia", idioma)}: <strong>{frecuencia}</strong> ·
      {texto("programado.proximo", idioma)}: <strong>{formatear_fecha(next_run, idioma, zona=zona)}</strong>
    </p>
    <hr style="border:none;border-top:1px solid #e2e8f0;margin:16px 0;">
    <p style="color:#94a3b8;font-size:11px;">
      {texto("programado.pie", idioma, marca=marca)}
    </p>
  </div>
</div>
"""


# ── Core executor ─────────────────────────────────────────────────────────────

def _destinatarios_de(report) -> list[str]:
    """Los correos del informe, sin duplicados y conservando el orden.

    Las dos listas se leen por separado y cada una tolera su propio JSON roto:
    si `recipients_extra` está corrupto, el informe todavía se puede enviar a
    los destinatarios principales.
    """
    correos: list[str] = []
    for campo in ("recipients", "recipients_extra"):
        try:
            crudo = json.loads(getattr(report, campo, None) or "[]")
        except Exception:
            logger.warning(
                "No se pudieron parsear los destinatarios (%s) del informe '%s'",
                campo, report.name,
            )
            continue
        correos += crudo
    return list(dict.fromkeys(correos))


def _organizacion_del_informe(report, db) -> Optional[str]:
    """La organización del informe, que es la que acota sus datos.

    Revisión multitenant 2026-11b: antes era la empresa de FICHA de quien lo
    creó. Con pertenencias en varias empresas eso mandaba los KPIs de otra, y
    si el creador ya no existía salía None y los KPIs OLAP de TODAS las
    empresas (sin filtro) iban a los destinatarios.
    """
    propia = getattr(report, "organization_id", None) or (getattr(db, "info", None) or {}).get("organization_id")
    if propia:
        return propia
    try:
        from app.models.user import User

        creador = db.query(User).filter(User.id == report.created_by).first()
        return getattr(creador, "organization_id", None) if creador else None
    except Exception:
        logger.exception(
            "Error resolviendo organización del creador del informe '%s'", report.name,
        )
        return None


def _pdf_del_informe(report, db, org_id, report_type: str) -> bytes:
    """El PDF del informe. Si no se puede generar, el envío falla con el motivo.

    Revisión 2026-11: antes caía a un generador antiguo con `data=[]` y se
    enviaba un PDF en blanco como si todo hubiera ido bien.
    """
    # import tardío: ciclo con app.services.report_pdf_service
    from app.services.report_pdf_service import build_report_pdf
    return build_report_pdf(report, db, org_id=org_id)


def _execute_report(report: ScheduledReport, db) -> None:
    """Genera el PDF del informe y lo reparte por correo y por Slack."""
    report_type = getattr(report, "report_type", None) or "custom"
    destinatarios = _destinatarios_de(report)
    org_id = _organizacion_del_informe(report, db)
    if not org_id:
        # Sin empresa, los KPIs y el PDF saldrían de todas (fail-closed).
        raise RuntimeError(f"El informe '{report.name}' no tiene organización: no se envía")

    # Los KPIs se piden siempre, aunque no haya correo: el resumen de Slack los
    # usa y no depende del PDF.
    kpis: dict = {}
    try:
        from app.services.olap.query_engine import get_kpi_summary

        kpis = get_kpi_summary(org_id)
    except Exception:
        logger.warning("Fallo obteniendo KPIs OLAP para el informe '%s'", report.name)

    with como_organizacion(db, org_id):
        pdf = _pdf_del_informe(report, db, org_id, report_type) if getattr(report, "include_pdf", True) else b""

    # 18-11-2026: idioma, nombre y hora de la empresa (antes castellano,
    # «ContecFlow» y la hora del servidor con «UTC»).
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import (
        ahora_local, formatear_fecha, idioma_de_salida, sello_de_hora, zona_horaria,
    )
    idioma = idioma_de_salida(db, org_id=org_id)
    marca = nombre_de_marca(db, org_id)
    zona = zona_horaria(db, org_id)
    ahora = ahora_local(zona=zona)
    cuando = sello_de_hora(db, org_id, idioma)

    if destinatarios and (pdf or not getattr(report, "include_pdf", True)):
        nombre = report.name.replace(" ", "_")[:40]
        marca_fichero = "".join(ch for ch in marca if ch.isalnum() or ch in "-_") or "report"
        try:
            from app.services.notification_service import ServidorSmtp
            envios.por_correo(
                destinatarios,
                texto("programado.asunto", idioma, marca=marca, nombre=report.name,
                      fecha=formatear_fecha(ahora.date(), idioma)),
                _build_html_body(
                    report.name, report_type, report.frequency,
                    proxima_ejecucion(report, zona=zona), idioma=idioma, marca=marca, cuando=cuando, zona=zona,
                ),
                adjunto=(f"{marca_fichero}_{nombre}_{ahora.strftime('%Y%m%d')}.pdf", pdf, "application/pdf")
                if pdf else None,
                servidor=ServidorSmtp.de_organizacion(db, org_id),
            )
        except Exception as exc:
            # El correo sí propaga: es la entrega principal, y un informe que
            # no llega tiene que marcar el envío como fallido.
            logger.error("Email delivery failed for '%s': %s", report.name, exc)
            raise

    slack = getattr(report, "slack_webhook", None)
    if slack:
        # import tardío: los tests sustituyen `simbolo_de_moneda`
        from app.services.formato_regional import simbolo_de_moneda
        envios.por_slack(slack, report.name, _resumen_para_slack(kpis, simbolo_de_moneda(db, org_id), idioma, cuando),
                         idioma=idioma)


# ── Public API ────────────────────────────────────────────────────────────────

def ejecutar_informes_vencidos(db, now: datetime | None = None) -> dict:
    """Envia los informes programados vencidos que ve esta sesion.

    El worker la llama una vez por organizacion con su contexto publicado
    (segunda auditoria 2026-11, #33). El fallo de un informe queda en su
    `last_status`/`last_error` (con traza en el log) y no para a los demas.
    """
    now = now or datetime.now(timezone.utc)
    reports = db.query(ScheduledReport).filter(
        ScheduledReport.is_active.is_(True),
        (ScheduledReport.report_type.is_(None)) | (ScheduledReport.report_type != TIPO_INFORME),
        (ScheduledReport.next_run_at.is_(None)) | (ScheduledReport.next_run_at <= now),
    ).all()
    # D-12: la misma decisión que los programas del generador único (`envios.vencido`).
    reports = [r for r in reports if envios.vencido(r, now, zona=_zona_del_informe(r, db))]
    enviados = fallidos = 0
    e, f = _ejecutar_programas_de_informe(db, now)
    enviados, fallidos = enviados + e, fallidos + f
    for report in reports:
        try:
            _execute_report(report, db)
            report.last_run_at = now
            report.next_run_at = proxima_ejecucion(report, now, zona=_zona_del_informe(report, db))
            report.last_status = "success"
            report.last_error = None
            db.commit()
            enviados += 1
            logger.info("Report '%s' (%s) sent OK", report.name, getattr(report, "report_type", "custom"))
        except EnvioParcial as exc:
            # Unos lo recibieron: se pasa a la próxima ejecución (no se reenvía).
            fallidos += 1
            logger.error("Report '%s' partially failed: %s", report.name, exc)
            report.last_run_at = now
            report.next_run_at = proxima_ejecucion(report, now, zona=_zona_del_informe(report, db))
            report.last_status = "error"
            report.last_error = str(exc)[:500]
            db.commit()
        except Exception as exc:
            fallidos += 1
            logger.error("Report '%s' failed: %s", report.name, exc, exc_info=True)
            db.rollback()
            report.last_status = "error"
            report.last_error = str(exc)[:500]
            db.commit()
    return {"enviados": enviados, "fallidos": fallidos}


def _ejecutar_programas_de_informe(db, now: datetime) -> tuple[int, int]:
    """Los programas del generador único (`report_type = "informe"`, antes JSON de entregas de BI en
    `app_settings`): misma tabla, mismo despacho y la misma decisión de «toca» (`envios.vencido`, D-12)."""
    from app.services import bi_report_delivery_service as entregas
    enviados = fallidos = 0
    filas = db.query(ScheduledReport).filter(ScheduledReport.is_active.is_(True),
                                             ScheduledReport.report_type == TIPO_INFORME).all()
    for fila in filas:
        zona = _zona_del_informe(fila, db)
        if not envios.vencido(fila, now, zona=zona):
            continue
        try:
            fila.next_run_at = envios.proxima_ejecucion(fila, now, zona=zona)   # D-12: como los demás programas
            resultado = entregas.ejecutar_programa(db, fila)
            if resultado.get("ok"):
                enviados += 1
            else:
                fallidos += 1
        except Exception:  # un programa no para a los demás
            fallidos += 1
            logger.exception("Programa de informe %s: fallo al enviar", fila.id)
            db.rollback()
    return enviados, fallidos


def ejecutar_programados_vencidos(db, now: datetime | None = None) -> dict:
    """El ÚNICO motor de envíos programados (F5 del motor analítico, 29-11-2026; un solo
    almacenamiento desde el 24-11-2026, migración 221).

    Antes había tres motores (informes :00, entregas BI :45 y la «entrega condicional» sin
    ejecutor) y dos formas de guardar (esta tabla y JSON de entregas en `app_settings`). Ahora un
    beat (`run-scheduled-reports`) y una tabla: los informes con tipo (PDF maquetado) y los
    programas del generador único (`report_type = "informe"`).
    """
    return {"informes": ejecutar_informes_vencidos(db, now)}


# Segunda auditoría 2026-11 (#19): `run_due_reports` (sesión propia SIN
# contexto de tenant, sin llamadas) se borró; el worker llama a
# `ejecutar_informes_vencidos` por organización.


def destinatarios_del_informe(report_id: str, db) -> Optional[list]:
    """Los destinatarios del informe, o None si no existe (o no es de la empresa).

    Segunda auditoria 2026-11 (n.º 20): `/run` comprueba el informe y responde
    con sus destinatarios antes de mandar la ejecucion a la cola.
    """
    report = db.query(ScheduledReport).filter(ScheduledReport.id == report_id).first()
    if not report:
        return None
    try:
        return list(json.loads(report.recipients or "[]"))
    except Exception:
        logger.warning("destinatarios_del_informe: recipients ilegible en %s", report_id, exc_info=True)
        return []


def execute_report_now(report_id: str, db) -> dict:
    """Execute a single report immediately (called from the /run endpoint)."""
    report = db.query(ScheduledReport).filter(ScheduledReport.id == report_id).first()
    if not report:
        return {"ok": False, "error": texto("ok.informe_no_encontrado")}
    if getattr(report, "report_type", None) == TIPO_INFORME:
        # Programa del generador único: lo envía su despacho (exportación de datos y canales).
        from app.services import bi_report_delivery_service as entregas
        r = entregas.ejecutar_programa(db, report)
        return {"ok": bool(r.get("ok")), "recipients": json.loads(report.recipients or "[]"),
                "report_type": TIPO_INFORME, **({} if r.get("ok") else {"error": "; ".join(r.get("errors") or [])})}
    try:
        _execute_report(report, db)
        report.last_run_at = datetime.now(timezone.utc)
        report.last_status = "success"
        report.last_error = None
        db.commit()
        recipients = []
        try:
            recipients = json.loads(report.recipients or "[]")
        except Exception:
            logger.warning("No se pudieron parsear los destinatarios del informe '%s'", report.name)
        return {"ok": True, "recipients": recipients, "report_type": getattr(report, "report_type", "custom")}
    except Exception as exc:
        report.last_status = "error"
        report.last_error = str(exc)[:500]
        try:
            db.commit()
        except Exception:
            logger.exception("Fallo persistiendo estado de error del informe '%s'", report.name)
            db.rollback()
        return {"ok": False, **resumen_de_error(exc)}


def resumen_de_programas(db) -> dict:
    """Agregados de los programas de la empresa (paneles de gobierno e inteligencia del BI).

    PENDIENTE 31 (07-12-2026, D-12): antes `scheduled_reports_compat.summarize_scheduled_reports`, SQL a mano que
    leía «las columnas que existan» por si la base iba atrasada respecto a las migraciones (el setup las aplica
    siempre) y repetía a mano el filtro por empresa. Ahora consulta ORM con el filtro de empresa de toda la
    aplicación (`TenantSession`).
    """
    filas = db.query(ScheduledReport.is_active, ScheduledReport.last_status, ScheduledReport.slack_webhook,
                     ScheduledReport.frequency).all()
    return {
        "total": len(filas),
        "active": sum(1 for f in filas if f.is_active),
        "errored": sum(1 for f in filas if f.last_status == "error"),
        "with_slack": sum(1 for f in filas if f.slack_webhook),
        "by_frequency": dict(Counter(str(f.frequency or "unknown") for f in filas)),
    }
