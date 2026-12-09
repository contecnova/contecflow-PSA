"""PENDIENTE 42 (09-12-2026): el catálogo de conectores no promete lo que no existe.

- Los 7 conectores del marketplace sin código salen del catálogo (y la migración 277 los desactiva y les quita
  `is_certified` en las bases ya sembradas). Segunda parte (misma fecha): se programaron y la 279 los reactiva.
- Salesforce solo traía oportunidades (422 a la salida); segunda parte: hace los tres sentidos.
- `GET /labels` (501) se retira.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
ORG = "org-con-honestos"
RETIRADOS = {"sap_s4", "netsuite", "workday", "bamboohr", "greenhouse", "azure_devops", "google_workspace"}


@pytest.fixture(autouse=True)
def _empresa(db):
    from tests.conftest import organizaciones, usuario_de_prueba
    organizaciones(db, ORG)
    usuario_de_prueba(db, "u-con-honestos", ORG)
    db.commit()


class _Usuario:
    id = "u-con-honestos"
    organization_id = ORG


# 09-12-2026 (PENDIENTE 42, segunda parte): los 7 conectores se programaron y vuelven al catálogo, y
# Salesforce hace salida y bidireccional; lo comprueba `test_conectores_marketplace_servicio_2026_12_09.py`.
# Aquí queda lo que sigue valiendo de la primera parte: el catálogo solo trae lo que tiene código.

def test_el_catalogo_solo_certifica_lo_que_tiene_codigo():
    from app.services.conectores_marketplace.sincronizacion import tiene_codigo
    from app.services.marketplace_service import CONNECTOR_CATALOG
    slugs = {c["slug"] for c in CONNECTOR_CATALOG}
    assert RETIRADOS <= slugs and all(tiene_codigo(s) for s in RETIRADOS | {"salesforce"})


def test_labels_retirado(client, admin_token):
    r = client.get("/api/v1/labels", headers={"Authorization": f"Bearer {admin_token}"})
    assert r.status_code == 404


def _m277():
    ruta = REPO / "alembic" / "versions" / "277_conectores_sin_codigo_fuera_del_catalogo.py"
    spec = importlib.util.spec_from_file_location("m277", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_277_sube_y_baja_en_sqlite(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m277()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm277.db'}")
    with motor.begin() as cx:
        cx.execute(sa.text("CREATE TABLE integration_connectors (id VARCHAR(36) PRIMARY KEY, slug VARCHAR(50), "
                           "organization_id VARCHAR(36), is_active BOOLEAN, is_certified BOOLEAN, description TEXT)"))
        cx.execute(sa.text("INSERT INTO integration_connectors VALUES "
                           "('1','sap_s4',NULL,1,1,'x'), ('2','greenhouse',NULL,1,0,'x'), "
                           "('3','sap_s4','org-propia',1,1,'mío'), ('4','salesforce',NULL,1,1,:sf)"),
                   {"sf": m.SALESFORCE_ANTES})
        m.op = Operations(MigrationContext.configure(cx))

        def filas():
            return {r[0]: tuple(r[1:]) for r in cx.execute(sa.text(
                "SELECT id, is_active, is_certified, description FROM integration_connectors"))}

        m.upgrade()
        m.upgrade()                                   # idempotente
        f = filas()
        assert f["1"][:2] == (0, 0) and f["2"][:2] == (0, 0)
        assert f["3"][:2] == (1, 1)                   # el propio de una empresa no se toca
        assert f["4"] == (1, 1, m.SALESFORCE_AHORA)
        m.downgrade()
        f = filas()
        assert f["1"][:2] == (1, 1) and f["2"][:2] == (1, 0)
        assert f["4"][2] == m.SALESFORCE_ANTES
