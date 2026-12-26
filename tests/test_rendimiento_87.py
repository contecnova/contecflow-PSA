"""PENDIENTE 87 (17-12-2026): los paneles valen hasta que cambie algo que leyeron; los presupuestos salen del resumen
mensual con las mismas cifras que en vivo; las peticiones de licencias van por páginas."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest

from app.core import cache_compartida, cache_hasta_que_cambie as cache
from app.core.config import settings
from app.models.ai_providers import AIUsageLog
from app.models.bookings import ExchangeRate
from app.models.imputation import Imputation
from app.models.mfa import Budget
from app.models.project import Project, ProjectStatus, ProjectType
from app.models.resumen_de_imputaciones import ResumenImputacionMes
from app.models.user import User
from app.services import resumen_de_imputaciones as resumen
from tests.conftest import auth


# ── La caché ──────────────────────────────────────────────────────────────────

class _Redis:
    """Lo que la caché usa de Redis, en memoria."""

    def __init__(self):
        self.valores, self.marcas, self._salida = {}, {}, []

    def get(self, k):
        return self.valores.get(k)

    def set(self, k, v, ex=None):
        self.valores[k] = v

    def pipeline(self, transaction=True):
        self._salida = []
        return self

    def hset(self, k, mapping):
        self.marcas.setdefault(k, {}).update({c: str(v) for c, v in mapping.items()})

    def expire(self, k, s):
        pass

    def hmget(self, k, campos):
        self._salida.append([self.marcas.get(k, {}).get(c) for c in campos])

    def execute(self):
        return self._salida


@pytest.fixture
def redis(monkeypatch):
    r = _Redis()
    monkeypatch.setattr(cache_compartida, "cliente", lambda: r)
    monkeypatch.setattr(cache, "MARGEN_S", 0.0)
    return r


def _contador(db):
    """Un cálculo que lee los proyectos, y cuántas veces se ha hecho."""
    veces: list = []

    def pedir(org="1", fresco=0):
        def calcular():
            veces.append(1)
            return db.query(Project.id).count()
        return cache.obtener_o_calcular("prueba", org, calcular, fresco_s=fresco, maximo_s=3600)
    return pedir, veces


def _proyecto(db, pid, org="1"):
    db.add(Project(id=pid, code=pid.upper(), name=pid, status=ProjectStatus.active,
                   project_type=ProjectType.development, organization_id=org))
    db.commit()


def test_EL_HALLAZGO_sin_cambios_no_se_recalcula_y_con_un_cambio_en_lo_leido_si(db, redis):
    pedir, veces = _contador(db)
    antes = pedir()
    assert (pedir(), len(veces)) == (antes, 1)
    admin = db.query(User).filter(User.username == "admin").one()
    db.add(AIUsageLog(organization_id="1", module="m", model="m", cost_usd=1, user_id=admin.id))
    db.commit()
    assert (pedir(), len(veces)) == (antes, 1), "nadie ha tocado lo que leyó"
    _proyecto(db, "p-nuevo")
    assert (pedir(), len(veces)) == (antes + 1, 2)


def test_lo_que_se_deshace_o_solo_anota_la_entrada_no_cuenta_como_cambio(db, redis):
    pedir, veces = _contador(db)
    pedir()
    db.query(User).filter(User.username == "admin").one().last_login = datetime.now(timezone.utc)
    db.commit()
    db.add(Project(id="p-fantasma", code="P-F", name="x", status=ProjectStatus.active,
                   project_type=ProjectType.development, organization_id="1"))
    db.flush()
    db.rollback()
    pedir()
    assert len(veces) == 1
    db.query(Project).filter(Project.organization_id == "1").update({"name": "otro"}, synchronize_session=False)
    db.commit()     # una escritura masiva también cuenta
    _proyecto(db, "p-otro")
    pedir()
    assert len(veces) == 2


def test_sin_redis_dura_lo_de_siempre(db, monkeypatch):
    monkeypatch.setattr(cache_compartida, "cliente", lambda: None)
    pedir, veces = _contador(db)
    pedir(fresco=0)
    pedir(fresco=0)
    assert len(veces) == 2
    pedir(fresco=60)
    assert len(veces) == 2


@pytest.mark.parametrize("sentencia,tabla", [
    ("INSERT INTO projects (id) VALUES (1)", "projects"), ('UPDATE "projects" SET name=1', "projects"),
    ("DELETE FROM public.projects WHERE id=1", "projects"), ("SELECT * FROM projects FOR UPDATE", None),
    ("UPDATE users SET last_login=%(a)s, updated_at=now() WHERE users.id = %(b)s", None),
    ("UPDATE users SET last_login=%(a)s, hourly_rate=%(c)s WHERE users.id = %(b)s", "users"),
])
def test_que_tabla_escribe_cada_sentencia(sentencia, tabla):
    assert cache._escribe(sentencia) == tabla


# ── Presupuestos con el resumen ───────────────────────────────────────────────

@pytest.fixture
def presupuestos(db):
    """Un proyecto que empieza a mitad de marzo y un departamento del año: una persona en EUR, con una imputación sin
    coste ni tarifa (vale la suya), y otra en USD; y uso de IA sin proyecto."""
    pm, dev = (db.query(User).filter(User.username == u).one() for u in ("pm_test", "dev_test"))
    pm.currency, pm.hourly_rate, pm.department = "EUR", 40, "Consultoría"
    dev.currency, dev.department = "USD", "Consultoría"
    _proyecto(db, "p-87")
    for dia, valor in ((date(2026, 1, 1), 0.9), (date(2026, 3, 20), 0.5)):
        db.add(ExchangeRate(from_currency="USD", to_currency="EUR", rate=valor, effective_date=dia))
    for uid, dia, horas, coste, facturable in (
            (pm.id, date(2026, 3, 10), 5, 100, True), (pm.id, date(2026, 3, 20), 2, None, False),
            (pm.id, date(2026, 4, 7), 3, None, True), (dev.id, date(2026, 3, 25), 4, 200, True),
            (dev.id, date(2026, 5, 5), 1, 50, False), (pm.id, date(2026, 2, 3), 8, 80, True)):
        db.add(Imputation(id=str(uuid.uuid4()), user_id=uid, project_id="p-87", date=dia, hours=horas, cost_amount=coste,
                          hourly_rate_snapshot=None, is_billable=facturable, organization_id="1"))
    db.add(AIUsageLog(organization_id="1", module="m", model="m", cost_usd=10, user_id=pm.id,
                      created_at=datetime(2026, 3, 21, 10, tzinfo=timezone.utc)))
    comun = {"year": 2026, "currency": "EUR", "version": 1, "estado": "aprobado", "organization_id": "1"}
    db.add(Budget(name="Proyecto", ambito="proyecto", project_id="p-87", periodo_desde=date(2026, 3, 15),
                  periodo_hasta=date(2026, 6, 30), **comun))
    db.add(Budget(name="En dólares", ambito="proyecto", project_id="p-87", periodo_desde=date(2026, 3, 1),
                  periodo_hasta=date(2026, 6, 30), **{**comun, "currency": "USD"}))
    db.add(Budget(name="Departamento", ambito="departamento", department="Consultoría",
                  periodo_desde=date(2026, 1, 1), periodo_hasta=date(2026, 12, 31), **comun))
    db.commit()
    return db


def _reales(db, monkeypatch, con_resumen: bool) -> dict:
    from app.services.presupuestos_real import por_lotes
    monkeypatch.setattr(settings, "RESUMEN_IMPUTACIONES_ACTIVO", con_resumen)
    db.info.pop("resumen_imputaciones_frontera", None)
    return {b.name: lote.real(b) for b, lote in por_lotes(db, db.query(Budget).order_by(Budget.name).all())}


def test_el_real_de_los_presupuestos_sale_igual_del_resumen_que_en_vivo(presupuestos, monkeypatch):
    db = presupuestos
    vivo = _reales(db, monkeypatch, False)
    # Desde el 15: 2 h × 40 € + 200 € (ya en euros, aunque dev cobre en USD). El departamento, también los 100 del día 10.
    assert vivo["Proyecto"]["2026-03"]["personal"] == pytest.approx(280)
    assert vivo["Departamento"]["2026-03"]["personal"] == pytest.approx(380)
    # Con el tipo de cada día: 100 € / 0,9 + 280 € / 0,5.
    assert vivo["En dólares"]["2026-03"]["personal"] == pytest.approx(100 / 0.9 + 560, abs=0.1)
    assert vivo["Proyecto"]["2026-03"]["ia"] == pytest.approx(5)
    monkeypatch.setattr(settings, "RESUMEN_IMPUTACIONES_ACTIVO", True)
    resumen.actualizar_empresa(db, "1")
    db.commit()
    marzo = db.query(ResumenImputacionMes).join(User, User.id == ResumenImputacionMes.user_id).filter(
        User.username == "pm_test", ResumenImputacionMes.mes == date(2026, 3, 1)).one()
    assert (marzo.horas, marzo.horas_facturables, marzo.horas_sin_tarifa) == (7, 5, 2)
    assert _reales(db, monkeypatch, True) == vivo


# ── Peticiones de licencias y avisos de automatización ────────────────────────

def test_las_peticiones_van_por_paginas(client, db, admin_token):
    from app.models.alm_integracion import ALMPeticion
    from app.models.service_desk import Ticket
    admin = db.query(User).filter(User.username == "admin").one()
    for i in range(5):
        db.add(Ticket(id=f"t-87-{i}", number=f"REQ-87{i}", title=f"Equipo {i}", ticket_type="service_request", description="x", organization_id="1"))
        db.flush()
        db.add(ALMPeticion(organization_id="1", ticket_id=f"t-87-{i}", tipo="equipo", estado="pendiente",
                           beneficiario_id=admin.id, created_at=datetime(2026, 1, 1 + i, tzinfo=timezone.utc)))
    db.commit()
    r = client.get("/api/v1/alm/integracion/peticiones?page=2&page_size=2", headers=auth(admin_token)).json()
    assert [p["ticket"]["number"] for p in r["items"]] == ["REQ-872", "REQ-871"]
    assert r["meta"]["total"] == 5


def test_el_aviso_de_una_automatizacion_dice_de_que_ticket_habla(db):
    from app.models.enterprise import Notification
    from app.models.service_desk import Ticket
    from app.services.automations_service.acciones import _avisar
    admin = db.query(User).filter(User.username == "admin").one()
    db.add(Ticket(id="t-aviso", number="INC-0087", title="No entra el correo", ticket_type="incident", description="x", organization_id="1"))
    db.commit()
    _avisar(db, [admin.id], {"message": "SLA de ticket incumplido"}, {"ticket_id": "t-aviso", "organization_id": "1"})
    db.commit()
    aviso = db.query(Notification).filter(Notification.resource_id == "t-aviso").one()
    assert aviso.body == "INC-0087 · No entra el correo"
