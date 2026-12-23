from fastapi import Cookie, Depends, Header, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.codigos_de_error import error_http
from app.models.user import User, UserRole
from app.core.capacidades import CAPACIDADES
from app.core.metricas_empresa import anotar_empresa_en_peticion
from app.core.security import decode_token_de_peticion, verify_client_token
from app.db.contexto_de_tenant import contexto_de_sistema
from app.db.session import exigir_organizacion_activa, publicar_contexto_de_tenant

security = HTTPBearer(auto_error=False)


TOKENS_DE_USO_CONCRETO = ("bi_embed", "bi_intelligence_stream", "ws", "document_file_access")


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """El usuario de la petición, con su empresa activa publicada en la sesión.

    Auditoría 22-11-2026: resolver la identidad (buscar el usuario, la clave
    de API o el token) se hace ANTES de saber la empresa, así que corre en un
    contexto de sistema declarado («identidad»); al publicar la empresa la
    sesión pasa a filtrar. Sin esa declaración, la sesión sin contexto avisaría
    o cerraría (`TENANT_SESION_SIN_CONTEXTO`).
    """
    with contexto_de_sistema(db, "identidad"):
        return _resolver_usuario(request, credentials, db)


def _aplicar_politicas(db: Session, user: User, request: Request) -> None:
    """Módulos del rol, permisos por proyecto, matriz GRC y ABAC del prefijo.

    Auditoría 22-11-2026 (A2, M1): GRC y ABAC se aplicaban solo en las guardas
    globales, que no veían claves de API ni tokens OAuth y evaluaban la empresa
    de la ficha. Aquí van con el principal resuelto y la empresa activa.
    """
    from app.core import modulos as _modulos, permisos_de_proyecto as _permisos
    # import tardío: ciclo con app.core.abac_dependency
    from app.core.abac_dependency import aplicar_abac_a_principal
    # import tardío: ciclo con app.core.grc_enforce
    from app.core.grc_enforce import aplicar_a_principal
    _modulos.comprobar(db, user, request)
    _permisos.comprobar(db, user, request)
    aplicar_a_principal(db, user, request)
    aplicar_abac_a_principal(db, user, request)


def _usuario_activo(db: Session, user_id) -> Optional[User]:
    """La persona activa con ese id (o `None`), por `db.get`: sale del mapa de identidad si ya se leyó."""
    user = db.get(User, user_id) if user_id else None
    return user if user is not None and user.is_active else None


def _payload_de_acceso(request: Request, token: Optional[str]) -> dict:
    """El contenido del token de acceso de la petición; sin token, inválido o de uso concreto, 401."""
    if not token:
        raise error_http(status.HTTP_401_UNAUTHORIZED, "no_autenticado", {"WWW-Authenticate": "Bearer"},
                         detail="No autenticado")
    payload = decode_token_de_peticion(request, token)  # 01 B11: una vez por petición

    if not payload or payload.get("type") != "access":
        raise error_http(status.HTTP_401_UNAUTHORIZED, "token_no_valido", {"WWW-Authenticate": "Bearer"},
                         detail="Token inválido o expirado")
    # Auditoria 2026-11: los tokens de uso concreto (incrustar un panel BI, el
    # flujo en tiempo real, el WebSocket) eran tokens de acceso completos: con
    # uno se llamaba a toda la API. Cada uno lo valida su propio receptor.
    if any(payload.get(c) for c in TOKENS_DE_USO_CONCRETO):
        raise error_http(status.HTTP_401_UNAUTHORIZED, "token_uso_restringido", {"WWW-Authenticate": "Bearer"})
    return payload


def _poner_empresa_de_la_peticion(db: Session, user: User, request: Request, payload: dict) -> None:
    """Contexto de empresa de la sesión, para que el filtro por organización aísle las filas.

    is_superadmin=True  → sin filtro solo en las rutas de plataforma (ver abajo).
    is_superadmin=False → filtro de empresa; sin empresa asignada no ve ninguna fila (no todas)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.acceso_de_superadmin import aplicar_a_la_peticion
    from app.services.entrada_service import organizacion_de_la_peticion  # import tardío: ídem
    if getattr(user, "is_superadmin", False):
        # 30-11-2026 (multitenant.md §5.1, B2): sin filtro solo en las rutas de plataforma;
        # en las de datos, la empresa elegida de esta sesión (motivo y caducidad) o 409
        # `empresa_requerida`. Con ella, la sesión filtra como la de cualquier usuario de
        # esa empresa y sus lecturas van al registro agregado (A3).
        aplicar_a_la_peticion(db, user, request, payload.get("sid"))
        return
    # La empresa activa es la del token (claim `org`), validada: pertenencia
    # vigente y, en modo subdominio, la del host. Tokens antiguos sin claim:
    # la de la ficha del usuario. Ver app/services/entrada_service.py.
    db.info["organization_id"] = organizacion_de_la_peticion(db, user, payload, request)
    db.info["is_superadmin"] = False
    exigir_organizacion_activa(db, db.info["organization_id"])


def _exigir_acceso_externo_vigente(db: Session, user: User) -> None:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.externos.ciclo import acceso_vigente
    if not acceso_vigente(db, user):
        raise error_http(status.HTTP_401_UNAUTHORIZED, "acceso_externo_caducado",
                         detail="Acceso de externo caducado o retirado")


def _resolver_usuario(request: Request, credentials, db: Session) -> User:
    # Accept token from Authorization header or httpOnly cookie
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.accion_superadmin import registrar as _registrar_superadmin
    from app.services.entrada_service import comprobar_suplantacion  # import tardío: ídem
    from app.services.seguridad_de_cuentas.guardas import comprobar_peticion  # import tardío: ídem
    token = None
    if credentials:
        token = credentials.credentials
    else:
        token = request.cookies.get("access_token")

    # Auditoria 2026-11: clave de API o token del portal de desarrolladores.
    from app.core import credenciales_delegadas as _delegadas
    delegada = _delegadas.resolver(db, request, credentials.credentials if credentials else None)
    if delegada is not None:
        return _usuario_de_credencial_delegada(db, request, *delegada)

    payload = _payload_de_acceso(request, token)

    user_id = payload.get("sub")
    # PENDIENTE 14 (06-12-2026): `db.get` sale del mapa de identidad si la zona horaria de la petición ya lo leyó
    # (misma sesión): una consulta menos por petición.
    user = _usuario_activo(db, user_id)
    # «Entrar como»: corta las rutas de credenciales y deja constancia en la peticion.
    suplantador = comprobar_suplantacion(payload, request)
    if suplantador:
        # Revision multitenant 2026-11b: lo que se hace «entrando como» queda en
        # la auditoria con quien lo hizo de verdad (ver `audit.audit_log`).
        db.info["suplantado_por"] = suplantador

    if not user:
        raise error_http(status.HTTP_401_UNAUTHORIZED, "usuario_no_encontrado_o_inactivo",
                         detail="Usuario no encontrado o inactivo")

    # Contexto de empresa en la sesión: el filtro por organización aísla las filas.
    _poner_empresa_de_la_peticion(db, user, request, payload)

    # PENDIENTE 7b: la empresa de la petición, para el filtro RGPD de las respuestas de analítica
    # (`app/api/v1/ruta_rgpd.py`), que corre cuando la sesión de la petición ya no se usa.
    request.state.organizacion = db.info.get("organization_id")

    # Externos (migracion 178; ya con el contexto de empresa puesto): sin acceso o con el acceso caducado, el token
    # que tuviera deja de valer en el acto (el trabajo diario revoca sesiones).
    if user.role == UserRole.subcontractor and not user.is_superadmin:
        _exigir_acceso_externo_vigente(db, user)

    # Make the authenticated user available to the service layer so events
    # can be emitted without passing actor as an explicit parameter.
    db.info["current_user"] = user
    # 29-11-2026 (Certificaciones §5, PAM): cada petición que modifica del superadmin queda en la
    # auditoría aunque el servicio no la audite (app/services/accion_superadmin.py).
    _registrar_superadmin(request, user)

    # PENDIENTE 14 (06-12-2026): la sesión se comprueba ANTES que las políticas de la empresa: las dos lecturas de
    # identidad seguidas y luego las de la empresa (dos `set_config` menos por petición); además una sesión revocada
    # se rechaza antes de evaluar nada más.
    # Políticas de cuenta (23-11-2026, docs/seguridad/politicas_de_cuenta.md):
    # sesión viva (`sid`), inactividad y tope, IP/horario/país de la empresa y
    # modo restringido (contraseña caducada o MFA obligatorio sin configurar).
    comprobar_peticion(db, user, payload, request)

    # Auditoria 2026-11: el acceso por modulo del rol y los permisos por
    # proyecto se aplican; 22-11-2026: también GRC y ABAC (`_aplicar_politicas`).
    _aplicar_politicas(db, user, request)

    # Observabilidad (22-11-2026): la empresa de la petición, para las métricas
    # HTTP por empresa (etiqueta acotada; nunca el usuario).
    anotar_empresa_en_peticion(request, db.info.get("organization_id"))

    return user


def _usuario_de_credencial_delegada(db: Session, request: Request, user_id: str, alcances: list, tipo: str,
                                    empresa: Optional[str] = None, credencial_id: Optional[str] = None) -> User:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.acceso_de_superadmin import aplicar_a_la_peticion
    from app.services.accion_superadmin import registrar as _registrar_superadmin  # import tardío: ídem
    from app.services.entrada_service import organizacion_de_la_peticion  # import tardío: ídem
    from app.services.entrada_service import pertenece  # import tardío: ídem
    from app.core import credenciales_delegadas as _delegadas  # import tardío: ídem
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        raise error_http(status.HTTP_401_UNAUTHORIZED, "usuario_no_encontrado_o_inactivo",
                         detail="El dueño de la credencial no existe o está inactivo")
    _delegadas.comprobar_alcance(request.method, request.url.path, alcances)
    db.commit()  # contadores de uso de la clave
    if getattr(user, "is_superadmin", False):
        # 30-11-2026 (multitenant.md §5.1): la clave de un superadmin no tiene sesión en la
        # que elegir empresa: trabaja en la empresa en la que se creó (registro agregado de
        # lecturas incluido) y, sin ella, solo en las rutas de plataforma.
        request.state.credencial_delegada = {"tipo": tipo, "alcances": alcances, "id": credencial_id}
        aplicar_a_la_peticion(db, user, request, None, empresa_fija=empresa)
    else:
        # Revision multitenant 2026-11b: la credencial trabaja en la empresa en
        # la que se creo, no en la de la ficha de su dueño (con pertenencias en
        # varias, una clave creada en B leia y escribia A). Si el dueño ya no
        # pertenece a ella, la credencial no vale.
        if empresa and empresa != user.organization_id and not pertenece(db, user, empresa):
            raise error_http(status.HTTP_401_UNAUTHORIZED, "credencial_dueno_fuera_de_empresa",
                             detail="El dueño de la credencial ya no pertenece a su organización")
        db.info["organization_id"] = organizacion_de_la_peticion(
            db, user, {"org": empresa} if empresa else {}, request)
        db.info["is_superadmin"] = False
        exigir_organizacion_activa(db, db.info["organization_id"])
    db.info["current_user"] = user
    # 23-11-2026: también el id de la credencial (auditoría y límite de uso de MCP).
    request.state.credencial_delegada = {"tipo": tipo, "alcances": alcances, "id": credencial_id}
    _registrar_superadmin(request, user)
    # Auditoría 22-11-2026 (A2): la clave de API y el token OAuth pasan por la
    # matriz GRC y la ABAC igual que la sesión.
    _aplicar_politicas(db, user, request)
    return user


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    # is_active is already checked inside get_current_user at the DB query level
    return current_user


class RequireRole:
    """Dependency factory for role-based access control."""

    def __init__(self, *roles: UserRole):
        self.roles = roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        if current_user.is_superadmin:
            return current_user
        if current_user.role not in self.roles:
            raise error_http(status.HTTP_403_FORBIDDEN, "roles_requeridos",
                             detail=f"Acceso denegado. Roles requeridos: {[r.value for r in self.roles]}",
                             roles=", ".join(r.value for r in self.roles))
        return current_user


def require_superadmin(current_user: User = Depends(get_current_user)) -> User:
    """Cross-tenant guard: only the platform superadmin passes.

    `require_admin` is NOT this: `UserRole.admin` is the *tenant* administrator
    role, so it grants nothing across organisations. Any endpoint that operates
    on the Organization model — the only mapped model without a tenant column,
    and therefore the only one TenantSession cannot scope — must use this
    dependency instead. See app/db/session.py::TenantSession.
    """
    if not getattr(current_user, "is_superadmin", False):
        raise error_http(status.HTTP_403_FORBIDDEN, "solo_superadmin",
                         detail="Acceso denegado. Requiere superadministrador de plataforma.")
    return current_user


# Shortcut dependencies
require_admin = RequireRole(UserRole.admin)
require_admin_or_hr = RequireRole(UserRole.admin, UserRole.hr)
require_admin_or_pm = RequireRole(UserRole.admin, UserRole.pm)
require_any_manager = RequireRole(UserRole.admin, UserRole.pm, UserRole.team_lead, UserRole.hr)
# All internal employees — excludes subcontractor from accessing organisation-wide data
require_internal_user = RequireRole(
    UserRole.admin, UserRole.pm, UserRole.team_lead, UserRole.hr, UserRole.employee
)
# Externos como internos (16-11-2026): quien TRABAJA (internos + subcontractor).
# Solo para acciones de trabajo sobre lo suyo o sus proyectos (tareas donde es
# miembro, imputar, tickets asignados, ausencias propias...). El ambito de datos
# (scoping de cada servicio) sigue acotando; los datos de toda la organizacion,
# finanzas y administracion siguen detras de `require_internal_user`.
require_worker = RequireRole(
    UserRole.admin, UserRole.pm, UserRole.team_lead, UserRole.hr, UserRole.employee,
    UserRole.subcontractor,
)


# ── Guardas por capacidad (19-11-2026) ───────────────────────────────────────
# La matriz de permisos (`app/core/capacidades.py`) decide en la pantalla con
# capacidades; esta guarda hace que la API decida con LA MISMA, en vez de
# repetir la lista de roles. Se escribe en la firma, con el nombre literal:
#
#     current_user: User = Depends(requiere_capacidad("costes.config"))
#
# Literal a propósito: los barridos de tests (`test_guardas_deniegan`,
# `test_guardas_de_rol`, `test_capacidades`) la leen del código fuente.

class RequiereCapacidad:
    """Guarda por capacidad: deja pasar a quien `capacidades.tiene(db, user, cap)`.

    - El superadmin pasa siempre (las tiene todas).
    - Un rol base sin la capacidad recibe 403 `capacidad_requerida`.
    - Un rol personalizado que cierra el módulo de la capacidad (`modulo`)
      también: la capacidad desaparece, como en la pantalla.
    `capacidad` queda como atributo para que los barridos la lean.
    """

    def __init__(self, capacidad: str):
        if capacidad not in CAPACIDADES:
            raise KeyError(f"Capacidad desconocida: {capacidad!r} (ver app/core/capacidades.py)")
        self.capacidad = capacidad

    def __repr__(self) -> str:
        return f"requiere_capacidad({self.capacidad!r})"

    def __call__(self, request: Request = None, current_user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> User:
        if getattr(current_user, "is_superadmin", False):
            return current_user
        from app.core import capacidades as _capacidades
        if self.capacidad in _capacidades.capacidades_de(db, current_user):
            return current_user
        # PENDIENTE 54: con una elevación temporal activa pasa, y queda el rastro (lecturas incluidas).
        from app.services import pam
        elevacion = pam.elevacion_para(db, current_user, self.capacidad)
        if elevacion is None:
            raise error_http(status.HTTP_403_FORBIDDEN, "capacidad_requerida", capacidad=self.capacidad)
        pam.registrar_uso(db, request, current_user, elevacion, self.capacidad)
        return current_user


_GUARDAS_POR_CAPACIDAD: dict[str, RequiereCapacidad] = {}


def requiere_capacidad(capacidad: str) -> RequiereCapacidad:
    """La guarda de `capacidad` (KeyError si no está en `CAPACIDADES`).

    Una instancia por capacidad: FastAPI cachea la dependencia en la petición y
    `app.dependency_overrides[requiere_capacidad("x")]` funciona en los tests.
    """
    guarda = _GUARDAS_POR_CAPACIDAD.get(capacidad)
    if guarda is None:
        guarda = _GUARDAS_POR_CAPACIDAD[capacidad] = RequiereCapacidad(capacidad)
    return guarda


def get_current_org_id(current_user: User = Depends(get_current_user)) -> Optional[str]:
    """Row-level tenant dependency.

    Returns the organisation ID of the current user so endpoints can
    filter queries to the user's tenant.  Superadmins return ``None``
    which signals 'no restriction' (they can see everything).

    30-11-2026 (multitenant.md §5.1): un superadmin con empresa elegida devuelve esa
    empresa (en memoria en `organization_id`); `None` solo en las rutas de plataforma.
    """
    if current_user.is_superadmin and not getattr(current_user, "_empresa_elegida", None):
        return None
    return current_user.organization_id

def get_current_client(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    """Authenticate a client portal user via JWT (header or cookie)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.client_portal_service.autenticacion import exigir_contrasena_cambiada
    token = None
    if credentials:
        token = credentials.credentials
    else:
        token = request.cookies.get("portal_access_token")

    if not token:
        raise error_http(401, "token_requerido", detail="Token de cliente requerido")
    with contexto_de_sistema(db, "identidad"):
        client = verify_client_token(token, db)
    if not client:
        raise error_http(401, "sesion_invalida", detail="Token de cliente inválido")
    # Revision 2026-11: no publicaba el tenant, y `TenantSession` sin contexto
    # no filtra (las rutas de colaboracion y conversaciones del portal).
    publicar_contexto_de_tenant(db, client, es_cliente=True)
    # 23-11-2026: contrasena generada sin cambiar -> 403 con codigo.
    exigir_contrasena_cambiada(client, request.scope.get("path"))
    return client


# ── Portal de cliente ────────────────────────────────────────────────────────
# Auditoria 2026-11 (item 36): estas dos dependencias vivian en
# `app/services/service_desk/portal_auth_service.py`, que importaba
# `Depends`/`Header`/`Cookie`/`Request`. Leer cabeceras y cookies es HTTP: vive
# aqui. La logica (resolver el token, `Lector`) sigue en el servicio.

def get_current_portal_client(
    authorization: Optional[str] = Header(None),
    portal_access_token: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Dependencia FastAPI para el cliente autenticado del portal.

    Usar SIEMPRE esta dependencia en lugar de llamar a `require_portal_client`
    dentro del handler. Motivos:

    - La authz queda en el grafo de dependencias, así que es auditable por
      herramientas (ver tests/test_route_auth_coverage.py) y aparece en OpenAPI.
    - Es imposible olvidar la llamada o descartar su valor de retorno, que es
      exactamente el fallo que provocó los IDOR de CSAT y comentarios de portal
      (auditoría 2026-07, docs/AUDIT_2026_07_FULL.md §1.1 y §1.2).

    Auditoria 2026-11: publica la organizacion del cliente en la sesion, como
    `get_portal_client_or_user`. Sin esto lo que creaba el portal (tickets)
    quedaba sin organizacion.
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.client_portal_service.autenticacion import exigir_contrasena_cambiada
    from app.services.service_desk.portal_auth_service import require_portal_client  # import tardío: ídem
    with contexto_de_sistema(db, "identidad"):
        cliente = require_portal_client(authorization, portal_access_token, db)
    publicar_contexto_de_tenant(db, cliente, es_cliente=True)
    exigir_contrasena_cambiada(cliente)
    return cliente


def get_portal_client_or_user(
    request: Request,
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(None),
    portal_access_token: Optional[str] = Cookie(None),
):
    """Un cliente del portal (con su organizacion publicada) o un usuario. Si no, 401.

    Auditoria 2026-11 (medido con un cliente sin cookies): el catalogo y la base
    de conocimiento se servian sin login, y sin sesion no hay filtro de
    organizacion: cualquiera leia el contenido interno de todas. Un visitante
    anonimo no se puede acotar a ninguna organizacion, asi que no lee.
    """

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.client_portal_service.autenticacion import exigir_contrasena_cambiada
    from app.services.service_desk.portal_auth_service import Lector  # import tardío: ídem
    from app.services.service_desk.portal_auth_service import resolve_portal_client  # import tardío: ídem
    with contexto_de_sistema(db, "identidad"):
        cliente = resolve_portal_client(authorization, portal_access_token, db)
    if cliente is not None:
        publicar_contexto_de_tenant(db, cliente, es_cliente=True)
        exigir_contrasena_cambiada(cliente, request.scope.get("path"))
        return Lector(cliente=cliente)
    credenciales = None
    if authorization and authorization.lower().startswith("bearer "):
        credenciales = HTTPAuthorizationCredentials(scheme="Bearer", credentials=authorization.split(" ", 1)[1].strip())
    return Lector(usuario=get_current_user(request, credenciales, db))
