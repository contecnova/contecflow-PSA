"""Explicador de accesos: ¿puede este usuario hacer esto, y qué capa lo decide? (revisión 2026-11).

Contecflow apila varias capas de permiso y, hasta ahora, un admin sólo veía un
403 sin saber de dónde venía. Esto recorre las capas **en el orden en que se
aplican** a una petición y dice qué responde cada una:

1. ABAC (políticas de la empresa; dependencia del router),
2. matriz GRC (rol × módulo × acción; dependencia del router),
3. cuenta y empresa (usuario activo, empresa no desactivada),
4. módulos del rol (`custom_roles.module_access`),
5. permisos por proyecto (si la ruta lleva `{project_id}`),
6. rol que exige el endpoint (`require_admin` y compañía).

Cada capa usa la MISMA función de decisión que la que deniega de verdad
(`modulos.modulo_cerrado`, `permisos_de_proyecto.decidir`, `grc_enforce.decidir`,
`abac_enforce.evaluar`), así que lo que se explica es lo que pasa. Gana la
primera que deniega.

Lo que no ve: las comprobaciones que un endpoint hace DENTRO de su servicio
(algunas rutas comprueban el rol ahí, no en la firma) y el aislamiento entre
empresas, que no deniega sino que esconde las filas ajenas (404). Se dice.
"""
from __future__ import annotations
import logging

import inspect
import re
from typing import Optional

from starlette.routing import Match
from app.core.codigos_de_error import error

PERMITE, DENIEGA, NO_APLICA, NO_SE_SABE = "allow", "deny", "not_applicable", "unknown"


def _capa(id_: str, veredicto: str, detalle: str, **datos) -> dict:
    return {"layer": id_, "verdict": veredicto, "detail": detalle, **datos}


def _ruta(app, metodo: str, camino: str):
    """(ruta, parámetros) que contestaría: la primera coincidencia completa, como Starlette."""
    alcance = {"type": "http", "path": camino, "method": metodo, "root_path": ""}
    parcial = None
    for r in app.routes:
        if not hasattr(r, "matches") or getattr(r, "dependant", None) is None:
            continue
        coincide, hijo = r.matches(alcance)
        if coincide == Match.FULL:
            return r, hijo.get("path_params", {}), None
        if coincide == Match.PARTIAL and parcial is None:
            parcial = r
    return None, {}, parcial


def _guardas(dependant) -> dict:
    """Qué exige la firma del endpoint, recorriendo su árbol de dependencias."""
    from app.core import deps
    conocidas = (deps.get_current_user, deps.get_current_active_user)
    roles: set[str] = set()
    capacidades: set[str] = set()
    propias: set[str] = set()
    salida = {"superadmin": False, "user": False, "client": False}
    pendientes = [dependant]
    while pendientes:
        d = pendientes.pop()
        llamada = getattr(d, "call", None)
        hijas = getattr(d, "dependencies", []) or []
        if isinstance(llamada, deps.RequireRole):
            roles |= {getattr(r, "value", r) for r in llamada.roles}
        elif isinstance(llamada, deps.RequiereCapacidad):
            # 23-11-2026: la guarda por capacidad (`requiere_capacidad`) se evalúa
            # con la misma función que la API (`capacidades.tiene`); antes caía
            # en «guarda propia» y el veredicto quedaba en «no se sabe».
            capacidades.add(llamada.capacidad)
            salida["user"] = True
            pendientes.extend(h for h in hijas if getattr(h, "call", None) not in conocidas)
            continue
        elif llamada is deps.require_superadmin:
            salida["superadmin"] = True
        elif llamada in conocidas:
            salida["user"] = True
        elif llamada is getattr(deps, "get_current_client", None):
            salida["client"] = True
        elif d is not dependant and any(getattr(h, "call", None) in conocidas for h in hijas):
            # Una guarda del propio módulo (p. ej. `_require_admin`) que recibe al
            # usuario: casi siempre mira el rol, pero aquí no se puede evaluar.
            propias.add(getattr(llamada, "__name__", type(llamada).__name__))
        pendientes.extend(hijas)
    salida["roles"] = sorted(roles)
    salida["capacidades"] = sorted(capacidades)
    salida["custom"] = sorted(propias)
    return salida


#: Señales de que el cuerpo del endpoint decide por su cuenta (rol o 403 propio).
#: 23-11-2026: también `error(403, ...)`/`error_http(403, ...)` (errores con código)
#: y `.role != X` (el `\b` tras `!=` nunca casaba con el espacio de detrás).
_EN_EL_CUERPO = re.compile(r"\bverify_\w+\(|\brequire_\w+\(|HTTPException\(\s*(?:status_code\s*=\s*)?403"
                           r"|\berror(?:_http)?\(\s*(?:status_code\s*=\s*)?(?:403|status\.HTTP_403_FORBIDDEN)\b"
                           r"|status\.HTTP_403_FORBIDDEN|\.role\s*(?:!=|==|\bnot in\b|\bin\b)")


def _comprueba_en_el_cuerpo(endpoint) -> bool:
    try:
        fuente = inspect.getsource(inspect.unwrap(endpoint))
    except (OSError, TypeError):
        return False
    cuerpo = fuente.split(":\n", 1)[-1]          # sin la firma, donde ya están las guardas
    return bool(_EN_EL_CUERPO.search(cuerpo))


def usuario_explicable(db, quien_pregunta, user_id: str):
    """El usuario a explicar: un admin, sólo gente de su empresa; el superadmin, cualquiera. 404 si no."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.user import User
    with sin_filtro_de_tenant(db):
        usuario = db.get(User, user_id)
    if usuario is None or (not quien_pregunta.is_superadmin
                           and usuario.organization_id != quien_pregunta.organization_id):
        raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    return usuario


def _camino_normalizado(camino: str) -> str:
    camino = "/" + (camino or "").strip().lstrip("/")
    if not camino.startswith("/api/"):
        camino = "/api/v1" + camino
    return camino.split("?", 1)[0]


def _capa_sin_ruta(parcial) -> dict:
    if parcial is not None:
        return _capa("route", DENIEGA, "method_not_allowed",
                     allowed_methods=sorted((parcial.methods or set()) - {"HEAD", "OPTIONS"}))
    return _capa("route", DENIEGA, "not_found")


def _capa_abac(db, usuario, camino: str) -> dict:
    """1. ABAC (dependencia del router): sólo si el prefijo está cubierto y la empresa tiene políticas."""
    from app.core import abac_enforce
    from app.core.abac_dependency import _resolve_coverage

    cobertura = _resolve_coverage(camino)
    if cobertura is None or abac_enforce._abac_no_aplica(usuario, cobertura[0]):
        return _capa("abac", NO_APLICA, "not_covered" if cobertura is None else "exempt_user")
    tipo, accion = cobertura
    try:
        permitido, aplicadas, _ = abac_enforce.evaluar(db, usuario, usuario.organization_id, tipo, None, accion,
                                                      auditar=False)
    except Exception:
        logging.getLogger(__name__).debug("explicar: excepcion ignorada", exc_info=True)
        return _capa("abac", DENIEGA, "evaluation_error", resource_type=tipo, action=accion)
    if not aplicadas:
        return _capa("abac", NO_APLICA, "no_matching_policy", resource_type=tipo, action=accion)
    return _capa("abac", PERMITE if permitido else DENIEGA, "policies",
                 resource_type=tipo, action=accion, policies=[str(p) for p in aplicadas])


def _capa_grc(db, usuario, metodo: str, camino: str) -> dict:
    """2. Matriz GRC (dependencia del router)."""
    from app.core import grc_enforce
    from app.core.grc_catalog import action_for, module_for_path

    modulo, accion = module_for_path(camino), action_for(metodo, camino)
    if modulo is None or accion is None:
        return _capa("grc", NO_APLICA, "exempt_path")
    d = grc_enforce.decidir(db, usuario, modulo, accion, usuario.organization_id)
    veredicto = DENIEGA if d["denied"] else (PERMITE if d["reason"] == "allowed" else NO_APLICA)
    return _capa("grc", veredicto, d["reason"], module=modulo, action=accion, role=d["role"],
                 company_row=d.get("company_row"))


def _capa_cuenta(db, usuario, guardas: dict) -> dict:
    """3. Cuenta y empresa (dentro de get_current_user)."""
    from app.models.mfa import Organization

    if guardas["client"] and not guardas["user"]:
        return _capa("account", DENIEGA, "portal_route")
    if not getattr(usuario, "is_active", True):
        return _capa("account", DENIEGA, "user_inactive")
    empresa = db.get(Organization, usuario.organization_id) if usuario.organization_id else None
    if empresa is not None and not empresa.is_active and not usuario.is_superadmin:
        return _capa("account", DENIEGA, "company_inactive")
    return _capa("account", PERMITE, "active")


def _capa_proyecto(db, usuario, metodo: str, camino: str, parametros: dict) -> dict:
    from app.core import permisos_de_proyecto

    proyecto = parametros.get("project_id")
    nivel, motivo = permisos_de_proyecto.decidir(db, usuario, metodo, camino, proyecto)
    if not proyecto:
        return _capa("project", NO_APLICA, "no_project_in_route")
    if motivo:
        return _capa("project", DENIEGA, motivo, level=nivel, project_id=proyecto)
    return _capa("project", PERMITE if nivel else NO_APLICA,
                 "level_allows" if nivel else "no_row_for_user", level=nivel, project_id=proyecto)


def _capas_de_modulos_y_proyecto(db, usuario, guardas: dict, metodo: str, camino: str,
                                 parametros: dict) -> list[dict]:
    """4 y 5. Módulos del rol y permisos por proyecto (también dentro de get_current_user)."""
    from app.core import modulos

    if not (guardas["user"] or guardas["roles"] or guardas["superadmin"]):
        return [_capa("modules", NO_APLICA, "no_user_guard"), _capa("project", NO_APLICA, "no_user_guard")]
    cerrado = modulos.modulo_cerrado(db, usuario, camino)
    capa_modulos = (_capa("modules", DENIEGA, "module_closed", module=cerrado) if cerrado
                    else _capa("modules", NO_APLICA if not modulos.vetados(db, usuario) else PERMITE,
                               "no_closed_modules" if not modulos.vetados(db, usuario) else "route_not_in_closed"))
    return [capa_modulos, _capa_proyecto(db, usuario, metodo, camino, parametros)]


def _capacidades_que_faltan(db, usuario, guardas: dict) -> list:
    if not guardas["capacidades"] or usuario.is_superadmin:
        return []
    from app.core import capacidades as _capacidades
    return [c for c in guardas["capacidades"] if not _capacidades.tiene(db, usuario, c)]


def _rol_que_deniega(db, usuario, guardas: dict, rol) -> Optional[dict]:
    """La capa de rol cuando la firma lo decide por sí sola (superadmin, rol o capacidad que falta)."""
    faltan = _capacidades_que_faltan(db, usuario, guardas)
    if guardas["superadmin"]:
        return _capa("role", PERMITE if usuario.is_superadmin else DENIEGA, "requires_superadmin", role=rol)
    if guardas["roles"] and not (usuario.is_superadmin or rol in guardas["roles"]):
        return _capa("role", DENIEGA, "requires_roles", required=guardas["roles"], role=rol)
    if faltan:
        from app.core.capacidades import CAPACIDADES
        return _capa("role", DENIEGA, "requires_capability", capabilities=faltan, role=rol,
                     required=sorted({r for c in faltan for r in CAPACIDADES[c].roles}))
    return None


def _rol_que_deja_pasar(guardas: dict, rol, endpoint) -> dict:
    if _comprueba_en_el_cuerpo(endpoint):
        # La firma deja pasar (o no pide rol), pero el cuerpo decide por su cuenta.
        return _capa("role", NO_SE_SABE, "in_body_check", role=rol, required=guardas["roles"] or None)
    if guardas["custom"]:
        # Con una guarda propia además del rol (p. ej. `editor_de_contenido`), el
        # rol deja pasar pero decide la propia: «no se sabe», no «permite».
        return _capa("role", NO_SE_SABE, "custom_guard", guards=guardas["custom"], role=rol)
    if guardas["roles"]:
        return _capa("role", PERMITE, "requires_roles", required=guardas["roles"], role=rol)
    if guardas["capacidades"]:
        return _capa("role", PERMITE, "requires_capability", capabilities=guardas["capacidades"], role=rol)
    if guardas["user"]:
        return _capa("role", PERMITE, "any_signed_in_user", role=rol)
    return _capa("role", NO_SE_SABE, "no_guard_in_signature")


def _capa_rol(db, usuario, guardas: dict, rol, endpoint) -> dict:
    """6. Rol (o capacidad) que exige la firma del endpoint."""
    return _rol_que_deniega(db, usuario, guardas, rol) or _rol_que_deja_pasar(guardas, rol, endpoint)


def _capa_servicio(usuario, metodo: str, plantilla: str, rol) -> dict:
    """Lo que no se ve desde fuera, salvo las reglas de servicio registradas."""
    regla = _REGLAS_DE_SERVICIO.get((metodo, plantilla))
    if regla is not None and not regla[0](usuario):
        return _capa("service", DENIEGA, regla[1], role=rol)
    return _capa("service", NO_SE_SABE, "service_checks_not_visible")


def explicar(db, app, usuario, metodo: str, camino: str) -> dict:
    metodo = (metodo or "GET").upper()
    camino = _camino_normalizado(camino)
    rol = getattr(usuario.role, "value", usuario.role)

    ruta, parametros, parcial = _ruta(app, metodo, camino)
    if ruta is None:
        return _resumen(usuario, metodo, camino, None, [_capa_sin_ruta(parcial)])
    guardas = _guardas(ruta.dependant)
    capas = [
        _capa("route", PERMITE, "found", template=ruta.path),
        _capa_abac(db, usuario, camino),
        _capa_grc(db, usuario, metodo, camino),
        _capa_cuenta(db, usuario, guardas),
        *_capas_de_modulos_y_proyecto(db, usuario, guardas, metodo, camino, parametros),
        _capa_rol(db, usuario, guardas, rol, ruta.endpoint),
        _capa_servicio(usuario, metodo, ruta.path, rol),
        _capa("tenant", NO_APLICA, "other_company_rows_hidden"),
    ]
    return _resumen(usuario, metodo, camino, ruta.path, capas)


def permisos() -> list[str]:
    """Los permisos que se pueden preguntar, por su clave. El nombre lo pone la pantalla en su idioma (`permiso.*`)."""
    from app.core.capacidades import CAPACIDADES
    return list(CAPACIDADES)


def _capas_del_permiso(db, usuario, nombre: str) -> list[dict]:
    """Módulos del rol y rol, con la misma decisión que la guarda (`capacidades.tiene`, elevaciones incluidas)."""
    from app.core import capacidades, modulos
    permiso = capacidades.CAPACIDADES[nombre]
    rol = getattr(usuario.role, "value", usuario.role)
    datos = {"role": rol, "required": list(permiso.roles)}
    if capacidades.tiene(db, usuario, nombre):
        return [_capa("modules", NO_APLICA, "no_closed_modules"), _capa("role", PERMITE, "has_permission", **datos)]
    if rol in permiso.roles and permiso.modulo in modulos.vetados(db, usuario):
        return [_capa("modules", DENIEGA, "module_closed", module=permiso.modulo),
                _capa("role", PERMITE, "has_permission", **datos)]
    return [_capa("modules", NO_APLICA, "no_closed_modules"),
            _capa("role", DENIEGA, "requires_roles" if permiso.roles else "requires_superadmin", **datos)]


def explicar_permiso(db, usuario, nombre: str, proyecto: Optional[str] = None) -> dict:
    """PENDIENTE 84 (17-12-2026): lo mismo, preguntado por un permiso y no por una operación de la API. Las políticas y
    la matriz se miran en la llamada que abre ese permiso (su `sonda`); con `proyecto`, también su permiso en él."""
    from app.core.capacidades import CAPACIDADES
    if nombre not in CAPACIDADES:
        raise error(404, "no_encontrado", que="permiso")
    capas = [_capa_cuenta(db, usuario, {"client": False, "user": True}), *_capas_del_permiso(db, usuario, nombre)]
    sonda = CAPACIDADES[nombre].sonda
    if sonda is not None:
        camino = sonda.ruta.split("?", 1)[0]
        capas += [_capa_abac(db, usuario, camino), _capa_grc(db, usuario, sonda.metodo, camino)]
    if proyecto:
        capas.append(_capa_proyecto(db, usuario, "GET", f"/api/v1/projects/{proyecto}", {"project_id": proyecto}))
    return {**_resumen(usuario, None, None, None, capas), "permission": nombre}


def _ve_el_organigrama(usuario) -> bool:
    from app.services.politica_de_visibilidad import ve_contacto_ajeno
    return ve_contacto_ajeno(usuario)


#: Reglas que un endpoint aplica DENTRO de su servicio y que dependen solo de
#: quién pregunta: (método, plantilla) -> (la MISMA función de decisión, motivo).
#: Segunda auditoría 2026-11: el organigrama ya no es para empleado ni
#: subcontratado (`politica_de_visibilidad.exigir_organigrama`).
_REGLAS_DE_SERVICIO = {
    ("GET", "/api/v1/users/org-chart"): (_ve_el_organigrama, "org_chart_not_for_role"),
}


#: El orden en que las capas actúan en una petición real.
ORDEN = ("route", "abac", "grc", "account", "modules", "project", "role", "service", "tenant")


def _resumen(usuario, metodo: Optional[str], camino: Optional[str], plantilla: Optional[str], capas: list[dict]) -> dict:
    capas.sort(key=lambda c: ORDEN.index(c["layer"]))
    primera = next((c for c in capas if c["verdict"] == DENIEGA), None)
    rol = next((c for c in capas if c["layer"] == "role"), None)
    # Sin una capa que deniegue, «permite» sólo si el rol del endpoint lo deja
    # claro; una guarda propia o una ruta sin usuario quedan en «no se sabe».
    veredicto = DENIEGA if primera else (PERMITE if rol and rol["verdict"] == PERMITE else NO_SE_SABE)
    return {"user": {"id": usuario.id, "name": getattr(usuario, "full_name", None),
                     "role": getattr(usuario.role, "value", usuario.role),
                     "is_superadmin": bool(usuario.is_superadmin)},
            "method": metodo, "path": camino, "template": plantilla,
            "verdict": veredicto,
            "decided_by": primera["layer"] if primera else None,
            "layers": capas}
