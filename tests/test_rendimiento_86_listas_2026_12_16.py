"""PENDIENTE 86 (16-12-2026): certificaciones, cambios, embudo y «mis equipos» no hacen una consulta por fila.

Medido con la demo de 10 años: 1.499, 219, 486 y 413 consultas. El número de lecturas no depende de las filas."""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from app.core import timeutil
from app.models.user import User

ORG = "1"


@contextmanager
def _contar(db):
    total = [0]

    def _una(_c, _cur, sql, *_a):
        total[0] += sql.lstrip().upper().startswith(("SELECT", "WITH"))
    event.listen(db.bind, "before_cursor_execute", _una)
    try:
        yield total
    finally:
        event.remove(db.bind, "before_cursor_execute", _una)


def _guardar(db, *filas):
    db.add_all(filas)
    db.commit()
    return filas[0]


@pytest.fixture
def persona(db):
    c = uuid.uuid4().hex[:8]
    u = _guardar(db, User(username=f"r86{c}", email=f"r86{c}@ejemplo.test", full_name=f"Persona {c}",
                          hashed_password="x", organization_id=ORG))
    return SimpleNamespace(id=u.id, organization_id=ORG, is_superadmin=False, role="admin")


def _oportunidad(db, persona, i):
    from app.models.pipeline import Opportunity
    from app.models.project import Project, ProjectStatus, ProjectType
    p = _guardar(db, Project(code=f"R86-{uuid.uuid4().hex[:6]}", name=f"Proyecto {i}", status=ProjectStatus.active,
                             project_type=ProjectType.development, organization_id=ORG))
    o = _guardar(db, Opportunity(code=f"O-{uuid.uuid4().hex[:6]}", name=f"Oportunidad {i}", client_name="Cliente", stage="lead", probability=10,
                                 owner_id=persona.id, project_id=p.id, organization_id=ORG))
    return o.id, f"{p.code} · {p.name}"


def _embudo(db, persona):
    from app.services import pipeline_service as s
    return {o["id"]: o["project_label"] for o in map(s.serialize_opportunity, s.get_opportunities(db, persona))}


def _cambio(db, persona, i):
    from app.models.pir import PirRevision
    from app.models.service_desk import ITSMChangeRequest, StandardChangeModel
    m = _guardar(db, StandardChangeModel(name=f"Modelo {i} {uuid.uuid4().hex[:4]}", procedure="-", organization_id=ORG))
    c = _guardar(db, ITSMChangeRequest(number=f"C-{uuid.uuid4().hex[:8]}", title=f"Cambio {i}", description="-", organization_id=ORG,
                                       requester_id=persona.id, standard_model_id=m.id))
    _guardar(db, PirRevision(organization_id=ORG, codigo=f"PIR-{uuid.uuid4().hex[:6]}", titulo="PIR", origen_tipo="cambio",
                             change_id=c.id, motivo="manual", estado="planificado", obligatorio=True))
    return c.id, (m.name, "planificado", True)


def _cambios(db, persona):
    from app.services.service_desk.change_service import list_changes_payload
    return {c["id"]: (c["standard_model_name"], c["pir_estado"], c["pir_obligatoria_pendiente"])
            for c in list_changes_payload(db, persona, None, None, None, None, 1, 200)}


def _programa(db, persona, i):
    from app.models.certificaciones import CertAplicabilidad, CertControl, CertEvidencia, CertPrograma
    from app.models.documents import Document
    from app.services.certificaciones import catalogo
    catalogo.asegurar_sembrado(db, ORG)
    control = db.query(CertControl).filter(CertControl.organization_id == ORG).order_by(CertControl.id).offset(i).first()
    p = _guardar(db, CertPrograma(organization_id=ORG, codigo=f"P-{uuid.uuid4().hex[:6]}", nombre=f"Programa {i}",
                                  estado="en_curso", objetivos="[]"))
    d = _guardar(db, Document(organization_id=ORG, title=f"Doc {i}", approval_status="approved"))
    _guardar(db, CertAplicabilidad(organization_id=ORG, programa_id=p.id, control_id=control.id, sede="", aplica=True,
                                   estado="implantado", eficacia="no_eficaz"),
             CertEvidencia(organization_id=ORG, programa_id=p.id, control_id=control.id, titulo="E", tipo="documento",
                           origen="manual", document_id=d.id, valida_desde=timeutil.today()))
    return p.codigo, control.titulo


def _certificaciones(db, persona):
    from app.services.certificaciones import panel
    r = panel.panel(db, persona)
    assert r["cobertura_evidencias"]["con_evidencia_valida"] >= len(r["carencias"])
    return {c["programa"]: c["titulo"] for c in r["carencias"]}


def _equipo(db, persona, i):
    from app.models.alm import ALMAsignacion, ALMAsset, ALMLicense
    a = _guardar(db, ALMAsset(name=f"Portátil {i}", type="laptop", organization_id=ORG))
    lic = _guardar(db, ALMLicense(name=f"Licencia {i}", product_name="P", type="subscription", organization_id=ORG))
    comun = {"holder_type": "user", "holder_user_id": persona.id, "status": "active", "organization_id": ORG,
             "valid_from": timeutil.today()}
    x = _guardar(db, ALMAsignacion(resource_type="asset", asset_id=a.id, **comun),
                 ALMAsignacion(resource_type="license", license_id=lic.id, **comun))
    return x.id, a.name


def _mis_equipos(db, persona):
    from app.services.alm_integracion import autoservicio
    r = autoservicio.mio(db, persona)
    assert len(r["licencias"]) == len(r["equipos"])
    return {e["assignment_id"]: e["name"] for e in r["equipos"]}


@pytest.mark.parametrize("crear,listar", [(_oportunidad, _embudo), (_cambio, _cambios), (_programa, _certificaciones),
                                          (_equipo, _mis_equipos)])
def test_las_consultas_no_crecen_con_las_filas(db, persona, crear, listar):
    esperado = dict([crear(db, persona, 0)])
    listar(db, persona)                     # ajustes en caché
    db.expunge_all()
    with _contar(db) as con_una:
        listar(db, persona)
    esperado.update(crear(db, persona, i) for i in range(1, 6))
    db.expunge_all()
    with _contar(db) as con_seis:
        salida = listar(db, persona)
    assert {k: salida.get(k) for k in esperado} == esperado
    assert con_seis[0] <= con_una[0] < 30
