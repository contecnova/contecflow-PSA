"""Quién puede usar cada herramienta del asistente (chat, agente y MCP).

Segunda auditoría 2026-11. Las herramientas eran una API paralela sin guardas:
por MCP (que admite a cualquier empleado) se leían los usuarios con su correo,
los contratos o las imputaciones de toda la empresa, y se cambiaba el estado de
cualquier proyecto o ticket. Ahora cada herramienta declara su **endpoint REST
equivalente** y hereda sus dos guardas de entrada:

- la capacidad (`app/core/capacidades.py`; 23-11-2026, M9: antes la `RequireRole`
  de la ruta, ahora la capacidad con esos mismos roles; `None` = cualquier sesión);
- la matriz GRC: el módulo sale de la ruta (`grc_catalog.module_for_path`), como
  en `enforce_grc_matrix`, y la acción es la del método.

El ALCANCE de los datos (qué proyectos, tickets o personas ve) lo aplica cada
herramienta con las mismas funciones que su listado (`scope_projects_query`,
`scope_ticket_query`, `politica_de_visibilidad`...), y las que escriben llaman
al mismo servicio que el endpoint (con su ABAC). Una herramienta sin política
no se ejecuta: falla cerrada (`tests/test_herramientas_ia_alcance_2026_11.py`
comprueba que todas la tienen y que su ruta existe).
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session



@dataclass(frozen=True)
class Politica:
    metodo: str                   #: método HTTP del endpoint equivalente
    ruta: str                     #: su ruta bajo /api/v1, tal como está registrada
    capacidad: Optional[str]      #: su capacidad (antes su guarda de rol); None = cualquier sesión


_GET, _POST, _PATCH = "GET", "POST", "PATCH"

POLITICAS: dict[str, Politica] = {
    # Proyectos
    "get_project_status":    Politica(_GET, "/projects/{project_id}", None),
    "search_projects":       Politica(_GET, "/projects", None),
    "get_dashboard_summary": Politica(_GET, "/dashboard/projects-health", "panel.gestionar"),
    "get_budget_status":     Politica(_GET, "/dashboard/projects-health", "panel.gestionar"),
    "update_project_status": Politica(_PATCH, "/projects/{project_id}", "proyectos.dirigir"),
    # Riesgos
    "get_project_risks":     Politica(_GET, "/risks/{project_id}", None),
    "get_all_risks":         Politica(_GET, "/risks/all/portfolio", "proyectos.responsables"),
    "create_risk":           Politica(_POST, "/risks/{project_id}", "proyectos.dirigir"),
    # Tareas
    "get_overdue_tasks":     Politica(_GET, "/tasks", None),
    "create_task":           Politica(_POST, "/tasks", "tareas.usar"),
    "update_task":           Politica(_PATCH, "/tasks/{task_id}", None),
    # Service desk
    "get_open_tickets":      Politica(_GET, "/sd/tickets", None),
    "update_ticket_status":  Politica(_PATCH, "/sd/tickets/{ticket_id}", None),
    "reassign_tickets":      Politica(_PATCH, "/sd/tickets/{ticket_id}", "sd.gestionar"),
    # Entrega
    "get_milestones":        Politica(_GET, "/milestones/project/{project_id}", None),
    "get_change_requests":   Politica(_GET, "/changes/{project_id}", None),
    "get_contracts":         Politica(_GET, "/contracts", "contratos.gestionar"),
    "get_deliverables":      Politica(_GET, "/deliverables/{project_id}", None),
    "get_sprints":           Politica(_GET, "/sprints/{project_id}/sprints", None),
    # Finanzas
    "get_expenses":          Politica(_GET, "/expenses/team", "gastos.responsables"),
    "get_invoices":          Politica(_GET, "/invoices", "facturacion.gestionar"),
    "get_profitability":     Politica(_GET, "/profitability/projects", "finanzas.gestionar"),
    "get_approvals":         Politica(_GET, "/approvals/stats", "aprobaciones.gestionar"),
    "get_pipeline":          Politica(_GET, "/pipeline", "comercial.gestionar"),
    "get_clients":           Politica(_GET, "/clients", None),
    # OKRs
    "get_okrs":              Politica(_GET, "/okrs", None),
    # Personas y recursos
    "get_resource_availability": Politica(_GET, "/resources/availability-matrix", "recursos.gestionar"),
    "get_users_list":        Politica(_GET, "/users", "personas.usar"),
    "get_imputations":       Politica(_GET, "/imputations", None),
    "get_absences":          Politica(_GET, "/absences", None),
    "get_timesheets":        Politica(_GET, "/timesheets/team", "partes.gestionar"),
    "get_skills":            Politica(_GET, "/skills/matrix", "competencias.gestionar"),
    "get_capacity_plans":    Politica(_GET, "/capacity/plans", "recursos.gestionar"),
    # Transversales
    "get_alerts":            Politica(_GET, "/alerts", None),
    "search_all":            Politica(_GET, "/global-search", None),
    # Sin ruta REST propia: solo existe como acción del agente (`POST /ai/agent`).
    "send_notification":     Politica(_POST, "/ai/agent", "ia.gestionar"),
    "get_git_activity":      Politica(_GET, "/git/pull-requests", None),
    # Asistente de reuniones (19-11-2026): solo las reuniones visibles (consultas.visibles).
    "search_meetings":       Politica(_GET, "/meeting-assistant/search", "reuniones.usar"),
    # CMDB de software (19-11-2026): solo lectura, la guarda de `/cmdb/software/where-used`.
    "search_software_inventory": Politica(_GET, "/cmdb/software/where-used", "software.ver"),
    # Motor analítico (F4, 29-11-2026): las rutas de `/analitica` y sus capacidades.
    "consultar_metrica":     Politica(_POST, "/analitica/metricas/{clave}/consultar", "analitica.metricas"),
    "preguntar_datos":       Politica(_POST, "/analitica/preguntar", "analitica.preguntar"),
    "explicar_cambio":       Politica(_POST, "/analitica/metricas/{clave}/explicar", "analitica.metricas"),
    # Documentos (F2 del gestor documental, 30-11-2026): las rutas de `/conocimiento` y sus capacidades;
    # los permisos de cada documento, los de F1 en SQL (los mismos que la pantalla).
    "buscar_documentos":     Politica(_GET, "/conocimiento/buscar", "documentos.ver"),
    "preguntar_documentos":  Politica(_POST, "/conocimiento/preguntar", "conocimiento.preguntar"),
}


#: Herramientas del asistente del PORTAL DE CLIENTES (service desk, mejoras de
#: mercado 16-11-2026). Las usa un cliente del portal, no un empleado: no hay
#: rol, y cada una declara el endpoint del portal que la respalda (la misma
#: ruta, el mismo acotado al cliente). Las que escriben piden confirmacion del
#: cliente (`escribe=True`). Sin politica, no se ejecuta.
@dataclass(frozen=True)
class PoliticaDelPortal:
    metodo: str
    ruta: str
    escribe: bool


POLITICAS_DEL_PORTAL: dict[str, PoliticaDelPortal] = {
    "portal_ticket_status":   PoliticaDelPortal(_GET, "/sd/tickets/client/my", False),
    # 17-11-2026: el asistente con IA busca en la base de conocimiento publicada
    # (solo articulos publicos, en el idioma del cliente si hay version).
    "portal_kb_search":       PoliticaDelPortal(_GET, "/sd/kb/suggest", False),
    "portal_catalog_request": PoliticaDelPortal(_POST, "/sd/tickets/client", True),
    "portal_password_reset":  PoliticaDelPortal(_POST, "/sd/tickets/client", True),
    # PENDIENTE 76 (portal de valor, `app/services/portal_valor/asistente.py`): el asistente de SU cuenta, solo
    # lectura acotada a la empresa cliente y a los permisos del usuario del portal.
    "cuenta_incidencias":     PoliticaDelPortal(_GET, "/portal/valor/estado", False),
    "cuenta_gasto":           PoliticaDelPortal(_GET, "/portal/valor/proyecto", False),
    "cuenta_decisiones":      PoliticaDelPortal(_GET, "/portal/asistente", False),
    "cuenta_aprobaciones":    PoliticaDelPortal(_GET, "/portal/valor/aprobaciones", False),
    "cuenta_facturas":        PoliticaDelPortal(_GET, "/portal/valor/facturas", False),
    "cuenta_valor":           PoliticaDelPortal(_GET, "/portal/valor/portada", False),
    # PENDIENTE 91 (asistente único del portal): sus proyectos, lo que contestaba el antiguo chat flotante.
    "cuenta_proyectos":       PoliticaDelPortal(_GET, "/portal/dashboard", False),
}


def codigo_de_denegacion_del_portal(db: Session, cliente, herramienta: str) -> Optional[tuple[str, dict]]:
    """`(codigo, datos)` del motivo por el que el cliente del portal no puede usar
    la herramienta (catalogo `app.core.codigos_de_error`), o None.

    Falla cerrado: sin politica, cliente inactivo o sin empresa, no se ejecuta.
    16-11-2026: codigo y datos en vez de texto, para que el portal lo pinte en
    el idioma del cliente (`err_srv.<codigo>`).
    """
    if POLITICAS_DEL_PORTAL.get(herramienta) is None:
        return "herramienta_sin_politica", {"herramienta": herramienta}
    if cliente is None or not getattr(cliente, "is_active", True) or not getattr(cliente, "organization_id", None):
        return "acceso_denegado", {}
    return None


def denegacion_del_portal(db: Session, cliente, herramienta: str) -> Optional[str]:
    """Motivo (texto en castellano) por el que el cliente del portal no puede usar
    la herramienta, o None. El codigo, en `codigo_de_denegacion_del_portal`."""
    from app.core.codigos_de_error import texto
    motivo = codigo_de_denegacion_del_portal(db, cliente, herramienta)
    return texto(*motivo) if motivo else None


def codigo_de_denegacion(db: Session, user, herramienta: str) -> Optional[tuple[str, dict]]:
    """`(clave, datos)` del motivo por el que `user` no puede usar `herramienta`
    (clave de `textos_de_salida`, `politica.*`), o None si puede (19-11-2026)."""
    politica = POLITICAS.get(herramienta)
    if politica is None:
        return "politica.herramienta_sin_politica", {"herramienta": herramienta}
    if getattr(user, "is_superadmin", False):
        return None
    if politica.capacidad is not None:
        from app.core import capacidades as _capacidades
        if not _capacidades.tiene(db, user, politica.capacidad):
            return "politica.herramienta_rol", {"herramienta": herramienta}
    from app.core.grc_catalog import action_for, module_for_path
    from app.core.grc_enforce import decidir
    ruta = "/api/v1" + politica.ruta
    modulo, accion = module_for_path(ruta), action_for(politica.metodo, ruta)
    if modulo and accion and decidir(db, user, modulo, accion, getattr(user, "organization_id", None))["denied"]:
        return "politica.herramienta_grc", {"accion": accion, "modulo": modulo}
    return None


def denegacion(db: Session, user, herramienta: str) -> Optional[str]:
    """Motivo por el que `user` no puede usar `herramienta`, o None si puede.

    19-11-2026: en el idioma de `user` (antes castellano fijo); lo lee el
    asistente, el cliente MCP y quien mira el registro de herramientas.
    """
    motivo = codigo_de_denegacion(db, user, herramienta)
    if not motivo:
        return None
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto
    idioma = idioma_de_salida(db, user_id=getattr(user, "id", None),
                              org_id=getattr(user, "organization_id", None))
    return texto(motivo[0], idioma, **motivo[1])


# ── Alcance compartido por las herramientas ───────────────────────────────────

def proyectos_visibles(db: Session, user):
    """Subconsulta de ids de los proyectos que ve `user` (`scope_projects_query`)."""
    from app.models.project import Project
    from app.services.project_service import scope_projects_query
    sub = scope_projects_query(db.query(Project.id), db, user).subquery()
    return db.query(sub.c.id)


def buscar_proyecto(db: Session, user, texto: str, limite: int = 1):
    """Proyecto(s) por id, nombre o código, entre los que ve `user`."""
    from app.models.project import Project
    from app.services.project_service import scope_projects_query
    if not texto:
        return [] if limite > 1 else None
    q = scope_projects_query(db.query(Project), db, user).filter(
        or_(Project.id == texto, contiene(Project.name, texto), contiene(Project.code, texto))
    )
    return q.limit(limite).all() if limite > 1 else q.first()


def por_proyecto_visible(q, columna, tool_input: dict, db: Session, user):
    """Acota `q` (por su `columna` de proyecto) a los proyectos que ve `user` y,
    si la herramienta pide uno (`project_id`: id, nombre o código), a ese. Un
    proyecto pedido que no ve deja la consulta vacía (antes se ignoraba el
    filtro y salía todo)."""
    pid = tool_input.get("project_id")
    if pid:
        proyecto = buscar_proyecto(db, user, pid)
        return q.filter(columna == proyecto.id) if proyecto else q.filter(False)
    return q.filter(columna.in_(proyectos_visibles(db, user)))


def buscar_persona(db: Session, user, nombre: str):
    """Persona por nombre, entre las que ve `user` (`politica_de_visibilidad`)."""
    from app.models.user import User
    from app.services import politica_de_visibilidad
    from app.services.user_service import scope_users_query
    q = scope_users_query(db.query(User), user).filter(contiene(User.full_name, nombre))
    from app.services import rgpd_tratamiento as rt
    q = politica_de_visibilidad.acotar_personas(q, db, user)
    # PENDIENTE 7b: una persona fuera del tratamiento con IA no se encuentra desde el agente.
    return rt.acotar_consulta(q, db, getattr(user, "organization_id", None), rt.IA, User.id, "ia/buscar-persona", user,
                              propio=getattr(user, "id", None)).first()
