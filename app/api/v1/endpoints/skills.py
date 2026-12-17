from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User, UserRole
from app.services import skill_service
from app.schemas.skills import SkillIn, UserSkillIn
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto

router = APIRouter()

# 01-12-2026 (cierre del 12d): eran dos diccionarios en castellano fijo; el rótulo sale del catálogo
# (`etiqueta.habilidad_*`) en el idioma de la petición al leerlo.
from app.services.rotulos import Rotulos  # noqa: E402

LEVEL_LABELS = Rotulos("etiqueta.habilidad_nivel", ("basic", "intermediate", "advanced", "expert"))
CAT_LABELS = Rotulos("etiqueta.habilidad_categoria",
                     ("technical", "language", "methodology", "tool", "soft", "certification"))


# ── Skill catalog ─────────────────────────────────────────────────────────────

@router.get("/catalog", response_model=APIListResponse[dict], summary="Catálogo de skills")
def get_catalog(
    category: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skills = skill_service.get_catalog(db, category)
    personas = skill_service.personas_por_skill(db)
    items = [{
        "id": s.id, "name": s.name, "category": s.category,
        "category_label": CAT_LABELS.get(s.category, s.category),
        "description": s.description,
        "user_count": personas.get(s.id, 0),
    } for s in skills]
    return APIListResponse.ok(items=items, page=page, page_size=page_size)


@router.post("/catalog", summary="Crear skill")
def create_skill(
    payload: SkillIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("competencias.gestionar")),
):
    if skill_service.get_skill_by_name(db, payload.name):
        raise error_http(400, "skill_nombre_duplicado", detail="Ya existe un skill con ese nombre")
    s = skill_service.create_skill(db, payload.model_dump())
    return APIResponse.ok(data={"id": s.id, "name": s.name, "category": s.category})


@router.patch("/catalog/{skill_id}", summary="Actualizar skill")
def update_skill(
    skill_id: str,
    payload: SkillIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("competencias.gestionar")),
):
    s = skill_service.get_skill_by_id(db, skill_id)
    if not s:
        raise error_http(404, "no_encontrado", detail="Skill no encontrado", que="habilidad")
    s = skill_service.update_skill(db, s, payload.model_dump())
    return APIResponse.ok(data={"id": s.id, "name": s.name})


@router.delete("/catalog/{skill_id}", summary="Eliminar skill")
def delete_skill(
    skill_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("competencias.gestionar")),
):
    enforce_abac(db, current_user, "skill", skill_id, action="delete")
    s = skill_service.get_skill_by_id(db, skill_id)
    if not s:
        raise error_http(404, "no_encontrado", detail="Skill no encontrado", que="habilidad")
    skill_service.deactivate_skill(db, s)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.habilidad_eliminada")})


# ── User skills ───────────────────────────────────────────────────────────────

@router.get("/users", summary="Skills de todas las personas, para sus tarjetas")
def get_skills_by_user(
    db: Session = Depends(get_db),
    _rol: User = Depends(requiere_capacidad("competencias.usar")),
):
    return APIResponse.ok(data=skill_service.habilidades_por_persona(db))


@router.get("/users/{user_id}", response_model=APIListResponse[dict], summary="Skills de un usuario")
def get_user_skills(
    user_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skills = skill_service.get_user_skills(db, user_id)
    items = [{
        "id": us.id,
        "skill_id": us.skill_id,
        "skill_name": us.skill.name if us.skill else "—",
        "category": us.skill.category if us.skill else "—",
        "category_label": CAT_LABELS.get(us.skill.category, us.skill.category) if us.skill else "—",
        "level": us.level,
        "level_label": LEVEL_LABELS.get(us.level, us.level),
        "years_experience": us.years_experience,
        "certified": us.certified,
        "cert_name": us.cert_name,
        "cert_expiry": str(us.cert_expiry) if us.cert_expiry else None,
        "notes": us.notes,
    } for us in skills]
    return APIListResponse.ok(items=items, page=page, page_size=page_size)


@router.post("/users/{user_id}", summary="Añadir skill a usuario")
def add_user_skill(
    user_id: str,
    payload: UserSkillIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in [UserRole.admin, UserRole.hr] and current_user.id != user_id:
        raise error_http(403, "sin_permiso", detail="Solo puedes editar tus propios skills")
    us, updated = skill_service.upsert_user_skill(db, user_id, payload.model_dump(), current_user.id)
    return APIResponse.ok(data={"id": us.id, "message": texto("skill.actualizada") if updated else texto("skill.anadida")})


@router.delete("/users/{user_id}/{skill_id}", summary="Eliminar skill de usuario")
def remove_user_skill(
    user_id: str,
    skill_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    # Segunda auditoria 2026-11: la guarda era `require_admin_or_hr`, asi que
    # el empleado podia anadir sus skills (POST de arriba) pero no quitarlas.
    # Minimo privilegio coherente: cualquier usuario interno gestiona las
    # SUYAS; las de otro, solo admin o RR. HH.
    _rol: User = Depends(requiere_capacidad("competencias.usar")),
):
    if current_user.role not in [UserRole.admin, UserRole.hr] and current_user.id != user_id:
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    enforce_abac(db, current_user, "user_skill", skill_id, action="delete")
    us = skill_service.get_user_skill_by_id(db, skill_id)
    # La skill tiene que ser de ese usuario: si no, bastaba poner el propio
    # `user_id` en la ruta para borrar la skill de otro por su id.
    if not us or us.user_id != user_id:
        raise error_http(404, "no_encontrado_generico")
    skill_service.remove_user_skill(db, us)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.habilidad_usuario_eliminada")})


# ── Staffing search ───────────────────────────────────────────────────────────

@router.get("/search", summary="Buscar recursos por skills")
def search_by_skills(
    skill_ids: str = Query(..., description="Comma-separated skill IDs"),
    min_level: str = Query("basic"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("competencias.gestionar")),
):
    """Find users who have all the required skills at minimum level."""
    ids = [s.strip() for s in skill_ids.split(",") if s.strip()]
    result = skill_service.search_by_skills(db, ids, min_level)
    for user in result:
        for sk in user["matching_skills"]:
            sk["level_label"] = LEVEL_LABELS.get(sk["level"], sk["level"])
    return APIListResponse.ok(items=result)


@router.get("/matrix", summary="Matriz de skills del equipo")
def get_skills_matrix(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("competencias.gestionar")),
):
    """Personas × skills; de cada persona, solo las que tiene (PENDIENTE 86: las casillas vacías eran casi todo el peso)."""
    data = skill_service.get_skills_matrix(db)
    users = data["users"]
    skills = data["skills"]
    user_skills = data["user_skills"]

    en_catalogo = {s.id for s in skills}
    por_persona: dict = {}
    for us in user_skills:
        if us.skill_id in en_catalogo:
            por_persona.setdefault(us.user_id, {})[us.skill_id] = {
                "level": us.level, "level_label": LEVEL_LABELS.get(us.level, ""), "certified": us.certified}

    return APIResponse.ok(data={
        "skills": [{"id": s.id, "name": s.name, "category": s.category, "category_label": CAT_LABELS.get(s.category, s.category)} for s in skills],
        "users": [{
            "user_id": u.id,
            "user_name": u.full_name,
            "department": u.department,
            "skills": por_persona.get(u.id, {}),
        } for u in users]
    })


# ── Historial de niveles por usuario/skill ────────────────────────────────────

@router.get("/users/{user_id}/history", response_model=APIListResponse[dict], summary="Historial de cambios de nivel")
def get_skill_history(
    user_id: str,
    skill_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    cu: User = Depends(get_current_user),
):
    # Migracion 256: el historial de niveles vive en la auditoria comun encadenada (misma forma).
    from app.services import historiales as H
    from app.services.textos_guardados import pintar
    entries = skill_service.get_skill_history(db, user_id, skill_id)
    competencias = skill_service.competencias_por_id(db, (e.skill_id for e in entries))
    personas = H.usuarios(db, (e.recorded_by for e in entries))
    sistema = H.nombre_de_sistema()
    items = [
        {
            "id":          e.id,
            "skill_id":    e.skill_id,
            "skill_name":  competencias[e.skill_id].name if e.skill_id in competencias else "—",
            "old_level":   e.old_level,
            "new_level":   e.new_level,
            "notes":       pintar(e.notes_key, None, e.notes, None) if e.notes_key else e.notes,
            "recorded_by": personas[e.recorded_by].full_name if e.recorded_by in personas else sistema,
            "recorded_at": str(e.recorded_at)[:19] if e.recorded_at else None,
        }
        for e in entries
    ]
    return APIListResponse.ok(items=items, page=page, page_size=page_size)


@router.post("/users/{user_id}/history", summary="Registrar evaluación manual de skill",
             status_code=201)
def record_skill_assessment(
    user_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("competencias.gestionar")),
):
    """Registra explícitamente un cambio de nivel evaluado por un manager/RRHH."""
    skill_id  = payload.get("skill_id")
    new_level = payload.get("new_level")
    notes     = payload.get("notes")
    if not skill_id or not new_level:
        raise error_http(400, "campos_obligatorios", detail="skill_id y new_level son obligatorios", campos="skill_id, new_level")
    entry = skill_service.record_skill_assessment(db, user_id, skill_id, new_level, notes, cu.id)
    return APIResponse.ok(data={
        "id": entry.id,
        "old_level": str(entry.old_level) if entry.old_level else None,
        "new_level": entry.new_level,
    })
