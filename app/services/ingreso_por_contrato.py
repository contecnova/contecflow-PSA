"""Ingreso de los proyectos que no se cobran por horas: precio cerrado y cuota mensual (PENDIENTE 173, 25-12-2026).

Docs: docs/MANUAL_FUNCIONAL.md (Rentabilidad). Lo usa el cálculo único del margen (`margen_de_proyectos`). Antes se les
contaba horas × tarifa: en la demo, 73 de 85 proyectos a precio cerrado tenían más ingreso que su contrato entero.

- **Precio cerrado** (`fixed_price`): importe del contrato × avance. El avance es el de las tareas
  (`evm_service.progresos_por_tareas`), 100 % si está completado o cerrado; nunca pasa del contrato. Se reparte entre los
  días según las horas imputadas, así que la suma de los tramos es lo ganado hasta hoy. Sin importe de contrato, o sin
  tareas de las que deducir el avance, los hitos facturados en su fecha.
- **Cuota mensual** (`recurring_retainer`): la cuota de cada mes, entera, desde el inicio del proyecto hasta hoy o hasta su
  fin, facturada o no. Sin cuota escrita, el contrato entre sus meses previstos.

Los demás (tiempo y materiales, bolsa de horas y todo lo no facturable) siguen por horas:
`profitability_service.partidas_de_ingreso`. Todo en la moneda del proyecto.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import timeutil
from app.core.dinero import a_float
from app.models.imputation import Imputation
from app.models.project import FACTURACION_PRECIO_CERRADO, FACTURACION_RETAINER, TERMINADOS, Project, ProjectStatus
from app.services.evm_service import progresos_por_tareas

#: Con el trabajo entregado, lo ganado es el contrato entero aunque queden tareas sin cerrar.
ENTREGADOS = (ProjectStatus.completed, ProjectStatus.closed)


def _meses(desde: date, hasta: date) -> list[date]:
    """El primer día de cada mes de [`desde`, `hasta`]; el del primero, el propio `desde`."""
    n = (hasta.year - desde.year) * 12 + hasta.month - desde.month
    return [desde if i == 0 else date(desde.year + (desde.month - 1 + i) // 12, (desde.month - 1 + i) % 12 + 1, 1)
            for i in range(n + 1)]


def _inicio(pr: Project) -> Optional[date]:
    return pr.start_date or (pr.created_at.date() if pr.created_at else None)


def cuota_mensual(pr: Project) -> float:
    """La cuota del proyecto; sin ella, su contrato entre los meses previstos (0 si no se puede saber)."""
    if pr.retainer_amount:
        return a_float(pr.retainer_amount)
    inicio = _inicio(pr)
    if not (pr.contract_amount and inicio and pr.end_date_planned and pr.end_date_planned >= inicio):
        return 0.0
    return a_float(pr.contract_amount) / len(_meses(inicio, pr.end_date_planned))


def va_por_contrato(pr: Project) -> bool:
    """¿Su ingreso sale del contrato y no de las horas?"""
    if not pr.is_billable:
        return False
    return pr.billing_type == FACTURACION_PRECIO_CERRADO or (
        pr.billing_type == FACTURACION_RETAINER and cuota_mensual(pr) > 0)


def ingreso_al_cierre(pr: Project, ingreso: float, tipo: float = 1.0) -> float:
    """El ingreso con el que acabará: el contrato, si es a precio cerrado; si no, el de hoy (`ingreso`).

    `ingreso` va en la moneda de la empresa; `tipo` es el cambio de la del proyecto a esa."""
    if va_por_contrato(pr) and pr.billing_type == FACTURACION_PRECIO_CERRADO and pr.contract_amount:
        return a_float(pr.contract_amount) * tipo
    return ingreso


class IngresosPorContrato:
    """Lo que hace falta de una lista de proyectos, leído de una vez (dos consultas, solo si hay precio cerrado)."""

    def __init__(self, db: Session, proyectos: list):
        cerrados = [pr.id for pr in proyectos if va_por_contrato(pr) and pr.billing_type == FACTURACION_PRECIO_CERRADO
                    and pr.contract_amount]
        self.hoy = timeutil.today()
        self.avance = progresos_por_tareas(db, cerrados) if cerrados else {}
        self.horas = {pid: float(h or 0) for pid, h in db.query(Imputation.project_id, func.sum(Imputation.hours)).filter(
            Imputation.project_id.in_(cerrados), Imputation.is_active.is_(True)).group_by(Imputation.project_id)
        } if cerrados else {}

    def partidas(self, pr: Project, imputaciones: list, hitos: list) -> Optional[list[tuple]]:
        """`[(fecha, importe)]` de las imputaciones y los hitos del periodo; None si el proyecto va por horas."""
        if not va_por_contrato(pr):
            return None
        if pr.billing_type == FACTURACION_RETAINER:
            return self._cuotas(pr)
        avance = 100.0 if pr.status in ENTREGADOS else self.avance.get(pr.id)
        if not pr.contract_amount or avance is None:
            return [(m.billed_at, a_float(m.billing_amount)) for m in hitos if m.billed_at]
        ganado = a_float(pr.contract_amount) * min(avance, 100.0) / 100
        horas = self.horas.get(pr.id, 0.0)
        if not horas:   # avance sin horas: no hay con qué repartirlo
            return [(min(pr.end_date_real or pr.end_date_planned or self.hoy, self.hoy), ganado)]
        return [(i.date, ganado * i.hours / horas) for i in imputaciones if i.hours]

    def _cuotas(self, pr: Project) -> list[tuple]:
        inicio = _inicio(pr)
        fin = pr.end_date_real or (pr.end_date_planned if pr.status in TERMINADOS else None) or self.hoy
        if inicio is None or pr.status == ProjectStatus.planning or min(fin, self.hoy) < inicio:
            return []
        cuota = cuota_mensual(pr)
        return [(dia, cuota) for dia in _meses(inicio, min(fin, self.hoy))]
