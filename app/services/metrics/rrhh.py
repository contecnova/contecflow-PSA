"""RRHH metrics: absences_by_type, absences_by_person, absences_by_month."""
from datetime import date
from typing import Optional
from sqlalchemy.orm import Session

from app.models.resources import Absence, AbsenceStatus
from ._registro import register_metric
from app.services.textos_de_salida_etiquetas import Rotulos

# 01-12-2026 (cierre del 12d): el mes se rotulaba con abreviaturas castellanas fijas («Ene 2024»);
# ahora es `AAAA-MM`, como el resto de series mensuales (la interfaz lo pinta en su idioma). Los
# tipos, del catálogo (`ausencia.tipo.*`).
TYPE_LABELS = Rotulos("ausencia.tipo",
                      ("vacation", "sick", "personal", "training", "maternity", "paternity", "other"))


@register_metric("absences_by_month")
def metric_absences_by_month(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Días de ausencia acumulados por mes."""
    monthly = {}
    for a in db.query(Absence).filter(
        Absence.status == AbsenceStatus.approved,
        Absence.start_date.between(d_from, d_to)
    ).all():
        key = a.start_date.strftime("%Y-%m")
        monthly[key] = monthly.get(key, 0) + (a.working_days or 0)

    rows = [
        {"label": k, "value": round(v, 1)}
        for k, v in sorted(monthly.items())
    ]
    return rows, {}
