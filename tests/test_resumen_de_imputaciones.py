"""PENDIENTE 79, pieza 2 (13-12-2026): el resumen mensual de imputaciones da las MISMAS cifras que el cálculo en
vivo (coste de personal con varias monedas, personas, horas y coste de la lista de proyectos) y sigue dándolas
tras tocar una imputación de un mes cerrado o un tipo de cambio antiguo, sin rehacer a mano.
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest

from app.core import timeutil
from app.core.config import settings
from app.db.resumen_de_imputaciones import mes_actual
from app.models.bookings import ExchangeRate
from app.models.imputation import Imputation
from app.models.project import Project
from app.models.resumen_de_imputaciones import (
    ResumenImputacionEstado,
    ResumenImputacionMes,
    ResumenImputacionTotal,
)
from app.models.user import User
from app.services import resumen_de_imputaciones as resumen
from tests.test_presupuestos_2026_11 import proyecto  # noqa: F401  (fixture: p-b1 y p-b2 de la empresa "1")


pytestmark = pytest.mark.usefixtures("reloj_fijo")


MARZO, MAYO = date(2026, 3, 2), date(2026, 5, 4)


def _imputar(db, uid, pid, dia, horas, coste=None, tarifa=None):
    imp = Imputation(id=str(uuid.uuid4()), user_id=uid, project_id=pid, date=dia, hours=horas, cost_amount=coste,
                     hourly_rate_snapshot=tarifa, organization_id="1", description="horas")
    db.add(imp)
    return imp


def _datos(db):
    """pm en USD imputa a p-b1 (EUR) en marzo, mayo y hoy; dev (sin moneda) a p-b2 con tarifa de la foto."""
    pm = db.query(User).filter(User.username == "pm_test").one()
    dev = db.query(User).filter(User.username == "dev_test").one()
    pm.currency = "USD"
    db.get(Project, "p-b1").currency = "EUR"
    marzo = _imputar(db, pm.id, "p-b1", MARZO, 10, coste=500)
    _imputar(db, pm.id, "p-b1", MAYO, 4, coste=200)
    _imputar(db, pm.id, "p-b1", timeutil.today(), 2, coste=100)
    _imputar(db, dev.id, "p-b2", MARZO, 8, tarifa=30)
    _imputar(db, dev.id, "p-b2", timeutil.today(), 1, tarifa=30)
    db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=0.9, effective_date=date(2026, 1, 1)))
    db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=0.8, effective_date=date(2026, 5, 1)))
    db.commit()
    return marzo


def _cifras(db, monkeypatch, activo: bool):
    from app.services.margen_de_proyectos import costes_y_equipos_en_bloque
    from app.services.project_service import ProjectService
    monkeypatch.setattr(settings, "RESUMEN_IMPUTACIONES_ACTIVO", activo)
    db.info.pop("resumen_imputaciones_frontera", None)
    proyectos = db.query(Project).filter(Project.id.in_(["p-b1", "p-b2"])).order_by(Project.id).all()
    costes, equipos = costes_y_equipos_en_bloque(db, proyectos)
    lista = ProjectService(db).enrich_batch([p.id for p in proyectos])
    horas = {pid: (round(m["total_hours_spent"], 6), round(m["total_cost_spent"], 6), m["team_size"])
             for pid, m in lista.items()}
    return {k: round(v, 6) for k, v in costes.items()}, equipos, horas


def test_resumen_igual_que_en_vivo_y_se_mantiene_al_tocar_meses_cerrados(db, proyecto, monkeypatch):
    marzo = _datos(db)
    vivo = _cifras(db, monkeypatch, False)
    # 500×0,9 + 200×0,8 + 100×(tipo de hoy 0,8) = 690 € · 8×30 + 1×30 = 270.
    assert vivo[0] == {"p-b1": 690.0, "p-b2": 270.0}

    r = resumen.actualizar_empresa(db, "1")
    db.commit()
    assert db.get(ResumenImputacionEstado, "1").hasta == mes_actual()
    assert db.query(ResumenImputacionMes).count() == 3            # marzo y mayo de pm, marzo de dev
    assert db.query(ResumenImputacionTotal).count() == 2
    assert r is not None
    assert _cifras(db, monkeypatch, True) == vivo

    # Tocar una imputación de un mes cerrado: el guardado rehace su mes y sus totales.
    marzo.cost_amount = 1000
    db.commit()
    vivo = _cifras(db, monkeypatch, False)
    assert vivo[0]["p-b1"] == 1140.0
    assert _cifras(db, monkeypatch, True) == vivo

    # Un tipo de cambio antiguo nuevo: la conversión guardada deja de valer y se calcula en vivo hasta reconvertir.
    db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=0.5, effective_date=date(2026, 3, 1)))
    db.commit()
    vivo = _cifras(db, monkeypatch, False)
    assert vivo[0]["p-b1"] == 1000 * 0.5 + 200 * 0.8 + 100 * 0.8
    assert _cifras(db, monkeypatch, True) == vivo
    resumen.actualizar_empresa(db, "1")
    db.commit()
    assert db.query(ResumenImputacionMes).filter(ResumenImputacionMes.convertido.is_(False)).count() == 0
    assert _cifras(db, monkeypatch, True) == vivo


def test_reconstruir_es_idempotente(db, proyecto, monkeypatch):
    _datos(db)
    resumen.actualizar_empresa(db, "1", reconstruir=True)
    db.commit()
    primera = sorted((f.project_id, f.mes, f.horas, f.coste) for f in db.query(ResumenImputacionMes).all())
    resumen.actualizar_empresa(db, "1", reconstruir=True)
    db.commit()
    assert sorted((f.project_id, f.mes, f.horas, f.coste) for f in db.query(ResumenImputacionMes).all()) == primera


@pytest.mark.parametrize("args", [["actualizar"], ["reconstruir", "--empresa", "1"]])
def test_la_orden_de_setup_no_falla_aunque_ya_exista(db, proyecto, args, monkeypatch):
    from tests.conftest import TestSession
    monkeypatch.setattr("app.db.session.SessionLocal", TestSession)
    _datos(db)
    assert resumen.main(args) == 0
    assert resumen.main(args) == 0
    db.expire_all()
    assert db.get(ResumenImputacionEstado, "1").hasta == mes_actual()


@pytest.mark.parametrize("hasta", [date(2026, 4, 1), date(2026, 4, 18)])
def test_un_estado_que_no_cuadra_se_rehace_solo(db, proyecto, monkeypatch, hasta):
    """15-12-2026: la demo traía un `hasta` inventado; solo se resumía desde ahí y el panel daba costes de menos."""
    _datos(db)
    vivo = _cifras(db, monkeypatch, False)
    db.add(ResumenImputacionEstado(organization_id="1", hasta=hasta))
    db.commit()
    resumen.actualizar_empresa(db, "1")
    db.commit()
    assert db.query(ResumenImputacionMes).count() == 3       # también marzo, anterior al `hasta` inventado
    assert db.get(ResumenImputacionEstado, "1").hasta == mes_actual()
    assert _cifras(db, monkeypatch, True) == vivo
    assert resumen.actualizar_empresa(db, "1")["filas"] == 0   # cuadrado, no se rehace nada


def test_la_demo_no_inventa_el_resumen():
    from app.db.seed_parts.historia.zz_relleno import EXENTAS
    from app.models import resumen_de_imputaciones as modelos
    tablas = {m.__tablename__ for m in vars(modelos).values()
              if getattr(m, "__module__", "") == modelos.__name__ and hasattr(m, "__tablename__")}
    assert tablas and tablas <= set(EXENTAS)
