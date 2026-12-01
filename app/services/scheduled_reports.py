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
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.models.billing_reports import ScheduledReport
from app.services.textos_de_salida import texto

logger = logging.getLogger("contecflow.scheduled_reports")

#: Programas del generador único de informes (`bi_report_delivery_service`, migración 221).
TIPO_INFORME = "informe"

#: Hora local de envio si el informe no fija `send_hour` (antes un 8 escrito en
#: `_get_next_run` e interpretado en UTC; ronda 2 auditoria 2026-11-22).
HORA_DE_ENVIO_POR_DEFECTO = 8


class EnvioParcial(RuntimeError):
    """El correo salio para unos destinatarios y no para otros. No se reintenta
    entero: se reenviaria a quien ya lo recibio (ronda 2 auditoria 2026-11-22)."""


# ── Scheduling helpers ────────────────────────────────────────────────────────

def _get_next_run(frequency: str, from_dt: Optional[datetime] = None, *, send_hour: Optional[int] = None,
                  day_of_week: Optional[int] = None, day_of_month: Optional[int] = None,
                  zona=None) -> datetime:
    """La próxima vez que toca, a la hora y el día configurados.

    Revisión 2026-11: ignoraba `send_hour`, `day_of_week` y `day_of_month` y
    sumaba un día o una semana a la última ejecución. Ronda 2 auditoría
    2026-11-22: la hora es la LOCAL de la empresa (`zona`); antes era UTC y un
    informe «a las 8» llegaba a las 9 o a las 10 en Madrid. Devuelve UTC.
    """
    if zona is not None:
        base_utc = from_dt or datetime.now(timezone.utc)
        if base_utc.tzinfo is None:
            base_utc = base_utc.replace(tzinfo=timezone.utc)
        local = _get_next_run(frequency, base_utc.astimezone(zona).replace(tzinfo=None),
                              send_hour=send_hour, day_of_week=day_of_week, day_of_month=day_of_month)
        return local.replace(tzinfo=zona).astimezone(timezone.utc)
    import calendar
    base = from_dt or datetime.now(timezone.utc)
    hora = HORA_DE_ENVIO_POR_DEFECTO if send_hour is None else int(send_hour)
    cand = base.replace(hour=hora, minute=0, second=0, microsecond=0)
    if frequency == "daily":
        return cand if cand > base else cand + timedelta(days=1)
    if frequency == "monthly":
        dia = int(day_of_month or 1)
        anio, mes = base.year, base.month
        for _ in range(2):
            ultimo = calendar.monthrange(anio, mes)[1]
            c = cand.replace(year=anio, month=mes, day=min(dia, ultimo))
            if c > base:
                return c
            anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
        return c
    # semanal (y por defecto): el día de la semana configurado, lunes si no hay
    dow = 0 if day_of_week is None else int(day_of_week)
    c = cand + timedelta(days=(dow - cand.weekday()) % 7)
    return c if c > base else c + timedelta(weeks=1)


def proxima_ejecucion(report, desde: Optional[datetime] = None, zona=None) -> datetime:
    """Próxima ejecución en UTC, a la hora local de la empresa del informe.

    Sin `zona`, la de la empresa si el informe ya está en una sesión (los
    altos y ediciones de `billing_reports_service` y `cmdb_software` llaman sin
    zona); si no, UTC."""
    if zona is None:
        from sqlalchemy.orm import object_session
        from sqlalchemy.orm.exc import UnmappedInstanceError
        try:
            sesion = object_session(report)
        except UnmappedInstanceError:  # objeto no mapeado (p. ej. un informe en memoria): UTC
            sesion = None
        if sesion is not None:
            zona = _zona_del_informe(report, sesion)
    return _get_next_run(report.frequency, desde, send_hour=getattr(report, "send_hour", None),
                         day_of_week=getattr(report, "day_of_week", None),
                         day_of_month=getattr(report, "day_of_month", None), zona=zona)


def _zona_del_informe(report, db):
    """Zona horaria de la empresa del informe (UTC si no se sabe)."""
    try:
        from app.services.formato_regional import zona_horaria
        return zona_horaria(db, _organizacion_del_informe(report, db))
    except Exception:
        logger.debug("_zona_del_informe: sin zona, UTC", exc_info=True)
        return None


# ── Email sender ──────────────────────────────────────────────────────────────

def _send_email(recipients: list[str], subject: str, html_body: str, pdf_bytes: bytes, filename: str) -> None:
    """Envia el informe por el camino comun (`entrega_saliente`). Lanza si no sale.

    Revisión 2026-11: sin SMTP el envío quedaba como correcto sin enviar nada.
    Auditoria 2026-11 (#35): un mensaje por destinatario, como el informe BI
    (antes uno solo con todos en `To`: cada destinatario veia a los demas).
    """
    from app.services.entrega_saliente import enviar_informe_por_correo

    fallidos = enviar_informe_por_correo(
        recipients, subject, html_body,
        adjunto=(filename, pdf_bytes, "application/pdf") if pdf_bytes else None,
    )
    if fallidos and len(fallidos) < len(recipients):
        raise EnvioParcial(f"El informe no se pudo enviar a {len(fallidos)} de {len(recipients)} destinatarios")
    if fallidos:
        raise RuntimeError(f"El informe no se pudo enviar a {len(fallidos)} de {len(recipients)} destinatarios")
    logger.info("Email sent: %s → %d destinatarios", subject, len(recipients))


# ── Slack sender ──────────────────────────────────────────────────────────────

def _send_slack(webhook_url: str, report_name: str, report_type: str, kpis: dict,
                simbolo: Optional[str] = None, idioma: Optional[str] = None,
                cuando: Optional[str] = None) -> None:
    """Resumen del informe a un Incoming Webhook de Slack (API única `integrations`, D-13). No lanza.

    `cuando`: la hora ya formateada en la zona de la empresa (con su etiqueta).
    """
    from app.services.integrations import send_slack_message
    from app.services.formato_regional import formatear_importe, sello_de_hora, simbolo_de_moneda
    from app.services.textos_de_salida import texto
    simbolo = simbolo or simbolo_de_moneda()
    cuando = cuando or sello_de_hora(codigo_idioma=idioma)

    type_emoji = {
        "executive_summary": ":bar_chart:",
        "utilization": ":busts_in_silhouette:",
        "pipeline": ":mega:",
        "portfolio": ":briefcase:",
        "custom": ":page_facing_up:",
    }
    emoji = type_emoji.get(report_type, ":page_facing_up:")

    lines = [f"{emoji} *{report_name}*"]
    if kpis:
        if kpis.get("active_projects") is not None:
            lines.append(f"• {texto('informe.kpi.active_projects', idioma)}: *{kpis['active_projects']}*")
        if kpis.get("avg_margin_pct") is not None:
            lines.append(f"• {texto('programado.slack.margen', idioma)}: *{kpis['avg_margin_pct']}%*")
        if kpis.get("pipeline_weighted") is not None:
            lines.append(f"• {texto('informe.kpi.pipeline_weighted', idioma)}: "
                         f"*{formatear_importe(kpis['pipeline_weighted'], simbolo)}*")
        if kpis.get("hours_mtd") is not None:
            lines.append(f"• {texto('informe.kpi.hours_mtd', idioma)}: *{kpis['hours_mtd']}h*")
        if kpis.get("billability_pct") is not None:
            lines.append(f"• {texto('informe.kpi.billability_pct', idioma)}: *{kpis['billability_pct']}%*")
    lines.append(f"_{texto('programado.slack.generado', idioma, cuando=cuando)}_")

    r = send_slack_message(webhook_url, "\n".join(lines), username=None, icon_emoji=None)
    if r["ok"]:
        logger.info("Slack notification sent for '%s': %s", report_name, r.get("status"))
    else:
        logger.warning("Slack send failed for '%s': %s", report_name, r.get("error"))


# ── HTML email body ───────────────────────────────────────────────────────────

def _build_html_body(report_name: str, report_type: str, frequency: str, next_run: datetime,
                     idioma: Optional[str] = None, marca: Optional[str] = None,
                     cuando: Optional[str] = None, zona=None) -> str:
    """Cuerpo del correo en `idioma`, firmado por `marca`, con la hora `cuando` (zona de la empresa)."""
    from html import escape
    from app.core.constantes import NOMBRE_DEL_PRODUCTO
    from app.services.formato_regional import formatear_fecha, sello_de_hora
    from app.services.textos_de_salida import TEXTOS, texto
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

    from app.services.service_desk.ticket_events import como_organizacion
    with como_organizacion(db, org_id):
        pdf = _pdf_del_informe(report, db, org_id, report_type) if getattr(report, "include_pdf", True) else b""

    # 18-11-2026: idioma, nombre y hora de la empresa (antes castellano,
    # «ContecFlow» y la hora del servidor con «UTC»).
    from app.services.formato_regional import (
        ahora_local, formatear_fecha, idioma_de_salida, sello_de_hora, zona_horaria,
    )
    from app.services.textos_de_salida import nombre_de_marca, texto
    idioma = idioma_de_salida(db, org_id=org_id)
    marca = nombre_de_marca(db, org_id)
    zona = zona_horaria(db, org_id)
    ahora = ahora_local(zona=zona)
    cuando = sello_de_hora(db, org_id, idioma)

    if destinatarios and (pdf or not getattr(report, "include_pdf", True)):
        nombre = report.name.replace(" ", "_")[:40]
        marca_fichero = "".join(ch for ch in marca if ch.isalnum() or ch in "-_") or "report"
        try:
            _send_email(
                destinatarios,
                texto("programado.asunto", idioma, marca=marca, nombre=report.name,
                      fecha=formatear_fecha(ahora.date(), idioma)),
                _build_html_body(
                    report.name, report_type, report.frequency,
                    proxima_ejecucion(report, zona=zona), idioma=idioma, marca=marca, cuando=cuando, zona=zona,
                ),
                pdf,
                f"{marca_fichero}_{nombre}_{ahora.strftime('%Y%m%d')}.pdf",
            )
        except Exception as exc:
            # El correo sí propaga: es la entrega principal, y un informe que
            # no llega tiene que marcar el envío como fallido.
            logger.error("Email delivery failed for '%s': %s", report.name, exc)
            raise

    slack = getattr(report, "slack_webhook", None)
    if slack:
        from app.services.formato_regional import simbolo_de_moneda
        _send_slack(slack, report.name, report_type, kpis, simbolo_de_moneda(db, org_id),
                    idioma=idioma, cuando=cuando)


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
    `app_settings`): misma tabla y mismo despacho; cada uno decide si toca por su cron o frecuencia."""
    from app.services import bi_report_delivery_service as entregas
    enviados = fallidos = 0
    filas = db.query(ScheduledReport).filter(ScheduledReport.is_active.is_(True),
                                             ScheduledReport.report_type == TIPO_INFORME).all()
    for fila in filas:
        if not entregas.programa_vencido(fila, now):
            continue
        try:
            resultado = entregas.ejecutar_programa(db, fila)
            if resultado.get("ok"):
                enviados += 1
            else:
                fallidos += 1
        except Exception:  # noqa: BLE001  un programa no para a los demás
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
        return {"ok": False, "error": str(exc)}
