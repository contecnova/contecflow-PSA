from fastapi import Body, APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Optional, Union
from datetime import date

from app.db.session import get_db
from app.core.abac_enforce import enforce_abac
from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.schemas.salidas import CadenaDeAprobacionSalida
from app.models.user import User, UserRole, UserStatus
from app.schemas import (
    PersonaInterna, PersonaVisible, UserCreate, UserUpdate, UserSelfUpdate, UserPublic, UserWithRate, UserLoad
)
from app.services import politica_de_visibilidad
from app.services.user_service import (
    ensure_same_org_user_access as _ensure_same_org_user_access,
    get_load_map_payload,
    get_org_chart_payload,
    approval_chain_for_user,
    create_user_record,
    update_user_record,
    get_user_productivity_payload,
    set_manager_record,
    get_preferences_payload,
    update_preferences_record,
    list_users_paged,
    list_directory,
    list_active_users_with_rates,
    get_user_by_id,
    update_self_profile,
    deactivate_user_record,
    reactivate_user_record,
    delete_user_record,
)
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto
from app.core.constantes import MAX_LISTA_COMPLETA
from app.api.cookies_de_sesion import current_refresh_jti
from app.services.seguridad_de_cuentas import cambio_de_correo

router = APIRouter()


@router.get("", response_model=APIListResponse[Union[UserPublic, PersonaInterna]], summary="Listar todos los recursos")
def list_users(
    department: Optional[str] = None,
    role: Optional[UserRole] = None,
    status: Optional[UserStatus] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_LISTA_COMPLETA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("personas.usar")),
):
    enforce_abac(db, current_user, "user", action="read")

    users, total = list_users_paged(
        db, current_user,
        department=department, role=role, status=status, search=search,
        page=page, page_size=page_size,
    )
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    # Segunda auditoría 2026-11: el empleado recibe la ficha interna de los demás
    # (sin correo ni teléfono), como en el resto de `politica_de_visibilidad`.
    items = [politica_de_visibilidad.ficha_de_listado(current_user, u) for u in users]
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)


@router.get("/with-rates", response_model=APIListResponse[UserWithRate], summary="Listar recursos con tarifas (admin/hr)")
def list_users_with_rates(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("personas.rrhh")),
):
    enforce_abac(db, current_user, "user", action="read")
    items = list_active_users_with_rates(db, current_user)
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/load", response_model=APIListResponse[UserLoad], summary="Mapa de carga actual de todos los recursos")
def get_load_map(
    week_start: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("personas.gestionar")),
):
    enforce_abac(db, current_user, "user", action="read")
    items = get_load_map_payload(db, current_user, week_start)
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/directory", response_model=APIListResponse[PersonaVisible], summary="Selector de personas (ficha mínima)")
def get_directory(
    search: Optional[str] = Query(None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Personas activas que quien pregunta puede asignar o mencionar.

    Segunda auditoría 2026-11. Para la plantilla interna, su empresa; para un
    subcontratado, la gente de sus proyectos (`politica_de_visibilidad`). Solo
    la ficha mínima: sirve a cualquier rol sin abrir correo, tarifa ni RR. HH.
    """
    enforce_abac(db, current_user, "user", action="read")
    items = list_directory(db, current_user, search)
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/org-chart", response_model=APIResponse[dict], summary="Org chart jerárquico")
def get_org_chart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enforce_abac(db, current_user, "user", action="read")
    return APIResponse.ok(data=get_org_chart_payload(db, current_user))


@router.get("/me/approval-chain", response_model=APIResponse[CadenaDeAprobacionSalida], summary="Mi cadena de aprobación")
def my_approval_chain(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enforce_abac(db, current_user, "user", current_user.id, action="read")
    chain = approval_chain_for_user(current_user, db, current_user)
    return APIResponse.ok(data={
        "user_id": current_user.id,
        "user_name": current_user.full_name,
        "chain": chain,
        "direct_approver": chain[0] if chain else None,
    })


@router.get("/me/preferences", response_model=APIResponse[dict], summary="Obtener preferencias del usuario actual")
def get_my_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=get_preferences_payload(current_user.id, db))


@router.patch("/me/preferences", summary="Actualizar preferencias del usuario actual")
def update_my_preferences(
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=update_preferences_record(current_user.id, payload, db))


@router.get("/me/notification-preferences", response_model=APIResponse[dict], summary="Mis avisos: qué tipos y por qué canal")
def get_my_notification_preferences(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    from app.services import preferencias_de_aviso
    return APIResponse.ok(data=preferencias_de_aviso.leer(db, current_user.id))


@router.put("/me/notification-preferences", summary="Guardar mis preferencias de aviso")
def put_my_notification_preferences(payload: dict = Body(default={}), db: Session = Depends(get_db),
                                    current_user: User = Depends(get_current_user)):
    from app.services import preferencias_de_aviso
    return APIResponse.ok(data=preferencias_de_aviso.guardar(db, current_user.id, payload.get("preferences") or {},
                                                            digest=payload.get("digest")))


@router.patch("/me", response_model=APIResponse[UserPublic], summary="El usuario actualiza su propio perfil")
def update_my_profile(
    payload: UserSelfUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    update_data = payload.model_dump(exclude_unset=True)
    user, pendiente = update_self_profile(current_user, update_data, db)
    datos = UserPublic.model_validate(user)
    datos.correo_pendiente = pendiente
    return APIResponse.ok(data=datos)


class ConfirmarCorreoIn(BaseModel):
    token: str = Field(..., min_length=10, max_length=4096)


@router.post("/me/confirmar-correo", response_model=APIResponse[UserPublic],
             summary="Confirmar el cambio del correo propio con el enlace recibido")
def confirmar_mi_correo(payload: ConfirmarCorreoIn, request: Request, db: Session = Depends(get_db),
                        current_user: User = Depends(get_current_user)):
    """PENDIENTE 55 [A2]: el correo nuevo se aplica solo con el enlace que llegó a ese buzón y la sesión
    de la misma persona; cierra sus demás sesiones."""
    return APIResponse.ok(data=cambio_de_correo.confirmar(db, current_user, payload.token,
                                                          salvo_jti=current_refresh_jti(request)))


@router.get("/{user_id}/approval-chain", response_model=APIResponse[CadenaDeAprobacionSalida], summary="Cadena de aprobación de un usuario")
def user_approval_chain(
    user_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(requiere_capacidad("personas.gestionar")),  # revisión 2026-11: hr y team_lead la ven en el organigrama
):
    user = get_user_by_id(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    enforce_abac(db, _, "user", user_id, action="read")
    _ensure_same_org_user_access(user, _)
    chain = approval_chain_for_user(user, db, _)
    return APIResponse.ok(data={
        "user_id": user.id,
        "user_name": user.full_name,
        "chain": chain,
        "direct_approver": chain[0] if chain else None,
    })


@router.get("/{user_id}", response_model=APIResponse[Union[UserWithRate, PersonaVisible]], summary="Detalle de un recurso")
def get_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enforce_abac(db, current_user, "user", user_id, action="read")

    user = get_user_by_id(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    _ensure_same_org_user_access(user, current_user)

    # Segunda auditoría 2026-11: quién ve qué ficha lo decide la política.
    if not politica_de_visibilidad.ve_ficha_completa_de(db, current_user, user):
        return APIResponse.ok(data=PersonaVisible(**politica_de_visibilidad.ficha_minima(user)))
    ficha = UserWithRate.model_validate(user)
    if not politica_de_visibilidad.ve_tarifas(current_user):
        # Sobre la copia: antes se ponía a None en el objeto ORM de la sesión.
        ficha = ficha.model_copy(update={"hourly_rate": None})
    return APIResponse.ok(data=ficha)


@router.post("", response_model=APIResponse[UserPublic], summary="Crear nuevo recurso")
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("personas.administrar")),
):
    enforce_abac(db, current_user, "user", action="create")
    return APIResponse.ok(data=create_user_record(payload, current_user, db))


@router.patch("/{user_id}", response_model=APIResponse[UserPublic], summary="Actualizar recurso")
def update_user(
    user_id: str,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enforce_abac(db, current_user, "user", user_id, action="update")
    return APIResponse.ok(data=update_user_record(user_id, payload, current_user, db))


@router.delete("/{user_id}", summary="Desactivar recurso (soft delete)")
def deactivate_user(
    user_id: str,
    confirmar_equipos: bool = Query(False, description="Desactivar aunque tenga equipo sin devolver "
                                                       "(política «confirmar» de licencias y hardware)"),
    db: Session = Depends(get_db),
    _: User = Depends(requiere_capacidad("personas.administrar")),
):
    user = get_user_by_id(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    _ensure_same_org_user_access(user, _)
    enforce_abac(db, _, "user", user_id, action="delete")
    baja = deactivate_user_record(user, db, _, confirmar_equipos=confirmar_equipos)
    return APIResponse.ok(data={"message": texto("usuario.desactivado", nombre=user.username), "alm_baja": baja})


@router.post("/{user_id}/reactivate", summary="Reactivar un usuario desactivado")
def reactivate_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("org.administrar")),
):
    """Auditoría 22-11-2026 (A1 del 04b): la vía para volver a activar a alguien.
    Misma guarda que administrar la empresa; ABAC y empresa como al desactivar."""
    user = get_user_by_id(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    _ensure_same_org_user_access(user, current_user)
    enforce_abac(db, current_user, "user", user_id, action="update")
    reactivate_user_record(user, db, current_user)
    return APIResponse.ok(data={"message": texto("usuario.reactivado", nombre=user.username)})


@router.delete("/{user_id}/permanent", summary="Eliminar usuario permanentemente")
def delete_user_permanent(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("personas.administrar")),
):
    if current_user.id == user_id:
        raise error_http(400, "no_puedes_contigo", detail="No puedes eliminarte a ti mismo")
    user = get_user_by_id(db, user_id)
    if not user:
        raise error_http(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    _ensure_same_org_user_access(user, current_user)
    enforce_abac(db, current_user, "user", user_id, action="delete")
    nombre = user.username
    # Migración 196 (GRC): con historial protegido se anonimiza en vez de borrar.
    resultado = delete_user_record(user, db, current_user)
    if resultado["modo"] == "anonimizado":
        return APIResponse.ok(data={"message": texto("usuario.anonimizado", nombre=nombre),
                                    **resultado})
    return APIResponse.ok(data={"message": texto("usuario.eliminado", nombre=nombre), **resultado})


@router.get("/{user_id}/productivity", response_model=APIResponse[dict], summary="Estadísticas de productividad de un recurso")
def get_user_productivity(
    user_id: str,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enforce_abac(db, current_user, "user", user_id, action="read")
    return APIResponse.ok(data=get_user_productivity_payload(user_id, date_from, date_to, current_user, db))


@router.patch("/{user_id}/manager", summary="Cambiar manager de un usuario")
def set_user_manager(
    user_id: str,
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("personas.administrar")),
):
    enforce_abac(db, current_user, "user", user_id, action="update")
    return APIResponse.ok(data=set_manager_record(user_id, payload.get("manager_id"), current_user, db,
                                                  extra={k: payload[k] for k in ("job_title", "department") if k in payload}))
