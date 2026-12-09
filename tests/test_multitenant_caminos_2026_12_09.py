"""PENDIENTE 58 (09-12-2026): cada camino por el que una consulta podría saltarse el filtro de empresa.

Revisión de `TenantSession.query`/`execute`, `_es_recarga` y el escuchador `do_orm_execute`
(`app/db/session.py`). Un caso por camino: la sesión trabaja en la empresa «1» y hay una fila de
«org-b»; ninguna forma de leer, cambiar, borrar o insertar debe alcanzar la de «org-b». El resultado,
camino a camino, en `docs/seguridad/multitenant.md` §8.

El SQL de texto (`text(...)`) no lo filtra el ORM: en SQLite no hay nada debajo y en PostgreSQL lo cubre
RLS (`app/db/rls.py`, probado en `tests/test_rls_postgres.py`); aquí se comprueba que la sesión publica su
empresa a RLS también para el SQL de texto y que el guardián de `SQL_A_MANO_PERMITIDO` sigue de pie.
"""
from __future__ import annotations

import pytest
from sqlalchemy import delete, func, insert, literal, select, union_all, update
from sqlalchemy.orm import make_transient_to_detached

from app.db import contexto_de_tenant as ctx
from app.db.session import TenantIsolationError, TenantSession, con_empresa, contexto_de_sistema
from app.models.mfa import Organization
from app.models.settings import Department, Holiday
from tests.conftest import TestSession

DEP = Department.__table__


@pytest.fixture
def s(db):
    db.add(Organization(id="org-b", name="B", slug="org-b", is_active=True))
    db.add_all([Department(id="dep-a", name="dep-a", organization_id="1"),
                Department(id="dep-b", name="dep-b", organization_id="org-b")])
    db.commit()
    sesion = TestSession()
    try:
        with con_empresa(sesion, "1"):
            yield sesion
    finally:
        sesion.rollback()
        sesion.close()


def _todas(sesion):
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(sesion):
        return sorted((o, n) for o, n in sesion.execute(select(DEP.c.organization_id, DEP.c.name)).all())


# ── Lecturas ─────────────────────────────────────────────────────────────────

LECTURAS = {
    "query_modelo": lambda s: [d.name for d in s.query(Department).all()],
    "query_columna": lambda s: [n for (n,) in s.query(Department.name).all()],
    "query_count_select_from": lambda s: s.query(func.count()).select_from(Department).scalar(),
    "execute_select_orm": lambda s: s.execute(select(Department.name)).scalars().all(),
    "execute_select_tabla": lambda s: s.execute(select(DEP.c.name)).scalars().all(),
    "execute_count_tabla": lambda s: s.execute(select(func.count()).select_from(DEP)).scalar(),
    "execute_join_core": lambda s: s.execute(
        select(DEP.c.name).select_from(DEP.join(Organization.__table__,
                                                Organization.__table__.c.id == DEP.c.organization_id))
    ).scalars().all(),
    "execute_subconsulta_core": lambda s: s.execute(select(select(DEP.c.name).subquery().c.name)).scalars().all(),
    "execute_subconsulta_orm": lambda s: s.execute(
        select(select(Department.name).subquery().c.name)).scalars().all(),
    "execute_alias_core": lambda s: s.execute(select(DEP.alias("d").c.name)).scalars().all(),
    "execute_union": lambda s: s.execute(union_all(select(Department.name), select(DEP.c.name))).scalars().all(),
    "execute_union_orm": lambda s: s.execute(union_all(select(Department.name), select(Department.name))
                                             ).scalars().all(),
    "execute_left_join_core": lambda s: [n for n in s.execute(
        select(DEP.c.name).select_from(Organization.__table__.outerjoin(
            DEP, Organization.__table__.c.id == DEP.c.organization_id))).scalars().all() if n],
    "execute_exists_core": lambda s: s.execute(
        select(literal(1)).where(select(DEP.c.id).where(DEP.c.id == "dep-b").exists())).scalars().all(),
    "scalar_subconsulta_core": lambda s: s.execute(
        select(Holiday.id).where(Holiday.name == select(DEP.c.name).where(DEP.c.id == "dep-b")
                                 .scalar_subquery())).all() + s.execute(
        select(select(DEP.c.name).where(DEP.c.id == "dep-b").scalar_subquery())).scalars().all(),
    "get_por_id": lambda s: s.get(Department, "dep-b"),
    "scalars_get": lambda s: s.scalars(select(Department).where(Department.id == "dep-b")).all(),
}


def _sin_b(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, int):
        return valor <= 1
    if isinstance(valor, list):
        return all(v in (None, "dep-a", 1) and not isinstance(v, Department) or
                   (isinstance(v, Department) and v.organization_id == "1") for v in valor)
    if isinstance(valor, Department):
        return valor.organization_id == "1"
    return "dep-b" not in str(valor)


@pytest.mark.parametrize("camino", sorted(LECTURAS))
def test_ninguna_lectura_alcanza_otra_empresa(s, camino):
    valor = LECTURAS[camino](s)
    assert _sin_b(valor), f"{camino} devolvió datos de otra empresa: {valor!r}"
    if camino in TRAEN_LO_PROPIO:
        assert valor in (1, ["dep-a"], ["dep-a", "dep-a"]), f"{camino} dejó de traer lo propio: {valor!r}"


#: Los caminos que leen la fila propia: el acotado no puede dejarlos vacíos.
TRAEN_LO_PROPIO = {"query_modelo", "query_columna", "query_count_select_from", "execute_select_orm",
                   "execute_select_tabla", "execute_count_tabla", "execute_join_core", "execute_subconsulta_core",
                   "execute_subconsulta_orm", "execute_alias_core", "execute_union", "execute_union_orm",
                   "execute_left_join_core"}


def test_la_recarga_no_trae_una_fila_de_otra_empresa(s):
    """`_es_recarga`: solo se salta el filtro para lo que la sesión ya cargó con él puesto.

    Un objeto construido a mano con el id de otra empresa (`make_transient_to_detached` + `add`)
    y luego `refresh` era una lectura entre empresas sin filtro.
    """
    falso = Department(id="dep-b", name="?", organization_id="1")
    make_transient_to_detached(falso)
    s.add(falso)
    from sqlalchemy.exc import InvalidRequestError
    with pytest.raises(InvalidRequestError):
        s.refresh(falso)   # «Could not refresh instance»: la fila no es de la empresa
    s.rollback()
    falso = Department(id="dep-b", name="?", organization_id="1")
    make_transient_to_detached(falso)
    s.add(falso)
    s.expire(falso)
    with pytest.raises(Exception) as caido:
        _ = falso.name     # recarga de atributos caducados: tampoco la trae
    assert "dep-b" not in str(getattr(falso, "__dict__", {}).get("name", "")), caido.value
    s.rollback()


def test_la_recarga_legitima_sigue_funcionando(s):
    """Lo que la sesión cargó con filtro se recarga tras el commit (el caso del 02-12-2026)."""
    dep = s.query(Department).filter_by(id="dep-a").one()
    s.commit()
    assert dep.name == "dep-a"
    s.refresh(dep)
    assert dep.name == "dep-a"


def test_la_recarga_de_lo_leido_entre_empresas_a_proposito_sigue(s):
    """La ficha de otra empresa leída dentro de `sin_filtro_de_tenant` (superadmin con empresa elegida,
    persona con pertenencia en varias) se recarga tras el commit sin `ObjectDeletedError`."""
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(s):
        dep = s.get(Department, "dep-b")
    s.commit()
    assert dep.name == "dep-b"


# ── Escrituras masivas ───────────────────────────────────────────────────────

ESCRITURAS = {
    "query_update": lambda s: s.query(Department).update({"name": "x"}, synchronize_session=False),
    "update_orm": lambda s: s.execute(update(Department).values(name="x")),
    "update_core": lambda s: s.execute(update(DEP).values(name="x")),
    "update_orm_por_id": lambda s: s.execute(update(Department).where(Department.id == "dep-b").values(name="x")),
    "delete_orm": lambda s: s.execute(delete(Department).where(Department.id == "dep-b")),
    "delete_core": lambda s: s.execute(delete(DEP).where(DEP.c.id == "dep-b")),
    "query_delete": lambda s: s.query(Department).filter(Department.id == "dep-b").delete(
        synchronize_session=False),
}


@pytest.mark.parametrize("camino", sorted(ESCRITURAS))
def test_ninguna_escritura_masiva_alcanza_otra_empresa(s, camino):
    ESCRITURAS[camino](s)
    s.commit()
    assert ("org-b", "dep-b") in _todas(s), f"{camino} tocó la fila de otra empresa"


MOVER_O_INSERTAR = {
    "update_orm_mueve_a_otra": lambda s: s.execute(update(Department).values(organization_id="org-b")),
    "update_core_mueve_a_otra": lambda s: s.execute(update(DEP).values(organization_id="org-b")),
    "query_update_mueve_a_otra": lambda s: s.query(Department).update(
        {"organization_id": "org-b"}, synchronize_session=False),
    "insert_orm_en_otra": lambda s: s.execute(insert(Department).values(
        id="dep-x", name="x", organization_id="org-b")),
    "insert_core_en_otra": lambda s: s.execute(insert(DEP).values(id="dep-x", name="x", organization_id="org-b")),
    "insert_core_varias_en_otra": lambda s: s.execute(insert(DEP), [
        {"id": "dep-x", "name": "x", "organization_id": "1"},
        {"id": "dep-y", "name": "y", "organization_id": "org-b"}]),
    "insert_desde_select_en_otra": lambda s: s.execute(insert(DEP).from_select(
        ["id", "name", "organization_id"], select(literal("dep-x"), literal("x"), literal("org-b")))),
}


@pytest.mark.parametrize("camino", sorted(MOVER_O_INSERTAR))
def test_un_masivo_no_escribe_en_otra_empresa(s, camino):
    """Lo que la guarda de escrituras corta en el flush, también en las sentencias masivas (Core u ORM)."""
    with pytest.raises(TenantIsolationError):
        MOVER_O_INSERTAR[camino](s)
    s.rollback()
    assert _todas(s) == [("1", "dep-a"), ("org-b", "dep-b")]


def test_un_masivo_en_su_empresa_sigue(s):
    s.execute(insert(DEP).values(id="dep-x", name="x", organization_id="1"))
    s.execute(insert(Department), [{"id": "dep-y", "name": "y", "organization_id": "1"}])
    s.execute(update(Department).values(organization_id="1", name="z"))
    s.commit()
    assert _todas(s) == [("1", "z"), ("1", "z"), ("1", "z"), ("org-b", "dep-b")]


def test_un_insert_masivo_sin_empresa_se_corta(s):
    """`insert` sin la columna de empresa desde una sesión de empresa: no queda una fila sin empresa (o
    global en las tablas que la admiten); se corta con su mensaje."""
    with pytest.raises(TenantIsolationError):
        s.execute(insert(DEP).values(id="dep-x", name="x"))
    s.rollback()


# ── SQL de texto, sesiones sin contexto y otras sesiones ─────────────────────

def test_el_sql_de_texto_publica_la_empresa_a_rls(s, monkeypatch):
    """RLS es lo que acota el SQL a mano: la sesión debe sincronizar `app.tenant` también para `text()`."""
    from sqlalchemy import text
    from app.db import rls
    vistos = []
    monkeypatch.setattr(rls, "sincronizar", lambda sesion, libre=False: vistos.append(rls.tenant_de(sesion.info)))
    s.execute(text("SELECT 1"))
    assert vistos and vistos[-1] == "1"


def test_sin_contexto_todo_camino_cierra(db, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "TENANT_SESION_SIN_CONTEXTO", "cerrar")
    s = TestSession()
    try:
        for camino in (lambda: s.query(Department).all(),
                       lambda: s.execute(select(Department.name)).all(),
                       lambda: s.execute(select(DEP.c.name)).all(),
                       lambda: s.get(Department, "dep-b"),
                       lambda: s.execute(update(DEP).values(name="x")),
                       lambda: s.execute(insert(DEP).values(id="dep-x", name="x", organization_id="org-b"))):
            with pytest.raises(TenantIsolationError):
                camino()
            s.rollback()
    finally:
        s.close()


def test_el_filtro_va_en_la_clase_y_no_depende_de_la_fabrica(db):
    """Una `TenantSession` de otra fábrica (script, motor de analítica, test) filtra igual: los
    escuchadores van en la clase, no en `SessionLocal` (antes los tests tenían que engancharlos a mano)."""
    from sqlalchemy.orm import sessionmaker
    db.add(Organization(id="org-b", name="B", slug="org-b", is_active=True))
    db.add(Department(id="dep-b", name="dep-b", organization_id="org-b"))
    db.commit()
    otra = sessionmaker(bind=db.get_bind(), class_=TenantSession)()
    try:
        with con_empresa(otra, "1"):
            assert otra.execute(select(func.count()).select_from(Department)
                                .where(Department.organization_id == "org-b")).scalar() == 0
            otra.execute(update(Department).values(name="x"))
            otra.commit()
        with contexto_de_sistema(otra, "test"):
            assert otra.get(Department, "dep-b").name == "dep-b"
    finally:
        otra.close()


def test_las_tareas_del_worker_declaran_y_retiran_su_contexto():
    """La tarea corre como trabajo de sistema con su nombre y, al acabar, no queda declarado
    para lo siguiente que corra en el mismo hilo."""
    from app.worker import celery_app

    visto = {}

    @celery_app.task(name="test.caminos_multitenant")
    def _tarea():
        visto["motivo"] = ctx.motivo_de_sistema({})

    _tarea()
    assert visto["motivo"] == "tarea:test.caminos_multitenant"
    assert ctx.motivo_de_sistema({}) is None
    assert ctx.estado({}) == ctx.SIN_CONTEXTO
