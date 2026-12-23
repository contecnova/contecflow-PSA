"""Qué es «vacío» en la demo: por persona, por proyecto, por cliente y por tipo de flujo.

Una sola definición para el medidor (`scripts/medir_siembra_demo.py`), el vigilante
(`tests/test_siembra_historia_postgres.py`) y el módulo que rellena los huecos (`p90_completar.py`).
Todo en SQL plano (se ejecuta con la conexión dueña, sin RLS) y acotado a la empresa `:o`.
"""
from __future__ import annotations

from sqlalchemy import text
from app.models.automations import TriggerType

#: Lo que ve una persona al entrar: nombre → SQL que cuenta sus filas (`:u` persona, `:o` empresa).
LO_QUE_VE: dict[str, str] = {
    "bandeja de aprobaciones": (
        "SELECT count(*) FROM approval_request_steps s JOIN approval_requests r ON r.id = s.request_id "
        "WHERE s.approver_user_id = :u AND r.organization_id = :o AND r.status = 'pending' "
        "AND s.step_order = r.current_step"),
    "sus solicitudes": "SELECT count(*) FROM approval_requests WHERE requested_by = :u AND organization_id = :o",
    "imputaciones": "SELECT count(*) FROM imputations WHERE user_id = :u AND organization_id = :o",
    "ausencias": "SELECT count(*) FROM absences WHERE user_id = :u AND organization_id = :o",
    "tareas o proyectos": (
        "SELECT (SELECT count(*) FROM tasks WHERE assignee_id = :u AND organization_id = :o) + "
        "(SELECT count(*) FROM project_members WHERE user_id = :u AND organization_id = :o)"),
    "avisos": "SELECT count(*) FROM notifications WHERE user_id = :u AND organization_id = :o",
}
SQL_PERSONAS = ("SELECT DISTINCT u.id, u.username FROM users u LEFT JOIN user_organization_memberships m "
                "ON m.user_id = u.id AND m.organization_id = :o WHERE u.is_active "
                "AND (u.organization_id = :o OR m.id IS NOT NULL) ORDER BY u.username")

#: Proyectos ágiles (llevan sprints).
TIPOS_AGILES = ("development", "maintenance")
#: Por proyecto: nombre → SQL `(project_id, filas)` de la empresa `:o`.
POR_PROYECTO: dict[str, str] = {
    "miembros": "SELECT project_id, count(*) FROM project_members WHERE organization_id = :o GROUP BY 1",
    "épicas": "SELECT project_id, count(*) FROM epics WHERE organization_id = :o GROUP BY 1",
    "tareas": "SELECT project_id, count(*) FROM tasks WHERE organization_id = :o GROUP BY 1",
    "sprints": "SELECT project_id, count(*) FROM sprints WHERE organization_id = :o GROUP BY 1",
    "hitos": "SELECT project_id, count(*) FROM project_milestones WHERE organization_id = :o GROUP BY 1",
    "riesgos": "SELECT project_id, count(*) FROM risks WHERE organization_id = :o GROUP BY 1",
    "documentos": ("SELECT entidad_id, count(*) FROM documentos_enlaces WHERE organization_id = :o "
                   "AND entidad = 'project' GROUP BY 1"),
    "imputaciones": "SELECT project_id, count(*) FROM imputations WHERE organization_id = :o GROUP BY 1",
    "flujos y aprobaciones": (
        "SELECT c.project_id, count(*) FROM approval_requests r JOIN change_requests c ON c.id = r.entity_id "
        "WHERE r.entity_type = 'change_request' AND r.organization_id = :o GROUP BY 1"),
}
#: Por cliente: nombre → SQL `(client_id, filas)`.
POR_CLIENTE: dict[str, str] = {
    "contactos": "SELECT client_id, count(*) FROM client_contacts WHERE organization_id = :o GROUP BY 1",
    "proyectos": "SELECT client_id, count(*) FROM projects WHERE organization_id = :o GROUP BY 1",
    "contratos": "SELECT client_id, count(*) FROM contracts WHERE organization_id = :o GROUP BY 1",
    "facturas": "SELECT client_id, count(*) FROM invoices WHERE organization_id = :o GROUP BY 1",
    "tickets": "SELECT client_id, count(*) FROM sd_tickets WHERE organization_id = :o GROUP BY 1",
    "documentos": ("SELECT entidad_id, count(*) FROM documentos_enlaces WHERE organization_id = :o "
                   "AND entidad = 'client' GROUP BY 1"),
}
SQL_PROYECTOS = "SELECT id, code, project_type FROM projects WHERE organization_id = :o ORDER BY code"
SQL_CLIENTES = "SELECT id, name FROM clients WHERE organization_id = :o ORDER BY name"


def _contar(conexion, sql: str, **params) -> int:
    return int(conexion.execute(text(sql), params).scalar() or 0)


def recuentos(conexion, consultas: dict[str, str], org: str) -> dict[str, dict]:
    """{nombre: {id: filas}} de cada consulta agrupada."""
    return {n: {str(k): int(v) for k, v in conexion.execute(text(sql), {"o": org}).all() if k is not None}
            for n, sql in consultas.items()}


def personas_con_vacios(conexion, org: str) -> tuple[int, dict[str, list[str]]]:
    """(personas activas, {usuario: [lo que tiene vacío]})."""
    personas = conexion.execute(text(SQL_PERSONAS), {"o": org}).all()
    vacios = {}
    for uid, usuario in personas:
        falta = [nombre for nombre, sql in LO_QUE_VE.items() if not _contar(conexion, sql, u=uid, o=org)]
        if falta:
            vacios[usuario] = falta
    return len(personas), vacios


def proyectos_con_vacios(conexion, org: str) -> tuple[int, dict[str, list[str]]]:
    proyectos = conexion.execute(text(SQL_PROYECTOS), {"o": org}).all()
    cuentas = recuentos(conexion, POR_PROYECTO, org)
    vacios = {}
    for pid, codigo, tipo in proyectos:
        falta = [n for n, c in cuentas.items()
                 if not c.get(str(pid)) and (n != "sprints" or str(getattr(tipo, "value", tipo)) in TIPOS_AGILES)]
        if falta:
            vacios[codigo] = falta
    return len(proyectos), vacios


def clientes_con_vacios(conexion, org: str) -> tuple[int, dict[str, list[str]]]:
    clientes = conexion.execute(text(SQL_CLIENTES), {"o": org}).all()
    cuentas = recuentos(conexion, POR_CLIENTE, org)
    vacios = {}
    for cid, nombre in clientes:
        falta = [n for n, c in cuentas.items() if not c.get(str(cid))]
        if falta:
            vacios[nombre] = falta
    return len(clientes), vacios


def flujos_sin_instancias(conexion, org: str) -> dict[str, list[str]]:
    """Tipos registrados en el código sin ninguna instancia en la empresa."""

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine.fuentes import TIPOS as TIPOS_DE_APROBACION
    from app.services.bpm.flujos.adaptadores import TIPOS as TIPOS_DE_FLUJO  # import tardío: ídem
    aprob = [t for t in TIPOS_DE_APROBACION if not _contar(
        conexion, "SELECT count(*) FROM approval_requests WHERE organization_id = :o AND entity_type = :t", o=org, t=t)]
    bpm = [t for t in TIPOS_DE_FLUJO
           if t not in INSTANCIAS_DE_FLUJO or not _contar(conexion, INSTANCIAS_DE_FLUJO[t], o=org)]
    sin_regla = [t.value for t in TriggerType if not _contar(
        conexion, "SELECT count(*) FROM automation_rules WHERE organization_id = :o AND trigger_type = :t",
        o=org, t=t.value)]
    sin_ejecucion = [t.value for t in TriggerType if t.value not in sin_regla and not _contar(
        conexion, "SELECT count(*) FROM automation_executions e JOIN automation_rules r ON r.id = e.rule_id "
                  "WHERE r.organization_id = :o AND r.trigger_type = :t", o=org, t=t.value)]
    procesos = [f[0] for f in conexion.execute(text(
        "SELECT p.key FROM bpmn_processes p WHERE p.organization_id = :o AND p.is_active AND NOT EXISTS "
        "(SELECT 1 FROM bpmn_instances i WHERE i.process_id = p.id) ORDER BY p.key"), {"o": org}).all()]
    return {
        "tipos de aprobación sin solicitudes": aprob,
        "tipos de flujo del BPM sin instancias": bpm,
        "flujos de los editores sin proceso con instancias en el BPM": definiciones_sin_instancias(conexion, org),
        "disparadores de automatización sin reglas": sin_regla,
        "disparadores de automatización sin ejecuciones": sin_ejecucion,
        "procesos BPMN activos sin instancias": procesos,
    }


def definiciones_sin_instancias(conexion, org: str) -> list[str]:
    """Flujos activos de los editores (aprobaciones, automatización, demanda, diseños del service desk…) cuyo proceso
    del BPM (`flujo_<tipo>_<id>`, el que crea la sincronización al arrancar o cada noche) no existe o no tiene
    instancias. Sin esto el medidor daba 0 justo tras sembrar y la demo, al arrancar la API, enseñaba procesos
    vacíos (13-12-2026: «Cambio con aprobación del CAB» de `p61`)."""
    # import tardío: los tests sustituyen `Session`
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bpm.flujos.registro import clave_de_proceso
    from sqlalchemy.orm import Session  # import tardío: ídem
    # import tardío: los tests sustituyen `ADAPTADORES`
    from app.services.bpm.flujos.adaptadores import ADAPTADORES

    con_instancias = {k for (k,) in conexion.execute(text(
        "SELECT p.key FROM bpmn_processes p WHERE p.organization_id = :o AND EXISTS "
        "(SELECT 1 FROM bpmn_instances i WHERE i.process_id = p.id)"), {"o": org})}
    faltan = []
    with Session(bind=conexion) as db:
        for tipo, adaptador in ADAPTADORES.items():
            for origen in adaptador.ids(db, org):
                if clave_de_proceso(tipo, origen) in con_instancias:
                    continue
                defn = adaptador.leer(db, org, origen)
                if defn is not None and defn.activo:
                    faltan.append(f"{tipo}: {defn.nombre}")
    return sorted(faltan)


#: Tipo de flujo del BPM → SQL que cuenta sus instancias en la empresa (`:o`).
INSTANCIAS_DE_FLUJO: dict[str, str] = {
    "aprobacion": "SELECT count(*) FROM approval_requests WHERE organization_id = :o",
    "automatizacion_regla": "SELECT count(*) FROM automation_executions WHERE organization_id = :o",
    "automatizacion_flujo": "SELECT count(*) FROM workflow_executions WHERE organization_id = :o",
    "demanda": "SELECT count(*) FROM demand_requests WHERE organization_id = :o",
    "estados_proyecto": "SELECT count(*) FROM task_state_snapshots WHERE organization_id = :o",
    "disenador_sd": "SELECT count(*) FROM sd_workflow_runs WHERE organization_id = :o",
    "politica": "SELECT count(*) FROM politica_evaluaciones WHERE organization_id = :o",
    "ciclo_ticket": "SELECT count(*) FROM sd_ticket_events WHERE organization_id = :o",
}


def informe(conexion, org: str) -> dict:
    personas, vacios_p = personas_con_vacios(conexion, org)
    proyectos, vacios_pr = proyectos_con_vacios(conexion, org)
    clientes, vacios_c = clientes_con_vacios(conexion, org)
    return {"personas_activas": personas, "personas_con_vacios": vacios_p,
            "proyectos": proyectos, "proyectos_con_vacios": vacios_pr,
            "clientes": clientes, "clientes_con_vacios": vacios_c,
            "flujos_sin_instancias": flujos_sin_instancias(conexion, org)}
