"""PENDIENTE 42 (09-12-2026): el catálogo de conectores no promete lo que no existe.

- Los 7 conectores del marketplace sin código salen del catálogo (y la migración 277 los desactiva y les quita
  `is_certified` en las bases ya sembradas).
- Salesforce solo trae oportunidades: «outbound» y «bidirectional» dan 422 en vez de aceptarse y no hacer nada.
- `GET /labels` (501) se retira.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.core.errores import ErrorDeDominio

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


def test_el_catalogo_no_trae_conectores_sin_codigo():
    from app.services.marketplace_service import CONNECTOR_CATALOG
    from app.services.textos_de_salida import TEXTOS
    slugs = {c["slug"] for c in CONNECTOR_CATALOG}
    assert not slugs & RETIRADOS
    assert not {f"marketplace.desc.{s}" for s in RETIRADOS} & set(TEXTOS)
    sf = next(c for c in CONNECTOR_CATALOG if c["slug"] == "salesforce")
    assert "idirectional" not in sf["description"]
    for idioma in ("es", "en", "zh"):
        assert TEXTOS["marketplace.desc.salesforce"][idioma]


def test_salesforce_se_instala_solo_de_entrada(db):
    from app.services import marketplace_service as svc
    sf = next(c for c in svc.catalogo_para_service_desk(db, _Usuario()) if c["slug"] == "salesforce")
    for sentido in ("outbound", "bidirectional"):
        with pytest.raises((HTTPException, ErrorDeDominio)) as exc:
            svc.instalar_por_id(db, _Usuario(), {"connector_id": sf["id"], "name": "SF", "sync_direction": sentido})
        assert exc.value.status_code == 422
    inst = svc.instalar_por_id(db, _Usuario(), {"connector_id": sf["id"], "name": "SF"})
    assert inst.sync_direction == "inbound"
    # Los demás conservan su valor de siempre.
    datos = svc.install_integration_connector(connector_slug="jira", name="J", config={}, sync_direction=None,
                                              sync_frequency="hourly", organization_id=ORG,
                                              user_id="u-con-honestos", db=db)
    assert datos["sync_direction"] == "bidirectional"


def test_la_sincronizacion_de_salida_de_salesforce_da_422(db):
    from app.services import salesforce_service
    assert salesforce_service.SENTIDOS_IMPLEMENTADOS == ("inbound",)
    for sentido in ("outbound", "bidirectional"):
        with pytest.raises((HTTPException, ErrorDeDominio)) as exc:
            salesforce_service.sincronizar_oportunidades(db, instance_id="x", direction=sentido, org_id=ORG)
        assert exc.value.status_code == 422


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
