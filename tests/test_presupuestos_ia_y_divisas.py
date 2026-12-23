"""La IA y las herramientas como coste en presupuestos y los tipos del BCE (PENDIENTE 77, 13-12-2026).

Docs: docs/PRESUPUESTOS_Y_DIVISAS.md. Antes: el uso de IA no tenía proyecto ni contaba en ningún presupuesto,
una suscripción en dólares se presupuestaba como si fueran euros, las licencias de ALM solo eran «comprometido»
(un mes pasado sin factura no era real de nada) y del BCE solo se descargaba el día.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.models.ai_providers import AIUsageLog
from app.models.bookings import ExchangeRate
from app.models.imputation import Imputation
from app.models.project import Project, ProjectStatus, ProjectType
from app.models.user import User
from tests.conftest import auth

URL = "/api/v1/budgets"


@pytest.fixture
def proyecto(db):
    for pid in ("p-ia1", "p-ia2"):
        db.add(Project(id=pid, code=pid.upper(), name=pid, status=ProjectStatus.active,
                       project_type=ProjectType.development, organization_id="1"))
    db.commit()
    return "p-ia1"


@pytest.fixture
def junio(monkeypatch):
    """Hoy es el 15-06-2026: enero-mayo ya pasaron."""
    from app.core import timeutil
    monkeypatch.setattr(timeutil, "today", lambda: date(2026, 6, 15))


def _crear(client, token, **campos):
    cuerpo = {"name": "Producto con IA", "ambito": "proyecto", "project_id": "p-ia1", "currency": "EUR",
              "periodo_desde": "2026-01-01", "periodo_hasta": "2026-06-01", **campos}
    r = client.post(URL, headers=auth(token), json=cuerpo)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _uso(db, coste, dia, proyecto=None, usuario=None, modulo="claude_code"):
    db.add(AIUsageLog(organization_id="1", module=modulo, model="m", cost_usd=coste, user_id=usuario,
                      project_id=proyecto, created_at=datetime(dia.year, dia.month, dia.day, 10, tzinfo=timezone.utc)))


def _fila(d, tipo):
    return next(x for x in d["informe"]["por_tipo"] if x["tipo"] == tipo)


def test_EL_HALLAZGO_el_uso_de_ia_del_proyecto_es_real_de_la_partida_ia_al_tipo_de_su_dia(client, db, admin_token,
                                                                                         proyecto, junio):
    db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=0.5, effective_date=date(2026, 1, 1), source="ecb"))
    db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=0.8, effective_date=date(2026, 3, 1), source="ecb"))
    _uso(db, 10, date(2026, 2, 3), proyecto)        # 10 USD × 0,5 (tipo de febrero)
    _uso(db, 10, date(2026, 3, 3), proyecto)        # 10 USD × 0,8 (tipo de marzo)
    _uso(db, 99, date(2026, 3, 3), "p-ia2")         # de otro proyecto: no
    db.commit()
    b = _crear(client, admin_token)
    r = client.post(f"{URL}/{b['id']}/lines", headers=auth(admin_token),
                    json={"tipo": "ia", "descripcion": "Asiento", "unidades": 1, "precio_unitario": 10,
                          "moneda": "usd", "recurrencia": "mensual"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    linea = d["lineas"][0]
    assert linea["moneda"] == "USD" and linea["meses"]["2026-01"] == 5.0 and linea["meses"]["2026-03"] == 8.0
    ia = _fila(d, "ia")
    assert ia["real"] == pytest.approx(13.0) and ia["semaforo"] in ("success", "warning", "danger")
    desglose = d["informe"]["ia_y_herramientas"]
    assert desglose["tipo_ia"] == "ia" and desglose["ia"]["peticiones"] == 2
    assert desglose["ia"]["por_agente"][0]["agente"] == "claude_code"
    assert next(m for m in desglose["ia"]["meses"] if m["mes"] == "2026-03")["real"] == 8.0


def test_el_uso_sin_proyecto_se_reparte_por_horas_del_mes_o_no_se_reparte(client, db, admin_token, proyecto, junio):
    from app.services import settings_service
    pm = db.query(User).filter(User.username == "pm_test").one()
    for pid, horas in (("p-ia1", 6), ("p-ia2", 2)):
        db.add(Imputation(user_id=pm.id, project_id=pid, date=date(2026, 2, 2), hours=horas, organization_id="1"))
    _uso(db, 100, date(2026, 2, 10), None, pm.id)   # sin proyecto: 3/4 al p-ia1
    db.commit()
    b = _crear(client, admin_token)
    d = client.get(f"{URL}/{b['id']}", headers=auth(admin_token)).json()["data"]
    assert _fila(d, "ia")["real"] == pytest.approx(75.0)
    settings_service.set_runtime_value(db, "presupuestos", "BUDGET_AI_UNATTRIBUTED_RULE", "ninguno", "1")
    d = client.get(f"{URL}/{b['id']}", headers=auth(admin_token)).json()["data"]
    assert not any(x["tipo"] == "ia" for x in d["informe"]["por_tipo"])


def test_alm_pasado_es_real_y_cada_licencia_en_su_partida(client, db, admin_token, proyecto, junio):
    from app.models.alm import ALMLicense, LicenseType
    db.add(ALMLicense(name="Asiento de IA", type=LicenseType.named, annual_cost=1200, purchase_date=date(2026, 1, 1),
                      project_id="p-ia1", organization_id="1", partida_presupuesto="ia"))
    db.add(ALMLicense(name="Repositorio", type=LicenseType.named, annual_cost=365, purchase_date=date(2026, 1, 1),
                      project_id="p-ia1", organization_id="1"))
    db.commit()
    b = _crear(client, admin_token)
    d = client.get(f"{URL}/{b['id']}", headers=auth(admin_token)).json()["data"]
    dias = (date(2026, 6, 1) - date(2026, 1, 1)).days        # enero-mayo, ya pasados
    assert _fila(d, "ia")["real"] == pytest.approx(1200 * dias / 365, abs=0.05)
    assert _fila(d, "herramientas")["real"] == pytest.approx(365 * dias / 365, abs=0.05)
    recursos = d["informe"]["ia_y_herramientas"]["herramientas"]["recursos"]
    assert {r["nombre"]: r["partida"] for r in recursos} == {"Asiento de IA": "ia", "Repositorio": "herramientas"}


def test_una_plantilla_nueva_trae_ia_y_herramientas(client, admin_token):
    r = client.post("/api/v1/budget-templates", headers=auth(admin_token),
                    json={"nombre": "Producto", "partidas": [{"tipo": "personal", "descripcion": "Equipo", "importe": 100}]})
    assert r.status_code == 200, r.text
    assert [p["tipo"] for p in r.json()["data"]["partidas"]] == ["personal", "ia", "herramientas"]


# ── BCE ──────────────────────────────────────────────────────────────────────

_HISTORICO = b"""<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
  <Cube>
    <Cube time="2026-04-15"><Cube currency="USD" rate="1.25"/><Cube currency="GBP" rate="0.5"/></Cube>
    <Cube time="2026-04-14"><Cube currency="USD" rate="1.20"/><Cube currency="GBP" rate="0"/></Cube>
    <Cube time="2019-01-02"><Cube currency="USD" rate="1.10"/></Cube>
  </Cube>
</gesmes:Envelope>"""


def _bce(contenido):
    respuesta = MagicMock(content=contenido, raise_for_status=MagicMock())
    cliente = MagicMock(get=MagicMock(return_value=respuesta))
    cliente.__enter__ = MagicMock(return_value=cliente)
    cliente.__exit__ = MagicMock(return_value=False)
    return patch("app.services.exchange_rate_service.httpx.Client", return_value=cliente)


def test_historico_del_bce_idempotente_desde_una_fecha_y_tipo_de_cada_dia(db):
    from app.services.currency_rates_service import tipo_de_cambio as get_rate   # PENDIENTE 129: el resolutor único
    from app.services.exchange_rate_service import cargar_historico_bce
    with _bce(_HISTORICO):
        r = cargar_historico_bce(db, desde="2026-01-01")
    # 2 días; 15-04: EUR→EUR, USD y GBP en los dos sentidos (5); 14-04: EUR→EUR y USD (3; GBP 0 no vale)
    assert (r["ok"], r["dias"], r["insertados"], r["desde"]) == (True, 2, 8, "2026-04-14")
    with _bce(_HISTORICO):
        assert cargar_historico_bce(db, desde="2026-01-01")["insertados"] == 0
    assert get_rate(db, "EUR", "USD", date(2026, 4, 14)) == pytest.approx(1.20)
    assert get_rate(db, "USD", "EUR", date(2026, 4, 15)) == pytest.approx(0.8)


def test_divisas_estado_aviso_de_tipos_antiguos_tabla_y_guardas(client, db, admin_token, dev_token, monkeypatch):
    from app.core import timeutil
    monkeypatch.setattr(timeutil, "today", lambda: date(2026, 4, 30))
    with _bce(_HISTORICO):
        from app.services.exchange_rate_service import cargar_historico_bce
        cargar_historico_bce(db, desde="2026-01-01")
    e = client.get("/api/v1/currency/estado", headers=auth(admin_token)).json()["data"]
    assert (e["ultima_fecha"], e["dias_sin_actualizar"], e["antiguos"], e["monedas"]) == ("2026-04-15", 15, True, 3)
    t = client.get("/api/v1/currency/tipos", headers=auth(admin_token), params={"q": "gbp"}).json()["data"]
    assert t["total"] == 2 and {f["de"] + f["a"] for f in t["items"]} == {"EURGBP", "GBPEUR"}
    t = client.get("/api/v1/currency/tipos", headers=auth(admin_token), params={"q": "2026-04-14"}).json()["data"]
    assert t["total"] == 3
    assert client.post("/api/v1/currency/cargar-historico", headers=auth(dev_token)).status_code == 403
