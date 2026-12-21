"""Service functions for SoD enforcement and violation logging."""
import uuid
from typing import Optional

from sqlalchemy.orm import Session
from app.models.billing_reports import SodViolation
from app.models.billing_reports import SodRule


#: Gravedad del evento de auditoría según el riesgo de la regla (PENDIENTE 6, 04-12-2026: antes siempre
#: «critical», y una infracción de riesgo bajo se mezclaba con las graves en los filtros y en el SIEM).
GRAVEDAD_POR_RIESGO = {"critical": "critical", "high": "critical", "medium": "warning", "low": "info"}


def _log_sod_violation_event(
    db: Session,
    user_id: Optional[str],
    rule_id: Optional[str],
    context_type: Optional[str],
    context_id: Optional[str],
    organization_id: Optional[str] = None,
    riesgo: Optional[str] = None,
    codigo: Optional[str] = None,
) -> None:
    """El evento en la auditoria comun encadenada (D-15; antes `grc_audit_log`), con el código de la regla (95a)."""
    from app.services.grc_service import anotar_evento_grc

    anotar_evento_grc(
        db, organization_id=organization_id, user_id=user_id,
        action_type="sod_violation_detected", resource_type="sod_violation", resource_id=context_id,
        detail={"rule_id": rule_id, "rule_code": codigo, "context": context_type, "context_id": context_id},
        severity=GRAVEDAD_POR_RIESGO.get((riesgo or "").lower(), "warning"),
    )


def record_sod_violation(
    db: Session,
    rule_id: str,
    user_id: Optional[str],
    role: Optional[str],
    context_type: Optional[str],
    context_id: Optional[str],
    organization_id: Optional[str] = None,
) -> None:
    """Create a SoD violation record plus its associated audit log entry.

    Revisión GRC 2026-11b: la infracción y su entrada de auditoría se guardan
    con la empresa de la regla (o la indicada). Antes dependían de que la
    sesión tuviera empresa: un trabajo de fondo o un superadministrador las
    dejaba sin empresa y el informe de cumplimiento (que cuenta por empresa)
    no las veía.
    """
    regla = db.get(SodRule, rule_id)
    if organization_id is None:
        organization_id = getattr(regla, "organization_id", None)
    violation = SodViolation(
        id=str(uuid.uuid4()),
        organization_id=organization_id,
        rule_id=rule_id,
        user_id=user_id,
        role=role,
        context_type=context_type,
        context_id=context_id,
    )
    db.add(violation)
    _log_sod_violation_event(db, user_id, rule_id, context_type, context_id, organization_id,
                             riesgo=getattr(regla, "risk", None), codigo=getattr(regla, "code", None))


# Revisión GRC 2026-11b. Las solicitudes y las rutas de aprobación directa
# nombran la entidad en singular (`expense`, `leave`, `itsm_change`) y las
# reglas SoD por defecto usan el módulo GRC, que es el segmento de la ruta
# (`expenses`, `absences`, `sd`). Sin esta tabla ninguna regla por defecto
# coincidía y la infracción no se registraba nunca (el 403 sí se daba).
MODULO_GRC_DE_ENTIDAD: dict[str, str] = {
    "expense": "expenses",
    "timesheet": "timesheets",
    "invoice": "invoices",
    "leave": "absences",
    "absence": "absences",
    "change_request": "changes",
    "budget": "budgets",
    "budget_transfer": "budgets",
    "document": "documents",
    "milestone": "milestones",
    "imputation": "imputations",
    "itsm_change": "sd",
    "catalog_request": "sd",     # segunda auditoría 2026-11
    "rollout_plan": "sd",        # segunda auditoría 2026-11
    "contract": "contracts",
    "mcp_action": "mcp",
    "license_reclaim": "alm",    # 16-11-2026: recuperación de licencias (fase 2)
    # 18-11-2026: horas extra. Son horas de trabajo: la regla «el empleado no
    # aprueba sus propios timesheets» (módulo timesheets) es la que aplica.
    "overtime": "timesheets",
    # 19-11-2026: excepción de vulnerabilidad (CMDB de software; quien la pide no la aprueba).
    "vuln_exception": "cmdb",
    # Migración 191: estado de cuenta del proveedor = factura recibida; la regla
    # «quien crea facturas no las aprueba» (módulo invoices) es la que aplica.
    "supplier_statement": "invoices",
    # PENDIENTE 59 (09-12-2026): factura de proveedor de ALM (regla de facturas) y análisis de causa (service desk).
    "supplier_invoice": "invoices",
    "problem_rca": "sd",
}


DEFAULT_SOD_RULES = [
    {"module_a":"invoices","action_a":"crear","module_b":"invoices","action_b":"aprobar","risk":"high","description":"sod.invoices_crear__invoices_aprobar","roles_conflict":["pm"]},
    {"module_a":"expenses","action_a":"crear","module_b":"expenses","action_b":"aprobar","risk":"high","description":"sod.expenses_crear__expenses_aprobar","roles_conflict":[]},
    {"module_a":"contracts","action_a":"crear","module_b":"contracts","action_b":"aprobar","risk":"high","description":"sod.contracts_crear__contracts_aprobar","roles_conflict":["pm"]},
    {"module_a":"resources","action_a":"editar","module_b":"timesheets","action_b":"aprobar","risk":"medium","description":"sod.resources_editar__timesheets_aprobar","roles_conflict":[]},
    {"module_a":"absences","action_a":"editar","module_b":"absences","action_b":"aprobar","risk":"high","description":"sod.absences_editar__absences_aprobar","roles_conflict":["hr"]},
    {"module_a":"settings","action_a":"editar","module_b":"approvals","action_b":"aprobar","risk":"critical","description":"sod.settings_editar__approvals_aprobar","roles_conflict":["admin"]},
    {"module_a":"timesheets","action_a":"crear","module_b":"timesheets","action_b":"aprobar","risk":"high","description":"sod.timesheets_crear__timesheets_aprobar","roles_conflict":["pm","team_lead"]},
    {"module_a":"grc","action_a":"editar","module_b":"approvals","action_b":"aprobar","risk":"critical","description":"sod.grc_editar__approvals_aprobar","roles_conflict":["admin"]},
    # Segunda auditoría 2026-11: presupuestos y Service Desk (servicios del
    # catálogo, planes de despliegue de cambios) también bloquean la autoaprobación.
    {"module_a":"budgets","action_a":"crear","module_b":"budgets","action_b":"aprobar","risk":"high","description":"sod.budgets_crear__budgets_aprobar","roles_conflict":[]},
    {"module_a":"sd","action_a":"crear","module_b":"sd","action_b":"aprobar","risk":"high","description":"sod.sd_crear__sd_aprobar","roles_conflict":[]},
    # Auditorías F2 (30-11-2026, docs/AUDITORIAS.md §11.7): reglas del módulo. Ninguna lleva `aprobar` en el
    # lado B (no son de autoaprobación); las aplica `auditorias/comun.exigir_segregacion`, que registra aquí.
    {"module_a":"auditorias","action_a":"ser_auditado","module_b":"auditorias","action_b":"auditar","risk":"high","description":"sod.auditorias_ser_auditado__auditorias_auditar","roles_conflict":[]},
    {"module_a":"auditorias","action_a":"ejecutar","module_b":"auditorias","action_b":"cerrar","risk":"high","description":"sod.auditorias_ejecutar__auditorias_cerrar","roles_conflict":[]},
    {"module_a":"auditorias","action_a":"corregir","module_b":"auditorias","action_b":"cerrar_hallazgo","risk":"high","description":"sod.auditorias_corregir__auditorias_cerrar_hallazgo","roles_conflict":[]},
    {"module_a":"auditorias","action_a":"hacer_accion","module_b":"auditorias","action_b":"verificar","risk":"high","description":"sod.auditorias_hacer_accion__auditorias_verificar","roles_conflict":[]},
    {"module_a":"auditorias","action_a":"disenar","module_b":"auditorias","action_b":"publicar","risk":"medium","description":"sod.auditorias_disenar__auditorias_publicar","roles_conflict":[]},
    # Auditorías F6 (30-11-2026, docs/AUDITORIAS.md §15.4): quien propone el programa anual no lo aprueba (ISO 19011).
    # Se aplica mientras la regla de la empresa esté activa (desactivarla en la matriz SoD la apaga).
    {"module_a":"auditorias","action_a":"proponer_programa","module_b":"auditorias","action_b":"aprobar_programa","risk":"high","description":"sod.auditorias_proponer_programa__auditorias_aprobar_programa","roles_conflict":[]},
]


def sembrar_reglas_por_defecto(db: Session, organization_id: Optional[str], commit: bool = True) -> None:
    """Siembra las reglas SoD por defecto en esa empresa si no tiene ninguna. Idempotente.

    Segunda auditoría 2026-11: antes sólo se sembraban al abrir la pestaña SoD,
    así que en una empresa donde nadie la había abierto ninguna autoaprobación
    quedaba registrada (el 403 sí se daba). Se llama al crear la empresa y,
    sin commit, en la primera comprobación de autoaprobación.
    """
    from app.services.grc_service import ensure_sod_seeded
    ensure_sod_seeded(db, DEFAULT_SOD_RULES, organization_id, commit=commit)


def regla_de_autoaprobacion(db: Session, entity_type: str, organization_id: Optional[str]):
    """La regla SoD «quien pide no aprueba» que aplica a esa entidad en esa empresa, o None.

    Coincide con el nombre de la entidad o con su módulo GRC, misma entidad en
    los dos lados y `aprobar` en el segundo; prefiere `crear` en el primero.
    """
    if organization_id:
        sembrar_reglas_por_defecto(db, organization_id, commit=False)
    candidatos = {entity_type, MODULO_GRC_DE_ENTIDAD.get(entity_type, entity_type)}
    q = db.query(SodRule).filter(
        SodRule.module_a.in_(candidatos),
        SodRule.module_b == SodRule.module_a,
        SodRule.action_b == "aprobar",
        SodRule.is_active == True,  # noqa: E712
    )
    if organization_id:
        from app.db.session import sin_filtro_de_tenant
        with sin_filtro_de_tenant(db):   # la empresa se nombra explícitamente
            reglas = q.filter(SodRule.organization_id == organization_id).all()
    else:
        reglas = q.all()
    return next((r for r in reglas if r.action_a == "crear"), reglas[0] if reglas else None)


def record_self_approval_violation_for_request(
    db: Session,
    entity_type: str,
    request_id: str,
    requested_by: str,
    actor_id: str,
    actor_role: Optional[str],
    organization_id: Optional[str] = None,
    context_type: str = "approval_request",
) -> bool:
    """
    Detect and record SoD violation when request creator tries to self-approve.

    Returns True when the violation condition is met, otherwise False. No hace
    commit. Es el único sitio que registra la autoaprobación: lo usan la bandeja
    de aprobaciones (`approval_engine._record_sod_violation`) y las rutas de
    aprobación directa (`approval_engine.exigir_que_no_sea_suyo`).
    """
    if not requested_by or requested_by != actor_id:
        return False

    matching = regla_de_autoaprobacion(db, entity_type, organization_id)
    if matching:
        record_sod_violation(
            db=db,
            rule_id=matching.id,
            user_id=actor_id,
            role=actor_role,
            context_type=context_type,
            context_id=request_id,
            organization_id=organization_id or matching.organization_id,
        )
    else:
        # PENDIENTE 59 (09-12-2026): sin regla SoD de ese módulo en la empresa el 403 se daba igual pero no quedaba
        # rastro; ahora el intento queda en la cadena de auditoría común (sin infracción, que necesita regla).
        _log_sod_violation_event(db, actor_id, None, context_type, request_id, organization_id)

    return True
