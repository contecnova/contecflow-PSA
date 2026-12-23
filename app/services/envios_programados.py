"""Envíos programados: cuándo toca y por dónde sale (PENDIENTE 31, 07-12-2026, DUPLICADOS D-12).

Una sola tabla (`scheduled_reports`, migración 221) y un solo beat (`run-scheduled-reports`) despachan dos clases de
programa: los informes con tipo (PDF maquetado, `scheduled_reports`) y los del generador único
(`report_type = "informe"`, exportación de datos, `bi_report_delivery_service`). Hasta hoy cada uno tenía su propio
«¿toca enviar?» (próxima ejecución por frecuencia frente a umbral desde el último envío o cron) y sus propias
funciones de envío por correo y por Slack. Aquí queda una sola de cada:

- **Cuándo** (`proxima_ejecucion`, `vencido`): la próxima ejecución se guarda en `next_run_at` para los dos. Con
  `cron_expression` (5 campos, UTC) es la siguiente hora que la cumple; si no, la frecuencia es azúcar de cron: cada
  hora en punto, o a `send_hour` (hora LOCAL de la empresa, 8 por defecto) el día, el día de la semana o el día del
  mes configurados. Sin `next_run_at` (programa recién creado o anterior a esto) se calcula desde el último envío (o
  el alta, con cron): así ni se pierde ni se repite un envío al cambiar de cálculo.
- **Por dónde** (`por_correo`, `por_slack`, `por_teams`): correo un mensaje por destinatario
  (`entrega_saliente.enviar_informe_por_correo`; lanza si no sale, `EnvioParcial` si sale para unos sí y otros no);
  Slack (Block Kit) y Teams (Adaptive Card) por la API única de mensajería (`integrations`, D-13, URL validada contra
  SSRF), con el botón en el idioma de la empresa.
"""
from __future__ import annotations

import calendar
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from app.core.codigos_de_error import ErrorConCodigo
from app.services.entrega_saliente import enviar_informe_por_correo
from app.services.integrations import send_teams_card
from app.services.textos_de_salida import texto

logger = logging.getLogger("contecflow.envios_programados")

#: Hora local de envío si el programa no fija `send_hour` (ronda 2 auditoría 2026-11-22).
HORA_DE_ENVIO_POR_DEFECTO = 8


class EnvioParcial(RuntimeError):
    """El correo salió para unos destinatarios y no para otros. No se reintenta entero: se reenviaría a quien ya lo
    recibió (ronda 2 auditoría 2026-11-22)."""


# ══ Cuándo ═══════════════════════════════════════════════════════════════════

# ── Expresión cron (auditoría 22-11-2026, A59): minuto hora día-mes mes día-semana, en UTC ──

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


def _dia_del_cron(d, dias, meses, semana) -> bool:
    if d.month not in meses:
        return False
    dia_libre, semana_libre = len(dias) == 31, len(semana) == 7
    en_dia, en_semana = d.day in dias, (d.isoweekday() % 7) in semana
    # Como cron: con los dos campos restringidos basta uno de los dos.
    return (en_dia or en_semana) if not (dia_libre or semana_libre) else (en_dia and en_semana)


def ultima_hora_del_cron(expresion: str, ahora: datetime) -> Optional[datetime]:
    """La hora más reciente (<= ahora, minuto exacto) que cumple la expresión, en el último año."""
    minutos, horas, dias, meses, semana = parsear_cron(expresion)
    base = ahora.replace(second=0, microsecond=0)
    for atras in range(0, 367):
        d = (base - timedelta(days=atras)).date()
        if not _dia_del_cron(d, dias, meses, semana):
            continue
        for h in sorted(horas, reverse=True):
            if atras == 0 and h > base.hour:
                continue
            for m in sorted(minutos, reverse=True):
                if atras == 0 and h == base.hour and m > base.minute:
                    continue
                return datetime(d.year, d.month, d.day, h, m, tzinfo=timezone.utc)
    return None


def siguiente_hora_del_cron(expresion: str, desde: datetime) -> Optional[datetime]:
    """La primera hora (> desde, minuto exacto) que cumple la expresión, en el año siguiente."""
    minutos, horas, dias, meses, semana = parsear_cron(expresion)
    base = desde.astimezone(timezone.utc).replace(second=0, microsecond=0)
    for adelante in range(0, 367):
        d = (base + timedelta(days=adelante)).date()
        if not _dia_del_cron(d, dias, meses, semana):
            continue
        for h in sorted(horas):
            for m in sorted(minutos):
                c = datetime(d.year, d.month, d.day, h, m, tzinfo=timezone.utc)
                if c > desde:
                    return c
    return None


# ── Frecuencia ──────────────────────────────────────────────────────────────

def _siguiente_mensual(cand: datetime, base: datetime, dia: int) -> datetime:
    anio, mes = base.year, base.month
    c = cand
    for _ in range(2):
        ultimo = calendar.monthrange(anio, mes)[1]
        c = cand.replace(year=anio, month=mes, day=min(dia, ultimo))
        if c > base:
            return c
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return c


def siguiente_por_frecuencia(frequency: str, from_dt: Optional[datetime] = None, *, send_hour: Optional[int] = None,
                             day_of_week: Optional[int] = None, day_of_month: Optional[int] = None,
                             zona=None) -> datetime:
    """La próxima vez que toca por frecuencia, a la hora y el día configurados (UTC).

    `zona`: la hora es la LOCAL de la empresa (antes UTC: «a las 8» llegaba a las 9 o a las 10 en Madrid).
    `hourly`: la siguiente hora en punto (antes los programas de BI contaban 1 h desde el último envío, con deriva).
    """
    base = from_dt or datetime.now(timezone.utc)
    if frequency == "hourly":
        if base.tzinfo is None:
            base = base.replace(tzinfo=timezone.utc)
        return base.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    if zona is not None:
        if base.tzinfo is None:
            base = base.replace(tzinfo=timezone.utc)
        local = siguiente_por_frecuencia(frequency, base.astimezone(zona).replace(tzinfo=None), send_hour=send_hour,
                                         day_of_week=day_of_week, day_of_month=day_of_month)
        return local.replace(tzinfo=zona).astimezone(timezone.utc)
    hora = HORA_DE_ENVIO_POR_DEFECTO if send_hour is None else int(send_hour)
    cand = base.replace(hour=hora, minute=0, second=0, microsecond=0)
    if frequency == "daily":
        return cand if cand > base else cand + timedelta(days=1)
    if frequency == "monthly":
        return _siguiente_mensual(cand, base, int(day_of_month or 1))
    # semanal (y por defecto): el día de la semana configurado, lunes si no hay
    dow = 0 if day_of_week is None else int(day_of_week)
    c = cand + timedelta(days=(dow - cand.weekday()) % 7)
    return c if c > base else c + timedelta(weeks=1)


def _utc(valor: Optional[datetime]) -> Optional[datetime]:
    if valor is None:
        return None
    return valor.replace(tzinfo=timezone.utc) if valor.tzinfo is None else valor


def proxima_ejecucion(programa, desde: Optional[datetime] = None, zona=None) -> datetime:
    """Próxima ejecución en UTC de un programa (`scheduled_reports`): su cron si lo tiene; si no, su frecuencia."""
    desde = _utc(desde) or datetime.now(timezone.utc)
    cron = getattr(programa, "cron_expression", None)
    if cron:
        try:
            siguiente = siguiente_hora_del_cron(cron, desde)
        except (ValueError, TypeError):
            logger.warning("Programa %s: cron no válido %r; se usa su frecuencia", getattr(programa, "id", None), cron)
            siguiente = None
        if siguiente is not None:
            return siguiente
    return siguiente_por_frecuencia(getattr(programa, "frequency", None) or "weekly", desde,
                                    send_hour=getattr(programa, "send_hour", None),
                                    day_of_week=getattr(programa, "day_of_week", None),
                                    day_of_month=getattr(programa, "day_of_month", None), zona=zona)


def vencido(programa, ahora: Optional[datetime] = None, zona=None) -> bool:
    """¿Toca enviar este programa ahora? La única decisión para los dos tipos de programa."""
    ahora = _utc(ahora) or datetime.now(timezone.utc)
    siguiente = _utc(getattr(programa, "next_run_at", None))
    if siguiente is not None:
        return siguiente <= ahora
    referencia = _utc(getattr(programa, "last_run_at", None))
    if referencia is None and getattr(programa, "cron_expression", None):
        referencia = _utc(getattr(programa, "created_at", None))
    if referencia is None:
        return True        # nunca se envió: toca ya
    return proxima_ejecucion(programa, referencia, zona=zona) <= ahora


# ══ Por dónde ════════════════════════════════════════════════════════════════

def por_correo(destinatarios: List[str], asunto: str, html: str, adjunto: Optional[tuple] = None,
               servidor=None) -> None:
    """Un mensaje por destinatario por el camino común. Lanza si no sale (`EnvioParcial` si solo a unos).

    `adjunto`: (nombre, bytes, tipo MIME) o None. Sin SMTP lanza (antes un envío así quedaba como correcto).
    `servidor`: el SMTP de la empresa (`ServidorSmtp.de_organizacion`, con la plataforma de respaldo); PENDIENTE 55
    [A2]: antes los informes salían siempre por el SMTP global del `.env`.
    """
    fallidos = enviar_informe_por_correo(destinatarios, asunto, html, adjunto=adjunto, servidor=servidor)
    if fallidos and len(fallidos) < len(destinatarios):
        raise EnvioParcial(f"El informe no se pudo enviar a {len(fallidos)} de {len(destinatarios)} destinatarios")
    if fallidos:
        raise RuntimeError(f"El informe no se pudo enviar a {len(fallidos)} de {len(destinatarios)} destinatarios")
    logger.info("Correo de informe enviado: %s → %d destinatarios", asunto, len(destinatarios))


def _boton(idioma: Optional[str]) -> str:
    return texto("programado.ver_informe", idioma)


def por_slack(url: str, titulo: str, resumen: str, enlace: Optional[str] = None,
              idioma: Optional[str] = None) -> bool:
    """Resumen del envío a un Incoming Webhook de Slack (Block Kit). No lanza: devuelve si salió."""
    # import tardío: los tests sustituyen `send_slack_message`
    from app.services.integrations import send_slack_message
    bloques: List[Dict] = [
        {"type": "header", "text": {"type": "plain_text", "text": f"📊 {titulo}"[:150], "emoji": True}},
        {"type": "section", "text": {"type": "mrkdwn", "text": resumen}},
    ]
    if enlace:
        bloques.append({"type": "actions", "elements": [
            {"type": "button", "text": {"type": "plain_text", "text": _boton(idioma)}, "url": enlace}]})
    r = send_slack_message(url, titulo, bloques, username=None, icon_emoji=None, estados_ok=(200,))
    if not r["ok"]:
        logger.warning("Slack: no salió el envío '%s': %s", titulo, r.get("error"))
    return bool(r["ok"])


def por_teams(url: str, titulo: str, resumen: str, enlace: Optional[str] = None,
              idioma: Optional[str] = None) -> bool:
    """Resumen del envío a un Incoming Webhook de Teams (Adaptive Card 1.2). No lanza: devuelve si salió."""
    tarjeta: Dict = {"type": "message", "attachments": [{
        "contentType": "application/vnd.microsoft.card.adaptive", "contentUrl": None,
        "content": {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard", "version": "1.2",
            "body": [{"type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": f"📊 {titulo}"},
                     {"type": "TextBlock", "text": resumen, "wrap": True}],
            "actions": [{"type": "Action.OpenUrl", "title": _boton(idioma), "url": enlace}] if enlace else [],
        }}]}
    r = send_teams_card(url, tarjeta, estados_ok=(200, 202))
    if not r["ok"]:
        logger.warning("Teams: no salió el envío '%s': %s", titulo, r.get("error"))
    return bool(r["ok"])
