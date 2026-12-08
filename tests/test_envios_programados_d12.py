"""PENDIENTE 31 (07-12-2026, DUPLICADOS D-12): un solo «¿toca enviar?» y una sola función de envío por canal para
los dos tipos de programa (informes con tipo y programas del generador único). `scheduled_reports_compat` retirado.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"
LUNES_10H30 = datetime(2026, 11, 9, 10, 30, tzinfo=timezone.utc)


def _programa(**k):
    base = dict(id="p", frequency="daily", cron_expression=None, send_hour=None, day_of_week=None,
                day_of_month=None, next_run_at=None, last_run_at=None, created_at=None)
    return SimpleNamespace(**{**base, **k})


def test_no_quedan_copias_de_cuando_ni_de_por_donde():
    definiciones = {"_send_email", "_send_slack", "_send_teams", "_is_schedule_due", "programa_vencido",
                    "parsear_cron", "ultima_hora_del_cron", "_get_next_run"}
    for rel in ("services/scheduled_reports.py", "services/bi_report_delivery_service.py"):
        fuente = (APP / rel).read_text(encoding="utf-8")
        assert not {d for d in definiciones if re.search(rf"^def {d}\(", fuente, re.M)}, rel
    assert not (APP / "services/scheduled_reports_compat.py").exists()


def test_el_cron_da_la_siguiente_hora_que_lo_cumple():
    from app.services.envios_programados import siguiente_hora_del_cron
    assert siguiente_hora_del_cron("0 10 * * *", LUNES_10H30) == datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc)
    assert siguiente_hora_del_cron("*/15 * * * *", LUNES_10H30) == datetime(2026, 11, 9, 10, 45, tzinfo=timezone.utc)
    assert siguiente_hora_del_cron("0 9 * * 5", LUNES_10H30) == datetime(2026, 11, 13, 9, 0, tzinfo=timezone.utc)


def test_cada_hora_en_punto_sin_deriva():
    from app.services.envios_programados import proxima_ejecucion
    assert proxima_ejecucion(_programa(frequency="hourly"), LUNES_10H30) == datetime(2026, 11, 9, 11, 0,
                                                                                     tzinfo=timezone.utc)


def test_vencido_una_sola_decision():
    from app.services.envios_programados import vencido
    assert vencido(_programa(), LUNES_10H30)                                          # nunca se envió
    assert not vencido(_programa(next_run_at=LUNES_10H30 + timedelta(minutes=1)), LUNES_10H30)
    assert vencido(_programa(next_run_at=LUNES_10H30), LUNES_10H30)
    # Sin próxima guardada: desde el último envío, con la programación de ahora (ni se pierde ni se repite).
    assert not vencido(_programa(last_run_at=LUNES_10H30 - timedelta(hours=2)), LUNES_10H30)   # daily 08:00 ya hecho
    assert vencido(_programa(last_run_at=LUNES_10H30 - timedelta(days=1)), LUNES_10H30)
    # Con cron y sin envíos: desde el alta (no al crearlo).
    assert not vencido(_programa(cron_expression="0 12 * * *", created_at=LUNES_10H30 - timedelta(hours=1)),
                       LUNES_10H30)
    assert vencido(_programa(cron_expression="0 10 * * *", created_at=LUNES_10H30 - timedelta(hours=1)),
                   LUNES_10H30)


def test_el_boton_de_slack_y_teams_va_en_el_idioma():
    from app.services.textos_de_salida import texto
    assert {texto("programado.ver_informe", i) for i in ("es", "en", "zh")} == {"Ver informe", "View report", "查看报告"}
    fuente = (APP / "services/envios_programados.py").read_text(encoding="utf-8")
    assert '"Ver informe"' not in fuente


def test_el_motor_guarda_la_proxima_de_los_programas_del_generador(db, monkeypatch):
    from app.models.billing_reports import ScheduledReport
    from app.services import bi_report_delivery_service as entregas
    from app.services import scheduled_reports as sr
    fila = ScheduledReport(name="BI", organization_id="1", report_type=sr.TIPO_INFORME, frequency="daily",
                           is_active=True, informe_clave="x", channels="[]", recipients="[]")
    db.add(fila)
    db.commit()
    llamadas = []
    monkeypatch.setattr(entregas, "ejecutar_programa", lambda d, f: (llamadas.append(f.id), {"ok": True})[1])
    ahora = datetime(2026, 12, 7, 9, 30, tzinfo=timezone.utc)
    assert sr._ejecutar_programas_de_informe(db, ahora) == (1, 0)
    db.commit()
    assert fila.next_run_at is not None and fila.next_run_at.replace(tzinfo=timezone.utc) > ahora
    assert sr._ejecutar_programas_de_informe(db, ahora + timedelta(minutes=30)) == (0, 0)   # no repite
    assert llamadas == [fila.id]
