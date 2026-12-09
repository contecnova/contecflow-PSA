"""PENDIENTE 55 [A1] (rendimiento, 09-12-2026): pantallas cuyas consultas crecían con el número de personas.

Medido con `scripts/datos_de_volumen.py barrido` en PostgreSQL con 25 personas (docs/auditoria/55_RENDIMIENTO.md):
`/absences/balances` hacía 414 consultas (unas 16 por persona). Aquí no se miden tiempos (frágiles): se cuenta que las
consultas de la ruta NO crecen al añadir personas, y que el cálculo en lote da lo mismo que el de una en una.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from app.core import consultas_por_peticion as cpp
from app.core import timeutil
from app.models.resources import Absence, AbsenceStatus
from app.models.user import User, UserRole, UserStatus
from tests.conftest import HASH_DE_PRUEBA, auth, engine

ORG = "1"


@pytest.fixture()
def contador():
    cpp.registrar_motor(engine)   # el motor de los tests (en producción lo registra app/db/session.py)
    return cpp


def _consultas(client, token, ruta) -> int:
    from app.core.metrics import http_db_queries
    h = http_db_queries.labels(method="GET", route=ruta.split("?")[0])
    antes = h._sum.get()
    r = client.get(ruta, headers=auth(token))
    assert r.status_code == 200, r.text[:300]
    return int(h._sum.get() - antes)


def _proyecto(db) -> str:
    from app.models.project import Project, ProjectStatus, ProjectType
    if db.get(Project, "p-rend55") is None:
        db.add(Project(id="p-rend55", code="P-REND55", name="Rendimiento", status=ProjectStatus.active,
                       project_type=ProjectType.consulting, organization_id=ORG))
        db.flush()
    return "p-rend55"


def _personas(db, prefijo: str, n: int) -> list[User]:
    salida = []
    for i in range(n):
        uid = f"{prefijo}-{i}"
        u = User(id=uid, username=uid, email=f"{uid}@t.es", full_name=f"{prefijo.title()} {i}", role=UserRole.employee,
                 status=UserStatus.active, is_active=True, hashed_password=HASH_DE_PRUEBA, organization_id=ORG,
                 team="Soporte", weekly_capacity_hours=40.0)
        db.add(u)
        salida.append(u)
    db.commit()
    return salida


#: Rutas de listas de personas medidas en el barrido (consultas con 25 personas, antes → después).
RUTAS_POR_PERSONA = (
    "/api/v1/absences/balances",            # 414 → 29
    "/api/v1/resources/availability-matrix",  # 412 → 28
    "/api/v1/resources/forecast",           # 412 → 28
    "/api/v1/resources/load-scoring",       # 112 → 16
    "/api/v1/resources/team-health",        # 112 → 16
    "/api/v1/resources/burnout-risk",       # 376 → 14
    "/api/v1/users/load",                   # 293 → 29
    "/api/v1/users",                        # 60 → 12
    "/api/v1/users/with-rates",             # 59 → 11
    "/api/v1/advanced-config/vacation-balances",  # 84 → 12
)


@pytest.mark.parametrize("ruta", RUTAS_POR_PERSONA)
def test_las_consultas_no_crecen_con_las_personas(client, db, admin_token, contador, ruta):
    from app.models.imputation import Imputation
    _personas(db, "pocas", 2)
    _consultas(client, admin_token, ruta)   # calienta cachés (ajustes, tipos de sistema)
    con_pocas = _consultas(client, admin_token, ruta)
    muchas = _personas(db, "muchas", 8)
    # Con horas imputadas (el riesgo de agotamiento traduce sus factores al idioma de cada persona).
    proyecto = _proyecto(db)
    for i, p in enumerate(muchas):
        db.add(Imputation(id=str(uuid.uuid4()), user_id=p.id, project_id=proyecto, date=timeutil.today() - timedelta(days=i % 7),
                          hours=10 + i, organization_id=ORG, description="x"))
    db.commit()
    con_muchas = _consultas(client, admin_token, ruta)
    assert con_muchas <= con_pocas, f"{ruta}: {con_pocas} consultas con 2 personas y {con_muchas} con 8 más"


def test_disponibilidad_en_lote_foto_plan_e_imputado(db):
    """`get_users_availability` (en lote) da lo de siempre: la foto de la semana si la hay; si no, plan + imputado."""
    from app.db.session import publicar_contexto_de_tenant
    from app.models.financial import CapacityPlan
    from app.models.imputation import Imputation
    from app.models.resources import ResourceUtilizationSnapshot
    from app.services.resource_analytics import ResourceAnalyticsService as R

    a, b, c = _personas(db, "disp", 3)
    publicar_contexto_de_tenant(db, db.query(User).filter(User.id == "admin-test-id").first())
    semana = R.get_week_iso(timeutil.today())
    lunes, _ = R.get_week_date_range(semana)
    db.add(ResourceUtilizationSnapshot(user_id=a.id, week_iso=semana, planned_hours=5, actual_hours=7,
                                       billable_hours=6, utilization_pct=30, billable_pct=85, organization_id=ORG))
    db.add(CapacityPlan(id=str(uuid.uuid4()), user_id=b.id, week_start=lunes, planned_hours=12, organization_id=ORG))
    proyecto = _proyecto(db)
    db.add(Imputation(id=str(uuid.uuid4()), user_id=b.id, project_id=proyecto, date=lunes, hours=4, is_billable=True, organization_id=ORG,
                      description="x"))
    db.add(Imputation(id=str(uuid.uuid4()), user_id=b.id, project_id=proyecto, date=lunes, hours=2, is_billable=False, organization_id=ORG,
                      description="x"))
    db.commit()
    r = R.get_users_availability(db, [a.id, b.id, c.id, "no-existe"], semana)
    assert set(r) == {a.id, b.id, c.id}
    assert (r[a.id]["planned_hours"], r[a.id]["actual_hours"], r[a.id]["billable_hours"]) == (5, 7, 6)
    assert (r[b.id]["planned_hours"], r[b.id]["actual_hours"], r[b.id]["billable_hours"]) == (12, 6, 4)
    assert (r[c.id]["planned_hours"], r[c.id]["actual_hours"]) == (0, 0)
    assert r[b.id]["load_pct"] == round(18 / 40 * 100, 2) and r[b.id]["available_hours"] == 22
    assert R.get_user_availability(db, b.id, semana) == r[b.id]


def test_saldos_en_lote_iguales_que_de_uno_en_uno(client, db, admin_token):
    """Lo que devuelve la pantalla (en lote) es lo mismo que el saldo de cada persona calculado solo."""
    from app.db.session import publicar_contexto_de_tenant
    from app.models.advanced_config import UserVacationBalance
    from app.models.horario import MovimientoDeSaldo
    from app.services.ausencias import catalogo, saldos

    personas = _personas(db, "lote", 3)
    publicar_contexto_de_tenant(db, db.query(User).filter(User.id == "admin-test-id").first())
    vac = catalogo.tipo_por_clave(db, "vacation")
    hoy = timeutil.today()
    db.add(UserVacationBalance(id=str(uuid.uuid4()), organization_id=ORG, user_id=personas[0].id, year=hoy.year,
                               days_entitled=30, days_carried_over=2))
    db.add(MovimientoDeSaldo(id=str(uuid.uuid4()), organization_id=ORG, user_id=personas[1].id,
                             saldo_clave="vacaciones", fecha=date(hoy.year, 1, 2), cantidad=3, unidad="dias",
                             origen="manual"))
    dia = date(hoy.year, 2, 3)
    db.add(Absence(id=str(uuid.uuid4()), organization_id=ORG, user_id=personas[2].id, type="vacation",
                   absence_type_id=vac.id, start_date=dia, end_date=dia + timedelta(days=1), working_days=2, amount=2,
                   unit="dias", status=AbsenceStatus.approved, is_active=True))
    db.commit()

    r = client.get("/api/v1/absences/balances", headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    en_lote = {f["user_id"]: f["saldos"] for f in r.json()["data"]}
    import json
    for p in personas:
        solo = json.loads(json.dumps(saldos.todos(db, p.id, hoy), default=str))
        assert en_lote[p.id] == solo, p.id
    # Los tres casos llegan de verdad al saldo (si no, la comparación no probaría nada).
    vac_de = {p.id: next(s for s in en_lote[p.id] if s["saldo"] == "vacaciones") for p in personas}
    assert vac_de[personas[0].id]["derecho"] == 30
    assert vac_de[personas[1].id]["restante"] > vac_de[personas[2].id]["restante"]


def test_salud_de_cartera_no_crece_con_los_proyectos(db, monkeypatch):
    """`/analytics/olap/portfolio-health` (respaldo en la base): 133 → 16 consultas con 40 proyectos. Ese respaldo abre
    su propia sesión (`SessionLocal`), que en los tests apunta a otra base: se le da la de los tests."""
    from sqlalchemy import event

    from app.models.project import Project, ProjectStatus, ProjectType
    from app.services.olap import query_engine
    from tests.conftest import TestSession
    monkeypatch.setattr("app.db.session.SessionLocal", TestSession)
    n = [0]

    def contar(*_a):
        n[0] += 1
    event.listen(engine, "before_cursor_execute", contar)

    def proyectos(prefijo, cuantos):
        for i in range(cuantos):
            db.add(Project(id=f"{prefijo}-{i}", code=f"{prefijo.upper()}-{i}", name=f"{prefijo} {i}",
                           status=ProjectStatus.active, project_type=ProjectType.consulting, organization_id=ORG))
        db.commit()

    def consultas() -> tuple[int, int]:
        n[0] = 0
        filas = query_engine.get_portfolio_health(ORG)
        return n[0], len(filas)

    try:
        proyectos("cartera-a", 2)
        con_pocos, filas_pocos = consultas()
        proyectos("cartera-b", 6)
        con_muchos, filas_muchos = consultas()
    finally:
        event.remove(engine, "before_cursor_execute", contar)
    assert filas_muchos == filas_pocos + 6 > 6
    assert con_muchos <= con_pocos, f"{con_pocos} consultas con {filas_pocos} proyectos y {con_muchos} con {filas_muchos}"


def test_riesgo_de_desvio_en_lote(client, db, admin_token, monkeypatch):
    """`POST /predictions/overrun-risk` con `project_ids`: una predicción por proyecto en una sola petición (la lista
    de proyectos hacía 40 peticiones en una página de 40), con tope `PREDICTIONS_BATCH_MAX` y sin salirse de la
    empresa (un proyecto de otra empresa sale como «no se puede predecir», igual que pedido suelto)."""
    from app.core.config import settings
    from app.models.project import Project, ProjectStatus, ProjectType
    from tests.conftest import organizaciones
    organizaciones(db, "2")
    for pid, org in (("lote-1", ORG), ("lote-2", ORG), ("lote-ajeno", "2")):
        db.add(Project(id=pid, code=pid.upper(), name=pid, status=ProjectStatus.active,
                       project_type=ProjectType.consulting, organization_id=org))
    db.commit()
    ruta = "/api/v1/predictions/overrun-risk"
    suelto = client.post(ruta, json={"project_id": "lote-1"}, headers=auth(admin_token)).json()["data"]
    r = client.post(ruta, json={"project_ids": ["lote-1", "lote-2", "lote-1", "lote-ajeno"]}, headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    items = r.json()["data"]["items"]
    assert list(items) == ["lote-1", "lote-2", "lote-ajeno"]
    assert items["lote-1"] == suelto
    assert items["lote-ajeno"]["can_predict"] is False and items["lote-ajeno"]["risk_level"] == "unknown"
    monkeypatch.setattr(settings, "PREDICTIONS_BATCH_MAX", 1)
    r = client.post(ruta, json={"project_ids": ["lote-1", "lote-2"]}, headers=auth(admin_token))
    assert list(r.json()["data"]["items"]) == ["lote-1"]


def test_saldos_de_vacaciones_en_lote_cuentan_lo_de_cada_persona(client, db, admin_token):
    from app.models.advanced_config import UserVacationBalance
    from app.models.resources import AbsenceType
    a, b = _personas(db, "vac", 2)
    anio = timeutil.today().year
    db.add(UserVacationBalance(id=str(uuid.uuid4()), organization_id=ORG, user_id=a.id, year=anio, days_entitled=25,
                               days_carried_over=3))
    for persona, estado, dias in ((a, AbsenceStatus.approved, 2), (a, AbsenceStatus.pending, 1),
                                  (b, AbsenceStatus.approved, 4)):
        dia = date(anio, 3, 2)
        db.add(Absence(id=str(uuid.uuid4()), organization_id=ORG, user_id=persona.id, type=AbsenceType.vacation,
                       start_date=dia, end_date=dia, working_days=dias, amount=dias, unit="dias", status=estado,
                       is_active=True))
    db.commit()
    r = client.get(f"/api/v1/advanced-config/vacation-balances?year={anio}", headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    filas = {f["user_id"]: f for f in (r.json().get("items") or r.json().get("data"))}
    assert (filas[a.id]["days_entitled"], filas[a.id]["days_taken"], filas[a.id]["days_pending"],
            filas[a.id]["days_remaining"], filas[a.id]["days_carried_over"]) == (25, 2, 1, 22, 3)
    assert (filas[b.id]["days_taken"], filas[b.id]["days_pending"]) == (4, 0)
