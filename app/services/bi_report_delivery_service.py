"""BI Report Scheduled Delivery service.

Provides multi-channel scheduled delivery of BI reports:
  - Email (SMTP via existing email template system)
  - Slack (incoming webhook)
  - Microsoft Teams (incoming webhook — Adaptive Card)
  - PDF export (ReportLab, fallback to plain text)
  - Excel export (openpyxl)

24-11-2026 (cierre de F5, migración 221): los programas son filas de `scheduled_reports`
(`report_type = "informe"`, con canales, webhooks, formato, cron, «solo si cambia», última foto y
diff); el informe sale del generador único (`analitica/informes.py`) con la identidad de sistema.
Solo el registro de ejecuciones sigue en `app_settings` (`bi.delivery.log`, últimas 300).
F5 del motor analítico (29-11-2026): las despacha el único motor de envíos programados
(`scheduled_reports.ejecutar_programados_vencidos`, beat `run-scheduled-reports`, cada hora);
el beat propio `bi-scheduled-delivery` se retiró. «Enviar solo si cambia» es
`send_only_on_change` (sustituye a la retirada «entrega condicional»).


Auditoria 2026-11 (#35): convive con `scheduled_reports.py` porque programan
cosas distintas (ver alli). Lo que comparten es la entrega: Slack/Teams por
la API unica de mensajeria `integrations` (D-13, 30-11-2026), que sale por
`entrega_saliente.enviar_a_webhook` (antes `httpx.post` sin validar la URL:
SSRF), el correo por `entrega_saliente.enviar_informe_por_correo` y el PDF
tabular por `report_pdf_service.generate_report_pdf` (antes un ReportLab propio
sin marca de la organizacion; `report_pdf` quedo absorbido en D-22).
"""
from __future__ import annotations

import json
import logging
import hashlib
import uuid

from sqlalchemy import func
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.settings import AppSetting
from dataclasses import dataclass
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)

#: Clave antigua de los programas (solo la lee la migración 221 para moverlos a la tabla).
SCHEDULES_KEY_TPL = "bi.delivery.schedules"
DELIVERY_LOG_KEY_TPL = "bi.delivery.log"

VALID_CHANNELS = {"email", "slack", "teams"}
VALID_FORMATS = {"json", "csv", "xlsx", "pdf"}
VALID_FREQUENCIES = {"hourly", "daily", "weekly", "monthly"}


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _setting_row(db: Session, key: str, organization_id: Optional[str]) -> Optional[AppSetting]:
    q = db.query(AppSetting).filter(AppSetting.key == key)
    if organization_id:
        q = q.filter(AppSetting.organization_id == organization_id)
    else:
        q = q.filter(AppSetting.organization_id.is_(None))
    return q.first()


def _get_json(db: Session, key: str, organization_id: Optional[str], default: Any = None) -> Any:
    row = _setting_row(db, key, organization_id)
    if not row or not row.value:
        return default if default is not None else {}
    try:
        return json.loads(row.value)
    except Exception:
        logger.warning("Failed to decode JSON for AppSetting key=%s org=%s", key, organization_id, exc_info=True)
        return default if default is not None else {}


def _set_json(db: Session, key: str, organization_id: Optional[str], value: Any, description: str) -> None:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    row = _setting_row(db, key, organization_id)
    if not row:
        row = AppSetting(key=key, organization_id=organization_id, description=description, value=payload)
        db.add(row)
    else:
        row.value = payload
    db.commit()


def _normalize_row(row: Dict[str, Any], columns: List[str]) -> Dict[str, Any]:
    return {c: row.get(c) for c in columns}


def _row_token(row: Dict[str, Any], columns: List[str]) -> str:
    payload = json.dumps(_normalize_row(row, columns), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _report_fingerprint(columns: List[str], rows: List[Dict[str, Any]]) -> str:
    tokens = sorted(_row_token(r, columns) for r in rows)
    payload = json.dumps({"columns": columns, "tokens": tokens}, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _compute_report_diff(
    previous: Optional[Dict[str, Any]],
    columns: List[str],
    rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    current_fp = _report_fingerprint(columns, rows)
    current_tokens = sorted(_row_token(r, columns) for r in rows)
    current_set = set(current_tokens)

    prev_fp = None
    prev_tokens: List[str] = []
    if previous and isinstance(previous, dict):
        prev_fp = previous.get("fingerprint")
        prev_tokens = list(previous.get("row_tokens") or [])
    prev_set = set(prev_tokens)

    added = sorted(current_set - prev_set)
    removed = sorted(prev_set - current_set)

    has_changes = prev_fp is None or prev_fp != current_fp
    return {
        "has_changes": has_changes,
        "previous_exists": prev_fp is not None,
        "previous_fingerprint": prev_fp,
        "current_fingerprint": current_fp,
        "previous_row_count": len(prev_tokens),
        "current_row_count": len(current_tokens),
        "added_rows": len(added),
        "removed_rows": len(removed),
        "added_samples": added[:10],
        "removed_samples": removed[:10],
    }


def _build_snapshot(columns: List[str], rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    row_tokens = sorted(_row_token(r, columns) for r in rows)
    return {
        "captured_at": _iso_now(),
        "columns": columns,
        "row_count": len(rows),
        "row_tokens": row_tokens,
        "fingerprint": _report_fingerprint(columns, rows),
    }


def _append_delivery_log(
    db: Session,
    *,
    organization_id: Optional[str],
    entry: Dict[str, Any],
) -> None:
    logs = _get_json(db, DELIVERY_LOG_KEY_TPL, organization_id, default=[])
    if not isinstance(logs, list):
        logs = []
    logs.append(entry)
    logs = logs[-300:]
    _set_json(
        db,
        DELIVERY_LOG_KEY_TPL,
        organization_id,
        logs,
        description="BI scheduled delivery execution log (JSON)",
    )


# ── Schedule CRUD ──────────────────────────────────────────────────────────────

# 24-11-2026 (cierre de F5, migración 221): los programas son filas de `scheduled_reports` con
# `report_type = "informe"`; antes, un JSON por empresa en `app_settings` (`bi.delivery.schedules`)
# y la última foto aparte (`bi.delivery.snapshot.<id>`). El contrato de las rutas
# `/bi/delivery/schedules*` (forma del diccionario) no cambia.

TIPO_INFORME = "informe"


def _cargar(texto: Optional[str], defecto: Any) -> Any:
    try:
        valor = json.loads(texto) if texto else defecto
    except (TypeError, ValueError):
        return defecto
    return valor if valor is not None else defecto


def _iso(valor) -> Optional[str]:
    return valor.isoformat() if valor is not None and hasattr(valor, "isoformat") else valor


def _programas(db: Session, organization_id: Optional[str]):
    from app.models.billing_reports import ScheduledReport
    q = db.query(ScheduledReport).filter(ScheduledReport.report_type == TIPO_INFORME)
    if organization_id:
        q = q.filter(ScheduledReport.organization_id == organization_id)
    return q


def _fila(db: Session, organization_id: Optional[str], schedule_id: str):
    from app.models.billing_reports import ScheduledReport
    fila = _programas(db, organization_id).filter(ScheduledReport.id == schedule_id).first()
    if fila is None:
        raise ValueError("schedule_not_found")
    return fila


def a_diccionario(fila) -> Dict[str, Any]:
    """El programa con la forma de siempre de `/bi/delivery/schedules`."""
    return {
        "id": fila.id, "name": fila.name, "report_preset_id": fila.informe_clave,
        "informe_clave": fila.informe_clave, "channels": _cargar(fila.channels, []),
        "recipients": _cargar(fila.recipients, []), "frequency": fila.frequency,
        "cron_expression": fila.cron_expression, "export_format": fila.export_format or "xlsx",
        "slack_webhook_url": fila.slack_webhook, "teams_webhook_url": fila.teams_webhook,
        "is_active": bool(fila.is_active), "send_only_on_change": bool(fila.send_only_on_change),
        "created_at": _iso(fila.created_at), "updated_at": _iso(fila.updated_at),
        "last_run_at": _iso(fila.last_run_at), "last_status": fila.last_status,
        "error_count": int(fila.error_count or 0), "last_diff": _cargar(fila.last_diff, None),
        "last_change_detected_at": _iso(fila.last_change_detected_at), "created_by": fila.created_by,
    }


def list_schedules(db: Session, *, organization_id: Optional[str]) -> List[Dict[str, Any]]:
    filas = [a_diccionario(f) for f in _programas(db, organization_id).all()]
    return sorted(filas, key=lambda s: s.get("created_at") or "", reverse=True)


def get_schedule(db: Session, *, organization_id: Optional[str], schedule_id: str) -> Dict[str, Any]:
    return a_diccionario(_fila(db, organization_id, schedule_id))


def _comprobar_informe(db: Session, organization_id: Optional[str], clave: str) -> str:
    """La clave canónica del informe (alias de preset antiguo → informe de sistema); 404 si no existe."""
    from app.services.analitica import informes
    from app.services.analitica.gobierno.sistema import identidad_de_sistema
    informe = informes.obtener(db, identidad_de_sistema(organization_id, "informes"), clave)
    return informe["clave"]


def _auditar(db: Session, usuario, accion: str, fila, anterior: Optional[dict] = None) -> None:
    from app.services.audit import audit_log
    datos = a_diccionario(fila)
    for oculto in ("slack_webhook_url", "teams_webhook_url"):   # la URL lleva el secreto del webhook
        datos[oculto] = bool(datos.get(oculto))
    if anterior:
        anterior = {**anterior, **{k: bool(anterior.get(k)) for k in ("slack_webhook_url", "teams_webhook_url")}}
    audit_log(db, usuario, accion, "scheduled_reports", fila.id, fila.name, old_values=anterior,
              new_values=None if accion == "DELETE" else datos,
              metadata={"evento": f"informe.programa.{accion.lower()}", "informe": fila.informe_clave})


def create_schedule(
    db: Session,
    *,
    organization_id: Optional[str],
    name: str,
    report_preset_id: str,
    channels: List[str],
    recipients: List[str],
    frequency: str,
    cron_expression: Optional[str] = None,
    export_format: str = "xlsx",
    slack_webhook_url: Optional[str] = None,
    teams_webhook_url: Optional[str] = None,
    is_active: bool = True,
    send_only_on_change: bool = False,
    usuario=None,
) -> Dict[str, Any]:
    from app.models.billing_reports import ScheduledReport
    _validate_channels(channels)
    _validate_format(export_format)
    _validate_frequency(frequency)
    validar_cron(cron_expression)
    _validate_webhooks({"slack_webhook_url": slack_webhook_url, "teams_webhook_url": teams_webhook_url})
    recipients = validar_destinatarios(db, organization_id, recipients)
    clave = _comprobar_informe(db, organization_id, report_preset_id)

    fila = ScheduledReport(
        id=str(uuid.uuid4()), organization_id=organization_id, name=name, report_type=TIPO_INFORME,
        informe_clave=clave, channels=json.dumps(list(channels)), recipients=json.dumps(recipients),
        frequency=frequency, cron_expression=cron_expression, export_format=export_format,
        slack_webhook=slack_webhook_url, teams_webhook=teams_webhook_url, is_active=bool(is_active),
        send_only_on_change=bool(send_only_on_change), include_pdf=False, error_count=0,
        created_by=getattr(usuario, "id", None), created_at=datetime.now(timezone.utc),
    )
    db.add(fila)
    db.flush()
    _auditar(db, usuario, "CREATE", fila)
    db.commit()
    return a_diccionario(fila)


_CAMPOS = {
    "name": "name", "channels": "channels", "recipients": "recipients", "frequency": "frequency",
    "cron_expression": "cron_expression", "export_format": "export_format",
    "slack_webhook_url": "slack_webhook", "teams_webhook_url": "teams_webhook", "is_active": "is_active",
    "report_preset_id": "informe_clave", "send_only_on_change": "send_only_on_change",
}


def update_schedule(
    db: Session,
    *,
    organization_id: Optional[str],
    schedule_id: str,
    payload: Dict[str, Any],
    usuario=None,
) -> Dict[str, Any]:
    fila = _fila(db, organization_id, schedule_id)
    anterior = a_diccionario(fila)
    if "channels" in payload:
        _validate_channels(payload["channels"])
    if "export_format" in payload:
        _validate_format(payload["export_format"])
    if "frequency" in payload:
        _validate_frequency(payload["frequency"])
    if "cron_expression" in payload:
        validar_cron(payload["cron_expression"])
    _validate_webhooks(payload)
    if "recipients" in payload:
        payload = {**payload, "recipients": validar_destinatarios(db, organization_id, payload["recipients"])}
    if "report_preset_id" in payload:
        payload = {**payload, "report_preset_id": _comprobar_informe(db, organization_id, payload["report_preset_id"])}
    for campo, columna in _CAMPOS.items():
        if campo in payload:
            valor = payload[campo]
            setattr(fila, columna, json.dumps(list(valor)) if campo in ("channels", "recipients") else valor)
    fila.updated_at = datetime.now(timezone.utc)
    _auditar(db, usuario, "UPDATE", fila, anterior)
    db.commit()
    return a_diccionario(fila)


def delete_schedule(db: Session, *, organization_id: Optional[str], schedule_id: str, usuario=None) -> bool:
    fila = _fila(db, organization_id, schedule_id)
    _auditar(db, usuario, "DELETE", fila, a_diccionario(fila))
    db.delete(fila)
    db.commit()
    return True


# ── Validation helpers ─────────────────────────────────────────────────────────

def _validate_channels(channels: List[str]) -> None:
    invalid = [c for c in channels if c not in VALID_CHANNELS]
    if invalid:
        raise ErrorConCodigo("canales_no_validos", detail=f"Invalid channels: {invalid}. Supported: {VALID_CHANNELS}", canales=invalid, opciones=VALID_CHANNELS)


def _validate_webhooks(datos: Dict[str, Any]) -> None:
    """Auditoria 2026-11 (#35): las URL de Slack/Teams se validan al guardar (400 si son internas)."""
    from app.core.outbound_url import validate_outbound_url

    for campo in ("slack_webhook_url", "teams_webhook_url"):
        if datos.get(campo):
            validate_outbound_url(datos[campo], field=campo)


def _dominios_permitidos(db: Session, organization_id) -> set:
    from app.services.settings_service import get_runtime_str
    texto = get_runtime_str(db, "BI_DELIVERY_ALLOWED_DOMAINS", organization_id) or ""
    return {d.strip().lower().lstrip("@") for d in texto.split(",") if d.strip()}


def _destinatarios_permitidos(db: Session, organization_id, recipients: List[str]) -> tuple[list, list]:
    """(permitidos, rechazados). A36 (auditoría 22-11-2026), estándar de las
    suscripciones de informes de Power BI/Tableau: un informe programado solo
    llega a personas ACTIVAS de la empresa o a direcciones de los dominios que
    el administrador autoriza (`BI_DELIVERY_ALLOWED_DOMAINS`, vacío = ninguno)."""
    from app.models.user import User
    limpios = []
    for r in recipients or []:
        r = str(r or "").strip().lower()
        if r and r not in limpios:
            limpios.append(r)
    if not limpios:
        return [], []
    q = db.query(func.lower(User.email)).filter(func.lower(User.email).in_(limpios), User.is_active.is_(True))
    if organization_id:
        q = q.filter(User.organization_id == organization_id)
    internos = {e for (e,) in q.all()}
    dominios = _dominios_permitidos(db, organization_id)
    ok, malos = [], []
    for r in limpios:
        if "@" in r and (r in internos or r.rsplit("@", 1)[1] in dominios):
            ok.append(r)
        else:
            malos.append(r)
    return ok, malos


def validar_destinatarios(db: Session, organization_id, recipients: List[str]) -> list:
    ok, malos = _destinatarios_permitidos(db, organization_id, recipients)
    if malos:
        from app.core.codigos_de_error import error
        raise error(422, "bi_destinatario_no_permitido", destinatarios=", ".join(malos[:5]))
    return ok


def _validate_format(fmt: str) -> None:
    if fmt not in VALID_FORMATS:
        raise ErrorConCodigo("formato_no_valido", detail=f"Invalid format: {fmt!r}. Supported: {VALID_FORMATS}", formato=fmt, opciones=VALID_FORMATS)


def _validate_frequency(freq: str) -> None:
    if freq not in VALID_FREQUENCIES:
        raise ErrorConCodigo("frecuencia_no_valida", detail=f"Invalid frequency: {freq!r}. Supported: {VALID_FREQUENCIES}", frecuencia=freq, opciones=VALID_FREQUENCIES)


# ── Export helpers ─────────────────────────────────────────────────────────────

def _export_to_excel(columns: List[str], rows: List[Dict], sheet_name: str = "Report") -> bytes:
    """El Excel de la entrega: el exportador único (F5 del motor analítico, `analitica/salida/exportar.py`)."""
    from app.services.analitica.salida.exportar import a_bytes, filas_de_dicts
    return a_bytes("xlsx", columns, filas_de_dicts(columns, rows), titulo=sheet_name)


def _export_to_pdf(title: str, columns: List[str], rows: List[Dict], paleta=None, *,
                   idioma: Optional[str] = None, marca: Optional[str] = None,
                   generado_el: Optional[str] = None) -> bytes:
    """El PDF tabular comun (`report_pdf_service.generate_report_pdf`), con la marca de la organizacion.

    Ese generador pone las primeras filas y resume el resto en una nota: para
    el informe completo esta el formato `xlsx`/`csv`. 18-11-2026: en el idioma
    de la empresa y con su nombre (`idioma`, `marca`, `generado_el`).
    """
    # F5 del motor analítico: por el exportador único (que usa ese mismo PDF tabular).
    from app.services.analitica.salida.exportar import a_bytes, filas_de_dicts
    from app.services.textos_de_salida import texto

    return a_bytes("pdf", columns, filas_de_dicts(columns, rows), titulo=title,
                   subtitulo=texto("pdf.informe_bi", idioma), resumen={texto("pdf.filas", idioma): len(rows)},
                   paleta=paleta, idioma=idioma, marca=marca, generado_el=generado_el)


# ── Channel senders ────────────────────────────────────────────────────────────

def _send_slack(webhook_url: str, title: str, summary: str, report_url: Optional[str] = None) -> bool:
    """Post a Slack message via incoming webhook (API única `integrations`, D-13)."""
    from app.services.integrations import send_slack_message

    blocks: List[Dict] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"📊 {title}", "emoji": True},
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": summary},
        },
    ]
    if report_url:
        blocks.append({
            "type": "actions",
            "elements": [{"type": "button", "text": {"type": "plain_text", "text": "Ver informe"}, "url": report_url}],
        })
    return send_slack_message(webhook_url, title, blocks, username=None, icon_emoji=None,
                              estados_ok=(200,))["ok"]


def _send_teams(webhook_url: str, title: str, summary: str, report_url: Optional[str] = None) -> bool:
    """Post an Adaptive Card to Microsoft Teams via incoming webhook (API única `integrations`, D-13)."""
    from app.services.integrations import send_teams_card

    # Teams Adaptive Card 1.2 format
    card: Dict = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.2",
                    "body": [
                        {"type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": f"📊 {title}"},
                        {"type": "TextBlock", "text": summary, "wrap": True},
                    ],
                    "actions": (
                        [{"type": "Action.OpenUrl", "title": "Ver informe", "url": report_url}]
                        if report_url
                        else []
                    ),
                },
            }
        ],
    }
    return send_teams_card(webhook_url, card, estados_ok=(200, 202))["ok"]


def _send_email(recipients: List[str], subject: str, body_html: str, attachment_bytes: Optional[bytes] = None,
                attachment_filename: Optional[str] = None) -> bool:
    """Envia el informe por correo: `entrega_saliente.enviar_informe_por_correo`.

    Auditoria 2026-11 (hallazgo 20): cada destinatario recibe su propio mensaje
    (antes el tercero veia a los dos anteriores en `To`). (#35): el mismo
    camino que `scheduled_reports`.
    """
    from app.services.entrega_saliente import enviar_informe_por_correo

    adjunto = ((attachment_filename, attachment_bytes, "application/octet-stream")
               if attachment_bytes and attachment_filename else None)
    try:
        return not enviar_informe_por_correo(recipients, subject, body_html, adjunto=adjunto)
    except RuntimeError:
        logger.warning("SMTP not configured — email delivery skipped")
        return False


# ── Delivery execution ────────────────────────────────────────────────────────

# ── Envío de un informe programado ───────────────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 18). `send_schedule_now` era complejidad 19 en
# cinco fases mezcladas: generar el informe, generar el adjunto, decidir si hay
# cambios, despachar por canal y actualizar los metadatos.
#
# Dos cosas que se vieron al separarlas:
#
#   · Slack y Teams son EL MISMO codigo con dos nombres. Lo unico que cambia es
#     la clave de configuracion de la que sale la URL y la funcion que envia.
#   · el calculo del estado final —`"error"` / `"skipped_no_changes"` / `"ok"`—
#     estaba escrito DOS VECES identico, una para los metadatos del programa y
#     otra para el registro de entregas. Si divergieran, el historial diria una
#     cosa y la ficha del programa otra sobre el mismo envio.


@dataclass(frozen=True, slots=True)
class _CanalDeWebhook:
    """Un canal que entrega por webhook: de donde sale la URL y quien envia."""

    clave_de_url: str
    enviar: object


_CANALES_DE_WEBHOOK = {
    "slack": _CanalDeWebhook("slack_webhook_url", _send_slack),
    "teams": _CanalDeWebhook("teams_webhook_url", _send_teams),
}


def _estado_de_la_entrega(errores: list, omitido_sin_cambios: bool) -> str:
    """El estado final del envio. Un solo sitio para las dos veces que se usa.

    El orden importa: un error manda sobre «omitido». Si se omitio el envio Y
    algo fallo antes —al generar el informe, por ejemplo— lo que hay que ver es
    el error.
    """
    if errores:
        return "error"
    return "skipped_no_changes" if omitido_sin_cambios else "ok"


def _max_filas(db: Session, organization_id) -> int:
    """Filas por informe entregado (`BI_DELIVERY_MAX_ROWS`; antes 5.000 fijas en el código)."""
    from app.services.settings_service import get_runtime_int
    return int(get_runtime_int(db, "BI_DELIVERY_MAX_ROWS", organization_id) or 5000)


def _generar_informe(db: Session, organization_id, clave: str, errores: list):
    """Genera los datos del informe con el generador único. Devuelve (columnas, filas como dicts).

    24-11-2026: lo ejecuta la identidad de sistema de la empresa (`gobierno/sistema.py`): mismo
    camino gobernado que la pantalla (solo métricas certificadas, sin datos salariales ni
    personales), auditado en `analitica_preguntas` con canal `informe` y con recibo por bloque.
    Un bloque que el motor no sirve se anota como error (el programa queda fallido). Un fallo aquí
    no aborta el envío: se anota y se sigue con cero filas, para dejar rastro del intento.
    """
    from app.services.analitica import informes
    from app.services.analitica.gobierno.sistema import identidad_de_sistema
    from app.services.formato_regional import idioma_de_salida
    try:
        idioma = idioma_de_salida(db, org_id=organization_id)
        r = informes.ejecutar(db, identidad_de_sistema(organization_id, "informes"), clave, idioma=idioma)
        for b in r["bloques"]:
            if b.get("error"):
                errores.append(f"report_generation: {b['metrica']}: {b['error'].get('code')}")
        columnas, filas = informes.tabla(r, idioma)
        return columnas, [dict(zip(columnas, f)) for f in filas]  # noqa: B905
    except Exception as exc:
        logger.exception("Failed to generate report for informe=%s org=%s", clave, organization_id)
        errores.append(f"report_generation: {exc}")
        return [], []


def _generar_adjunto(preset_id: str, export_format: str, title: str,
                     columns: list, rows: list, errores: list, paleta=None, **regional):
    """El fichero que se adjunta al correo. Devuelve (bytes, nombre).

    Sin columnas no se genera Excel: una hoja sin cabeceras no sirve de nada.
    El PDF si se genera igualmente porque su plantilla tolera un informe vacio.
    """
    try:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
        if export_format == "xlsx" and columns:
            # 31 caracteres es el limite de Excel para el nombre de una hoja.
            return _export_to_excel(columns, rows, sheet_name=title[:31]), f"{preset_id}_{ts}.xlsx"
        if export_format == "pdf":
            return _export_to_pdf(title, columns, rows, paleta=paleta, **regional), f"{preset_id}_{ts}.pdf"
    except Exception as exc:
        logger.exception(
            "Failed to generate report attachment for preset=%s format=%s",
            preset_id, export_format,
        )
        errores.append(f"export_generation: {exc}")
    return None, None


def _entregar_por_webhook(canal: str, sched: dict, title: str, summary: str) -> str:
    """Entrega por Slack o Teams. Devuelve el estado de ese canal."""
    spec = _CANALES_DE_WEBHOOK[canal]
    url = sched.get(spec.clave_de_url, "")
    if not url:
        return "skipped_no_url"
    return "ok" if spec.enviar(url, title=title, summary=summary) else "failed"


def _entregar_por_correo(recipients: list, title: str, summary: str,
                         attachment_bytes, attachment_filename, marca: Optional[str] = None) -> str:
    """Entrega por correo, con el informe adjunto si se pudo generar.

    18-11-2026: el asunto lleva el nombre de la empresa (`OrgBranding`) o el del
    producto, no «Contecflow» fijo.
    """
    from app.core.constantes import NOMBRE_DEL_PRODUCTO
    if not recipients:
        return "skipped_no_recipients"
    body_html = f"<h2>📊 {title}</h2><p>{summary.replace(chr(10), '<br>')}</p>"
    ok = _send_email(
        recipients, subject=f"[{marca or NOMBRE_DEL_PRODUCTO} BI] {title}", body_html=body_html,
        attachment_bytes=attachment_bytes, attachment_filename=attachment_filename,
    )
    return "ok" if ok else "failed"


def _despachar_a_los_canales(sched: dict, channels: list, recipients: list,
                             title: str, summary: str, attachment_bytes,
                             attachment_filename, schedule_id: str,
                             errores: list, marca: Optional[str] = None) -> dict:
    """Envia por cada canal configurado. Un canal caido no impide los demas.

    Ese aislamiento es el motivo del `try` por canal: si Slack no responde, el
    correo tiene que salir igualmente.
    """
    resultados: dict = {}
    for channel in channels:
        try:
            if channel in _CANALES_DE_WEBHOOK:
                resultados[channel] = _entregar_por_webhook(
                    channel, sched, title, summary
                )
            elif channel == "email":
                resultados["email"] = _entregar_por_correo(
                    recipients, title, summary, attachment_bytes, attachment_filename, marca=marca
                )
            # Un canal desconocido no deja rastro, igual que antes: la
            # configuracion la valida quien crea el programa.
        except Exception as exc:
            logger.exception(
                "BI delivery channel %s failed for schedule=%s", channel, schedule_id
            )
            errores.append(f"{channel}: {exc}")
            resultados[channel] = "error"
    return resultados


def _actualizar_metadatos_del_programa(db: Session, organization_id, schedule_id: str,
                                       errores: list, omitido: bool, diff: dict) -> None:
    """Deja en el programa cuando corrio, como acabo y que cambio."""
    try:
        fila = _fila(db, organization_id, schedule_id)
    except ValueError:
        return
    ahora = datetime.now(timezone.utc)
    fila.last_run_at = ahora
    fila.last_status = _estado_de_la_entrega(errores, omitido)
    fila.last_error = "; ".join(errores)[:500] if errores else None
    fila.last_diff = json.dumps(diff, ensure_ascii=False, default=str)
    if diff.get("has_changes"):
        fila.last_change_detected_at = ahora
    if errores:
        fila.error_count = int(fila.error_count or 0) + 1
    db.commit()


def _foto_anterior(db: Session, organization_id, schedule_id: str) -> Optional[dict]:
    try:
        return _cargar(_fila(db, organization_id, schedule_id).ultima_foto, None)
    except ValueError:
        return None


def _guardar_foto(db: Session, organization_id, schedule_id: str, foto: dict) -> None:
    fila = _fila(db, organization_id, schedule_id)
    fila.ultima_foto = json.dumps(foto, ensure_ascii=False, default=str)
    db.commit()


def send_schedule_now(
    db: Session,
    *,
    organization_id: Optional[str],
    schedule_id: str,
) -> Dict[str, Any]:
    """Execute a single scheduled delivery immediately."""
    sched = get_schedule(db, organization_id=organization_id, schedule_id=schedule_id)
    preset_id = sched.get("informe_clave") or sched.get("report_preset_id", "")
    export_format = sched.get("export_format", "xlsx")
    title = sched.get("name", preset_id)
    channels = sched.get("channels", [])
    # A36: se vuelve a comprobar al enviar (una persona dada de baja deja de recibirlo).
    recipients, descartados = _destinatarios_permitidos(db, organization_id, sched.get("recipients", []))
    if descartados:
        logger.warning("BI delivery %s: %d destinatarios ya no permitidos", schedule_id, len(descartados))
    send_only_on_change = bool(sched.get("send_only_on_change", False))

    started_at = _iso_now()
    errors: List[str] = []

    columns, rows = _generar_informe(db, organization_id, preset_id, errors)

    # Comparacion con el ultimo envio, para poder omitir si no ha cambiado nada.
    prev_snapshot = _foto_anterior(db, organization_id, schedule_id)
    diff = _compute_report_diff(prev_snapshot, columns, rows)
    skipped_no_changes = bool(send_only_on_change and not diff.get("has_changes"))

    paleta = None
    from app.services.formato_regional import formatear_fecha, idioma_de_salida, sello_de_hora
    from app.services.textos_de_salida import nombre_de_marca, texto
    idioma = idioma_de_salida(db, org_id=organization_id)
    marca = nombre_de_marca(db, organization_id)
    regional = {"idioma": idioma, "marca": marca, "generado_el": sello_de_hora(db, organization_id, idioma)}
    if export_format == "pdf":
        from app.services._pdf_marca import PALETA_POR_DEFECTO, marca_de_organizacion
        paleta = marca_de_organizacion(db, organization_id, base=PALETA_POR_DEFECTO).paleta
    attachment_bytes, attachment_filename = _generar_adjunto(
        preset_id, export_format, title, columns, rows, errors, paleta=paleta, **regional
    )

    summary = texto("bi.entrega.resumen", idioma, titulo=title, n=len(rows),
                    fecha=formatear_fecha(datetime.now(timezone.utc).date(), idioma), formato=export_format)

    if skipped_no_changes:
        results: Dict[str, Any] = {c: "skipped_no_changes" for c in channels}
    else:
        results = _despachar_a_los_canales(
            sched, channels, recipients, title, summary,
            attachment_bytes, attachment_filename, schedule_id, errors, marca=marca,
        )

    # La foto se guarda SOLO si todo fue bien: guardarla tras un fallo haria que
    # el siguiente envio comparara contra un informe que nadie recibio y lo
    # omitiera por «sin cambios».
    if not errors and columns:
        _guardar_foto(db, organization_id, schedule_id, _build_snapshot(columns, rows))

    _actualizar_metadatos_del_programa(
        db, organization_id, schedule_id, errors, skipped_no_changes, diff
    )

    _append_delivery_log(
        db,
        organization_id=organization_id,
        entry={
            "schedule_id": schedule_id,
            "ok": not errors,
            "status": _estado_de_la_entrega(errors, skipped_no_changes),
            "rows_delivered": len(rows),
            "results": results,
            "diff": diff,
            "timestamp": _iso_now(),
        },
    )

    return {
        "schedule_id": schedule_id,
        "ok": not errors,
        "send_only_on_change": send_only_on_change,
        "skipped_no_changes": skipped_no_changes,
        "diff": diff,
        "results": results,
        "rows_delivered": len(rows),
        "errors": errors,
        "started_at": started_at,
        "finished_at": _iso_now(),
    }


def get_schedule_report_diff(
    db: Session,
    *,
    organization_id: Optional[str],
    schedule_id: str,
) -> Dict[str, Any]:
    """Return diff between last sent snapshot and current report (generador único)."""
    sched = get_schedule(db, organization_id=organization_id, schedule_id=schedule_id)
    clave = sched.get("informe_clave") or ""
    errores: list = []
    columns, rows = _generar_informe(db, organization_id, clave, errores)
    return {
        "schedule_id": schedule_id,
        "preset_id": clave,
        "informe_clave": clave,
        "diff": _compute_report_diff(_foto_anterior(db, organization_id, schedule_id), columns, rows),
        "errors": errores,
        "checked_at": _iso_now(),
    }


def ejecutar_programa(db: Session, fila) -> Dict[str, Any]:
    """Lo llama el motor único de envíos (`scheduled_reports.ejecutar_informes_vencidos`) para una
    fila `report_type = "informe"` que ya toca (`programa_vencido`)."""
    return send_schedule_now(db, organization_id=fila.organization_id, schedule_id=fila.id)


def programa_vencido(fila, ahora: Optional[datetime] = None) -> bool:
    """¿Toca enviar este programa? (cron si lo tiene; si no, umbral por frecuencia)."""
    return _is_schedule_due({"id": fila.id, "last_run_at": _iso(fila.last_run_at),
                             "created_at": _iso(fila.created_at), "frequency": fila.frequency,
                             "cron_expression": fila.cron_expression}, ahora)


# ── Expresión cron (auditoría 22-11-2026, A59) ───────────────────────────────
#
# `cron_expression` se guardaba y no se leía nunca: la programación iba solo
# por umbrales desde `last_run_at` (1 h/24 h/7 d/30 d), con deriva. Ahora, si
# el programa tiene expresión cron (5 campos: minuto hora día-mes mes
# día-semana, en UTC; `*`, listas, rangos y `/paso`), se envía cuando ha
# llegado una hora que la cumple posterior al último envío (o al alta).

_RANGOS_CRON = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))


def _campo_cron(texto: str, minimo: int, maximo: int) -> set:
    valores: set = set()
    for parte in texto.split(","):
        paso = 1
        if "/" in parte:
            parte, paso_txt = parte.split("/", 1)
            paso = int(paso_txt)
            if paso < 1:
                raise ValueError("cron_paso_no_valido")
        if parte in ("*", ""):
            ini, fin = minimo, maximo
        elif "-" in parte:
            ini, fin = (int(x) for x in parte.split("-", 1))
        else:
            ini = fin = int(parte)
        if ini < minimo or fin > maximo or ini > fin:
            raise ValueError("cron_rango_no_valido")
        valores.update(range(ini, fin + 1, paso))
    return valores


def parsear_cron(expresion: str) -> tuple:
    """(minutos, horas, días, meses, días de semana) o ValueError. Domingo = 0 (y 7)."""
    campos = (expresion or "").split()
    if len(campos) != 5:
        raise ValueError("cron_campos_no_validos")
    m, h, d, mes, sem = (_campo_cron(c, a, b) for c, (a, b) in zip(campos, _RANGOS_CRON))  # noqa: B905
    return m, h, d, mes, {x % 7 for x in sem}


def validar_cron(expresion: Optional[str]) -> None:
    if not expresion:
        return
    try:
        parsear_cron(expresion)
    except (ValueError, TypeError):
        raise ErrorConCodigo("cron_no_valido", expresion=expresion)


def ultima_hora_del_cron(expresion: str, ahora: datetime) -> Optional[datetime]:
    """La hora más reciente (<= ahora, minuto exacto) que cumple la expresión, en el último año."""
    from datetime import timedelta
    minutos, horas, dias, meses, semana = parsear_cron(expresion)
    dia_libre, semana_libre = len(dias) == 31, len(semana) == 7
    base = ahora.replace(second=0, microsecond=0)
    for atras in range(0, 367):
        d = (base - timedelta(days=atras)).date()
        if d.month not in meses:
            continue
        en_dia, en_semana = d.day in dias, (d.isoweekday() % 7) in semana
        # Como cron: con los dos campos restringidos basta uno de los dos.
        if not ((en_dia or en_semana) if not (dia_libre or semana_libre) else (en_dia and en_semana)):
            continue
        for h in sorted(horas, reverse=True):
            if atras == 0 and h > base.hour:
                continue
            for m in sorted(minutos, reverse=True):
                if atras == 0 and h == base.hour and m > base.minute:
                    continue
                return datetime(d.year, d.month, d.day, h, m, tzinfo=timezone.utc)
    return None


def _is_schedule_due(sched: Dict[str, Any], now: Optional[datetime] = None) -> bool:
    """Return True if the schedule should run now based on its cron or its frequency."""
    from datetime import timedelta

    last_run = sched.get("last_run_at")
    frequency = sched.get("frequency", "daily")
    now = now or datetime.now(timezone.utc)

    if sched.get("cron_expression"):
        try:
            ultima = ultima_hora_del_cron(sched["cron_expression"], now)
        except (ValueError, TypeError):
            logger.warning("Schedule %s: cron_expression no válida %r", sched.get("id"), sched.get("cron_expression"))
            return False
        if ultima is None:
            return False
        referencia = last_run or sched.get("created_at")
        if not referencia:
            return True
        try:
            ref_dt = datetime.fromisoformat(referencia)
        except Exception:
            logger.debug("_is_schedule_due: excepcion ignorada", exc_info=True)
            return True
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=timezone.utc)
        return ultima > ref_dt

    if not last_run:
        return True  # Never run — due immediately

    try:
        last_dt = datetime.fromisoformat(last_run)
    except Exception:
        logger.debug("Schedule has invalid last_run_at=%r; treating as due", last_run, exc_info=True)
        return True

    thresholds = {
        "hourly": timedelta(hours=1),
        "daily": timedelta(hours=24),
        "weekly": timedelta(days=7),
        "monthly": timedelta(days=30),
    }
    threshold = thresholds.get(frequency, timedelta(hours=24))
    return (now - last_dt) >= threshold
