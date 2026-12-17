"""PENDIENTE 86 (16-12-2026): clientes internos, rentabilidad y evolución del margen se calculan en lote.

Medido con la demo de 10 años: el cuadro de las unidades internas repetía proyectos, horas, licencias, software y
reparto por unidad (243 consultas con 8 unidades), y la rentabilidad cargaba las tareas de todos los proyectos con
sus imputaciones y comentarios. Lo que se fija aquí: las consultas no crecen con las filas y las cifras de una lista
son las de cada uno por separado.
"""
from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

from sqlalchemy import event as sa_event

ANIO, HASTA = 2026, date(2026, 6, 30)


def _contar(db, funcion):
    enlace, cuenta = db.get_bind(), {"n": 0}

    def contar(*_):
        cuenta["n"] += 1

    sa_event.listen(enlace, "before_cursor_execute", contar)
    try:
        resultado = funcion()
    finally:
        sa_event.remove(enlace, "before_cursor_execute", contar)
    return resultado, cuenta["n"]


def _sembrar_unidades(db, cuantas: int, desde: int = 0) -> None:
    """Cada unidad: departamento con una persona, proyecto por horas (con y sin coste guardado), otro a precio cerrado
    (uno de cada dos con hitos), una aplicación propia con licencia, un equipo en renting y presupuesto."""
    from app.models.alm import ALMAsignacion, ALMAsset, ALMLicense
    from app.models.clients import Client
    from app.models.cmdb_software import SoftwareInstance, SoftwareProduct, SoftwareProductLicense
    from app.models.financial import ProjectMilestone
    from app.models.imputation import Imputation
    from app.models.mfa import Budget
    from app.models.project import Project
    from app.models.settings import Department
    from app.models.user import User

    org = {"organization_id": "1"}
    for i in range(desde, desde + cuantas):
        persona = User(username=f"r86-{i}", email=f"r86-{i}@example.com", full_name=f"Persona {i}", role="developer",
                       hashed_password="x", department=f"R86 {i}", hourly_rate=20 + i, is_active=True, **org)
        dep = Department(name=f"R86 {i}", **org)
        db.add_all([persona, dep])
        db.flush()
        u = Client(name=f"Unidad R86 {i}", kind="interno", internal_type="departamento", finance_mode="chargeback",
                   cost_method="horas_coste", department_id=dep.id, is_active=True, **org)
        db.add(u)
        db.flush()
        horas = Project(code=f"R86H-{i}", name=f"Horas {i}", project_type="internal", client_id=u.id, **org)
        cerrado = Project(code=f"R86C-{i}", name=f"Cerrado {i}", project_type="internal", client_id=u.id,
                          billing_type="fixed_price", contract_amount=1200, start_date=date(ANIO, 1, 1),
                          end_date_planned=date(ANIO, 12, 31), **org)
        lic = ALMLicense(name=f"Lic {i}", annual_cost=365 * (i + 1), purchase_date=date(ANIO, 1, 1), total_seats=2,
                         is_active=True, type="subscription", **org)
        equipo = ALMAsset(name=f"Equipo {i}", type="laptop", lease_monthly_cost=30, purchase_date=date(ANIO, 1, 1), **org)
        app = SoftwareProduct(name=f"App {i}", match_key=f"r86-{i}", owner_user_id=persona.id, is_active=True, **org)
        db.add_all([horas, cerrado, lic, equipo, app])
        db.flush()
        if i % 2:
            db.add(ProjectMilestone(project_id=cerrado.id, name="Hito", billing_amount=500, is_active=True,
                                    approved_at=datetime(ANIO, 3, 1, 12), **org))
        db.add_all([
            Imputation(user_id=persona.id, project_id=horas.id, date=date(ANIO, 2, 3), hours=4, cost_amount=100.5, **org),
            Imputation(user_id=persona.id, project_id=horas.id, date=date(ANIO, 2, 4), hours=3, cost_amount=70, **org),
            ALMAsignacion(resource_type="asset", asset_id=equipo.id, holder_type="user", holder_user_id=persona.id, status="active",
                          quantity=1, valid_from=date(ANIO, 1, 1), **org),
            SoftwareProductLicense(product_id=app.id, license_id=lic.id, **org),
            SoftwareInstance(product_id=app.id, client_id=u.id, is_active=True, **org),
            Budget(name=f"R86 {i}", year=ANIO, total_amount=5000, cliente_id=u.id, estado="aprobado", **org)])
    db.commit()


def _servicios(db) -> None:
    from app.models.clientes_internos import InternalSharedCost
    db.add_all([InternalSharedCost(organization_id="1", name=c, monthly_amount=300, criterion=c)
                for c in ("usuarios", "licencias", "software", "tickets")])
    db.commit()


def test_el_cuadro_de_unidades_no_gasta_consultas_por_unidad(db):
    from app.models.user import User
    from app.services.clientes_internos import paneles
    admin = db.query(User).filter(User.username == "admin").first()
    _servicios(db)
    _sembrar_unidades(db, 2)
    pocas, n_pocas = _contar(db, lambda: paneles.overview(db, admin, ANIO))
    db.expunge_all()
    admin = db.query(User).filter(User.username == "admin").first()
    _sembrar_unidades(db, 5, desde=2)
    muchas, n_muchas = _contar(db, lambda: paneles.overview(db, admin, ANIO))

    assert len(muchas["units"]) == len(pocas["units"]) + 5
    assert n_muchas <= n_pocas, f"{n_pocas} consultas con 2 unidades y {n_muchas} con 7"
    assert n_muchas <= 32


def test_el_coste_en_lote_es_el_de_cada_unidad_por_separado(db):
    from app.services.clientes_internos import costes as C, unidades as U
    _servicios(db)
    _sembrar_unidades(db, 4)
    unidades = [u for u in U.unidades(db) if u.name.startswith("Unidad R86")]
    lote = C.CostesEnLote(db, unidades, date(ANIO, 1, 1), HASTA)
    for i, u in enumerate(unidades):
        c = lote.coste(u)
        assert c == C.coste(db, u, date(ANIO, 1, 1), HASTA)
        por_fuente = c["by_source"]
        assert por_fuente["horas"] == 170.5
        assert por_fuente["precio_cerrado"] == (500.0 if i % 2 else 600.0)
        assert por_fuente["software"] == 181.0 * (i + 1)      # 1.º de enero a 30 de junio
        assert por_fuente["activos"] > 0 and por_fuente["reparto"] > 0


def test_las_horas_sin_coste_guardado_van_al_coste_de_la_persona(db):
    from app.models.imputation import Imputation
    from app.models.project import Project
    from app.models.user import User
    from app.services.clientes_internos import costes as C, unidades as U
    _sembrar_unidades(db, 1)
    persona = db.query(User).filter(User.username == "r86-0").first()
    proyecto = db.query(Project).filter(Project.code == "R86H-0").first()
    sin_coste = Imputation(organization_id="1", user_id=persona.id, project_id=proyecto.id, date=date(ANIO, 5, 4), hours=2)
    db.add(sin_coste)
    db.flush()
    db.query(Imputation).filter(Imputation.id == sin_coste.id).update({"cost_amount": None})
    db.commit()
    unidad = next(u for u in U.unidades(db) if u.name == "Unidad R86 0")
    assert C.coste(db, unidad, date(ANIO, 1, 1), HASTA)["by_source"]["horas"] == 170.5 + 2 * 20


def _periodo(granularidad: str):
    from app.core.periodo import resolver_periodo
    return resolver_periodo(desde=f"{ANIO}-01-10", hasta=str(HASTA), granularidad=granularidad)


def test_el_desglose_del_margen_suma_lo_mismo_que_la_serie_y_no_crece(db):
    from app.services import evolucion_del_margen as E
    _sembrar_unidades(db, 2)
    _, n_pocos = _contar(db, lambda: E.desglose(db, "1", _periodo("week")))
    db.expunge_all()
    _sembrar_unidades(db, 5, desde=2)
    filas, n_muchos = _contar(db, lambda: E.desglose(db, "1", _periodo("week"), limite=500))
    assert n_muchos <= n_pocos and n_muchos < 30
    serie = E.serie(db, "1", _periodo("week"))
    for campo in ("revenue", "total_cost", "hours"):
        assert abs(sum(f[campo] for f in filas) - sum(t[campo] for t in serie)) < 0.5, campo


def test_la_tarifa_se_busca_por_tramo_y_respeta_los_cortes():
    """Una búsqueda por tramo sin cambios, no por día; el corte y el 1 de enero (escalado anual) abren otro."""
    from app.services.rate_card_service import TarifasPrecargadas
    t = TarifasPrecargadas.__new__(TarifasPrecargadas)
    entrada = SimpleNamespace(valid_from=date(ANIO, 3, 15), valid_to=None)
    t._exc, t._tablas, t._cache = {}, [SimpleNamespace(entries=[entrada])], {}
    pedidas: list = []
    t._efectiva = lambda perfil, project, hoy: pedidas.append(hoy) or {"billing_rate": len(pedidas)}
    persona, proyecto = SimpleNamespace(job_title="Dev", hourly_rate=1), SimpleNamespace(id="p", billing_rate=None)
    dias = [date(ANIO - 1, 12, 31), date(ANIO, 1, 1), date(ANIO, 3, 14), date(ANIO, 3, 15), date(ANIO, 12, 31)]
    assert [t.tarifa(persona, proyecto, d) for d in dias] == [1.0, 2.0, 2.0, 3.0, 3.0]
    assert t.cambios == {date(ANIO, 3, 15): None}


def test_el_progreso_de_todos_en_una_consulta(db):
    from app.models.project import Project
    from app.models.task import Task, TaskStatus
    from app.services.evm_service import progresos_por_tareas
    ids = []
    for i in range(3):
        p = Project(organization_id="1", code=f"R86P-{i}", name="P", project_type="internal")
        db.add(p)
        db.flush()
        ids.append(p.id)
        for j, estado in enumerate([TaskStatus.done, TaskStatus.todo][:i]):
            db.add(Task(organization_id="1", project_id=p.id, code=f"R86T-{i}-{j}", title="T", status=estado))
    db.commit()
    progresos, n = _contar(db, lambda: progresos_por_tareas(db, ids))
    assert n == 1
    assert progresos == {ids[1]: 100.0, ids[2]: 50.0}     # el que no tiene tareas no está
