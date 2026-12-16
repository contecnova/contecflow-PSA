"""Presupuestos por lotes (PENDIENTE 86, 16-12-2026).

Con la demo de 10 años, la lista de un ejercicio hacía de 7.283 a 30.748 consultas: cada presupuesto leía por su
cuenta todo lo imputado, gastado y facturado. Docs: docs/PRESUPUESTOS_Y_DIVISAS.md y docs/RENDIMIENTO.md.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import event

from app.models.ai_providers import AIUsageLog
from app.models.bookings import ExchangeRate
from app.models.expenses import Expense, ExpenseStatus
from app.models.imputation import Imputation
from app.models.mfa import Budget
from app.models.project import Project, ProjectStatus, ProjectType
from app.models.user import User
from app.services import budgets_service, presupuestos_seguir
from app.services.presupuestos_real import RealEnLote
from tests.conftest import auth

URL = "/api/v1/budgets"


def _sembrar(db, cuantos: int, desde: int = 0) -> None:
    """Proyectos con presupuesto que empieza a mitad de mes, horas, uso de IA con y sin proyecto y un gasto."""
    pm = db.query(User).filter(User.username == "pm_test").one()
    for i in range(desde, desde + cuantos):
        pid = f"p-lote{i}"
        db.add(Project(id=pid, code=pid.upper(), name=pid, status=ProjectStatus.active,
                       project_type=ProjectType.development, organization_id="1"))
        db.flush()
        db.add(Budget(name=f"Lote {i:02d}", year=2026, ambito="proyecto", project_id=pid, currency="EUR", version=1,
                      estado="aprobado", organization_id="1", periodo_desde=date(2026, 1, 5 + i), periodo_hasta=date(2026, 6, 30)))
        for dia in (2, 20):
            db.add(Imputation(user_id=pm.id, project_id=pid, date=date(2026, 1, dia), hours=1 + i, cost_amount=10.005,
                              organization_id="1"))
        for proyecto, dia in ((pid, 21), (None, 3), (None, 22)):
            db.add(AIUsageLog(organization_id="1", module="m", model="m", cost_usd=1.5, user_id=pm.id,
                              project_id=proyecto, created_at=datetime(2026, 1, dia, 10, tzinfo=timezone.utc)))
        db.add(Expense(code=f"L{i}", user_id=pm.id, project_id=pid, category="meals", description="x", amount=20,
                       expense_date=date(2026, 2, 3), status=ExpenseStatus.approved, organization_id="1"))
    db.commit()


@pytest.fixture
def datos(db):
    db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=0.8, effective_date=date(2026, 1, 1), source="ecb"))
    pm = db.query(User).filter(User.username == "pm_test").one()
    pm.department = "Consultoría"
    db.add(Budget(name="Departamento", year=2026, ambito="departamento", department="Consultoría", currency="EUR",
                  version=1, estado="aprobado", organization_id="1", periodo_desde=date(2026, 1, 1), periodo_hasta=date(2026, 12, 31)))
    _sembrar(db, 2)
    return db


def _consultas(db, hacer) -> int:
    n: list = []
    contar = lambda *a: n.append(1)  # noqa: E731
    db.expire_all()
    event.listen(db.get_bind(), "before_cursor_execute", contar)
    try:
        hacer()
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", contar)
    return len(n)


@pytest.mark.parametrize("pantalla", [
    lambda db: budgets_service.listar(db, None, year=2026),
    lambda db: budgets_service.resumen(db, None, 2026),
    lambda db: presupuestos_seguir.cuadro(db, None, 2026),
], ids=["lista", "resumen", "cuadro"])
def test_EL_HALLAZGO_las_consultas_no_crecen_con_los_presupuestos(datos, pantalla):
    pantalla(datos)     # ajustes en su caché
    con_dos = _consultas(datos, lambda: pantalla(datos))
    _sembrar(datos, 6, desde=2)
    con_ocho = _consultas(datos, lambda: pantalla(datos))
    assert con_ocho <= con_dos, (con_dos, con_ocho)
    assert con_ocho <= 35


def test_el_lote_da_las_mismas_cifras_que_uno_a_uno_aunque_el_periodo_empiece_a_mitad_de_mes(datos):
    presupuestos = datos.query(Budget).order_by(Budget.name).all()
    lote = RealEnLote(datos, presupuestos)
    juntos = {b.name: lote.real(b) for b in presupuestos}
    assert juntos == {b.name: RealEnLote(datos, [b]).real(b) for b in presupuestos}
    # «Lote 00» empieza el día 5: cuentan las horas del 20 (1 de las 3 de la persona desde ese día), su uso de IA
    # (1,5 USD) y un tercio de los 2 usos sin proyecto del 22, al 0,8.
    enero = juntos["Lote 00"]["2026-01"]
    assert enero["personal"] == pytest.approx(10.0, abs=0.011)
    assert enero["ia"] == pytest.approx((1.5 + 3.0 / 3) * 0.8, abs=0.005)
    assert juntos["Departamento"]["2026-01"]["ia"] == pytest.approx(1.5 * 6 * 0.8)


def test_los_selectores_piden_los_nombres_sin_calcular_nada(client, datos, admin_token):
    datos.add(Budget(name="Lote 00", year=2026, ambito="proyecto", project_id="p-lote0", currency="EUR", version=2,
                     estado="borrador", organization_id="1",
                     origen_id=datos.query(Budget.id).filter(Budget.name == "Lote 00").scalar()))
    datos.commit()
    filas = client.get(f"{URL}/names", headers=auth(admin_token)).json()["items"]
    assert [(f["name"], f["version"]) for f in filas] == [("Departamento", 1), ("Lote 00", 2), ("Lote 01", 1)]
    assert _consultas(datos, lambda: budgets_service.nombres_de_vigentes(datos)) == 1
    del_proyecto = client.get(f"{URL}?project_id=p-lote1", headers=auth(admin_token)).json()["items"]
    assert [f["name"] for f in del_proyecto] == ["Lote 01"]


def test_la_lista_guardada_se_rehace_al_confirmar_un_cambio(client, datos, admin_token):
    def total():
        filas = client.get(f"{URL}?year=2026", headers=auth(admin_token)).json()["items"]
        return next(f["total_real"] for f in filas if f["name"] == "Lote 00")
    antes = total()
    assert total() == antes
    datos.add(Expense(code="NUEVO", user_id=datos.query(User).filter(User.username == "pm_test").one().id,
                      project_id="p-lote0", category="meals", description="x", amount=100,
                      expense_date=date(2026, 2, 4), status=ExpenseStatus.approved, organization_id="1"))
    datos.commit()
    assert total() == pytest.approx(antes + 100)
