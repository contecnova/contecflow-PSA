"""
grc.py — Governance, Risk & Compliance API

La matriz de permisos por rol SE APLICA en el camino de la petición desde la
auditoría 2026-08 (hallazgo 27). Antes no: `check_permission()` llevaba escrito
"Used by other API endpoints to enforce GRC" y tenía cero invocaciones, y en el
frontend sólo la leía la propia pantalla de GRC. Era un bucle cerrado —
desmarcar una casilla no cambiaba nada.

── Cómo se aplica ahora ──────────────────────────────────────────────────────
`app/core/grc_enforce.py::enforce_grc_matrix` cuelga como dependencia de los
routers v1 y v2 (registrado en app/main.py). Es una dependencia y no un
middleware por la misma razón que ABAC: las dependencias se resuelven después de
la autenticación, los middlewares antes.

El modelo es DENEGACIÓN ADITIVA: una fila sólo puede quitar permiso, nunca darlo.
Sin fila, deciden los controles de siempre. Con `allowed=True` tampoco se
promueve nada por encima del RBAC. El razonamiento completo está en la cabecera
de grc_enforce.py.

── Cobertura ─────────────────────────────────────────────────────────────────
El módulo y la acción de cada permiso se DERIVAN de la ruta (ver
app/core/grc_catalog.py): el módulo del primer segmento del path, la acción del
método HTTP matizado por el path para distinguir `aprobar` y `exportar`.

Eso lleva la cobertura de los 15 módulos que enumeraba DEFAULT_MATRIX a todos
los dominios no exentos que expone la API (111 medidos en la revisión GRC
2026-11b) — antes quedaban fuera áreas financieramente sensibles como budgets,
revenue, profitability, accounting, revenue-recognition, user-costs, rate-cards,
imputations, pipeline, gdpr y organizations. Y no hay lista que mantener: un
dominio nuevo entra en la matriz el día que se añade su primera ruta, y las
casillas globales de un dominio cuya ruta se borra se retiran solas
(`grc_service.ensure_matrix_covers_all_modules`).

DEFAULT_MATRIX es la opinión inicial sobre una docena de módulos; el resto se
siembra permisivo para que activar la aplicación no cierre de golpe lo que nunca
se configuró. `tests/test_grc_enforcement.py` prueba por HTTP que denegar una
casilla produce un 403 de verdad.

── Segregación de Funciones (SoD) ────────────────────────────────────────────
Su regla nuclear se aplica en el motor de aprobaciones y en las rutas de
aprobación directa (`approval_engine.exigir_que_no_sea_suyo`): el solicitante no
puede aprobar su propia solicitud (403). Esa regla está escrita en el código, no
sale de la tabla SodRule. La infracción se registra, en la empresa de la regla,
con un único registrador (`grc_sod.record_self_approval_violation_for_request`)
que traduce la entidad a su módulo GRC (`expense` → `expenses`). Una regla
entre módulos distintos sólo la evalúa `/sod-check` (limitación conocida, ver
tests/test_grc_coverage.py).

Expone:
  - Matriz de permisos por rol (RolePermission) — lectura y escritura, APLICADA
  - Reglas SoD (SodRule) — CRUD (aplicación parcial, ver arriba)
  - Violaciones SoD (SodViolation) — listado, resolución
  - Audit log GRC — lectura paginada
  - Comprobación SoD ad-hoc

Todos los cambios de permisos y violaciones quedan registrados en la auditoría común encadenada (audit_logs, resource «grc»; D-15).
"""
import json
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query, Request
from app.schemas.grc import PermissionUpdate, SodRuleIn, SodRuleUpdate, ViolationResolveIn
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.deps import requiere_capacidad
from app.core.network import ip_del_cliente
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services.grc_sod import record_sod_violation as _record_sod_violation
import app.services.grc_service as grc_svc
from app.core.codigos_de_error import error_http
from app.core.responses import APIListResponse, APIResponse
from app.core.constantes import MAX_LISTA_LARGA, MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error

router = APIRouter(tags=["GRC"])

# ── Default permission matrix (used for DB seeding) ──────────────────────────
#  Format: role -> module -> action -> allowed (bool)
#
# Revisión GRC 2026-11b: se quitaron los módulos `service_desk` y `hr`, que no
# corresponden a ninguna ruta (el Service Desk vive en /sd y las ausencias en
# /absences): sus casillas se sembraban, se pintaban y no gobernaban nada. No
# se renombraron a `sd`/`absences` a propósito: sus valores en False habrían
# pasado a DENEGAR de verdad (p. ej. que un PM pida sus ausencias). Esos
# módulos nacen permitidos, como el resto; restringirlos es decisión de producto.
#
# 01-12-2026: fuera `reports`. Las rutas `/reports/*` se retiraron con el constructor único de
# informes (motor analítico F5, `/analitica/informes`) y sus casillas ya no gobernaban nada. No se
# pasaron a `analitica` a propósito: el «no» de `employee` habría cerrado de verdad la analítica.
DEFAULT_MATRIX = {
    "admin":     { m: {a: True  for a in ["ver","crear","editar","eliminar","aprobar","exportar"]}
                   for m in ["projects","tasks","timesheets","invoices","expenses","resources",
                              "contracts","clients","settings","approvals","alm","grc"] },
    "pm":        {
        "projects":    {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "tasks":       {"ver":True,"crear":True,"editar":True,"eliminar":True, "aprobar":False,"exportar":True},
        "timesheets":  {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "invoices":    {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":True},
        "expenses":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":True,"exportar":True},
        "resources":   {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "contracts":   {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "clients":     {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "settings":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "approvals":   {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":False},
        "alm":         {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":True},
        "grc":         {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
    },
    "team_lead": {
        "projects":    {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":True},
        "tasks":       {"ver":True,"crear":True,"editar":True,"eliminar":True, "aprobar":False,"exportar":True},
        "timesheets":  {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "invoices":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
        "expenses":    {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "resources":   {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":True},
        "contracts":   {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "clients":     {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "settings":    {"ver":False,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "approvals":   {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":False},
        "alm":         {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":True},
        "grc":         {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
    },
    "employee": {
        "projects":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "tasks":       {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":False},
        "timesheets":  {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":False},
        "invoices":    {"ver":False,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "expenses":    {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":False,"exportar":False},
        "resources":   {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "contracts":   {"ver":False,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "clients":     {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "settings":    {"ver":False,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "approvals":   {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "alm":         {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "grc":         {"ver":False,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
    },
    "hr": {
        "projects":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
        "tasks":       {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
        "timesheets":  {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "invoices":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
        "expenses":    {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "resources":   {"ver":True,"crear":True,"editar":True,"eliminar":False,"aprobar":True,"exportar":True},
        "contracts":   {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "clients":     {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "settings":    {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":False},
        "approvals":   {"ver":True,"crear":True,"editar":False,"eliminar":False,"aprobar":True,"exportar":False},
        "alm":         {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
        "grc":         {"ver":True,"crear":False,"editar":False,"eliminar":False,"aprobar":False,"exportar":True},
    },
    # Revisión GRC 2026-11b: el rol `subcontractor` (UserRole) no tenía fila y la
    # pantalla lo pintaba todo en rojo sin que se aplicara nada. Sin opinión
    # propia: sus casillas nacen permitidas (la matriz sólo resta) y el
    # administrador puede cerrarlas. El antiguo rol `client` se quitó: el
    # cliente entra por el portal (`ClientUser`, exento de GRC) y sus filas no
    # gobernaban nada.
    #
    # Segunda auditoría 2026-11: el subcontratado nace SIN acceso a los módulos
    # financieros y de administración (todas sus acciones en False). En
    # `settings` y `users` sólo se le quita escribir/crear/borrar: la interfaz
    # lee `/settings/app-translations`, los estados de tarea y
    # `/users/me/preferences`, y edita su perfil con `PATCH /users/me`. `sd` y
    # `absences` siguen permitidos. Sólo cambia las casillas globales que se
    # siembran de nuevo (instalación nueva o «Resetear matriz» del
    # superadministrador): las ya sembradas no se tocan.
    "subcontractor": {
        **{m: {a: False for a in ["ver", "crear", "editar", "eliminar", "aprobar", "exportar"]}
           for m in ["budgets", "invoices", "revenue-recognition", "accounting", "user-costs", "rate-cards",
                     "profitability", "organizations", "grc", "gdpr"]},
        # Las seis acciones declaradas (sin casillas implícitas): lee ajustes y
        # personas y edita su perfil; aprobar/exportar no tienen ruta en estos
        # módulos, así que nacen cerradas (mínimo privilegio).
        "settings": {"ver": True, "crear": False, "editar": False, "eliminar": False,
                     "aprobar": False, "exportar": False},
        "users": {"ver": True, "crear": False, "editar": True, "eliminar": False,
                  "aprobar": False, "exportar": False},
    },
}

# Segunda auditoría 2026-11: las reglas SoD por defecto viven en el servicio
# (`grc_sod`), que las siembra al crear la empresa y, en las que ya existían,
# la primera vez que se comprueba una autoaprobación. Se reexportan aquí.
from app.services.grc_sod import DEFAULT_SOD_RULES
from app.services.textos_de_salida import texto
import json as _json
from app.core.grc_catalog import GRC_ACTIONS
from datetime import datetime, timezone
from fastapi.responses import Response


# ── Helpers ───────────────────────────────────────────────────────────────────

def _log_grc(db: Session, user_id: Optional[str], action_type: str,
             resource_type: Optional[str] = None, resource_id: Optional[str] = None,
             detail=None, ip: Optional[str] = None, severity: str = "info"):
    grc_svc.log_grc_entry(db, user_id, action_type, resource_type, resource_id, detail, ip, severity)


def _org(user) -> Optional[str]:
    return getattr(user, "organization_id", None)


def _ensure_matrix_seeded(db: Session, request: Request):
    grc_svc.ensure_matrix_seeded(db, DEFAULT_MATRIX)
    # Completa la matriz para todos los módulos que expone la API, derivados del
    # router (auditoría 2026-08, hallazgo 28), y retira las casillas globales que
    # ya no gobiernan nada (revisión GRC 2026-11b). Es idempotente.
    grc_svc.ensure_matrix_covers_all_modules(db, DEFAULT_MATRIX, request.app)


def _ensure_sod_seeded(db: Session, organization_id: Optional[str] = None):
    grc_svc.ensure_sod_seeded(db, DEFAULT_SOD_RULES, organization_id)


# ── Schemas ───────────────────────────────────────────────────────────────────





# ── Permission Matrix ─────────────────────────────────────────────────────────

# ── Informe de cumplimiento (revisión 2026-11) ───────────────────────────────
@router.get("/compliance-report", summary="Informe de evidencias medido sobre el sistema (admin)")
def compliance_report(signed: bool = Query(False), db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("gobierno.administrar"))):
    from app.services import informe_de_cumplimiento
    if not signed:
        # PENDIENTE 147: en pantalla, el informe precalculado si vale (su `generated_at` es cuándo se midió); el
        # firmado para el auditor se mide siempre ahora.
        from app.services import resumenes_precalculados as resumenes
        informe, _calculado_en = resumenes.servir(
            db, "cumplimiento.informe", {},
            lambda: informe_de_cumplimiento.generar(db, current_user.organization_id),
            empresa=current_user.organization_id)
        return APIResponse.ok(data=informe)
    informe = informe_de_cumplimiento.generar(db, current_user.organization_id)
    doc = informe_de_cumplimiento.firmar_y_registrar(db, current_user, informe)
    nombre = f"compliance-report-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.json"
    return Response(_json.dumps(doc, ensure_ascii=False, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


# ── Explicador de accesos (revisión 2026-11) ─────────────────────────────────
@router.get("/access-explainer", summary="¿Puede este usuario hacer esto y qué capa lo decide? (admin)")
def access_explainer(
    request: Request,
    user_id: str = Query(..., max_length=36),
    permission: Optional[str] = Query(None, max_length=80, description="Permiso (`/access-explainer/permissions`)"),
    project_id: Optional[str] = Query(None, max_length=36, description="Con `permission`: en este proyecto"),
    method: str = Query("GET", max_length=10, description="Con `path`: una operación concreta de la API"),
    path: Optional[str] = Query(None, min_length=1, max_length=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    from app.services import explicar_acceso
    usuario = explicar_acceso.usuario_explicable(db, current_user, user_id)
    if permission:
        return APIResponse.ok(data=explicar_acceso.explicar_permiso(db, usuario, permission, project_id))
    if not path:
        raise error_http(422, "campos_obligatorios", campos="permission")
    return APIResponse.ok(data=explicar_acceso.explicar(db, request.app, usuario, method, path))


@router.get("/access-explainer/permissions", summary="Permisos que se pueden preguntar al explicador de accesos (admin)")
def access_explainer_permissions(current_user: User = Depends(requiere_capacidad("gobierno.administrar"))):
    from app.services import explicar_acceso
    return APIResponse.ok(data=explicar_acceso.permisos())


@router.get("/permissions", summary="Obtener matriz de permisos completa")
def get_permissions(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.gestionar")),
):
    _ensure_matrix_seeded(db, request)
    rows = grc_svc.get_all_permissions(db, _org(current_user))
    # Revisión GRC 2026-11b: sólo lo que gobierna algo hoy (una excepción de la
    # empresa sobre un módulo ya borrado no se pinta).
    vivas = grc_svc.celdas_vivas(request.app, DEFAULT_MATRIX)

    # Build nested dict: role -> module -> action -> allowed
    matrix: dict = {}
    for row in rows:
        if (row.role, row.module, row.action) in vivas:
            matrix.setdefault(row.role, {}).setdefault(row.module, {})[row.action] = row.allowed
    modulos = sorted({m for (_, m, _) in vivas})
    # Revisión GRC 16-11-2026: el vocabulario de acciones también lo da la API
    # (la pantalla lo llevaba copiado a mano).
    return APIResponse.ok(data={"matrix": matrix, "modules": modulos, "roles": list(DEFAULT_MATRIX),
                                "actions": list(GRC_ACTIONS)})


@router.patch("/permissions/{role}/{module}/{action}", summary="Actualizar un permiso")
def update_permission(
    role: str, module: str, action: str,
    body: PermissionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    _ensure_matrix_seeded(db, request)
    # Revisión GRC 2026-11b: una casilla que no corresponde a ninguna ruta (o a
    # un rol inexistente) se guardaba igual y no gobernaba nada.
    if (role, module, action) not in grc_svc.celdas_vivas(request.app, DEFAULT_MATRIX):
        raise error(422, "grc_permiso_no_valido", rol=role, recurso=module, operacion=action)
    row, old_val = grc_svc.upsert_permission(db, role, module, action, body.allowed, current_user.id,
                                             _org(current_user))
    _log_grc(db, current_user.id, "permission_changed", "role_permission",
             f"{role}/{module}/{action}",
             {"old": old_val, "new": body.allowed, "role": role, "module": module, "action": action},
             ip=ip_del_cliente(request),
             severity="warning")
    grc_svc.commit_db(db)
    return APIResponse.ok(data={"role": role, "module": module, "action": action, "allowed": body.allowed})


@router.post("/permissions/seed", summary="Resetear matriz al estado por defecto")
def seed_permissions(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    """Borra todos los permisos y los recrea con la matriz por defecto."""
    grc_svc.reset_permission_matrix(db, DEFAULT_MATRIX, _org(current_user))
    _log_grc(db, current_user.id, "permission_matrix_reset", severity="critical")
    grc_svc.commit_db(db)
    return APIResponse.ok(data={"ok": True, "message": texto("grc.matriz_restaurada")})


# ── SoD Rules ─────────────────────────────────────────────────────────────────

@router.get("/sod-rules", summary="Listar reglas SoD")
def list_sod_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.gestionar")),
):
    _ensure_sod_seeded(db, _org(current_user))
    rules = grc_svc.list_sod_rules_db(db, _org(current_user))
    items = [_rule_out(r) for r in rules]
    return APIListResponse.ok(items=items, total=len(items))


_rule_out = grc_svc.serialize_sod_rule


@router.post("/sod-rules", summary="Crear nueva regla SoD")
def create_sod_rule(
    payload: SodRuleIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    grc_svc.validar_regla_sod(db, request.app, DEFAULT_MATRIX, _org(current_user), payload.model_dump())
    grc_svc.exigir_regla_sod_unica(db, _org(current_user), payload.model_dump())
    rule = grc_svc.create_sod_rule_db(
        db,
        name=payload.name,
        module_a=payload.module_a, action_a=payload.action_a,
        module_b=payload.module_b, action_b=payload.action_b,
        risk=payload.risk, description=payload.description,
        roles_conflict=payload.roles_conflict,
        mitigated_by_workflow_id=payload.mitigated_by_workflow_id,
        created_by=current_user.id,
        organization_id=_org(current_user),
    )
    _log_grc(db, current_user.id, "sod_rule_created", "sod_rule", rule.id,
             {"code": rule.code, **payload.model_dump()}, ip=ip_del_cliente(request),
             severity="warning")
    grc_svc.commit_db(db)
    db.refresh(rule)
    return APIResponse.ok(data=_rule_out(rule))


_OPERACIONES_SOD = ("module_a", "action_a", "module_b", "action_b")


@router.patch("/sod-rules/{rule_id}", summary="Actualizar regla SoD")
def update_sod_rule(
    rule_id: str,
    payload: SodRuleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    rule = grc_svc.get_sod_rule_or_404(db, rule_id, _org(current_user))
    cambios = payload.model_dump(exclude_unset=True)
    # Revisión GRC 16-11-2026: se valida lo que cambia (ver validar_regla_sod).
    a_validar = {k: cambios[k] for k in ("mitigated_by_workflow_id",) if k in cambios}
    if cambios.get("roles_conflict"):
        # Sólo los roles que se añaden: uno antiguo que ya estaba no impide editar la regla.
        ya = set(json.loads(rule.roles_conflict or "[]"))
        a_validar["roles_conflict"] = [r for r in cambios["roles_conflict"] if r not in ya]
    if any(k in cambios for k in _OPERACIONES_SOD):
        a_validar.update({k: cambios.get(k, getattr(rule, k)) for k in _OPERACIONES_SOD})
    grc_svc.validar_regla_sod(db, request.app, DEFAULT_MATRIX, _org(current_user), a_validar)
    grc_svc.exigir_regla_sod_unica(db, _org(current_user), a_validar, rule_id=rule.id)
    # Revisión GRC 2026-11b: editar o borrar una regla SoD no dejaba rastro.
    _log_grc(db, current_user.id, "sod_rule_updated", "sod_rule", rule.id, {"code": rule.code, **cambios},
             ip=ip_del_cliente(request), severity="warning")
    grc_svc.update_sod_rule_db(db, rule, cambios)
    return APIResponse.ok(data=_rule_out(rule))


@router.delete("/sod-rules/{rule_id}", summary="Eliminar regla SoD")
def delete_sod_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    enforce_abac(db, current_user, "grc_sod_rule", rule_id, action="delete")
    rule = grc_svc.get_sod_rule_or_404(db, rule_id, _org(current_user))
    _log_grc(db, current_user.id, "sod_rule_deleted", "sod_rule", rule.id,
             {"code": rule.code, "module_a": rule.module_a, "action_a": rule.action_a, "module_b": rule.module_b,
              "action_b": rule.action_b}, severity="critical")
    grc_svc.delete_sod_rule_db(db, rule, current_user.id)
    return APIResponse.ok(data={"ok": True})


# ── SoD Check ─────────────────────────────────────────────────────────────────

@router.get("/sod-check", summary="Verificar violaciones SoD activas por rol")
def sod_check(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.gestionar")),
):
    """
    Para cada regla SoD activa, determina qué roles tienen AMBAS acciones permitidas
    (es decir, tienen el conflicto potencial) y lo devuelve como lista de violaciones.
    """
    _ensure_matrix_seeded(db, request)
    _ensure_sod_seeded(db, _org(current_user))

    rules = grc_svc.get_active_sod_rules(db, _org(current_user))
    # Revisión GRC 16-11-2026: la matriz efectiva se lee UNA vez (antes eran dos
    # consultas por regla y rol: con 10 reglas y 6 roles, 120 viajes a la base).
    efectiva = {(c.role, c.module, c.action): c.allowed
                for c in grc_svc.get_all_permissions(db, _org(current_user))}
    violations = []
    # Revisión GRC 16-11-2026: una regla cuyas dos operaciones no son casillas de
    # la matriz (p. ej. «aprobar» facturas, que no tiene ruta propia y sólo
    # vigila el registro de autoaprobaciones) no puede dar conflicto aquí. Antes
    # se callaba y parecía «sin conflictos»; ahora se dice.
    no_evaluables = [rule.id for rule in rules
                     if not json.loads(rule.roles_conflict or "[]") and (not any((r, rule.module_a, rule.action_a) in efectiva for r in DEFAULT_MATRIX)
                     or not any((r, rule.module_b, rule.action_b) in efectiva for r in DEFAULT_MATRIX))]
    for rule in rules:
        # PENDIENTE 6 (04-12-2026): `roles_conflict` (roles con conflicto conocido, que declara quien
        # mantiene la regla) no se evaluaba: una regla que la matriz no puede comprobar quedaba muda.
        # Ahora cuenta también: el rol sale como conflicto «declarado» aunque la matriz no lo vea.
        declarados = set(json.loads(rule.roles_conflict or "[]"))
        for role in list(DEFAULT_MATRIX) + sorted(declarados - set(DEFAULT_MATRIX)):
            por_matriz = bool(efectiva.get((role, rule.module_a, rule.action_a))
                              and efectiva.get((role, rule.module_b, rule.action_b)))
            if por_matriz or role in declarados:
                violations.append({
                    "rule_id": rule.id,
                    # PENDIENTE 95a: la pantalla dice «SOD-001 · Nombre», nunca el id.
                    "rule_code": rule.code, "rule_name": grc_svc.nombre_de_regla_sod(rule),
                    "rule_description": grc_svc.serialize_sod_rule(rule)["description"],
                    "module_a": rule.module_a, "action_a": rule.action_a,
                    "module_b": rule.module_b, "action_b": rule.action_b,
                    "risk": rule.risk,
                    "conflicting_role": role,
                    "source": "matrix" if por_matriz else "declared",
                    "mitigated": bool(rule.mitigated_by_workflow_id),
                })
    return APIResponse.ok(data={"violations": violations, "count": len(violations),
                                "not_evaluable_rule_ids": no_evaluables})


# ── SoD Violations (runtime) ──────────────────────────────────────────────────

@router.get("/violations", summary="Listar violaciones SoD detectadas")
def list_violations(
    resolved: Optional[bool] = Query(None),
    limit: int = Query(50, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.gestionar")),
):
    rows = grc_svc.list_violations_db(db, resolved, limit, _org(current_user))
    items = [_violation_out(v) for v in rows]
    return APIListResponse.ok(items=items, total=len(items))


_violation_out = grc_svc.serialize_violation


@router.patch("/violations/{violation_id}/resolve", summary="Marcar violación SoD como resuelta")
def resolve_violation(
    violation_id: str,
    payload: ViolationResolveIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    v = grc_svc.get_violation_or_404(db, violation_id, _org(current_user))
    if v.resolved:   # revisión GRC 16-11-2026: resolver dos veces pisaba la nota y la fecha
        raise error(409, "violacion_ya_resuelta")
    _log_grc(db, current_user.id, "sod_violation_resolved", "sod_violation", violation_id,
             {"note": payload.resolution_note}, severity="info")
    grc_svc.resolve_violation_db(db, v, payload.resolution_note, current_user.id)
    return APIResponse.ok(data=_violation_out(v))


# ── Audit Log ─────────────────────────────────────────────────────────────────

@router.get("/audit-log", summary="Historial de auditoría GRC")
def get_audit_log(
    severity: Optional[Literal["info", "warning", "critical"]] = Query(None),
    action_type: Optional[str] = Query(None, max_length=80),
    limit: int = Query(100, le=MAX_LISTA_LARGA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("gobierno.administrar")),
):
    rows = grc_svc.list_audit_log_db(db, severity, action_type, limit, _org(current_user))
    # D-15: los eventos viven en la auditoria comun; la forma de la respuesta es la de siempre.
    items = [grc_svc.evento_grc_como_dict(e) for e in rows]
    return APIListResponse.ok(items=items, total=len(items))


def record_sod_violation(
    db: Session,
    rule_id: str,
    user_id: Optional[str],
    role: Optional[str],
    context_type: Optional[str],
    context_id: Optional[str],
):
    """
    Records a SoD violation in grc_sod_violations.
    Called from approvals and other enforcement points.
    """
    _record_sod_violation(
        db=db,
        rule_id=rule_id,
        user_id=user_id,
        role=role,
        context_type=context_type,
        context_id=context_id,
    )
