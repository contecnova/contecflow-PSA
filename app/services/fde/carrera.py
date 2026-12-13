"""Perfil y carrera FDE: datos de configuración, sin tablas nuevas (PENDIENTE 75, docs/FDE.md §1.9 y §2).

`preparar` deja en la empresa, de forma idempotente, lo que dice `app/core/fde_catalogo.json`:

- **Competencias FDE** en `skills` (producto, datos, integraciones, despliegue, trato con cliente y descubrimiento
  de negocio), con el nombre en el idioma de la empresa.
- **Ruta formativa** en Training: cursos de categoría `fde`.
- **Plantilla de evaluación FDE**: un ciclo de evaluación en borrador con su cuestionario en el motor de formularios
  común (`performance_service.motor`), textos en es/en/zh; se activa y se usa desde Evaluaciones.
- **Rol de ejemplo «FDE»**: un rol personalizado (`custom_roles`, sin cerrar módulos: solo restringe si se le
  cierran) y su **menú por defecto reducido** (`menu.por_defecto`, clave `personalizado:FDE`): se esconden
  contabilidad, presupuestos, intercompañía, GRC de fondo, ALM, proveedores, CMDB de detalle y administración de BI.
  No se borra nada y sigue accesible por permiso.

`carrera` es la vista de una persona: sus niveles en esas competencias, sus cursos de la ruta y el ciclo de
evaluación FDE.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.services.audit import audit_log

_CATALOGO = Path(__file__).resolve().parents[2] / "core" / "fde_catalogo.json"


@lru_cache(maxsize=1)
def catalogo() -> dict:
    return json.loads(_CATALOGO.read_text(encoding="utf-8"))


def _idioma(db, org: str) -> str:
    from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma
    lengua = idioma(db, org_id=org) or IDIOMA_DE_RESPALDO
    return lengua if lengua in ("es", "en", "zh") else "en"


def _en(textos: dict, lengua: str) -> str:
    return textos.get(lengua) or textos.get("en") or next(iter(textos.values()))


def _todas(textos: dict) -> set[str]:
    return set(textos.values())


def _competencias(db, org: str, lengua: str) -> int:
    from app.models.resources import Skill, SkillCategory
    nuevas = 0
    for c in catalogo()["competencias"]:
        if db.query(Skill.id).filter(Skill.organization_id == org, Skill.name.in_(_todas(c["nombre"]))).first():
            continue
        db.add(Skill(organization_id=org, name=_en(c["nombre"], lengua)[:100], category=SkillCategory(c["categoria"]),
                     description=_en(c["descripcion"], lengua)[:255], is_active=True))
        nuevas += 1
    return nuevas


def _cursos(db, org: str, lengua: str) -> int:
    from app.models.training import Course
    cat = catalogo()["categoria_de_curso"]
    nuevos = 0
    for c in catalogo()["cursos"]:
        if db.query(Course.id).filter(Course.organization_id == org, Course.category == cat,
                                      Course.title.in_(_todas(c["titulo"]))).first():
            continue
        db.add(Course(organization_id=org, title=_en(c["titulo"], lengua), category=cat, duration_h=c["horas"],
                      is_active=True))
        nuevos += 1
    return nuevos


def _evaluacion(db, user, org: str, lengua: str) -> int:
    from app.models.performance import ReviewCycle, ReviewCycleStatus
    from app.services.performance_service import motor
    ev = catalogo()["evaluacion"]
    if db.query(ReviewCycle.id).filter(ReviewCycle.organization_id == org,
                                       ReviewCycle.name.in_(_todas(ev["nombre"]))).first():
        return 0
    ciclo = ReviewCycle(organization_id=org, name=_en(ev["nombre"], lengua), status=ReviewCycleStatus.draft,
                        created_by=getattr(user, "id", None))
    db.add(ciclo)
    db.flush()
    for i, p in enumerate(ev["preguntas"]):
        motor.escribir_pregunta(db, ciclo, {"key": p["clave"], "label": _en(p["texto"], lengua), "kind": p["tipo"],
                                            "order": i, "required": p["tipo"] != "text_long",
                                            "textos": dict(p["texto"])})
    return 1


def _rol_y_menu(db, user, org: str, lengua: str) -> int:
    from app.models.advanced_config import CustomRole
    from app.services.advanced_config_service import DEFAULT_MODULES
    from app.services.settings_service import menu_por_defecto as menu
    rol = catalogo()["rol"]
    hechos = 0
    if not db.query(CustomRole.id).filter(CustomRole.organization_id == org, CustomRole.name == rol["nombre"]).first():
        db.add(CustomRole(organization_id=org, name=rol["nombre"], description=_en(rol["descripcion"], lengua)[:255],
                          color=rol["color"], is_system=False, is_active=True,
                          module_access=json.dumps({m: True for m in DEFAULT_MODULES})))
        hechos += 1
    actual = menu.leer(db, org)
    clave = menu.clave_personalizada(rol["nombre"])
    if clave not in actual["roles"]:
        roles = {**actual["roles"], clave: {"version": menu.VERSION, "orden": ["trabajo"],
                                            "ocultas": rol["menu_oculto"], "orden_pestanas": {}}}
        db.flush()
        menu.guardar(db, org, {"version": menu.VERSION, "roles": roles}, usuario=user)   # hace commit y audita
        hechos += 1
    return hechos


def preparar(db, user) -> dict:
    """Competencias, ruta formativa, plantilla de evaluación y rol de ejemplo con su menú (idempotente)."""
    org = user.organization_id
    lengua = _idioma(db, org)
    hecho = {"competencias": _competencias(db, org, lengua), "cursos": _cursos(db, org, lengua),
             "evaluacion": _evaluacion(db, user, org, lengua)}
    db.flush()
    if any(hecho.values()):
        audit_log(db, user, "CREATE", "fde_perfil", None, "FDE", new_values=hecho, organization_id=org)
    db.commit()
    # El rol y el menú por defecto son ajustes de la empresa: solo con `org.administrar` (si no, `None`: lo hace
    # dirección después con el mismo botón).
    from app.core.capacidades import tiene
    hecho["rol_y_menu"] = _rol_y_menu(db, user, org, lengua) if tiene(db, user, "org.administrar") else None
    db.commit()
    return hecho


def carrera(db, user) -> dict:
    """Mis competencias FDE, mi ruta formativa y el ciclo de evaluación FDE."""
    from app.models.performance import PerformanceReview, ReviewCycle
    from app.models.resources import Skill, UserSkill
    from app.models.training import Course, CourseEnrollment
    org = user.organization_id
    cat = catalogo()
    nombres = set().union(*(_todas(c["nombre"]) for c in cat["competencias"]))
    skills = db.query(Skill).filter(Skill.organization_id == org, Skill.name.in_(nombres)).order_by(Skill.name).all()
    niveles = {s.skill_id: s for s in db.query(UserSkill).filter(UserSkill.organization_id == org,
                                                                UserSkill.user_id == user.id)}
    cursos = db.query(Course).filter(Course.organization_id == org, Course.category == cat["categoria_de_curso"],
                                     Course.is_active.is_(True)).order_by(Course.title).all()
    inscripciones = {i.course_id: i for i in db.query(CourseEnrollment).filter(
        CourseEnrollment.organization_id == org, CourseEnrollment.user_id == user.id)}
    ciclos = db.query(ReviewCycle).filter(ReviewCycle.organization_id == org,
                                          ReviewCycle.name.in_(_todas(cat["evaluacion"]["nombre"]))).all()
    mias = 0
    if ciclos:
        mias = db.query(PerformanceReview.id).filter(PerformanceReview.organization_id == org,
                                                     PerformanceReview.cycle_id.in_([c.id for c in ciclos]),
                                                     PerformanceReview.reviewee_id == user.id).count()
    return {
        "competencias": [{"nombre": s.name, "descripcion": s.description,
                          "nivel": getattr(getattr(niveles.get(s.id), "level", None), "value", None)} for s in skills],
        "cursos": [{"titulo": c.title, "horas": c.duration_h,
                    "estado": getattr(getattr(inscripciones.get(c.id), "status", None), "value", None)} for c in cursos],
        "evaluacion": [{"nombre": c.name, "estado": getattr(c.status, "value", c.status)} for c in ciclos],
        "mis_evaluaciones": mias,
        "preparado": bool(skills and cursos and ciclos),
        "rutas": {"competencias": "/skills", "formacion": "/training", "evaluaciones": "/performance-reviews"},
    }
