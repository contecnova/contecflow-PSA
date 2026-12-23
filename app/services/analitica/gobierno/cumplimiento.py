"""Controles del informe de cumplimiento para la analítica conversacional (docs/MOTOR_ANALITICO.md §7, F6).

Tres controles medidos sobre los datos vivos de la empresa (nada fijo en el código):

- `analytics_signed_receipts`: los recibos de los últimos 30 días llevan firma Ed25519 (D8).
- `analytics_metric_certification_sod`: ninguna métrica certificada lo fue por quien la creó (D9) ni sin
  certificador; cuántas hay certificadas, en borrador y retiradas.
- `analytics_question_audit_and_spend`: preguntas auditadas, rechazos, valoraciones negativas, columnas
  sensibles de la capa semántica (se leen solo con su capacidad) y el tope de gasto de IA del motor.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def controles(db, org: str, _control) -> list[dict]:
    from sqlalchemy import func
    from app.models.analitica import (AnaliticaColumna, AnaliticaMetrica, AnaliticaPregunta, AnaliticaRecibo,
                                      AnaliticaValoracion)
    from app.services.analitica.pregunta.limites import ajustes_pregunta, gasto_de_hoy

    desde = datetime.now(timezone.utc) - timedelta(days=30)
    salida: list[dict] = []

    # Recibos firmados (D8)
    recibos = db.query(AnaliticaRecibo).filter(AnaliticaRecibo.organization_id == org,
                                               AnaliticaRecibo.created_at >= desde)
    total = recibos.count()
    sin_firma = recibos.filter(AnaliticaRecibo.firma.is_(None)).count()
    salida.append(_control(
        "analytics_signed_receipts", "pass" if sin_firma == 0 else "attention",
        {"receipts_30d": total, "unsigned_30d": sin_firma,
         "key_ids": sorted(k for (k,) in recibos.with_entities(AnaliticaRecibo.kid).distinct() if k)},
        "analitica_recibos (firma Ed25519, una clave por despliegue: ANALITICA_CLAVE_FIRMA)",
        ("ISO27001 A.8.15", "ISO27001 A.8.24", "SOC2 CC7.2")))

    # Certificación de métricas con separación de funciones (D9)
    m = db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org)
    certificadas = m.filter(AnaliticaMetrica.estado == "certificada")
    autocertificadas = certificadas.filter(AnaliticaMetrica.creada_por.isnot(None),
                                           AnaliticaMetrica.certificada_por == AnaliticaMetrica.creada_por).count()
    sin_certificador = certificadas.filter(AnaliticaMetrica.certificada_por.is_(None),
                                           AnaliticaMetrica.origen != "semilla").count()
    # PENDIENTE 102: las de serie con la definición de fábrica las certifica el producto (sin persona).
    por_el_producto = certificadas.filter(AnaliticaMetrica.certificada_por.is_(None),
                                          AnaliticaMetrica.origen == "semilla").count()
    por_estado = {e: n for e, n in m.with_entities(AnaliticaMetrica.estado, func.count()).group_by(
        AnaliticaMetrica.estado)}
    salida.append(_control(
        "analytics_metric_certification_sod",
        "pass" if autocertificadas == 0 and sin_certificador == 0 else "attention",
        {"metrics_by_state": por_estado, "self_certified": autocertificadas,
         "certified_without_certifier": sin_certificador, "certified_by_product": por_el_producto},
        "analitica_metricas (creada_por, certificada_por, estado)",
        ("ISO27001 A.5.3", "ISO27001 A.8.32", "SOC2 CC8.1", "SOX ITGC")))

    # Auditoría de preguntas, columnas sensibles y gasto de IA
    preguntas = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                                   AnaliticaPregunta.created_at >= desde)
    n_preguntas = preguntas.count()
    rechazos = preguntas.filter(AnaliticaPregunta.estado != "ok").count()
    negativas = db.query(AnaliticaValoracion).filter(AnaliticaValoracion.organization_id == org,
                                                     AnaliticaValoracion.created_at >= desde,
                                                     AnaliticaValoracion.valor < 0).count()
    sensibles = {s: n for s, n in db.query(AnaliticaColumna.sensibilidad, func.count()).filter(
        AnaliticaColumna.organization_id == org,
        AnaliticaColumna.sensibilidad.in_(("personal", "salarial"))).group_by(AnaliticaColumna.sensibilidad)}
    tope = ajustes_pregunta(db, org).gasto_diario
    salida.append(_control(
        "analytics_question_audit_and_spend", "pass" if tope > 0 else "attention",
        {"questions_30d": n_preguntas, "rejected_30d": rechazos, "negative_ratings_30d": negativas,
         "sensitive_columns": sensibles, "ai_daily_cap_usd": tope, "ai_spend_today_usd": round(gasto_de_hoy(db, org), 4)},
        "analitica_preguntas, analitica_valoraciones, analitica_columnas, ai_usage_logs (módulo analitica)",
        ("ISO27001 A.8.15", "ISO27001 A.8.11", "RGPD art. 5.1.f", "RGPD art. 25", "SOC2 CC6.1")))
    return salida
