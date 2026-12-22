"""Piezas comunes del portal de valor (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md §2).

Acceso del cliente: el usuario del portal (`ClientUser`) ve SOLO lo de su empresa cliente (`client_org_id`; si no la
tiene, la del primer proyecto que puede ver) y, dentro, lo que sus permisos de siempre dejan:

- `can_view_budget`: facturas, pagos y presupuesto del proyecto;
- `can_approve_deliverables`: decidir aprobaciones y elegir los destinatarios del informe;
- cualquier usuario activo: valor, informes publicados, estado, proyecto (sin presupuesto), asistente y votos.

Cada consulta va además acotada a la empresa (`organization_id`) y la sesión del portal lleva el contexto de tenant
(`get_current_client` → `publicar_contexto_de_tenant`). Las escrituras dejan rastro en la cadena HMAC.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from typing import Iterable, Optional

from app.core import timeutil
from app.core.codigos_de_error import error

#: (entidad de numeración, prefijo) de cada ficha con código.
PREFIJOS = {"portal_informe": "INF-", "portal_aprobacion": "APC-", "portal_pago": "PAG-"}

#: Ajustes en vivo del grupo `portal_valor` (tipo de cada uno).
AJUSTES = {
    "PORTAL_INFORME_DIA_PREPARACION": "int", "PORTAL_INFORME_HORA_ENVIO": "int", "PORTAL_INFORME_ENLACE_DIAS": "int",
    "PORTAL_INFORME_MAX_TOKENS": "int", "PORTAL_PASARELA_DE_PAGO": "str", "PORTAL_VOTOS_PESO": "float",
    "PORTAL_VOTOS_RETENCION_DIAS": "int", "PORTAL_DESTINATARIOS_RETENCION_DIAS": "int",
    "PORTAL_ASISTENTE_CUENTA_MAX_TOKENS": "int", "PORTAL_DISPONIBILIDAD_DIAS": "int",
}

#: Función de la IA (Hub de IA → «Por función»): informe ejecutivo y asistente de la cuenta.
MODULO_IA = "portal_valor"
#: Turnos anteriores de la conversación que se le pasan a la IA como contexto, y su largo.
MAX_TURNOS = 6
MAX_LARGO_DE_TURNO = 1000
_JSON = re.compile(r"\{.*\}", re.S)


def leer_json(texto: Optional[str]) -> Optional[dict]:
    """El objeto JSON de la respuesta de la IA (aunque venga con texto alrededor), o None."""
    hallado = _JSON.search(texto or "")
    if not hallado:
        return None
    try:
        datos = json.loads(hallado.group(0))
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


def turnos_para_la_ia(historial: Optional[list]) -> list[dict]:
    """Los últimos `MAX_TURNOS` turnos válidos (`user`/`assistant`, recortados); el primero, del cliente."""
    salida = []
    for turno in (historial or [])[-MAX_TURNOS:]:
        rol = (turno or {}).get("role")
        contenido = str((turno or {}).get("content") or "").strip()[:MAX_LARGO_DE_TURNO]
        if rol in ("user", "assistant") and contenido:
            salida.append({"role": rol, "content": contenido})
    while salida and salida[0]["role"] != "user":
        salida.pop(0)
    return salida


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def hoy() -> date:
    return timeutil.today()


def iso(v) -> Optional[str]:
    if v is None:
        return None
    return v.isoformat() if hasattr(v, "isoformat") else str(v)


def num(v) -> Optional[float]:
    return None if v is None else float(v)


def ajustes(db, org: str):
    from app.services.settings_service import get_runtime_namespace
    return get_runtime_namespace(db, AJUSTES, org_id=org)


def codigo_nuevo(db, entidad: str, org: str) -> str:
    """PREFIJO-0001 por empresa con la numeración común (`app/services/numbering.py`)."""
    from app.services.numbering import siguiente_codigo
    return siguiente_codigo(db, entidad, prefijo=PREFIJOS[entidad], relleno=4, org_id=org)


def ids_de_proyectos(db, cliente) -> list:
    """Los proyectos del usuario del portal, una vez por petición (93, 21-12-2026).

    Las confirmaciones intermedias (gasto de IA, mensajes) caducan al cliente y cada `get_project_ids()` volvía a
    cargar sus proyectos y fases: 4 consultas de más en cada pregunta al asistente. Solo para lecturas."""
    clave = ("_ids_de_proyectos", getattr(cliente, "id", None))
    en_sesion = getattr(db, "info", None)
    if isinstance(en_sesion, dict) and clave in en_sesion:
        return list(en_sesion[clave])
    ids = list(cliente.get_project_ids() or [])
    if isinstance(en_sesion, dict):
        en_sesion[clave] = ids
    return list(ids)


def cliente_de(db, cliente) -> str:
    """La empresa cliente del usuario del portal; 403 `portal_sin_cliente` si no tiene ninguna."""
    if getattr(cliente, "client_org_id", None):
        return cliente.client_org_id
    # 21-12-2026 (PENDIENTE 91): el asistente del portal la pedía 6 veces por pregunta; una por petición.
    clave = ("_cliente_de", getattr(cliente, "id", None))
    en_sesion = getattr(db, "info", None)
    if isinstance(en_sesion, dict) and clave in en_sesion:
        valor = en_sesion[clave]
    else:
        from app.models.project import Project
        ids = ids_de_proyectos(db, cliente)
        fila = db.query(Project.client_id).filter(
            Project.organization_id == cliente.organization_id, Project.id.in_(ids),
            Project.client_id.isnot(None)).first() if ids else None
        valor = fila[0] if fila and fila[0] else None
        if isinstance(en_sesion, dict):
            en_sesion[clave] = valor
    if valor:
        return valor
    raise error(403, "portal_sin_cliente")


def exigir(cliente, permiso: str) -> None:
    """403 `portal_sin_permiso` si el usuario del portal no tiene ese permiso (`can_*`)."""
    if not getattr(cliente, permiso, False):
        raise error(403, "portal_sin_permiso", permiso=permiso)


def proyectos_visibles(db, cliente) -> list:
    """Los proyectos del cliente que el usuario del portal puede ver (los suyos de siempre)."""
    from app.models.project import Project
    ids = ids_de_proyectos(db, cliente)
    if not ids:
        return []
    return (db.query(Project).filter(Project.organization_id == cliente.organization_id, Project.id.in_(ids))
            .order_by(Project.code).all())


def proyectos_de_la_empresa(db, org: str, client_id: str) -> list:
    """Todos los proyectos de la empresa cliente (votos: las peticiones de su empresa)."""
    from app.models.project import Project
    return db.query(Project).filter(Project.organization_id == org, Project.client_id == client_id).all()


def idioma_del_cliente(db, cliente) -> str:
    # PENDIENTE 97: su idioma si su empresa lo ofrece en el portal; si no, el de por defecto del portal.
    from app.services.idiomas_del_portal import idioma_para_el_cliente
    return idioma_para_el_cliente(db, cliente)


def auditar_cliente(db, cliente, accion: str, recurso: str, ident: Optional[str], nombre: Optional[str],
                    valores: Optional[dict] = None) -> None:
    """Rastro en la cadena HMAC de lo que hace un usuario del portal (no es un `User`)."""
    from app.services.audit import audit_log
    audit_log(db, None, accion, recurso, ident, nombre, new_values=valores or {},
              metadata={"client_user_id": cliente.id, "portal": True},
              organization_id=cliente.organization_id, user_name=(cliente.full_name or cliente.email or "")[:120])


def nombres_de_proyectos(db, org: str, ids: Iterable[Optional[str]]) -> dict:
    from app.models.project import Project
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {p.id: {"codigo": p.code, "nombre": p.name}
            for p in db.query(Project).filter(Project.organization_id == org, Project.id.in_(ids))}


def usuarios_del_cliente(db, org: str, client_id: str, permiso: Optional[str] = None) -> list:
    """Usuarios activos del portal de esa empresa cliente (por `client_org_id` o por sus proyectos)."""
    from sqlalchemy import or_
    from app.models.client_portal import ClientUser, client_user_projects
    from app.models.project import Project
    proyectos = db.query(Project.id).filter(Project.organization_id == org, Project.client_id == client_id)
    con_proyecto = db.query(client_user_projects.c.client_user_id).filter(
        client_user_projects.c.project_id.in_(proyectos))
    q = db.query(ClientUser).filter(ClientUser.organization_id == org, ClientUser.is_active.isnot(False),
                                    ClientUser.archived_at.is_(None),
                                    or_(ClientUser.client_org_id == client_id, ClientUser.project_id.in_(proyectos),
                                        ClientUser.id.in_(con_proyecto)))
    if permiso:
        q = q.filter(getattr(ClientUser, permiso).isnot(False))
    return q.all()


def ultima_entrada_por_cliente(db, org: str, client_ids: list[str]) -> dict:
    """{cliente: {usuario activo del portal: su última entrada}} de muchos clientes: las mismas personas que
    `usuarios_del_cliente` (por su empresa, su proyecto o sus proyectos), en tres consultas (PENDIENTE 89)."""
    from datetime import timezone
    from app.models.client_portal import ClientUser, client_user_projects
    from app.models.project import Project
    ids = [c for c in set(client_ids) if c]
    if not ids:
        return {}
    vivos = (ClientUser.organization_id == org, ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None))
    del_proyecto = (Project.organization_id == org, Project.client_id.in_(ids))
    cup = client_user_projects.c
    consultas = (
        db.query(ClientUser.client_org_id, ClientUser.id, ClientUser.last_login)
        .filter(*vivos, ClientUser.client_org_id.in_(ids)),
        db.query(Project.client_id, ClientUser.id, ClientUser.last_login)
        .join(ClientUser, ClientUser.project_id == Project.id).filter(*vivos, *del_proyecto),
        db.query(Project.client_id, ClientUser.id, ClientUser.last_login)
        .join(client_user_projects, cup.project_id == Project.id)
        .join(ClientUser, ClientUser.id == cup.client_user_id).filter(*vivos, *del_proyecto))
    salida: dict = {}
    for q in consultas:
        for cliente, usuario, ultima in q.distinct():
            if ultima is not None and ultima.tzinfo is None:
                ultima = ultima.replace(tzinfo=timezone.utc)
            salida.setdefault(cliente, {})[usuario] = ultima
    return salida


def avisar(db, org: str, client_id: str, clave: str, seccion: str, permiso: Optional[str] = None, **datos) -> int:
    """Aviso en la campana del portal a los usuarios de la empresa cliente, cada uno en su idioma."""
    from app.services import idiomas_del_portal
    from app.services.avisos_del_portal import avisar_al_cliente
    from app.services.textos_de_salida import texto
    n = 0
    idiomas = idiomas_del_portal.ficha(db, org)  # PENDIENTE 97: su idioma si está activo; si no, el de por defecto
    for u in usuarios_del_cliente(db, org, client_id, permiso):
        idioma = idiomas_del_portal.elegir((u.language,), idiomas)
        avisar_al_cliente(db, organization_id=org, client_user_id=u.id, titulo=texto(clave, idioma, **datos)[:200],
                          tipo="system", seccion=seccion)
        n += 1
    return n
