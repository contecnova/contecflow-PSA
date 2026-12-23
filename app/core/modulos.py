"""Acceso por modulo de los roles (`custom_roles.module_access`).

Auditoria 2026-11. La tabla se editaba en Ajustes > Roles y nadie la leia; y no
habia forma de asignar un rol personalizado a una persona. Ahora:

- El rol base (`users.role`: admin, pm, team_lead, hr, employee, subcontractor)
  sigue decidiendo que puede hacer cada uno. El acceso por modulo **solo
  restringe**: nunca da a nadie algo que su rol base no tuviera.
- Manda el rol personalizado asignado (`users.custom_role_id`); si no tiene, la
  fila de sistema de su rol base en su organizacion.
- Un modulo marcado como `false` se cierra en la API (403 en sus rutas) y en la
  pantalla (desaparece del menu y su ruta lleva a /403). Un modulo que no
  aparece en el JSON queda abierto.
- Un admin (y el superadmin) no se restringe nunca: es quien puede deshacerlo.
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import Request, status
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.db.session import sin_filtro_de_tenant
from app.models.advanced_config import CustomRole

#: modulo -> (prefijos de la API, rutas de la pantalla). Los nombres son los
#: de `advanced_config_service.DEFAULT_MODULES`.
MODULOS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "dashboard":     (("/api/v1/dashboard",), ("/projects-dashboard", "/executive", "/team-dashboard")),
    "projects":      (("/api/v1/projects", "/api/v1/portfolios", "/api/v1/milestones", "/api/v1/epics",
                       "/api/v1/sprints"),
                      ("/projects", "/portfolio", "/sprints", "/sprint-planning", "/sprint-charts", "/epics",
                       "/epic-gantt", "/gantt")),
    "tasks":         (("/api/v1/tasks", "/api/v1/task-dependencies"), ("/tasks", "/kanban-advanced")),
    "imputations":   (("/api/v1/imputations",), ("/imputar", "/time", "/timer")),
    "timesheets":    (("/api/v1/timesheets",), ("/timesheets",)),
    "resources":     (("/api/v1/resources", "/api/v1/resource-forecast", "/api/v1/resource-demand"),
                      ("/resources", "/resource-forecast", "/resource-scheduler")),
    "capacity":      (("/api/v1/capacity",), ("/capacity",)),
    "profitability": (("/api/v1/profitability", "/api/v1/revenue", "/api/v1/revenue-forecast"),
                      ("/profitability", "/finance-dashboard", "/revenue")),
    "pipeline":      (("/api/v1/pipeline",), ("/pipeline",)),
    "contracts":     (("/api/v1/contracts", "/api/v1/contracts-ai"), ("/contracts", "/contracts-ai")),
    "risks":         (("/api/v1/risks", "/api/v1/risk-scores"), ("/risks", "/risk-scores")),
    "changes":       (("/api/v1/changes",), ("/changes",)),
    "deliverables":  (("/api/v1/deliverables",), ("/deliverables",)),
    "skills":        (("/api/v1/skills",), ("/skills",)),
    "absences":      (("/api/v1/absences",), ("/absences",)),
    "reports":       (("/api/v1/reports", "/api/v1/analytics", "/api/v1/bi", "/api/v1/analitica"),
                      ("/reports", "/informes", "/bi")),
    "alerts":        (("/api/v1/alerts",), ("/alerts",)),
    "exports":       (("/api/v1/pdf",), ("/exports",)),
    "settings":      (("/api/v1/settings", "/api/v1/advanced-config"), ("/settings",)),
    # PENDIENTE 75 (docs/FDE.md): contecflow para FDE. PENDIENTE 76: la parte del equipo del portal de valor
    # (`/portal-valor`, pestaña «Portal del cliente» de FDE) usa `fde.trabajo` y se cierra con el módulo.
    "fde":           (("/api/v1/fde", "/api/v1/portal-valor"), ("/fde",)),
}

#: Lecturas que la propia aplicacion necesita para arrancar, aunque el modulo
#: este cerrado (zona horaria, moneda, tiempo de inactividad).
_SIEMPRE = ("/api/v1/settings/org-defaults", "/api/v1/settings/general")


def _cubre(ruta: str, prefijo: str) -> bool:
    return ruta == prefijo or ruta.startswith(prefijo + "/")


def _rol_efectivo(db: Session, user):

    org = getattr(user, "organization_id", None)
    with sin_filtro_de_tenant(db):
        if getattr(user, "custom_role_id", None):
            rol = db.query(CustomRole).filter(CustomRole.id == user.custom_role_id,
                                              CustomRole.is_active.is_(True),
                                              CustomRole.organization_id == org).first()
            if rol is not None:
                return rol
        base = getattr(user.role, "value", user.role)
        return db.query(CustomRole).filter(CustomRole.name == base, CustomRole.is_system.is_(True),
                                           CustomRole.is_active.is_(True),
                                           CustomRole.organization_id == org).first() if org else None


def vetados(db: Session, user) -> set[str]:
    """Modulos cerrados para `user` (vacio para admin y superadmin)."""
    if getattr(user, "is_superadmin", False) or getattr(user.role, "value", user.role) == "admin":
        return set()
    # PENDIENTE 14 (06-12-2026): se evalúa en cada petición; caché corta por empresa y rol, que se vacía al
    # guardar un rol (app/core/cache_de_politicas.py).
    from app.core import cache_de_politicas as _cp
    clave = (getattr(user, "organization_id", None), getattr(user, "custom_role_id", None),
             getattr(user.role, "value", user.role))
    return set(_cp.obtener(_cp.ROLES, clave, lambda: frozenset(_vetados_sin_cache(db, user))))


def _vetados_sin_cache(db: Session, user) -> set[str]:
    rol = _rol_efectivo(db, user)
    if rol is None or not rol.module_access:
        return set()
    try:
        acceso = json.loads(rol.module_access) or {}
    except ValueError:
        return set()
    return {m for m in MODULOS if acceso.get(m) is False}


def modulo_cerrado(db: Session, user, ruta: str) -> Optional[str]:
    """El modulo cerrado para `user` al que pertenece la ruta, o None.

    Revisión 2026-11: la misma decisión la usan `comprobar` y el explicador de
    accesos, para que lo que este cuenta sea lo que de verdad pasa.
    """
    if not ruta.startswith("/api/") or ruta in _SIEMPRE:
        return None
    for modulo in sorted(vetados(db, user)):
        if any(_cubre(ruta, p) for p in MODULOS[modulo][0]):
            return modulo
    return None


def comprobar(db: Session, user, request: Request) -> None:
    """403 si la ruta pertenece a un modulo cerrado para este usuario."""
    modulo = modulo_cerrado(db, user, request.url.path)
    if modulo:
        raise error(status.HTTP_403_FORBIDDEN, "modulo_sin_acceso_rol", modulo=modulo)


def rutas_cerradas(db: Session, user) -> list[str]:
    """Rutas de la pantalla que el menu esconde y el enrutador lleva a /403."""
    return sorted({r for m in vetados(db, user) for r in MODULOS[m][1]})


def con_rutas_cerradas(db: Session, user):
    """El usuario con `blocked_routes` y `capacidades` puestos, para `UserPublic`.

    19-11-2026: también las capacidades efectivas (`app.core.capacidades`), que
    la pantalla usa para rutas, menú, pestañas y botones.
    """
    # import tardío: ciclo con app.core.capacidades
    from app.core.capacidades import capacidades_efectivas
    user.blocked_routes = rutas_cerradas(db, user)
    user.capacidades = capacidades_efectivas(db, user)   # PENDIENTE 54: con las elevadas ahora
    # 23-11-2026: cambio de contraseña obligatorio, caducidad y MFA pendiente
    # (docs/seguridad/politicas_de_cuenta.md); la pantalla lo pide o avisa.
    try:
        from app.services.seguridad_de_cuentas.guardas import marcas
        user.account_security = marcas(db, user)
    except Exception:
        __import__("logging").getLogger(__name__).warning("account_security no calculado", exc_info=True)
        user.account_security = None
    return user


def validar_acceso(module_access: Optional[dict]) -> None:
    if not module_access:
        return
    desconocidos = sorted(set(module_access) - set(MODULOS))
    if desconocidos:
        raise error(422, "modulos_desconocidos", modulos=', '.join(desconocidos))
