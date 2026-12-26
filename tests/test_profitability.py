"""Tests de rentabilidad — EAC/ETC/CPI y métricas EVM."""

import pytest

from app.core import timeutil
from app.models.bookings import ExchangeRate
from app.models.imputation import Imputation
from app.models.user import User
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

def make_project(client, token):
    r = client.post("/api/v1/projects", json={
        "name":"P EVM","code":"EVM","status":"active",
        "billing_type":"time_material","budget_amount":50000,"billing_rate":120,
    }, headers=auth(token))
    return r.json()["data"]["id"]

def test_profitability_summary(client, admin_token, db):
    res = client.get("/api/v1/profitability/summary", headers=auth(admin_token))
    assert res.status_code == 200
    data = res.json()["data"]
    assert "projects" in data or "summary" in data or isinstance(data, list)

def test_profitability_project_detail(client, pm_token, db):
    pid = make_project(client, pm_token)
    res = client.get(f"/api/v1/profitability/{pid}", headers=auth(pm_token))
    assert res.status_code == 200
    data = res.json()["data"]
    # Verificar que devuelve métricas EVM
    assert "margin_pct" in data
    assert "eac" in data
    assert "cpi" in data
    assert "etc" in data

def test_evm_values_are_numeric(client, pm_token, db):
    pid = make_project(client, pm_token)
    res = client.get(f"/api/v1/profitability/{pid}", headers=auth(pm_token))
    data = res.json()["data"]
    for field in ["eac", "etc", "vac", "margin_pct"]:
        assert isinstance(data.get(field), (int, float, type(None))), f"{field} no es numérico"

def test_profitability_requires_auth(client, db):
    res = client.get("/api/v1/profitability/summary")
    assert res.status_code in (401, 403)


def test_el_coste_ya_esta_en_la_moneda_de_la_empresa_y_no_se_convierte_otra_vez(client, pm_token, db):
    """PENDIENTE 172: `cost_amount` se guarda convertido; con la persona en USD se le aplicaba el tipo otra vez (90)."""
    pid = make_project(client, pm_token)

    dev = db.query(User).filter(User.id == "dev-test-id").first()
    dev.currency = "USD"
    db.add(ExchangeRate(
        from_currency="USD",
        to_currency="EUR",
        rate=0.9,
        effective_date=timeutil.today(),
        source="manual",
    ))
    db.add(Imputation(
        user_id=dev.id,
        task_id=None,
        project_id=pid,
        date=timeutil.today(),
        hours=1.0,
        is_billable=True,
        hourly_rate_snapshot=100.0,
        cost_amount=100.0,
    ))
    db.commit()

    res = client.get(f"/api/v1/profitability/{pid}", headers=auth(pm_token))
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["internal_cost"] == 100.0


def test_drilldowns_exclude_soft_deleted_imputations(client, pm_token, db):
    """get_imputations_by_person/by_day must ignore soft-deleted rows so the
    drill-downs reconcile with the (already-filtered) project totals."""
    from app.services.profitability_service import (
        get_imputations_by_day,
        get_imputations_by_person,
    )

    pid = make_project(client, pm_token)
    dev = db.query(User).filter(User.id == "dev-test-id").first()
    common = dict(user_id=dev.id, task_id=None, project_id=pid, date=timeutil.today(),
                  is_billable=True, hourly_rate_snapshot=50.0)
    db.add(Imputation(hours=4.0, cost_amount=200.0, is_active=True, **common))
    db.add(Imputation(hours=8.0, cost_amount=400.0, is_active=False, **common))  # soft-deleted
    db.commit()

    by_person = get_imputations_by_person(db, pid)
    assert sum(float(r.hours) for r in by_person) == 4.0
    assert sum(float(r.cost) for r in by_person) == 200.0

    by_day = get_imputations_by_day(db, pid)
    assert sum(float(r.hours) for r in by_day) == 4.0
