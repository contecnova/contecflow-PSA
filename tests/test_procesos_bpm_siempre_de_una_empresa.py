"""PENDIENTE 38 (09-12-2026): todo proceso BPM pertenece a una empresa (decisión del usuario, opción a).

- Vigilante: `bpmn_processes.organization_id` es NOT NULL en el modelo, no está entre las tablas que admiten
  empresa vacía y no queda el índice parcial del antiguo catálogo global.
- Sembrar o crear un proceso sin empresa da el error con código `bpm_proceso_sin_empresa` antes de tocar la base.
- La migración 280 copia cada plantilla global a cada empresa que no tenía esa clave (con sus versiones y su rastro
  en la cadena), lleva las instancias de la empresa a su proceso, borra las globales y deja la columna NOT NULL;
  baja y vuelve a subir en SQLite.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from app.core.errores import ErrorDeDominio

REPO = Path(__file__).resolve().parents[1]
ORG = "org-bpm-con-empresa"


# ── Vigilante ─────────────────────────────────────────────────────────────────

def test_ningun_proceso_bpm_puede_quedar_sin_empresa():
    from app.db.empresa_obligatoria import TABLAS_SIN_EMPRESA_PERMITIDA
    from app.models.bpmn_process import BPMNProcess, BPMNProcessVersion
    assert BPMNProcess.__table__.c.organization_id.nullable is False
    assert BPMNProcessVersion.__table__.c.organization_id.nullable is False
    assert "bpmn_processes" not in TABLAS_SIN_EMPRESA_PERMITIDA
    assert "uq_bpmn_processes_key_global" not in {i.name for i in BPMNProcess.__table__.indexes}
    assert not getattr(BPMNProcess, "_tenant_filter_include_global", False)


def test_el_servicio_no_lee_procesos_globales():
    texto = (REPO / "app" / "services" / "bpmn_process_service.py").read_text(encoding="utf-8")
    assert "organization_id.is_(None)" not in texto


def test_la_siembra_sin_empresa_da_error_con_codigo(db):
    from app.models.bpmn_process import BPMNProcess
    from app.services import bpmn_process_service as svc
    antes = db.query(BPMNProcess).count()
    for org in (None, ""):
        with pytest.raises(ErrorDeDominio) as e:
            svc.seed_catalogue(db, organization_id=org)
        assert e.value.status_code == 400 and e.value.code == "bpm_proceso_sin_empresa"
    with pytest.raises(ErrorDeDominio) as e:
        svc.create_process(db, name="Sin empresa", category="custom", key="sin_empresa", organization_id=None)
    assert e.value.code == "bpm_proceso_sin_empresa"
    assert db.query(BPMNProcess).count() == antes


def test_la_siembra_con_empresa_deja_todo_con_empresa(db):
    from tests.conftest import organizaciones
    from app.models.bpmn_process import BPMNProcess, BPMNProcessVersion
    from app.services import bpmn_process_service as svc
    organizaciones(db, ORG)
    db.commit()
    out = svc.seed_catalogue(db, organization_id=ORG)
    assert out["created"] == out["total"] == len(svc.PROCESS_CATALOGUE)
    assert db.query(BPMNProcess).filter(BPMNProcess.organization_id.is_(None)).count() == 0
    assert db.query(BPMNProcessVersion).filter(BPMNProcessVersion.organization_id.is_(None)).count() == 0


def test_el_codigo_tiene_texto_en_los_tres_idiomas():
    from app.core.codigos_de_error import TODOS
    assert "bpm_proceso_sin_empresa" in TODOS
    for idioma in ("es", "en", "zh"):
        texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf-8")
        assert "    bpm_proceso_sin_empresa: " in texto, idioma


# ── Migración 280 ─────────────────────────────────────────────────────────────

def _m280():
    ruta = REPO / "alembic" / "versions" / "280_procesos_bpm_siempre_de_una_empresa.py"
    spec = importlib.util.spec_from_file_location("m280", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_280_sube_y_baja_en_sqlite(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    import app.models  # noqa: F401
    from app.db.base import Base
    m = _m280()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm280.db'}")
    Base.metadata.create_all(motor)               # todo el esquema: el batch de SQLite refleja las FK
    with motor.begin() as cx:
        m.op = Operations(MigrationContext.configure(cx))
        m.downgrade()                                 # el esquema de la 274: admite NULL
        cx.execute(sa.text("INSERT INTO organizations (id, name, slug, is_active, created_at) VALUES "
                           "('o1','Uno','uno',1,CURRENT_TIMESTAMP), ('o2','Dos','dos',1,CURRENT_TIMESTAMP)"))
        proc = ("INSERT INTO bpmn_processes (id, organization_id, key, name, category, latest_version, status, "
                "is_seeded, is_active, created_at) VALUES (:i, :o, :k, :n, 'custom', 1, 'draft', 0, 1, "
                "CURRENT_TIMESTAMP)")
        cx.execute(sa.text(proc), {"i": "g1", "o": None, "k": "alta", "n": "Alta global"})
        cx.execute(sa.text(proc), {"i": "g2", "o": None, "k": "baja", "n": "Baja global"})
        cx.execute(sa.text(proc), {"i": "p1", "o": "o1", "k": "alta", "n": "Alta propia"})
        cx.execute(sa.text("INSERT INTO bpmn_process_versions (id, organization_id, process_id, version, "
                           "bpmn_xml, is_published, created_at) VALUES ('v1','o2','g2',1,'<x/>',0,CURRENT_TIMESTAMP)"))
        cx.execute(sa.text("INSERT INTO bpmn_instances (id, organization_id, process_id, version, status, "
                           "started_at) VALUES ('i1','o2','g1',1,'running',CURRENT_TIMESTAMP)"))

        m.upgrade()
        filas = {(o, k): (i, n) for i, o, k, n in cx.execute(sa.text(
            "SELECT id, organization_id, key, name FROM bpmn_processes"))}
        assert set(filas) == {("o1", "alta"), ("o2", "alta"), ("o1", "baja"), ("o2", "baja")}
        assert filas[("o1", "alta")] == ("p1", "Alta propia")        # la propia manda; no se duplica
        assert filas[("o2", "alta")][1] == "Alta global"
        # cada copia tiene su versión, con la empresa de la copia (la de g2 copia su XML)
        versiones = {(o, p): x for o, p, x in cx.execute(sa.text(
            "SELECT organization_id, process_id, bpmn_xml FROM bpmn_process_versions"))}
        assert versiones[("o1", filas[("o1", "baja")][0])] == "<x/>"
        assert "bpmn:definitions" in versiones[("o2", filas[("o2", "alta")][0])]
        assert len(versiones) == 3                                   # p1 no tenía; 3 copias
        # la instancia de o2 sigue viva, ahora en el proceso de o2
        assert cx.execute(sa.text("SELECT process_id FROM bpmn_instances")).scalar() == filas[("o2", "alta")][0]
        # rastro de cada copia en la cadena de su empresa
        rastro = cx.execute(sa.text("SELECT organization_id, seq, entry_hash FROM audit_logs "
                                    "WHERE resource = 'bpmn_process'")).all()
        assert len(rastro) == 3 and all(s and h for _, s, h in rastro)
        # NOT NULL de verdad
        with pytest.raises(sa.exc.IntegrityError), cx.begin_nested():
            cx.execute(sa.text(proc), {"i": "g3", "o": None, "k": "otra", "n": "x"})
        m.upgrade()                                   # idempotente
        assert cx.execute(sa.text("SELECT COUNT(*) FROM bpmn_processes")).scalar() == 4
        m.downgrade()
        cx.execute(sa.text(proc), {"i": "g3", "o": None, "k": "otra", "n": "x"})   # vuelve a admitir NULL
        cx.execute(sa.text("DELETE FROM bpmn_processes WHERE id = 'g3'"))
        m.upgrade()
        assert cx.execute(sa.text("SELECT COUNT(*) FROM bpmn_processes")).scalar() == 4


def test_migracion_280_sin_empresas_no_borra_nada(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    import app.models  # noqa: F401
    from app.db.base import Base
    m = _m280()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm280b.db'}")
    Base.metadata.create_all(motor)               # todo el esquema: el batch de SQLite refleja las FK
    with motor.begin() as cx:
        m.op = Operations(MigrationContext.configure(cx))
        m.downgrade()
        cx.execute(sa.text("INSERT INTO bpmn_processes (id, organization_id, key, name, category, latest_version, "
                           "status, is_seeded, is_active) VALUES ('g1', NULL, 'k', 'n', 'c', 1, 'draft', 0, 1)"))
        with pytest.raises(m.MigracionParada):
            m.upgrade()
        assert cx.execute(sa.text("SELECT COUNT(*) FROM bpmn_processes")).scalar() == 1
