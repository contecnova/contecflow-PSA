"""
user_service.py — Lógica de negocio para usuarios y recursos.

Funciones exportadas:
  scope_users_query(q, current_user) -> Query
  ensure_same_org_user_access(target_user, current_user)
  get_load_map_payload(db, current_user, week_start) -> list
  get_org_chart_payload(db, current_user) -> dict
  approval_chain_for_user(user, db, requesting_user) -> list
  create_user_record(payload, current_user, db) -> User
  update_user_record(user_id, payload, current_user, db) -> User
  get_user_productivity_payload(user_id, date_from, date_to, current_user, db) -> dict
  set_manager_record(user_id, manager_id, current_user, db) -> dict
  get_preferences_payload(user_id, db) -> dict
  update_preferences_record(user_id, payload, db) -> dict
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
import json
import re
import uuid
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.services.settings_service import por_empresa as _pe
from app.db.session import sin_filtro_de_tenant

from app.core.security import get_password_hash, validate_password_policy
from app.models.imputation import Imputation
from app.models.task import Task, TaskStatus
from app.models.user import User
from app.models.user import UserStatus
from app.models.user import UserRole
from app.models.user import UserPreference
from app.models.user import UserOrganizationMembership
from app.models.mfa import Organization
from app.schemas import UserLoad, UserPublic
from app.core import timeutil
from app.core.errores import ErrorDeDominio
from app.services import politica_de_visibilidad
from app.core.codigos_de_error import error
from app.core.security import codigo_de_politica_de_contrasena
from app.db.base import Base
from app.models.advanced_config import CustomRole
from app.schemas.users import UserSelfUpdate
from app.services.formato_regional import idioma_de_la_empresa, resolver_idioma
from app.services.organizations_service import exigir_cupo
from app.services.resource_analytics import capacidad_de_semana, get_user_week_hours, precargar_horas_semanas
from app.services.settings_service.menu_por_defecto import normalizar_menu
from app.services.supresion_service import exigir_sin_bloqueo_legal, suprimir_persona
from app.services.traduccion.idiomas import normalizar
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload


# ── Query helpers ──────────────────────────────────────────────────────────────

#: Roles que ven el coste/hora de las personas (antes la tupla `("admin", "hr")`
#: escrita en el listado de carga; ronda 2 auditoria 2026-11-22, §6).
ROLES_QUE_VEN_TARIFAS = (UserRole.admin.value, UserRole.hr.value)

#: Campos de la ficha cuyo cambio deja rastro en `audit_log` (ronda 2, M-RZ:
#: antes cambiar el rol, la tarifa o el responsable no dejaba ninguno).
CAMPOS_AUDITADOS = ("role", "custom_role_id", "hourly_rate", "manager_id", "email", "status", "is_active")


def scope_users_query(q, current_user):
    if current_user.organization_id:
        q = q.outerjoin(
            UserOrganizationMembership,
            UserOrganizationMembership.user_id == User.id,
        ).filter(
            or_(
                User.organization_id == current_user.organization_id,
                UserOrganizationMembership.organization_id == current_user.organization_id,
            )
        ).distinct()
    return q


def ensure_same_org_user_access(target_user, current_user) -> None:
    if not current_user.organization_id:
        return
    if not target_user.belongs_to_organization(current_user.organization_id):
        raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")


def _normalize_org_ids(org_ids: Optional[list[str]]) -> list[str]:
    if not org_ids:
        return []
    return sorted({str(v).strip() for v in org_ids if str(v).strip()})


def _validate_org_ids(org_ids: list[str], db: Session) -> list[str]:
    if not org_ids:
        return []
    found = {
        str(o.id)
        for o in db.query(Organization).filter(Organization.id.in_(org_ids)).all()
    }
    missing = [org_id for org_id in org_ids if org_id not in found]
    if missing:
        raise error(400, "no_encontrado", detail=f"Organizaciones no encontradas: {', '.join(missing)}", que="organizacion")
    return org_ids


def _sync_user_memberships(user: User, org_ids: list[str], db: Session) -> None:
    current = {
        str(m.organization_id): m
        for m in (user.organization_memberships or [])
        if m.organization_id
    }

    for org_id in org_ids:
        if org_id not in current:
            db.add(UserOrganizationMembership(user_id=user.id, organization_id=org_id))

    for org_id, membership in current.items():
        if org_id not in org_ids:
            db.delete(membership)


# ── Load map ───────────────────────────────────────────────────────────────────

def _empresas_en_lote() -> tuple:
    """Opciones para listar personas que se serializan como `UserPublic` (`organizations`, `organization_ids`):
    sus empresas y pertenencias en dos consultas para toda la lista (PENDIENTE 55; antes, dos por persona)."""
    return selectinload(User.organizations), selectinload(User.organization_memberships)


def get_load_map_payload(db: Session, current_user, week_start: Optional[date] = None) -> list:

    if not week_start:
        today = timeutil.today()
        week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    month_start = week_start.replace(day=1)

    # PENDIENTE 55: empresas y pertenencias en lote (UserPublic las serializa; antes, dos consultas por persona).
    users = scope_users_query(
        db.query(User).filter(User.is_active == True, User.status == UserStatus.active).options(*_empresas_en_lote()),
        current_user,
    ).all()
    if not users:
        return []

    user_ids = [u.id for u in users]

    week_hours_rows = (
        db.query(Imputation.user_id, func.sum(Imputation.hours).label("total"))
        .filter(Imputation.user_id.in_(user_ids), Imputation.date >= week_start, Imputation.date <= week_end)
        .group_by(Imputation.user_id).all()
    )
    week_hours = {row.user_id: float(row.total) for row in week_hours_rows}

    month_hours_rows = (
        db.query(Imputation.user_id, func.sum(Imputation.hours).label("total"))
        .filter(Imputation.user_id.in_(user_ids), Imputation.date >= month_start, Imputation.date <= week_end)
        .group_by(Imputation.user_id).all()
    )
    month_hours = {row.user_id: float(row.total) for row in month_hours_rows}

    active_tasks_rows = (
        db.query(Task.assignee_id, func.count(Task.id).label("cnt"))
        .filter(Task.assignee_id.in_(user_ids), Task.status.in_([TaskStatus.in_progress, TaskStatus.todo]))
        .group_by(Task.assignee_id).all()
    )
    active_tasks_map = {row.assignee_id: row.cnt for row in active_tasks_rows}

    active_projects_rows = (
        db.query(Imputation.user_id, func.count(func.distinct(Imputation.project_id)).label("cnt"))
        .filter(Imputation.user_id.in_(user_ids), Imputation.date >= week_start, Imputation.date <= week_end)
        .group_by(Imputation.user_id).all()
    )
    active_projects_map = {row.user_id: row.cnt for row in active_projects_rows}

    # PENDIENTE 55 (rendimiento): las horas de la semana de todas las personas de una vez (antes, un horario
    # efectivo y dos consultas por persona: 293 consultas con 25 personas). Mismo cálculo (`precargar_horas_semanas`).
    precargar_horas_semanas(db, user_ids, [week_start])
    result = []
    for user in users:
        hours_week   = week_hours.get(user.id, 0.0)
        hours_month  = month_hours.get(user.id, 0.0)
        active_tasks = active_tasks_map.get(user.id, 0)
        active_proj  = active_projects_map.get(user.id, 0)
        # Revisión 2026-11: la carga es lo mayor entre lo imputado y lo comprometido (reservas firmes y
        # planes) sobre la capacidad neta de ausencias y festivos. Con sólo lo imputado, un lunes salía
        # todo el mundo libre.
        hw = get_user_week_hours(db, user.id, week_start)
        capacity = capacidad_de_semana(hw, _pe.capacidad_semanal(db, user))
        carga = max(hours_week, hw["committed_hours"])
        load_pct = round((carga / capacity) * 100, 1) if capacity > 0 else (100.0 if carga else 0)
        result.append(UserLoad(
            user=UserPublic.model_validate(user),
            current_load_pct=load_pct,
            hours_this_week=hours_week,
            hours_this_month=hours_month,
            active_tasks=active_tasks,
            active_projects=active_proj,
            hourly_rate=user.hourly_rate if getattr(current_user, 'role', None) in ROLES_QUE_VEN_TARIFAS else None,
        ))

    result.sort(key=lambda x: x.current_load_pct, reverse=True)
    return result


# ── Org chart ──────────────────────────────────────────────────────────────────

def get_org_chart_payload(db: Session, current_user) -> dict:
    politica_de_visibilidad.exigir_organigrama(current_user)
    users =scope_users_query(db.query(User).filter(User.is_active == True), current_user).all()
    user_map = {u.id: {
        "id": u.id, "full_name": u.full_name, "job_title": u.job_title,
        "department": u.department, "role": u.role, "email": u.email,
        "manager_id": u.manager_id, "avatar_url": u.avatar_url,
        "children": []
    } for u in users}
    roots = []
    for uid, node in user_map.items():  # noqa: B007
        mid = node["manager_id"]
        if mid and mid in user_map:
            user_map[mid]["children"].append(node)
        else:
            roots.append(node)
    return {"nodes": roots, "total": len(user_map)}


# ── Approval chain ─────────────────────────────────────────────────────────────

def approval_chain_for_user(user, db: Session, requesting_user) -> list:
    """Walk the manager hierarchy for `user`, returning list of manager dicts."""
    chain = []
    current = user
    visited = set()
    while current.manager_id and current.manager_id not in visited:
        visited.add(current.id)
        manager = db.query(User).filter(User.id == current.manager_id).first()
        if not manager:
            break
        ensure_same_org_user_access(manager, requesting_user)
        chain.append({
            "id": manager.id,
            "full_name": manager.full_name,
            "job_title": manager.job_title,
            "department": manager.department,
            "role": manager.role,
            "level": len(chain) + 1,
        })
        current = manager
        if len(chain) >= 5:
            break
    return chain


# ── Create user ────────────────────────────────────────────────────────────────

def _resolver_organizaciones_del_alta(user_data: dict, requested_org_ids: list,
                                      current_user, db: Session) -> list:
    """Decide en qué organizaciones se da de alta al usuario, y comprueba que se puede.

    Dos caminos que no se parecen:

      · **Administrador de cliente**: no puede dar de alta fuera de su propia
        organización, ni como principal ni como pertenencia adicional. Si lo
        intenta es un 403, no un silencio: pedir una organización ajena y que
        el alta salga en la propia sería peor que fallar.
      · **Superadmin**: puede elegir, así que las organizaciones pedidas se
        validan contra las que existen. Si da pertenencias pero no principal, la
        primera pasa a ser la principal — un usuario sin organización principal
        no se puede listar en ningún sitio.

    Devuelve la lista de pertenencias y deja `organization_id` puesto en
    `user_data`.
    """
    principal = user_data.get("organization_id")

    # Revisión 2026-11: un admin de empresa podía dar de alta usuarios en
    # cualquier otra (sólo se limitaba a quien no era admin). Fuera del
    # superadmin, sólo las empresas a las que pertenece quien da el alta.
    permitidas = _empresas_permitidas(current_user)
    if permitidas is not None:
        pedidas = {str(o) for o in requested_org_ids} | ({str(principal)} if principal else set())
        if pedidas - permitidas:
            raise error(403, "usuario_otra_empresa", detail="No puedes crear usuarios en otra organización")
        if not pedidas:
            propia = current_user.organization_id
            user_data["organization_id"] = propia
            return [str(propia)] if propia else []

    pertenencias = _validate_org_ids(requested_org_ids, db)
    if principal:
        principal = str(principal)
        _validate_org_ids([principal], db)
        if principal not in pertenencias:
            pertenencias.append(principal)
    elif pertenencias:
        principal = pertenencias[0]
    user_data["organization_id"] = principal
    return pertenencias


def _empresas_permitidas(current_user):
    """Empresas en las que puede dar de alta o mover usuarios; None = todas (superadmin)."""
    if getattr(current_user, "is_superadmin", False):
        return None
    propias = {str(m.organization_id) for m in (getattr(current_user, "organization_memberships", None) or [])
               if m.organization_id}
    if current_user.organization_id:
        propias.add(str(current_user.organization_id))
    return propias


def _exigir_usuario_y_correo_libres(payload, db: Session) -> None:
    if db.query(User).filter(User.username == payload.username).first():
        raise error(400, "usuario_ya_existe", detail="Username ya existe")
    if db.query(User).filter(User.email == payload.email).first():
        raise error(400, "email_ya_registrado", detail="Email ya registrado")


def _exigir_politica_de_contrasena(payload, current_user, db: Session) -> None:
    if not payload.password:
        return
    ok, err = validate_password_policy(
        payload.password, db=db,
        org_id=getattr(current_user, "organization_id", None),
    )
    if not ok:
        _cod, _par = codigo_de_politica_de_contrasena(err)
        raise error(400, _cod, detail=err, **_par)


def _exigir_que_no_sea_externo(payload) -> None:
    # Externos como internos (migracion 178): un externo se da de alta con su
    # proveedor (`POST /enterprise/subcontractors/{id}/workers`, tambien desde
    # Recursos), que crea su ficha, responsable y caducidad de acceso. Un
    # usuario «externo» suelto no tendria nada de eso.
    if str(getattr(payload.role, "value", payload.role) or "") == UserRole.subcontractor.value:
        raise ErrorDeDominio(400, "Un externo se da de alta desde su proveedor (Recursos › Nuevo externo).",
                             code="externo_alta_desde_proveedor")


def _preparar_campos_de_administrador(user_data: dict, current_user, db: Session) -> None:
    # Auditoria 2026-11: la tarifa y el rol personalizado son de administrador. El
    # endpoint ya exige `require_admin`; se repite aqui porque el servicio no sabe
    # quien lo llama.
    if current_user.role != UserRole.admin and (
        user_data.get("hourly_rate") is not None or user_data.get("custom_role_id")
    ):
        raise error(403, "solo_admin_tarifa_rol")
    if user_data.get("custom_role_id"):
        _exigir_rol_personalizado(db, user_data["custom_role_id"], user_data.get("organization_id"))
    else:
        user_data["custom_role_id"] = None
    if not user_data.get("timezone"):
        user_data["timezone"] = None


def _exigir_cupo_de_usuarios(user_data: dict, pertenencias, current_user, db: Session) -> None:
    # Revision multitenant 2026-11: el limite de usuarios del plan.
    # Sin empresa explicita, el alta queda en la de quien la hace (el sellado).
    destino = {user_data.get("organization_id"), *(pertenencias or [])} - {None}
    for org_id in destino or {getattr(current_user, "organization_id", None)} - {None}:
        exigir_cupo(db, org_id, "users")


def guardar_usuario(db: Session, user: Optional[User] = None) -> None:
    """Escribe el alta o el cambio de un usuario; correo o nombre de usuario ya usados → 409.

    Las comprobaciones previas solo ven a las personas de la empresa de la sesión (RLS):
    si el correo es de alguien de **otra** empresa, lo frena el índice único al escribir.
    Antes eso salía como `IntegrityError` (500); ahora es el mismo 409 sin decir de quién
    es (PENDIENTE 99). Se escribe en un punto de guardado para no perder la transacción.
    """
    try:
        with db.begin_nested():
            if user is not None:
                db.add(user)
            db.flush()
    except IntegrityError as exc:
        texto = str(getattr(exc, "orig", exc)).lower()
        if "email" in texto:
            raise error(409, "email_ya_registrado", detail="Email ya registrado") from None
        if "username" in texto:
            raise error(409, "usuario_ya_existe", detail="Username ya existe") from None
        raise


def create_user_record(payload, current_user, db: Session):
    """Da de alta un usuario, con sus pertenencias a organizaciones."""
    _exigir_usuario_y_correo_libres(payload, db)
    _exigir_politica_de_contrasena(payload, current_user, db)
    _exigir_que_no_sea_externo(payload)

    user_data = payload.model_dump(exclude={"password"})
    pertenencias = _resolver_organizaciones_del_alta(
        user_data,
        _normalize_org_ids(user_data.pop("organization_ids", None)),
        current_user, db,
    )
    _preparar_campos_de_administrador(user_data, current_user, db)
    _exigir_cupo_de_usuarios(user_data, pertenencias, current_user, db)

    user = User(**user_data)
    if payload.password:
        user.hashed_password = get_password_hash(payload.password)

    guardar_usuario(db, user)
    if pertenencias:
        _sync_user_memberships(user, pertenencias, db)
    # Fase 4 de licencias y hardware: el kit de alta que le corresponde, para que
    # su responsable lo confirme con un clic (`ALM_KIT_ON_HIRE`).
    # import tardío: ciclo con app.services.alm_integracion.personas
    from app.services.alm_integracion import personas as alm_personas
    alm_personas.al_crear(db, user, current_user)
    db.commit()

    # Mismo caso que en `update_user_record`: si el alta crea al usuario en otra
    # organizacion —un superadmin dando de alta al primer administrador de un
    # cliente nuevo—, la sesion de quien llama no puede releer la fila. El
    # porque, largo, esta en `sin_filtro_de_tenant`.
    with sin_filtro_de_tenant(db):
        db.refresh(user)
        # Y las pertenencias **dentro** del bloque, no fuera: son una relacion
        # perezosa, asi que si se cargan al serializar la respuesta lo hacen ya
        # con el filtro puesto y el alta responde con las organizaciones del que
        # llama en vez de las del usuario recien creado. Tocarlas aqui las deja
        # cargadas.
        _ = list(user.organization_memberships or [])
    return user


# ── Update user ────────────────────────────────────────────────────────────────

# ── Edicion de un usuario ────────────────────────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 18 + defecto de autorizacion encontrado de paso).
# `update_user_record` era complejidad 23 en cuatro fases: autorizar, validar el
# cambio de organizacion, comprobar el correo y aplicar los campos.
#
# ── El defecto ────────────────────────────────────────────────────────────────
#
# `PATCH /users/{user_id}` usa `get_current_user`, no `require_admin`: una
# persona puede editar su PROPIA ficha por ahi, con el esquema ANCHO
# (`UserUpdate`). Y los campos se aplicaban con un bucle generico:
#
#     for field, value in payload.model_dump(exclude_unset=True).items():
#         setattr(user, field, value)
#
# La guarda que habia solo protegia `role` y `hourly_rate`. Se dejaba fuera
# `manager_id`, y `manager_id` ES UNA ENTRADA DE AUTORIZACION: un paso de
# aprobacion con `approver_type == "manager"` autoriza a quien sea
# `requester.manager_id` (ver `approval_engine/_base.py`). La plantilla de flujo
# por defecto trae ese paso como el primero, llamado «Direct Manager».
#
# Es decir: un empleado podia hacer `PATCH /users/{su_propio_id}` con
# `{"manager_id": "..."}` y ELEGIR QUIEN APRUEBA SUS PROPIAS SOLICITUDES.
#
# Y por esa via se saltaban ademas las tres validaciones del endpoint dedicado
# `PATCH /users/{id}/manager` -> `set_manager_record()`, que si comprueba que el
# manager existe, que es de la misma organizacion y que no se forma un ciclo en
# la jerarquia. Tambien quedaba libre `status`.
#
# Mismo patron que atraviesa la auditoria: el control cuidadoso existe, y hay
# una segunda via que lo salta entera.
#
# ── El arreglo ────────────────────────────────────────────────────────────────
#
# Quien no es administrador solo puede cambiar de su propia ficha los campos que
# la propia aplicacion declara como autoeditables: los de `UserSelfUpdate`, el
# esquema del endpoint `/users/me`. Se leen de ahi en vez de repetirlos, para
# que las dos listas no puedan separarse.


def _campos_de_autoedicion() -> frozenset[str]:
    """Los campos que una persona puede cambiar de su propia ficha.

    Se derivan de `UserSelfUpdate` —el esquema que el endpoint `/users/me` ya
    usa— y no de una lista escrita aqui: una lista paralela se separaria de la
    otra al primer campo nuevo, y el que se olvidara quedaria abierto sin que
    nada fallara.
    """

    return frozenset(UserSelfUpdate.model_fields)


def _autorizar_edicion(user: User, payload, current_user) -> None:
    """Decide si `current_user` puede aplicar este `payload` sobre `user`.

    Un administrador puede todo. El resto solo su propia ficha, y solo los
    campos autoeditables — ver la nota de cabecera para por que eso importa.
    """
    es_admin = current_user.role == UserRole.admin

    if current_user.id != user.id and not es_admin:
        raise error(403, "sin_permiso", detail="No tienes permiso para editar este usuario")
    if es_admin:
        return

    enviados = set(payload.model_dump(exclude_unset=True))
    reservados = sorted(enviados - _campos_de_autoedicion())
    if reservados:
        raise error(
            403, "campos_solo_admin", campos=", ".join(reservados),
            detail=(
                "Solo un administrador puede cambiar estos campos: "
                + ", ".join(reservados)
            ),
        )


def _autorizar_y_validar_organizaciones(payload, current_user, db: Session):
    """Comprueba el cambio de organizacion y devuelve (org_id, org_ids).

    Devuelve None en cada hueco que el payload no traiga. Solo un administrador
    puede mover a alguien de organizacion, y `_autorizar_edicion` ya lo impide
    antes de llegar aqui; estas comprobaciones se conservan como segunda capa
    porque son las que validan que las organizaciones existen.
    """
    payload_org_id = getattr(payload, "organization_id", None)
    payload_org_ids_raw = getattr(payload, "organization_ids", None)
    payload_org_ids = (
        _normalize_org_ids(payload_org_ids_raw)
        if payload_org_ids_raw is not None else None
    )

    permitidas = _empresas_permitidas(current_user)
    if permitidas is not None:
        pedidas = set(map(str, payload_org_ids or [])) | ({str(payload_org_id)} if payload_org_id else set())
        if pedidas - permitidas:
            raise error(403, "usuario_otra_empresa", detail="No puedes mover usuarios a otra organización")

    if (payload_org_id is not None or payload_org_ids is not None) and current_user.role != UserRole.admin:
        raise error(403, "solo_admin", detail="Solo admin puede cambiar organizaciones")

    if payload_org_ids is not None:
        _validate_org_ids(payload_org_ids, db)

    if payload_org_id is not None:
        payload_org_id = str(payload_org_id) if payload_org_id else None
        if payload_org_id:
            _validate_org_ids([payload_org_id], db)

    return payload_org_id, payload_org_ids


def _validar_correo_unico(payload, user: User, db: Session) -> None:
    """El correo identifica a la persona al iniciar sesion: no puede repetirse.

    La comparacion es sin distinguir mayusculas porque el correo se guarda
    normalizado a minusculas.
    """
    incoming_email = getattr(payload, "email", None)
    if incoming_email is None:
        return
    normalizado = incoming_email.strip().lower()
    existente = (db.query(User)
                   .filter(func.lower(User.email) == normalizado, User.id != user.id)
                   .first())
    if existente:
        raise error(400, "email_ya_registrado", detail="Email ya registrado")


def _validar_rol(payload, user: User, db: Session) -> None:
    """Rol base valido y rol personalizado de la misma organizacion.

    Auditoria 2026-11: la pantalla ofrecia los roles personalizados en el
    selector del rol base, y guardar uno daba error (no es un `UserRole`).
    """
    enviados = payload.model_dump(exclude_unset=True)
    if enviados.get("role") is not None and enviados["role"] not in {r.value for r in UserRole}:
        raise error(422, "valor_no_valido", detail=f"Rol base desconocido: {enviados['role']}", valor=enviados['role'])
    if "custom_role_id" not in enviados:
        return
    if not enviados["custom_role_id"]:
        payload.custom_role_id = None
        return
    _exigir_rol_personalizado(db, enviados["custom_role_id"], user.organization_id)


def _exigir_rol_personalizado(db: Session, custom_role_id: str, organization_id) -> None:
    """El rol personalizado existe, esta activo, no es de sistema y es de la organizacion."""
    rol = db.query(CustomRole).filter(CustomRole.id == custom_role_id,
                                      CustomRole.is_active.is_(True),
                                      CustomRole.organization_id == organization_id).first()
    if rol is None or rol.is_system:
        raise error(422, "no_encontrado", detail="Rol personalizado no encontrado en la organización del usuario", que="rol")


def _aplicar_campos(payload, user: User) -> None:
    """Copia al usuario los campos enviados.

    `organization_ids` se salta: no es una columna sino una pertenencia, y la
    sincroniza `_sincronizar_organizaciones`.
    """
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "organization_ids":
            continue
        if field == "email" and isinstance(value, str):
            value = value.strip().lower()
        setattr(user, field, value)


def _sincronizar_organizaciones(user: User, payload_org_id, payload_org_ids, db: Session) -> None:
    """Ajusta las pertenencias y deja la organizacion principal coherente.

    El ultimo bloque existe para que nadie quede con una organizacion principal
    a la que ya no pertenece: eso lo dejaria sin ver nada, porque el filtro de
    tenant usa ese campo.
    """
    target_org_ids = payload_org_ids
    if target_org_ids is None:
        target_org_ids = user.organization_ids
    if payload_org_id and payload_org_id not in target_org_ids:
        target_org_ids.append(payload_org_id)
    target_org_ids = _normalize_org_ids(target_org_ids)
    _sync_user_memberships(user, target_org_ids, db)

    if payload_org_id is not None:
        user.organization_id = payload_org_id
    elif user.organization_id and str(user.organization_id) not in target_org_ids:
        user.organization_id = target_org_ids[0] if target_org_ids else None
    elif not user.organization_id and target_org_ids:
        user.organization_id = target_org_ids[0]


def update_user_record(user_id: str, payload, current_user, db: Session):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    ensure_same_org_user_access(user, current_user)

    _autorizar_edicion(user, payload, current_user)
    payload_org_id, payload_org_ids = _autorizar_y_validar_organizaciones(
        payload, current_user, db
    )
    _validar_correo_unico(payload, user, db)
    _validar_rol(payload, user, db)
    enviados = payload.model_dump(exclude_unset=True)
    _exigir_correo_por_admin(user, enviados.get("email"), current_user.role == UserRole.admin,
                             propio=user.id == current_user.id)
    if "manager_id" in enviados:
        _validar_responsable(db, user.id, enviados["manager_id"], current_user)
    antes = {c: getattr(user, c, None) for c in CAMPOS_AUDITADOS}
    desactiva = (payload.model_dump(exclude_unset=True).get("status") == UserStatus.inactive
                 and user.status != UserStatus.inactive)
    if desactiva:
        # import tardío: ciclo con app.services.alm_integracion.personas
        from app.services.alm_integracion import personas as alm_personas
        alm_personas.comprobar_baja_manual(db, user, False)
    _aplicar_campos(payload, user)
    if desactiva:
        # Fase 4 de licencias y hardware: pasar a inactivo es una baja.
        alm_personas.al_desactivar(db, user, "manual", current_user, tolerante=True)

    cambia_de_organizacion = payload_org_ids is not None or payload_org_id is not None
    if cambia_de_organizacion:
        _sincronizar_organizaciones(user, payload_org_id, payload_org_ids, db)

    guardar_usuario(db)
    _auditar_campos_sensibles(db, current_user, user, antes)
    db.commit()
    # Auditoria 2026-08. Si el `PATCH` ha movido al usuario a otra organizacion,
    # este `refresh` **no lo encuentra**: la sesion sigue acotada a la
    # organizacion de quien llamo y la fila ya no esta ahi. SQLAlchemy responde
    # `InvalidRequestError: Could not refresh instance`, que sale como 500 —
    # **con el cambio ya cometido**. Salio al registrar el filtro de tenant en
    # la suite; antes ningun test corria con el filtro puesto.
    #
    # Releer una fila que uno mismo acaba de mover es el caso legitimo de
    # `sin_filtro_de_tenant`, y se declara solo cuando hace falta: si el `PATCH`
    # no toca organizaciones, el `refresh` va acotado como siempre.
    if cambia_de_organizacion:
        with sin_filtro_de_tenant(db):
            db.refresh(user)
            # Ver la nota de `create_user_record`: la relacion es perezosa y hay
            # que cargarla aqui dentro o vuelve filtrada.
            _ = list(user.organization_memberships or [])
    else:
        db.refresh(user)
    return user


# ── Productivity ───────────────────────────────────────────────────────────────

def get_user_productivity_payload(
    user_id: str,
    date_from: Optional[date],
    date_to: Optional[date],
    current_user,
    db: Session,
) -> dict:

    politica_de_visibilidad.exigir_estadisticas_de(current_user, user_id)

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    ensure_same_org_user_access(user, current_user)

    if not date_from:
        date_from = timeutil.today().replace(day=1)
    if not date_to:
        date_to = timeutil.today()

    total_logged = db.query(func.sum(Imputation.hours)).filter(
        Imputation.user_id == user_id,
        Imputation.date.between(date_from, date_to),
    ).scalar() or 0.0

    tasks_done = db.query(func.count(Task.id)).filter(
        Task.assignee_id == user_id,
        Task.status == TaskStatus.done,
        Task.completed_at >= date_from,
        Task.completed_at <= date_to,
    ).scalar() or 0

    by_project = db.query(
        Imputation.project_id,
        func.sum(Imputation.hours).label("hours"),
    ).filter(
        Imputation.user_id == user_id,
        Imputation.date.between(date_from, date_to),
    ).group_by(Imputation.project_id).all()

    return {
        "user_id": user_id,
        "user_name": user.full_name,
        "period_start": date_from,
        "period_end": date_to,
        "total_hours_logged": total_logged,
        "tasks_completed": tasks_done,
        "by_project": [{"project_id": r[0], "hours": r[1]} for r in by_project],
    }


# ── Set manager ────────────────────────────────────────────────────────────────

def _validar_responsable(db: Session, user_id: str, manager_id: Optional[str], current_user) -> None:
    """El responsable existe, es visible para quien edita (misma empresa) y no
    forma un ciclo. Lo usan `set_manager_record` y, desde la ronda 2 de la
    auditoria 2026-11-22, tambien `update_user_record` (antes un administrador
    podia poner por `PATCH /users/{id}` un `manager_id` inexistente, de otra
    empresa o ciclico)."""
    if not manager_id:
        return
    if manager_id == user_id:
        raise error(400, "jerarquia_ciclica")
    manager = db.query(User).filter(User.id == manager_id).first()
    if not manager:
        raise error(404, "no_encontrado", detail="Manager no encontrado", que="responsable_directo")
    ensure_same_org_user_access(manager, current_user)
    check = manager
    vistos = {user_id}
    while check.manager_id:
        if check.manager_id in vistos:
            raise error(400, "jerarquia_ciclica")
        vistos.add(check.manager_id)
        check = db.query(User).filter(User.id == check.manager_id).first()
        if not check:
            break
        ensure_same_org_user_access(check, current_user)


def _exigir_correo_por_admin(user: User, nuevo, es_admin: bool, *, propio: bool = False) -> None:
    """El correo de OTRA persona solo lo cambia un administrador (auditado). El propio, nadie
    desde aquí: se pide en el perfil y se confirma por enlace (`cambio_de_correo`, PENDIENTE 55
    [A2]); antes un administrador cambiaba el suyo sin verificar. Mandar el mismo correo no cuenta."""
    if nuevo is None or str(nuevo).strip().lower() == (user.email or "").strip().lower():
        return
    if propio:
        raise error(403, "correo_propio_por_enlace")
    if not es_admin:
        raise error(403, "correo_solo_admin")


def _auditar_campos_sensibles(db: Session, actor, user: User, antes: dict) -> None:
    """`audit_log` de los `CAMPOS_AUDITADOS` que han cambiado (ronda 2)."""
    def _v(x):
        return getattr(x, "value", x)
    viejos, nuevos = {}, {}
    for campo, valor in antes.items():
        ahora = getattr(user, campo, None)
        if _v(ahora) != _v(valor):
            viejos[campo] = None if valor is None else str(_v(valor))
            nuevos[campo] = None if ahora is None else str(_v(ahora))
    if nuevos:
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, actor, "UPDATE", "user", user.id, user.username,
                  old_values=viejos, new_values=nuevos, metadata={"accion": "campos_sensibles"})


def set_manager_record(user_id: str, manager_id: Optional[str], current_user, db: Session,
                       extra: Optional[dict] = None) -> dict:
    """Responsable de una persona; con `extra`, también su puesto y departamento, en la misma
    transacción (revisión 2026-11: el organigrama los guardaba en dos llamadas y, si fallaba la
    segunda, la primera quedaba guardada)."""

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    ensure_same_org_user_access(user, current_user)

    _validar_responsable(db, user_id, manager_id, current_user)

    anterior = user.manager_id
    user.manager_id = manager_id
    if anterior != manager_id:
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, current_user, "UPDATE", "user", user.id, user.username,
                  old_values={"manager_id": anterior}, new_values={"manager_id": manager_id},
                  metadata={"accion": "responsable"})
    for campo in ("job_title", "department"):
        if extra and campo in extra:
            setattr(user, campo, extra[campo] or None)
    db.commit()
    return {"ok": True, "manager_id": manager_id}


# ── Preferences ────────────────────────────────────────────────────────────────

#: Los temas de `index.css` (`dark` es el de `:root`) y `system`, que sigue al
#: sistema operativo. Auditoria 2026-11: la columna era `String(10)` y en
#: Postgres `high-contrast` y la densidad `comfortable` no se podian guardar.
TEMAS = ("freight", "dark", "light", "high-contrast", "midnight", "slate", "system")
DENSIDADES = ("compact", "normal", "comfortable")

def _idiomas_de_la_cadena(user_id: str, db: Session) -> dict:
    """PENDIENTE 64 (DECISIONES §9): los eslabones (3) y (4) de la cadena del idioma, para que la interfaz
    la aplique igual que el servidor: elegido a mano (`language`) → navegador → empresa → instalación."""
    org_id = db.query(User.organization_id).filter(User.id == user_id).scalar()
    return {"idioma_de_la_empresa": idioma_de_la_empresa(db, org_id), "idioma_de_la_instalacion": resolver_idioma()}


def get_preferences_payload(user_id: str, db: Session) -> dict:
    pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if not pref:
        return {
            "dashboard_widgets": None, "accent_color": None,
            "theme_mode": "freight", "sidebar_collapsed": False,
            # PENDIENTE 64: `language` es solo el que la persona eligió a mano (`None` si no eligió); el
            # navegador, la empresa y la instalación van detrás (antes, la empresa iba aquí y tapaba el navegador).
            "language": None, "ui_density": "normal", "extra": None,
            **_idiomas_de_la_cadena(user_id, db),
        }
    return {
        "dashboard_widgets": json.loads(pref.dashboard_widgets) if pref.dashboard_widgets else None,
        # Vacio: el acento del tema. Auditoria 2026-11: se devolvia #4f8ef7 y
        # tapaba siempre el acento propio de cada tema (el dorado de freight).
        "accent_color":      pref.accent_color,
        "theme_mode":        pref.theme_mode or "freight",
        "sidebar_collapsed": pref.sidebar_collapsed or False,
        "language":          pref.language or None,
        "ui_density":        pref.ui_density or "normal",
        "extra":             json.loads(pref.extra) if pref.extra else None,
        **_idiomas_de_la_cadena(user_id, db),
    }


# ── Paged user list ────────────────────────────────────────────────────────────

def list_users_paged(
    db: Session,
    current_user,
    department: Optional[str] = None,
    role=None,
    status=None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
):
    q = scope_users_query(db.query(User), current_user)
    if department:
        q = q.filter(User.department == department)
    if role:
        q = q.filter(User.role == role)
    if status:
        q = q.filter(User.status == status)
    if search:
        # Buscar por correo solo quien lo ve (si no, sería un oráculo del correo).
        campos = [User.full_name, User.username] + (
            [User.email] if politica_de_visibilidad.ve_contacto_ajeno(current_user) else [])
        q = q.filter(or_(*(contiene(c, search) for c in campos)))
    total = q.count()
    # PENDIENTE 55: empresas y pertenencias en lote (UserPublic las serializa; antes, dos consultas por persona).
    users = q.options(*_empresas_en_lote()).offset((page - 1) * page_size).limit(page_size).all()
    return users, total


def list_directory(db: Session, current_user, search: Optional[str] = None) -> list[dict]:
    """Selector de personas (`GET /users/directory`, segunda auditoría 2026-11).

    Fichas mínimas de las personas activas que `current_user` puede ver: su
    empresa (`scope_users_query`) acotada por `politica_de_visibilidad` (al
    subcontratado, la gente de sus proyectos).
    """
    q = scope_users_query(db.query(User).filter(User.is_active == True), current_user)
    q = politica_de_visibilidad.acotar_personas(q, db, current_user)
    if search:
        q = q.filter(contiene(User.full_name, search) | contiene(User.username, search))
    return [politica_de_visibilidad.ficha_minima(u) for u in q.order_by(User.full_name).all()]


def list_active_users_with_rates(db: Session, current_user):
    return scope_users_query(
        db.query(User).filter(User.is_active == True).options(*_empresas_en_lote()),
        current_user,
    ).all()


# ── Single user lookup ─────────────────────────────────────────────────────────

def get_user_by_id(db: Session, user_id: str):
    return db.query(User).filter(User.id == user_id).first()


# ── Self-profile update ────────────────────────────────────────────────────────

def update_self_profile(user, update_data: dict, db: Session):
    """Perfil propio. El correo no cambia aquí: se pide y se confirma por enlace
    (`seguridad_de_cuentas.cambio_de_correo`, PENDIENTE 55 [A2]). Devuelve `(user, correo_pendiente)`."""
    # import tardío: ciclo con app.services.seguridad_de_cuentas.cambio_de_correo
    from app.services.seguridad_de_cuentas import cambio_de_correo
    allowed_fields = {"first_name", "last_name", "full_name", "phone", "job_title", "avatar_url"}

    incoming_email = update_data.get("email")
    pendiente = None
    if isinstance(incoming_email, str):
        pendiente = cambio_de_correo.solicitar(db, user, incoming_email)["pendiente"]

    for field, value in update_data.items():
        if field in allowed_fields:
            setattr(user, field, value)
            if field in ("first_name", "last_name"):
                fn = user.first_name or ""
                ln = user.last_name or ""
                if fn or ln:
                    user.full_name = f"{fn} {ln}".strip()
    db.commit()
    db.refresh(user)
    return user, pendiente


# ── Deactivate / delete user ───────────────────────────────────────────────────

def deactivate_user_record(user, db: Session, actor=None, *, confirmar_equipos: bool = False) -> Optional[dict]:
    """Desactiva a la persona y abre su baja en ALM (licencias y devolución de
    equipos, fase 4). La política de equipo sin devolver se aplica antes
    (`ALM_OFFBOARDING_PENDING_ASSETS`). Devuelve el resumen de la baja."""
    # import tardío: ciclo con app.services.alm_integracion.personas
    from app.services.alm_integracion import personas as alm_personas
    alm_personas.comprobar_baja_manual(db, user, confirmar_equipos)
    user.is_active = False
    user.status = UserStatus.inactive
    baja = alm_personas.al_desactivar(db, user, "manual", actor, confirmada=confirmar_equipos, tolerante=True)
    db.commit()
    return baja


def reactivate_user_record(user, db: Session, actor) -> None:
    """Vuelve a activar a una persona desactivada (auditoría 22-11-2026, A1 del 04b).

    Antes el botón «Activar» llamaba a desactivar otra vez (y relanzaba la baja
    de ALM). Reactivar no devuelve licencias ni equipos: eso se reasigna a mano
    en ALM. Respeta el límite de usuarios del plan y deja rastro en auditoría.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if user.is_active:
        return
    if getattr(user, "organization_id", None):
        exigir_cupo(db, user.organization_id, "users")
    user.is_active = True
    user.status = UserStatus.active
    audit_log(db, actor, "UPDATE", "user", user.id, user.username,
              old_values={"is_active": False}, new_values={"is_active": True},
              metadata={"accion": "reactivar"})
    db.commit()


def historial_que_retiene(db: Session, user) -> dict[str, int]:
    """Filas que impiden borrar la ficha: claves ajenas a `users.id` SIN borrado
    en cascada ni a NULL (`RESTRICT` o sin `ondelete`), por `tabla.columna`.

    Migración 196 (23-11-2026): las autorías obligatorias (quién aprobó, quién
    evaluó, quién votó en el CAB, horas de ticket...) son `RESTRICT`: borrar la
    ficha las rompería o se llevaría la evidencia por delante.
    """


    retiene: dict[str, int] = {}
    with sin_filtro_de_tenant(db):
        for nombre, tabla in Base.metadata.tables.items():
            if nombre == "users":
                continue
            for col in tabla.columns:
                for fk in col.foreign_keys:
                    if fk.column.table.name != "users" or (fk.ondelete or "").upper() in ("CASCADE", "SET NULL"):
                        continue
                    n = db.execute(select(func.count()).select_from(tabla).where(col == user.id)).scalar() or 0
                    if n:
                        retiene[f"{nombre}.{col.name}"] = n
    return retiene


def delete_user_record(user, db: Session, actor=None) -> dict:
    """Borrado definitivo de una persona.

    Migración 196 (23-11-2026, GRC): si tiene historial que la base protege
    (`historial_que_retiene`), NO se borra la ficha —la base lo impediría y,
    además, perderíamos la evidencia—: se anonimiza con la supresión RGPD
    (`supresion_service.suprimir_persona`: datos personales fuera, credenciales
    borradas, ficha desactivada y seudónima; el `id` se queda para que horas,
    aprobaciones y evaluaciones sigan cuadrando). Sin historial, se borra.
    Devuelve `{"modo": "borrado"|"anonimizado", ...}`.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    retiene = historial_que_retiene(db, user)
    nombre = user.username
    if retiene:
        informe = suprimir_persona(db, user)   # 409 si hay bloqueo legal
        audit_log(db, actor, "DELETE", "user", user.id, user.username,
                  metadata={"accion": "anonimizar_en_vez_de_borrar", "historial": retiene,
                            "tablas_reescritas": len(informe.get("tablas", {})),
                            "credenciales": informe.get("credenciales", {})})
        db.commit()
        return {"modo": "anonimizado", "historial": retiene}
    # Ronda 2 auditoria 2026-11-22: sin historial tambien se respeta el bloqueo
    # legal (antes solo la rama de anonimizar lo miraba).
    exigir_sin_bloqueo_legal(db, user)
    audit_log(db, actor, "DELETE", "user", user.id, nombre, metadata={"accion": "borrado_definitivo"})
    db.delete(user)
    db.commit()
    return {"modo": "borrado"}


# ── Preferences ────────────────────────────────────────────────────────────────

def _validar_preferencias(payload: dict) -> None:
    acento = payload.get("accent_color")
    if acento is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(acento)):
        raise error(422, "color_hex_no_valido", detail="El acento es un color #rrggbb, o vacío para usar el del tema")
    for campo, permitidos, texto in (("theme_mode", TEMAS, "Tema desconocido"),
                                     ("ui_density", DENSIDADES, "Densidad desconocida")):
        valor = payload.get(campo)
        if valor is not None and valor not in permitidos:
            raise error(422, "valor_no_valido", detail=f"{texto}: {valor}", valor=valor)


def _valor_de_extra(clave: str, valor):
    if clave != "menu":
        return valor
    # 23-11-2026: menú lateral personal (orden y pestañas ocultas); se valida la forma.
    return normalizar_menu(valor)


def _fusionar_extra(guardado: Optional[str], extra) -> Optional[str]:
    """Revisión 2026-11: `extra` se fusiona por claves (una clave a null se
    borra), para que cada pantalla guarde lo suyo sin pisar lo de otra."""
    if extra is None:
        return None
    if not isinstance(extra, dict):
        raise error(422, "extra_no_es_objeto", detail="extra es un objeto de claves")
    actual = json.loads(guardado) if guardado else {}
    for clave, valor in extra.items():
        if valor is None:
            actual.pop(clave, None)
        else:
            actual[clave] = _valor_de_extra(clave, valor)
    return json.dumps(actual) if actual else None


#: Preferencias que se guardan tal cual llegan.
_PREFERENCIAS_DIRECTAS = ("theme_mode", "sidebar_collapsed", "language", "ui_density")


def update_preferences_record(user_id: str, payload: dict, db: Session) -> dict:
    _validar_preferencias(payload)
    pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if not pref:
        pref = UserPreference(id=str(uuid.uuid4()), user_id=user_id)
        db.add(pref)

    if "dashboard_widgets" in payload:
        widgets = payload["dashboard_widgets"]
        pref.dashboard_widgets = json.dumps(widgets) if widgets is not None else None
    if "accent_color" in payload:
        pref.accent_color = payload["accent_color"] or None
    if "language" in payload:
        # PENDIENTE 64: el idioma elegido a mano, normalizado (`pt-BR` → `pt`); vacío = volver al automático
        # (navegador → empresa → instalación). Un código que no es un idioma se rechaza.
        crudo = payload.get("language")
        if crudo and not normalizar(crudo):
            raise error(422, "valor_no_valido", valor=crudo)
        payload = {**payload, "language": normalizar(crudo) if crudo else None}
    for campo in _PREFERENCIAS_DIRECTAS:
        if campo in payload:
            setattr(pref, campo, payload[campo])
    if "extra" in payload:
        pref.extra = _fusionar_extra(pref.extra, payload["extra"])

    db.commit()
    return {"ok": True}
