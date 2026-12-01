"""Códigos `CR-` de cambio: una sola secuencia por empresa (30-11-2026, docs/NUMERACION.md).

Antes el portal de clientes numeraba con su secuencia (`portal_change_request`) y el resto de altas
(Cambios, BPMN, demanda) con `change_request`: dos contadores sobre la misma columna que podían dar el
mismo código. Ahora todos llaman a `change_service._next_code` con la empresa del cambio.

Escrito sin ejecutar (orden del usuario: la prueba general va al final).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _proyecto(db, code="PRJ-CR-1"):
    from app.models.project import Project, ProjectStatus, ProjectType
    p = Project(organization_id="1", code=code, name="Proyecto CR", project_type=ProjectType.consulting,
                status=ProjectStatus.active, pm_id="pm-test-id", created_by="admin-test-id")
    db.add(p)
    db.commit()
    return p


def test_portal_y_cambios_comparten_secuencia_y_no_repiten(db):
    from app.models.advanced_config import NumberingSequence
    from app.services.change_service import _next_code
    from app.services.client_portal_service.peticiones import _next_cr_code
    p = _proyecto(db)
    codigos = []
    for i in range(6):
        codigos.append(_next_cr_code(p.id, db) if i % 2 else _next_code(db, org_id="1"))
    assert len(set(codigos)) == len(codigos), codigos
    assert all(c.startswith("CR-") for c in codigos)
    entidades = {e for (e,) in db.query(NumberingSequence.entity).filter(NumberingSequence.organization_id == "1")}
    assert "change_request" in entidades and "portal_change_request" not in entidades


def test_salta_un_codigo_ya_usado_por_el_portal_antiguo(db):
    """Un `CR-` creado por la secuencia vieja del portal no se repite: la común lo salta."""
    from app.models.resources import ChangeRequest
    from app.services.change_service import _next_code
    p = _proyecto(db, "PRJ-CR-2")
    db.add(ChangeRequest(organization_id="1", project_id=p.id, code="CR-001", title="viejo", description="viejo",
                         requested_by="admin-test-id"))
    db.commit()
    assert _next_code(db, org_id="1") != "CR-001"


def test_todas_las_altas_usan_la_misma_funcion():
    fuentes = {
        "app/services/client_portal_service/peticiones.py": "_next_code(db, org_id=org)",
        "app/services/bpmn_acciones.py": "_next_code(db, org_id=inst.organization_id)",
        "app/services/demanda/ejecucion.py": "_next_code(db, org_id=req.organization_id)",
    }
    for ruta, llamada in fuentes.items():
        assert llamada in (REPO / ruta).read_text(encoding="utf-8"), ruta
    assert "portal_change_request" not in (REPO / "app/services/numbering.py").read_text(encoding="utf-8").split(
        "# 30-11-2026: `portal_change_request` ya no existe")[0]


def test_la_migracion_une_las_secuencias():
    ruta = REPO / "alembic" / "versions" / "240_flujos_en_motor_bpmn.py"
    spec = importlib.util.spec_from_file_location("rev240", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert (mod.ENTIDAD_COMUN, mod.ENTIDAD_PORTAL) == ("change_request", "portal_change_request")
