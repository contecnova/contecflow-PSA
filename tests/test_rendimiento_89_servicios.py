"""PENDIENTE 89 (17-12-2026): auditorías, evidencias, versiones, renovaciones, gastos y guardias no hacen una consulta
por fila. Medido con la demo de 10 años: de 193 a 2.790 consultas por lista. El número de lecturas no depende de las
filas y cada fila dice lo mismo que si se pidiera sola."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core import timeutil
from app.models.user import User
from tests import test_rendimiento_86_listas_2026_12_16 as listas_86

ORG, _contar, _guardar, persona = listas_86.ORG, listas_86._contar, listas_86._guardar, listas_86.persona


def _cod(prefijo: str) -> str:
    return f"{prefijo}-{uuid.uuid4().hex[:8]}"


def _otra_persona(db) -> User:
    c = uuid.uuid4().hex[:8]
    return _guardar(db, User(username=f"r89{c}", email=f"r89{c}@ejemplo.test", full_name=f"Persona {c}",
                             hashed_password="x", organization_id=ORG))


def _auditoria(db, persona, i):
    from app.models.auditorias import AudAmbito, AudAuditoria
    from app.services.auditorias import catalogo
    catalogo.asegurar_tipos(db, ORG)
    quien = _otra_persona(db)
    ambito = _guardar(db, AudAmbito(organization_id=ORG, codigo=_cod("AMB"), nombre=f"Ámbito {i}", ruta="/"))
    a = _guardar(db, AudAuditoria(organization_id=ORG, codigo=_cod("AUD"), tipo="cinco_s", estado="planificada",
                                  ambito_id=ambito.id, auditor_usuario_id=quien.id))
    return a, quien, ambito


def _crear_auditoria(db, persona, i):
    a, quien, ambito = _auditoria(db, persona, i)
    return a.id, (quien.full_name, ambito.nombre)


def _auditorias(db, persona):
    from app.services.auditorias import ejecucion
    return {a["id"]: (a["auditor"], a["ambito"]) for a in ejecucion.listar(db, persona)}


def _crear_hallazgo(db, persona, i):
    from app.models.auditorias import AudAccion, AudHallazgo
    a, quien, _ = _auditoria(db, persona, i)
    h = _guardar(db, AudHallazgo(organization_id=ORG, auditoria_id=a.id, codigo=_cod("HAL"), tipo="observacion",
                                 titulo=f"Hallazgo {i}"))
    _guardar(db, AudAccion(organization_id=ORG, hallazgo_id=h.id, plan=f"Plan {i}", responsable_id=quien.id))
    return h.id, (a.codigo, [(f"Plan {i}", quien.full_name)])


def _hallazgos(db, persona):
    from app.services.auditorias import hallazgos
    return {h["id"]: (h["auditoria"], [(x["plan"], x["responsable"]) for x in h["acciones"]])
            for h in hallazgos.listar_hallazgos(db, persona)}


def _crear_plan(db, persona, i):
    from app.models.auditorias import AudPlan
    _, quien, ambito = _auditoria(db, persona, i)
    p = _guardar(db, AudPlan(organization_id=ORG, codigo=_cod("PLA"), nombre=f"Plan {i}", tipo="cinco_s",
                             ambito_ids=[ambito.id], auditores=[quien.id]))
    return p.id, ([ambito.nombre], [quien.full_name])


def _planes(db, persona):
    from app.services.auditorias import planificacion
    return {p["id"]: (p["ambitos"], p["auditores_nombres"]) for p in planificacion.listar_planes(db, persona)}


def _crear_evidencia(db, persona, i):
    from app.models.certificaciones import CertControl, CertEvidencia
    from app.models.documents import Document
    from app.services.certificaciones import catalogo
    catalogo.asegurar_sembrado(db, ORG)
    control = db.query(CertControl).filter(CertControl.organization_id == ORG).order_by(CertControl.id).offset(i).first()
    d = _guardar(db, Document(organization_id=ORG, title=f"Doc {i}", approval_status="approved" if i % 2 else "pending"))
    e = _guardar(db, CertEvidencia(organization_id=ORG, control_id=control.id, titulo=f"E{i}", tipo="documento",
                                   origen="manual", document_id=d.id, valida_desde=timeutil.today()))
    return e.id, (control.titulo, f"Doc {i}", "valida" if i % 2 else "pendiente_aprobacion")


def _evidencias(db, persona):
    from app.services.certificaciones import evidencias
    return {e["id"]: (e["control_titulo"], e["documento"], e["estado"]) for e in evidencias.listar(db, persona)}


def _crear_gasto(db, persona, i):
    from app.models.expenses import Expense
    from app.models.project import Project, ProjectStatus, ProjectType
    quien = _otra_persona(db)
    p = _guardar(db, Project(code=_cod("R89"), name=f"Proyecto {i}", status=ProjectStatus.active,
                             project_type=ProjectType.development, organization_id=ORG))
    e = _guardar(db, Expense(organization_id=ORG, code=_cod("EXP"), user_id=quien.id, project_id=p.id, category="travel",
                             description="Taxi", amount=10, expense_date=timeutil.today()))
    return e.id, (quien.full_name, p.name)


def _gastos(db, persona):
    from app.services import expense_service as s
    return {e["id"]: (e["user_name"], e["project_name"])
            for e in map(s.serialize_expense, s.list_all_expenses(db, persona))}


def _crear_guardia(db, persona, i):
    from app.models.service_desk import AgentGroup, OnCallEntry, OnCallSchedule, SupportLevel
    quien = _otra_persona(db)
    g = _guardar(db, AgentGroup(organization_id=ORG, name=_cod("Grupo"), support_level=list(SupportLevel)[0]))
    s = _guardar(db, OnCallSchedule(organization_id=ORG, name=f"Guardia {i}", group_id=g.id))
    ahora = datetime.now(timezone.utc)
    _guardar(db, OnCallEntry(organization_id=ORG, schedule_id=s.id, user_id=quien.id, start_dt=ahora,
                             end_dt=ahora + timedelta(days=1)))
    return s.id, [quien.full_name]


def _guardias(db, persona):
    from app.services.service_desk.oncall_service import list_oncall_schedules_payload
    return {s["id"]: [e["user_name"] for e in s["entries"]] for s in list_oncall_schedules_payload(db)}


@pytest.mark.parametrize("crear,listar", [
    (_crear_auditoria, _auditorias), (_crear_hallazgo, _hallazgos), (_crear_plan, _planes),
    (_crear_evidencia, _evidencias), (_crear_gasto, _gastos), (_crear_guardia, _guardias)])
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


def test_la_prevision_de_bi_tiene_limite_de_tiempo():
    """Prophet por Newton tardaba más de 30 s con una serie mensual."""
    from app.services.analitica.explicar.proyeccion import AJUSTE_DE_PROPHET
    assert AJUSTE_DE_PROPHET["algorithm"] == "LBFGS" and AJUSTE_DE_PROPHET["timeout"] <= 15
