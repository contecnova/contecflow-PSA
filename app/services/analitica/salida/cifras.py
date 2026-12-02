"""Cifras del periodo para la exportación de BI (02-12-2026: sacadas de la capa API)."""

from __future__ import annotations

from datetime import timezone

from sqlalchemy.orm import Session

from app.core.periodo import Periodo


def cifras_del_periodo(db: Session, p: Periodo) -> dict:
    """Cifras del periodo, por mes, calculadas de la base.

    * ingresos: suma de ``Invoice.total`` por ``issue_date`` (sin borradores ni anuladas);
    * tickets: creados en el periodo; SLA = (tickets − incumplidos) / tickets de cada mes
      (``None`` si ese mes no hubo tickets: no es un 0 %);
    * resolución media: horas entre creación y resolución de los tickets del periodo ya resueltos;
    * proyectos activos: los que están activos ahora (es un estado, no un acumulado).

    La empresa la pone el filtro automático de la sesión (no se repite aquí). Tramos mensuales
    con la agrupación común (``expresion_de_bucket``).
    """
    from sqlalchemy import func

    from app.core.periodo import expresion_de_bucket, filtro_de_periodo
    from app.models.billing_reports import Invoice, InvoiceStatus
    from app.models.project import Project, ProjectStatus
    from app.models.service_desk import Ticket
    from app.models.service_desk._enums import ESTADOS_DE_TICKET_RESUELTOS

    claves = p.claves()
    mes_factura = expresion_de_bucket(db, Invoice.issue_date, p).label("clave")
    ingresos = dict(
        db.query(mes_factura, func.sum(Invoice.total))
        .filter(filtro_de_periodo(Invoice.issue_date, p),
                Invoice.status.notin_([InvoiceStatus.draft, InvoiceStatus.cancelled]))
        .group_by(mes_factura).all()
    )

    tickets_por_mes = {k: 0 for k in claves}
    incumplidos_por_mes = {k: 0 for k in claves}
    horas_de_resolucion = []
    for creado, resuelto, estado, sla in (
        db.query(Ticket.created_at, Ticket.resolved_at, Ticket.status, Ticket.sla_resolution_status)
        .filter(filtro_de_periodo(Ticket.created_at, p)).all()
    ):
        k = p.clave(creado)
        if k not in tickets_por_mes:
            continue
        tickets_por_mes[k] += 1
        if getattr(sla, "value", sla) == "breached":
            incumplidos_por_mes[k] += 1
        if getattr(estado, "value", estado) in ESTADOS_DE_TICKET_RESUELTOS and resuelto and creado:
            r = resuelto if resuelto.tzinfo else resuelto.replace(tzinfo=timezone.utc)
            c = creado if creado.tzinfo else creado.replace(tzinfo=timezone.utc)
            horas_de_resolucion.append((r - c).total_seconds() / 3600)

    revenue = [round(float(ingresos.get(k) or 0), 2) for k in claves]
    abiertos = db.query(func.count(Project.id)).filter(Project.status == ProjectStatus.active).scalar() or 0
    return {
        "labels": [f"{k[5:7]}/{k[:4]}" for k in claves],
        "revenue": revenue,
        "tickets": [tickets_por_mes[k] for k in claves],
        "sla_compliance": [
            round((tickets_por_mes[k] - incumplidos_por_mes[k]) / tickets_por_mes[k], 4) if tickets_por_mes[k] else None
            for k in claves
        ],
        "open_projects": int(abiertos),
        "total_revenue_period": round(sum(revenue), 2),
        "avg_resolution_hours": round(sum(horas_de_resolucion) / len(horas_de_resolucion), 1) if horas_de_resolucion else 0,
    }
