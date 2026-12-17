from typing import Optional, List

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.resources import Skill, UserSkill
from app.models.user import User
from app.core.codigos_de_error import error
import logging

logger = logging.getLogger(__name__)


# ── Skill catalog ──────────────────────────────────────────────────────────────

def get_catalog(db: Session, category: Optional[str] = None) -> List[Skill]:
    q = db.query(Skill).filter(Skill.is_active == True)
    if category:
        q = q.filter(Skill.category == category)
    return q.order_by(Skill.category, Skill.name).all()


def personas_por_skill(db: Session) -> dict[str, int]:
    """{skill_id: cuántas personas la tienen}, en una consulta (PENDIENTE 88: antes, una por competencia)."""
    return dict(db.query(UserSkill.skill_id, func.count(UserSkill.id)).group_by(UserSkill.skill_id).all())


def get_skill_by_id(db: Session, skill_id: str) -> Optional[Skill]:
    return db.query(Skill).filter(Skill.id == skill_id).first()


def get_skill_by_name(db: Session, name: str) -> Optional[Skill]:
    return db.query(Skill).filter(Skill.name == name).first()


def create_skill(db: Session, data: dict) -> Skill:
    s = Skill(**data)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def update_skill(db: Session, skill: Skill, data: dict) -> Skill:
    otra = get_skill_by_name(db, data["name"]) if data.get("name") else None
    if otra and otra.id != skill.id:
        raise error(400, "skill_nombre_duplicado", detail="Ya existe un skill con ese nombre")
    for k, v in data.items():
        setattr(skill, k, v)
    db.commit()
    db.refresh(skill)
    return skill


def deactivate_skill(db: Session, skill: Skill) -> None:
    skill.is_active = False
    db.commit()


# ── User skills ────────────────────────────────────────────────────────────────

def get_user_skills(db: Session, user_id: str) -> List[UserSkill]:
    return (
        db.query(UserSkill)
        .options(joinedload(UserSkill.skill))
        .filter(UserSkill.user_id == user_id)
        .all()
    )


def habilidades_por_persona(db: Session) -> dict[str, list[dict]]:
    """{persona: [{skill_id, skill_name, level}]} de toda la empresa, por nombre y en una consulta.

    PENDIENTE 86 (16-12-2026): los perfiles pedían las de cada persona por separado (una petición por tarjeta)."""
    salida: dict[str, list[dict]] = {}
    for persona, skill_id, nombre, nivel in db.query(
            UserSkill.user_id, UserSkill.skill_id, Skill.name, UserSkill.level).join(
            Skill, Skill.id == UserSkill.skill_id).order_by(Skill.name):
        salida.setdefault(persona, []).append({"skill_id": skill_id, "skill_name": nombre, "level": nivel})
    return salida


def get_user_skill_by_skill_id(db: Session, user_id: str, skill_id: str) -> Optional[UserSkill]:
    return db.query(UserSkill).filter(
        UserSkill.user_id == user_id, UserSkill.skill_id == skill_id
    ).first()


def get_user_skill_by_id(db: Session, user_skill_id: str) -> Optional[UserSkill]:
    return db.query(UserSkill).filter(UserSkill.id == user_skill_id).first()


def upsert_user_skill(
    db: Session, user_id: str, payload: dict, recorded_by: str
) -> tuple:
    """
    Returns (user_skill, was_updated: bool).
    If the user already has the skill, updates it and records a history entry if level changed.
    Otherwise creates a new UserSkill and a history entry.
    """
    skill_id = payload["skill_id"]
    existing = get_user_skill_by_skill_id(db, user_id, skill_id)
    if existing:
        old_level = existing.level
        for k, v in payload.items():
            setattr(existing, k, v)
        if str(old_level) != str(payload["level"]):
            anotar_nivel(db, user_id, skill_id, old_level, payload["level"], recorded_by,
                         clave="historial.competencia_editada")
        db.commit()
        db.refresh(existing)
        return existing, True
    us = UserSkill(user_id=user_id, **payload)
    db.add(us)
    anotar_nivel(db, user_id, skill_id, None, payload["level"], recorded_by, clave="historial.competencia_inicial")
    db.commit()
    db.refresh(us)
    return us, False


def remove_user_skill(db: Session, us: UserSkill) -> None:
    db.delete(us)
    db.commit()


# ── Staffing search ────────────────────────────────────────────────────────────

def search_by_skills(db: Session, ids: List[str], min_level: str) -> List[dict]:
    level_order = {"basic": 1, "intermediate": 2, "advanced": 3, "expert": 4}
    min_score = level_order.get(min_level, 1)

    user_skill_data = (
        db.query(
            UserSkill.user_id,
            UserSkill.skill_id,
            UserSkill.level,
            UserSkill.years_experience,
            UserSkill.certified,
            User.full_name,
            User.department,
            User.role,
            User.is_active,
            Skill.name.label("skill_name"),
        )
        .join(User, User.id == UserSkill.user_id)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .filter(UserSkill.skill_id.in_(ids), User.is_active == True)
        .all()
    )

    users_data: dict = {}
    for row in user_skill_data:
        if row.user_id not in users_data:
            users_data[row.user_id] = {
                "user_id": row.user_id,
                "user_name": row.full_name,
                "department": row.department,
                "role": row.role,
                "matching_skills": [],
                "skill_count": 0,
            }
        score = level_order.get(row.level, 1)
        if score >= min_score:
            users_data[row.user_id]["matching_skills"].append({
                "skill_id": row.skill_id,
                "skill_name": row.skill_name,
                "level": row.level,
                "years_experience": row.years_experience,
                "certified": row.certified,
            })
            users_data[row.user_id]["skill_count"] += 1

    result = [
        u for u in users_data.values()
        if len({s["skill_id"] for s in u["matching_skills"]}) == len(ids)
    ]
    result.sort(key=lambda x: x["skill_count"], reverse=True)
    return result


# ── Skills matrix ──────────────────────────────────────────────────────────────

def get_skills_matrix(db: Session) -> dict:
    users = db.query(User).filter(User.is_active == True).order_by(User.full_name).all()
    skills = (
        db.query(Skill)
        .filter(Skill.is_active == True)
        .order_by(Skill.category, Skill.name)
        .all()
    )
    user_skills = db.query(UserSkill).all()
    return {"users": users, "skills": skills, "user_skills": user_skills}


# ── Skill history ──────────────────────────────────────────────────────────────

#: Migracion 256 (01-12-2026): el historial de niveles (antes `skill_history`) es una entrada
#: `skill.level` de la auditoria comun encadenada: `resource_id` = la persona evaluada,
#: `resource_name` = la competencia, `old_values`/`new_values` = `{"level": ...}`, nota en `metadata`.
RECURSO_NIVEL = "skill.level"
ACCION_NIVEL = "level_changed"


def _nivel(valor) -> Optional[str]:
    return None if valor is None else str(getattr(valor, "value", valor))


def anotar_nivel(db: Session, user_id: str, skill_id: str, antes, despues, recorded_by: Optional[str], *,
                 notas: Optional[str] = None, clave: Optional[str] = None):
    """Un cambio de nivel en el historial (no confirma)."""
    from app.services import historiales as H
    persona = db.get(User, user_id)
    meta = {"user_id": user_id, "skill_id": skill_id, "notes": notas}
    if clave:
        meta["notes_key"] = clave
        if notas is None:
            from app.services.textos_de_salida import texto
            meta["notes"] = texto(clave)
    return H.anotar(db, recurso=RECURSO_NIVEL, ficha_id=user_id, accion=ACCION_NIVEL,
                    organization_id=getattr(persona, "organization_id", None)
                    or (getattr(db, "info", None) or {}).get("organization_id"),
                    actor_id=recorded_by, campo="level", antes=_nivel(antes), despues=_nivel(despues),
                    nombre=skill_id, metadata=meta)


class CambioDeNivel:
    """Un cambio de nivel con los atributos de la fila antigua de `skill_history`."""

    __slots__ = ("id", "user_id", "skill_id", "old_level", "new_level", "notes", "notes_key", "recorded_by",
                 "recorded_at")

    def __init__(self, entrada):
        from app.services import historiales as H
        meta = H.metadatos(entrada)
        self.id = H.id_visible(entrada, meta)
        self.user_id = meta.get("user_id") or entrada.resource_id
        self.skill_id = meta.get("skill_id") or entrada.resource_name
        self.old_level = H.valor(entrada, "old", "level")
        self.new_level = H.valor(entrada, "new", "level")
        self.notes = meta.get("notes")
        self.notes_key = meta.get("notes_key")
        self.recorded_by = H.actor_id(entrada, meta)
        self.recorded_at = entrada.created_at


def get_skill_history(
    db: Session, user_id: str, skill_id: Optional[str] = None
) -> List[CambioDeNivel]:
    from app.models.enterprise import AuditLog
    from app.services import historiales as H
    q = H.consulta(db, RECURSO_NIVEL, user_id, organization_id=(getattr(db, "info", None) or {}).get("organization_id"))
    if skill_id:
        q = q.filter(AuditLog.resource_name == skill_id)
    return [CambioDeNivel(e) for e in H.recientes_primero(q).limit(100).all()]


def competencias_por_id(db: Session, ids) -> dict:
    """{id: Skill} de las competencias pedidas (para pintar el historial). 02-12-2026: antes en la API."""
    ids = list({i for i in ids if i})
    return {s.id: s for s in db.query(Skill).filter(Skill.id.in_(ids))} if ids else {}


def record_skill_assessment(
    db: Session,
    user_id: str,
    skill_id: str,
    new_level: str,
    notes: Optional[str],
    recorded_by: str,
) -> CambioDeNivel:
    us = get_user_skill_by_skill_id(db, user_id, skill_id)
    old_level = us.level if us else None
    entrada = anotar_nivel(db, user_id, skill_id, old_level, new_level, recorded_by, notas=notes)
    if us:
        us.level = new_level
    db.commit()
    return CambioDeNivel(entrada)
