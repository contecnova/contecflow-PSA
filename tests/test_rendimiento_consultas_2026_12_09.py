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


def test_saldos_de_personas_no_crecen_con_las_personas(client, db, admin_token, contador):
    _personas(db, "pocas", 2)
    _consultas(client, admin_token, "/api/v1/absences/balances")   # calienta cachés (ajustes, tipos de sistema)
    con_pocas = _consultas(client, admin_token, "/api/v1/absences/balances")
    _personas(db, "muchas", 8)
    con_muchas = _consultas(client, admin_token, "/api/v1/absences/balances")
    assert con_muchas == con_pocas, f"{con_pocas} consultas con pocas personas y {con_muchas} con 8 más"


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
