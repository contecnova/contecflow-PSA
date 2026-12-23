"""Clientes del portal: alta, edicion, acceso, perfil propio y marca.

Parte de `app.services.client_portal_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models.client_portal import ClientUser, client_user_projects
from app.models.clients import ClientPortalConfig, Client
from app.models.clients import Client as ClientOrg
from app.models.project import Project as ProjectModel
from sqlalchemy.orm import joinedload

from app.core.paginacion import Pagina, Paginacion, paginar

from app.services.client_portal_service.autenticacion import (
    create_client_token,
    hash_password,
    verify_password,
)
from app.core.codigos_de_error import ErrorConCodigo
from app.services.textos_de_salida import texto
import secrets
import sqlalchemy as sa
from app.core.codigos_de_error import error
from app.db.session import publicar_empresa
from app.models.mfa import Organization
from app.services.branding_service import traducciones_del_portal
from app.services.formato_regional import resolver_idioma
from app.services.seguridad_de_cuentas.auditoria import auditar
from app.services.seguridad_de_cuentas.contrasenas import validar_del_portal
from app.services.traduccion.idiomas import normalizar
from sqlalchemy import func, func as _func


# ── Client Management ─────────────────────────────────────────────────────────

def list_clients(project_id: Optional[str], client_org_id: Optional[str], db: Session,
                 pagina: Optional[Paginacion] = None, incluir_archivados: bool = False) -> Pagina:
    """Usuarios del portal, por nombre. Pagina con el mecanismo comun
    (`app.core.paginacion`): sin `pagina`, la lista entera hasta LIST_MAX_ROWS.
    23-11-2026: los archivados solo con `incluir_archivados` («Ver archivados»)."""

    q = db.query(ClientUser).options(joinedload(ClientUser.project), joinedload(ClientUser.projects))
    if project_id:
        q = q.outerjoin(
            client_user_projects,
            ClientUser.id == client_user_projects.c.client_user_id,
        ).filter(
            sa.or_(
                ClientUser.project_id == project_id,
                client_user_projects.c.project_id == project_id,
            )
        ).distinct()
    if client_org_id:
        q = q.filter(ClientUser.client_org_id == client_org_id)
    if not incluir_archivados:
        q = q.filter(ClientUser.archived_at.is_(None))
    resultado = paginar(q.order_by(ClientUser.full_name, ClientUser.id), pagina, "portal.clients")
    return resultado.mapear(lambda c: {
        "id": c.id,
        "project_id": c.project_id,
        "project_ids": c.get_project_ids(),
        "project_name": c.project.name if c.project else (c.projects[0].name if c.projects else None),
        "client_org_id": c.client_org_id,
        "full_name": c.full_name, "email": c.email,
        "job_title": c.job_title, "company": c.company,
        "phone": c.phone,
        "is_active": c.is_active,
        "archived_at": c.archived_at.isoformat() if c.archived_at else None,
        "can_approve_deliverables": c.can_approve_deliverables,
        "can_request_changes": c.can_request_changes,
        "can_view_budget": c.can_view_budget,
        "can_view_team": c.can_view_team,
        "last_login": str(c.last_login)[:16] if c.last_login else None,
        "created_at": str(c.created_at)[:10],
        "portal_url": "/portal",
    })


def generar_contrasena() -> str:
    """Contraseña aleatoria (16 caracteres URL-safe, ~96 bits) que no se comunica a nadie."""
    return secrets.token_urlsafe(12)


def enviar_acceso(client: ClientUser, db: Session) -> bool:
    """Manda al titular la invitación al portal (PENDIENTE 22, 06-12-2026).

    Antes el correo llevaba la contraseña en claro (un buzón comprometido o reenviado daba acceso durante días).
    Ahora lleva un enlace de un solo uso, con caducidad (`PORTAL_INVITE_TTL_HOURS`), para que el titular elija su
    contraseña con la política de la empresa (`seguridad_de_cuentas.restablecimiento.enviar_invitacion_al_cliente`).
    Ninguna contraseña viaja por correo, vuelve a la pantalla del equipo ni se registra. Devuelve si el correo salió
    (sin SMTP, False: el equipo puede «Reenviar acceso» cuando el correo esté configurado).
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.seguridad_de_cuentas.restablecimiento import enviar_invitacion_al_cliente
    return enviar_invitacion_al_cliente(db, client)


def reenviar_acceso(client_id: str, db: Session) -> dict:
    """Nueva invitación de un solo uso. La contraseña anterior deja de valer (se sustituye por una aleatoria que
    nadie conoce) y se cierran sus sesiones del portal: entra quien abra el enlace del buzón del titular."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.seguridad_de_cuentas.restablecimiento import cerrar_sesiones_del_portal
    client = db.query(ClientUser).filter(ClientUser.id == client_id).first()
    if not client:
        raise ErrorConCodigo("cliente_no_encontrado")
    if client.archived_at is not None:
        raise ErrorConCodigo("portal_usuario_archivado")
    client.hashed_password = hash_password(generar_contrasena())
    client.must_change_password = True
    cerrar_sesiones_del_portal(client.id)
    for sesion in list(client.sessions or []):
        db.delete(sesion)
    db.commit()
    return {"id": client.id, "email": client.email, "credenciales_enviadas": enviar_acceso(client, db)}


def reenviar_acceso_y_auditar(client_id: str, db: Session, actor) -> dict:
    """Reenvía el acceso, deja la auditoría (sin la contraseña) y confirma."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    resultado = reenviar_acceso(client_id, db)
    audit_log(db, actor, "UPDATE", "client_user", client_id, resultado.get("email"),
              metadata={"accion": "reenviar_acceso", "enviado": resultado.get("credenciales_enviadas")})
    db.commit()
    return resultado


def _cliente_visible(db: Session, client_org_id):
    """El cliente (`ClientOrg`) pedido, visible en la sesión; sin id, ninguno.

    02-12-2026: un cliente que no es de la empresa de la sesión (o no existe) era invisible
    y el acceso se creaba igual en la empresa de quien lo daba, colgado de un cliente ajeno.
    """
    if not client_org_id:
        return None
    empresa = db.query(ClientOrg).filter(ClientOrg.id == client_org_id).first()
    if empresa is None:
        raise error(404, "cliente_no_encontrado")
    return empresa


def _exigir_cupo_de_usuarios(db: Session, client_org_id) -> None:
    """Tope de usuarios activos del portal por cliente (`max_portal_users`)."""
    if not client_org_id:
        return
    cfg = db.query(ClientPortalConfig).filter(ClientPortalConfig.client_id == client_org_id).first()
    if cfg and cfg.max_portal_users:
        activos = db.query(ClientUser).filter(ClientUser.client_org_id == client_org_id,
                                              ClientUser.is_active == True).count()
        if activos >= cfg.max_portal_users:
            raise ErrorConCodigo("portal_limite_usuarios", max=cfg.max_portal_users)


def _organizacion_del_alta(db: Session, empresa, project_ids: list, actor):
    """La de la empresa cliente o, sin ella, la de su primer proyecto (la de la sesión o el actor si no hay)."""
    organizacion = empresa.organization_id if empresa else None
    if organizacion is None and project_ids:
        primero = db.query(ProjectModel).filter(ProjectModel.id == project_ids[0]).first()
        organizacion = primero.organization_id if primero else None
    return organizacion or (db.info or {}).get("organization_id") or getattr(actor, "organization_id", None)


def _exigir_correo_libre(db: Session, email, organizacion) -> None:
    """Migración 208: el correo es único POR EMPRESA (sin distinguir mayúsculas);
    el mismo correo en otra empresa es otra cuenta."""
    existente = db.query(ClientUser).filter(_func.lower(ClientUser.email) == str(email).strip().lower(),
                                            ClientUser.organization_id == organizacion).first()
    if existente is not None and existente.archived_at is not None:
        raise ErrorConCodigo("portal_usuario_email_archivado")
    if existente is not None:
        raise ErrorConCodigo("email_ya_registrado", detail="Ya existe un usuario de portal con ese email")


def _proyectos_de_la_empresa(db: Session, organizacion, project_ids: list) -> list:
    """Los ids pedidos, sin repetir y en su orden, si TODOS son proyectos de `organizacion`; si no, 404.

    PENDIENTE 108 (22-12-2026): antes cada id se buscaba con una consulta (N+1) y sin mirar la empresa: un
    superadmin (sesión sin filtro) podía dar a un usuario del portal acceso a un proyecto de otra empresa, y un id
    ajeno se ignoraba en silencio. Ahora una sola consulta, acotada a la empresa del usuario del portal."""
    pedidos = list(dict.fromkeys(p for p in project_ids if p))
    if not pedidos:
        return []
    validos = {pid for (pid,) in db.query(ProjectModel.id).filter(ProjectModel.id.in_(pedidos),
                                                                  ProjectModel.organization_id == organizacion)}
    if len(validos) != len(pedidos):
        raise ErrorConCodigo("proyecto_no_encontrado")
    return pedidos


def _enlazar_proyectos(db: Session, client: ClientUser, project_ids: list) -> None:
    """Escribe en `client_user_projects` los que faltan, con la empresa del usuario del portal (migración 383).

    Ya validados por `_proyectos_de_la_empresa`. Una lectura de los que tiene y un INSERT en lote (antes, una
    consulta y una fila por proyecto)."""
    if not project_ids:
        return
    cup = client_user_projects.c
    ya = {pid for (pid,) in db.execute(sa.select(cup.project_id).where(cup.client_user_id == client.id))}
    nuevos = [{"client_user_id": client.id, "project_id": pid, "organization_id": client.organization_id}
              for pid in project_ids if pid not in ya]
    if nuevos:
        db.execute(client_user_projects.insert(), nuevos)
    db.expire(client, ["projects"])


def create_client(payload, db: Session, actor=None) -> dict:
    """Alta de un usuario del portal.

    Sin `password`, el servidor pone una aleatoria que nadie conoce y manda al
    titular una invitación de un solo uso para elegir la suya (PENDIENTE 22).
    Con `password` (puesta a mano, 23-11-2026): pasa la política de la empresa,
    obliga a cambiarla si `must_change_password` y, si `send_access`, el titular
    recibe la invitación (la contraseña puesta a mano no viaja por correo). La contraseña nunca vuelve en la respuesta ni va a
    la auditoría (`PORTAL_USER_CREATED`, si hay `actor`).
    """

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.client_service import vincular_usuario_del_portal
    all_project_ids = list(dict.fromkeys([
        *(payload.project_ids or []),
        *([payload.project_id] if payload.project_id else [])
    ]))
    if not all_project_ids and not payload.client_org_id:
        raise ErrorConCodigo("portal_usuario_sin_alcance", detail="Debe especificar al menos un proyecto o una empresa cliente")
    # Revisión 2026-11: el tope de usuarios por cliente sólo lo aplicaba un
    # segundo camino de alta sin pantalla (/clients/{id}/portal-users, retirado).
    _exigir_cupo_de_usuarios(db, payload.client_org_id)
    company = payload.company
    empresa = _cliente_visible(db, payload.client_org_id)
    if empresa and not company:
        company = empresa.name
    # Auditoria 2026-11: la organizacion la ponia el sellado de la sesion (la
    # del empleado que lo crea), no la del cliente; el filtro de organizacion
    # del portal le ocultaba entonces sus proyectos. Es la de la empresa
    # cliente o, sin ella, la de su primer proyecto.
    organizacion = _organizacion_del_alta(db, empresa, all_project_ids, actor)
    _exigir_correo_libre(db, payload.email, organizacion)
    # PENDIENTE 108: todos los proyectos (también el principal, `project_id`) de la empresa del usuario del portal.
    all_project_ids = _proyectos_de_la_empresa(db, organizacion, all_project_ids)
    manual = bool(payload.password)
    if manual:
        # import tardío: ciclo con app.services.client_portal_service.usuarios
        from app.services.client_portal_service.usuarios import validar_alta_con_contrasena
        validar_alta_con_contrasena(db, email=payload.email, full_name=payload.full_name,
                                    organization_id=organizacion, clave=payload.password)
    clave_generada = None if manual else generar_contrasena()
    # Contraseña a mano: obliga a cambiarla solo si se pide (la pantalla lo marca
    # por defecto; la API sin el campo, como antes). La generada, siempre.
    obligar = bool(payload.must_change_password) if manual else True
    enviar_manual = manual and bool(payload.send_access)
    create_data = {k: v for k, v in payload.model_dump().items()
                   if k not in ("password", "company", "project_ids", "project_id", "organization_id",
                                "must_change_password", "send_access")}
    client = ClientUser(
        **create_data,
        organization_id=organizacion,
        project_id=payload.project_id or (all_project_ids[0] if all_project_ids else None),
        company=company,
        hashed_password=hash_password(payload.password or clave_generada),
        # La contrasena generada solo la conoce el sistema y el buzon: se cambia al entrar.
        must_change_password=obligar,
        avatar_initials=payload.full_name[:2].upper(),
    )
    db.add(client)
    db.flush()
    _enlazar_proyectos(db, client, all_project_ids)
    # 18-11-2026: el usuario del portal es una persona del cliente: existe como contacto suyo.
    vincular_usuario_del_portal(db, client)
    db.commit()
    db.refresh(client)
    # PENDIENTE 22: al titular le llega una invitación de un solo uso, nunca la contraseña. Con contraseña
    # generada (nadie la conoce) siempre; con la puesta a mano, solo si se pidió.
    enviadas = enviar_acceso(client, db) if (clave_generada or enviar_manual) else None
    if actor is not None:
        auditar(db, actor, "PORTAL_USER_CREATED", client, org_id=client.organization_id, recurso="client_user",
                datos={"password_manual": manual, "must_change_password": obligar,
                       "send_requested": enviar_manual or not manual, "sent": bool(enviadas)})
        db.commit()
    return {
        "id": client.id,
        "email": client.email,
        "project_ids": client.get_project_ids(),
        "portal_url": "/portal",
        "credenciales_enviadas": enviadas,
        "message": texto("portal_op.usuario_creado", correo=client.email)
    }


def _proyectos_pedidos(payload: dict) -> Optional[list]:
    """Los proyectos de la edición (`project_ids` o, si no, `project_id`); None si no se tocan."""
    if "project_ids" in payload:
        return [pid for pid in (payload.get("project_ids") or []) if pid]
    if "project_id" in payload:
        return [payload["project_id"]] if payload.get("project_id") else []
    return None


def _exigir_correo_libre_al_cambiar(db: Session, client: ClientUser, payload: dict) -> None:
    """Un correo nuevo no puede ser el de otro usuario del portal de su empresa (migración 208)."""
    nuevo = str(payload.get("email") or "").strip().lower() if "email" in payload else ""
    if not nuevo or nuevo == (client.email or "").lower():
        return
    otro = db.query(ClientUser.id).filter(_func.lower(ClientUser.email) == nuevo,
                                          ClientUser.organization_id == client.organization_id,
                                          ClientUser.id != client.id).first()
    if otro:   # migración 208: único por empresa
        raise ErrorConCodigo("email_ya_registrado", detail="Ya existe un usuario de portal con ese email")


def _sustituir_proyectos(db: Session, client: ClientUser, project_ids: list) -> None:
    """Sus proyectos pasan a ser los pedidos; el principal, el primero de ellos.

    PENDIENTE 108: todos de la empresa del usuario del portal (si no, 404 y no cambia nada), en una consulta."""
    validos = _proyectos_de_la_empresa(db, client.organization_id, project_ids)
    db.execute(client_user_projects.delete().where(client_user_projects.c.client_user_id == client.id))
    _enlazar_proyectos(db, client, validos)
    client.project_id = validos[0] if validos else None


def update_client(client_id: str, payload: dict, db: Session) -> dict:

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.client_service import vincular_usuario_del_portal
    client = db.query(ClientUser).filter(ClientUser.id == client_id).first()
    if not client:
        raise ErrorConCodigo("cliente_no_encontrado")
    allowed = ["full_name", "email", "job_title", "company", "phone", "is_active", "project_id",
               "can_approve_deliverables", "can_request_changes", "can_view_budget", "can_view_team", "language"]
    project_ids_payload = _proyectos_pedidos(payload)
    # 23-11-2026 (portal_usuarios): la contraseña ya no se cambia por aquí (sin
    # política, sin cerrar sesiones y sin auditoría): «Establecer contraseña».
    if "password" in payload:
        raise ErrorConCodigo("portal_usuario_contrasena_solo_con_su_accion")
    # Un archivado no se reactiva con «Reactivar»: se restaura (queda auditado).
    if client.archived_at is not None and payload.get("is_active"):
        raise ErrorConCodigo("portal_usuario_archivado")
    _exigir_correo_libre_al_cambiar(db, client, payload)
    for k, v in payload.items():
        if k in allowed and k != "project_id":
            setattr(client, k, v)
    if project_ids_payload is not None:
        _sustituir_proyectos(db, client, project_ids_payload)
    if any(k in payload for k in ("full_name", "email", "phone", "job_title")):
        # Su contacto lleva los mismos datos (desactivarlo no toca el contacto).
        vincular_usuario_del_portal(db, client)
    db.commit()
    return {"ok": True, "project_ids": client.get_project_ids()}


# 23-11-2026: `delete_client` (borrado siempre, con SET NULL en el historial) lo
# sustituye `usuarios.eliminar_o_archivar`: sin historial borra, con historial archiva.


# ── Auth ──────────────────────────────────────────────────────────────────────

def get_active_client_by_id(db: Session, client_id: str) -> Optional[ClientUser]:
    """Return an active ClientUser by id, or None if not found / inactive."""
    return db.query(ClientUser).filter(ClientUser.id == client_id, ClientUser.is_active == True).first()


def cuentas_del_portal(db: Session, correo: str, empresa: Optional[str] = None) -> list:
    """Usuarios activos del portal con ese correo (sin distinguir mayúsculas), de
    `empresa` si se sabe. Migración 208: el correo es único POR EMPRESA."""
    q = db.query(ClientUser).filter(func.lower(ClientUser.email) == (correo or "").strip().lower(),
                                    ClientUser.is_active == True)
    if empresa:
        q = q.filter(ClientUser.organization_id == empresa)
    return q.all()


def _empresas_activas(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {o.id: o.name for o in db.query(Organization).filter(Organization.id.in_(ids),
                                                              Organization.is_active == True).all()}


def client_login(email: str, password: str, db: Session, *, organization_id: Optional[str] = None,
                 codigo: Optional[str] = None, host: Optional[str] = None, origen=None) -> dict:
    """Login del portal. Migración 208 (24-11-2026): el correo es único por empresa.

    La empresa sale, por este orden, de la elegida (`organization_id`, segunda
    vuelta), del código de acceso del portal o del host
    (`empresa_por_codigo_o_host`). Si no sale y la contraseña vale en VARIAS
    empresas, no hay token: devuelve `{"choose_organization": True,
    "organizations": [{id, name}]}` solo con las empresas en las que la
    contraseña vale (las demás no se revelan) y el portal vuelve a llamar con la
    elegida. Elegir empresa (o resolverla por código u host habiendo varias
    cuentas con ese correo) queda en la auditoría: `PORTAL_LOGIN_EMPRESA_ELEGIDA`.
    """
    # import tardío: ciclo con app.services.client_portal_service.autenticacion
    from app.services.client_portal_service.autenticacion import empresa_por_codigo_o_host
    empresa, via = empresa_por_codigo_o_host(db, codigo, host)
    todas = cuentas_del_portal(db, email)
    cuentas = [c for c in todas if not empresa or c.organization_id == empresa]
    validas = [c for c in cuentas if c.hashed_password and verify_password(password, c.hashed_password)]
    if not validas:
        raise ErrorConCodigo("credenciales_incorrectas")
    n_ofrecidas = 1
    if len(validas) > 1 or organization_id:
        # Con varias, solo las empresas activas (una desactivada no se ofrece).
        activas = _empresas_activas(db, [c.organization_id for c in validas])
        candidatas = [c for c in validas if c.organization_id in activas]
        n_ofrecidas = len(candidatas)
        if organization_id:
            elegida = [c for c in candidatas if c.organization_id == organization_id]
            if not elegida:
                raise ErrorConCodigo("credenciales_incorrectas")
            validas, via = elegida, "eleccion"
        elif len(candidatas) > 1:
            return {"choose_organization": True,
                    "organizations": sorted(({"id": c.organization_id, "name": activas[c.organization_id]}
                                             for c in candidatas), key=lambda e: (e["name"] or "").lower())}
        elif candidatas:
            validas = candidatas
    client = validas[0]
    # Revision multitenant 2026-11b: el login del portal emitia token aunque la
    # empresa estuviera desactivada (luego cada llamada daba 403).
    # PENDIENTE 106 (22-12-2026): resuelta la cuenta, el resto de la petición (último acceso, auditoría, proyectos e
    # idiomas de la respuesta) va en SU empresa: filtro del ORM y RLS. `publicar_empresa` también corta si está
    # desactivada.
    publicar_empresa(db, client.organization_id)
    client.last_login = datetime.now(timezone.utc)
    if via == "eleccion" or (via and len(todas) > 1):
        auditar(db, None, "PORTAL_LOGIN_EMPRESA_ELEGIDA", client, org_id=client.organization_id, origen=origen,
                recurso="client_user", datos={"via": via, "cuentas_con_ese_correo": len(todas),
                                              "empresas_ofrecidas": n_ofrecidas})
    db.commit()
    return respuesta_de_entrada(db, client)


def respuesta_de_entrada(db: Session, client) -> dict:
    """Token y datos del cliente que ya ha entrado (contraseña o SSO, PENDIENTE 63)."""
    token = create_client_token(client.id)
    project_ids = client.get_project_ids()
    projects = []
    if project_ids:
        projects = [{"id": p.id, "name": p.name, "code": p.code, "status": p.status}
                    # PENDIENTE 57 (09-12-2026): ruta anónima con sesión de sistema (sin filtro de empresa
                    # todavía): solo los proyectos de la empresa de la cuenta, aunque la lista trajera otro.
                    for p in db.query(ProjectModel).filter(ProjectModel.id.in_(project_ids),
                                                           ProjectModel.organization_id == client.organization_id).all()]
    return {
        "token": token,
        "client": {
            "id": client.id, "full_name": client.full_name, "email": client.email,
            "project_id": client.project_id,
            "can_approve_deliverables": client.can_approve_deliverables,
            "can_request_changes": client.can_request_changes,
            "can_view_budget": client.can_view_budget,
            "can_view_team": client.can_view_team,
            **idiomas_del_portal(db, client),
            "project_ids": project_ids,
            "projects": projects,
            # 23-11-2026: el portal lleva a la pantalla de cambio de contrasena.
            "must_change_password": bool(client.must_change_password),
        }
    }


def idiomas_del_portal(db: Session, client) -> dict:
    """La cadena del idioma del portal (PENDIENTE 64, DECISIONES §9), igual que la de los operadores.

    `language` es SOLO el que eligió a mano el usuario del portal (`None` si no eligió); detrás van su
    navegador (lo aplica el portal), `idioma_de_la_empresa` (el del portal de su empresa cliente,
    `ClientPortalConfig.default_language`, o el de la empresa proveedora) y `idioma_de_la_instalacion`
    (`DEFAULT_LANGUAGE`). El portal se queda con el primero de sus 8 idiomas. Antes (incidencia 5,
    23-11-2026) `language` mezclaba la elección con la empresa y la empresa tapaba al navegador.

    PENDIENTE 97: además `idiomas_activos` e `idioma_por_defecto` del portal de la empresa; los cuatro
    eslabones salen ya dentro de los activos.
    """
    from app.services import idiomas_del_portal as _idiomas
    empresa = None
    org_cliente = getattr(client, "client_org_id", None)
    if org_cliente:
        cfg = db.query(ClientPortalConfig.default_language).filter(
            ClientPortalConfig.client_id == org_cliente).first()
        empresa = normalizar(cfg[0]) if cfg and cfg[0] else None
    # PENDIENTE 97 (DECISIONES §14): solo los idiomas que la empresa ofrece en su portal (caché de ajustes, sin
    # consultas). Un idioma elegido que se desactivó cae al de por defecto. El eslabón de la empresa es el del
    # portal de su empresa cliente si está activo y, si no, el de por defecto del portal (que sin elegir es el
    # `DEFAULT_LANGUAGE` de la empresa si está activo): antes `idioma_de_la_empresa`, que podía no estar activo.
    datos = _idiomas.ficha(db, getattr(client, "organization_id", None))
    elegido = normalizar(getattr(client, "language", None))
    return {
        "language": _idiomas.elegir((elegido,), datos) if elegido else None,
        "idioma_de_la_empresa": _idiomas.elegir((empresa,), datos),
        "idioma_de_la_instalacion": _idiomas.elegir((resolver_idioma(),), datos),
        **datos,
    }


def get_me(current_client, db: Session) -> dict:

    project_ids = current_client.get_project_ids()
    projects_info = []
    if project_ids:
        projs = db.query(ProjectModel).filter(ProjectModel.id.in_(project_ids)).all()
        projects_info = [{"id": p.id, "name": p.name, "code": p.code, "status": p.status} for p in projs]
    return {
        "id": current_client.id, "full_name": current_client.full_name,
        "email": current_client.email, "job_title": current_client.job_title,
        # Auditoria 2026-11: sin el telefono, el formulario de perfil lo enviaba
        # vacio al guardar y lo borraba.
        "phone": getattr(current_client, "phone", None),
        "company": current_client.company, "project_id": current_client.project_id,
        "project_ids": project_ids,
        "projects": projects_info,
        "can_approve_deliverables": current_client.can_approve_deliverables,
        "can_request_changes": current_client.can_request_changes,
        "can_view_budget": current_client.can_view_budget,
        "can_view_team": current_client.can_view_team,
        **idiomas_del_portal(db, current_client),
        "must_change_password": bool(getattr(current_client, "must_change_password", False)),
    }


def get_portal_branding(current_client, db: Session) -> dict:

    cfg = None
    client_name = current_client.company
    if current_client.client_org_id:
        cfg = db.query(ClientPortalConfig).filter(
            ClientPortalConfig.client_id == current_client.client_org_id
        ).first()
        client_org = db.query(Client).filter(Client.id == current_client.client_org_id).first()
        if client_org and client_org.name:
            client_name = client_org.name
    return {
        "brand_name": client_name or "Portal Cliente",
        "logo_url": cfg.logo_url if cfg else None,
        "primary_color": cfg.accent_color if cfg and cfg.accent_color else "#00d4ff",
        # Las traducciones que el administrador personalizó: antes solo las leía
        # su propio navegador y al cliente no le llegaban nunca.
        "translations": _traducciones_del_portal_de(db, current_client),
    }


def _traducciones_del_portal_de(db: Session, current_client) -> dict:
    org_id = getattr(current_client, "organization_id", None)
    return traducciones_del_portal(db, str(org_id)) if org_id else {}


#: Lo que el cliente puede cambiar de su perfil y lo que nunca se toma de su petición.
_CAMPOS_DEL_PERFIL = {"full_name", "phone", "language", "job_title"}
_CAMPOS_BLOQUEADOS_DEL_PERFIL = {"email", "hashed_password", "current_password", "can_approve_deliverables",
                                 "can_request_changes", "can_view_budget", "can_view_team",
                                 "project_id", "client_org_id", "is_active", "id"}


def _permisos_del_perfil(db: Session, current_client) -> tuple[bool, bool]:
    """(puede editar su perfil, puede cambiar su contraseña) según la configuración del portal de su cliente."""
    cfg = None
    if current_client.client_org_id:
        cfg = db.query(ClientPortalConfig).filter(
            ClientPortalConfig.client_id == current_client.client_org_id
        ).first()
    allow_edit = cfg.allow_profile_edit if cfg else True
    allow_pwd = cfg.allow_pwd_change if cfg else True
    return allow_edit, allow_pwd


def _cambiar_contrasena_propia(db: Session, current_client, payload: dict, nueva, allow_pwd: bool,
                               min_password_length: int) -> None:
    """Cambio de contraseña desde el perfil: exige la actual y la política de la empresa."""
    # El cambio obligatorio (contrasena generada) se permite siempre.
    if not allow_pwd and not current_client.must_change_password:
        raise ErrorConCodigo("cambio_contrasena_desactivado")
    # Auditoria 2026-11: sin la actual, una sesion robada o un equipo
    # desbloqueado bastaba para quedarse la cuenta.
    actual = payload.get("current_password")
    if not actual or not verify_password(str(actual), current_client.hashed_password or ""):
        raise ErrorConCodigo("contrasena_actual_incorrecta")
    # 23-11-2026: la política de contraseñas de la empresa también en el
    # portal (docs/seguridad/politicas_de_cuenta.md §3).
    validar_del_portal(db, current_client, str(nueva), min_password_length)
    if verify_password(str(nueva), current_client.hashed_password or ""):
        raise ErrorConCodigo("portal_contrasena_igual_a_la_anterior")
    current_client.hashed_password = hash_password(str(nueva))
    current_client.must_change_password = False


def update_my_profile(payload: dict, current_client, db: Session, min_password_length: int = 8) -> dict:

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.client_service import vincular_usuario_del_portal
    allow_edit, allow_pwd = _permisos_del_perfil(db, current_client)
    has_safe_fields = any(k in _CAMPOS_DEL_PERFIL for k in payload if k != "password")
    if not allow_edit and has_safe_fields:
        raise ErrorConCodigo("perfil_no_editable")

    for k, v in payload.items():
        if k in _CAMPOS_BLOQUEADOS_DEL_PERFIL:
            continue
        if k == "password":
            _cambiar_contrasena_propia(db, current_client, payload, v, allow_pwd, min_password_length)
        elif k in _CAMPOS_DEL_PERFIL:
            setattr(current_client, k, v)
    if any(k in payload for k in ("full_name", "phone", "job_title")):
        vincular_usuario_del_portal(db, current_client)

    db.commit()
    db.refresh(current_client)
    return {
        "id": current_client.id,
        "full_name": current_client.full_name,
        "email": current_client.email,
        "phone": current_client.phone,
        "job_title": current_client.job_title,
        "language": current_client.language,
        "must_change_password": bool(current_client.must_change_password),
        "message": texto("ok.perfil_actualizado"),
    }
