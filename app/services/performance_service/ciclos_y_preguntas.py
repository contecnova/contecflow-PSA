"""Ciclos de evaluacion y sus preguntas: alta, siembra, clonado, edicion y estado del ciclo.

Parte de `app.services.performance_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.

Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): las preguntas viven en el motor de formularios
común (`performance_service/motor.py`): el borrador de la plantilla del ciclo mientras el ciclo está
en borrador, publicado y congelado al activarlo. Mismos ids y misma forma por las rutas.

Cierre de F7 (01-12-2026, docs/AUDITORIAS.md §16.8): el cuestionario entero se lee y se guarda con el
constructor común (`formulario_del_ciclo`, `guardar_cuestionario`), con los textos por idioma; la
siembra por defecto escribe ya los tres idiomas (`evaluacion.pregunta.*` de textos_de_salida) y el
clonado copia las traducciones.
"""
from typing import Optional
from sqlalchemy.orm import Session
import uuid as _uuid
from app.models.performance import ReviewCycle, ReviewCycleStatus, QuestionKind
from app.services.performance_service import motor
from app.services.performance_service.motor import PreguntaDeCiclo

from app.services.performance_service.guardas import pregunta_propia
from app.core.codigos_de_error import error
from app.core.codigos_de_error import ErrorConCodigo
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.services.formularios.traduccion import traducir_definicion
from app.services.textos_de_salida import TEXTOS


# Plantilla por defecto que se siembra al crear un ciclo (clonable después).
# 30-11-2026: textos de respaldo leídos del catálogo (`evaluacion.pregunta.*`/`evaluacion.ayuda.*`),
# no escritos aquí: la siembra escribe cada idioma con `_todos`.
def _respaldo(clave: str) -> str:
    from app.services.textos_de_salida import IDIOMA_DE_RESPALDO, TEXTOS
    return TEXTOS[clave][IDIOMA_DE_RESPALDO]


DEFAULT_QUESTIONS = [
    {"key": "score_quality",    "label": _respaldo("evaluacion.pregunta.score_quality"),
     "hint": _respaldo("evaluacion.ayuda.score_quality"),
     "kind": QuestionKind.rating_5, "order": 0, "required": True,
     "scale_min": 1, "scale_max": 5},
    {"key": "score_delivery",   "label": _respaldo("evaluacion.pregunta.score_delivery"),
     "hint": _respaldo("evaluacion.ayuda.score_delivery"),
     "kind": QuestionKind.rating_5, "order": 1, "required": True,
     "scale_min": 1, "scale_max": 5},
    {"key": "score_teamwork",   "label": _respaldo("evaluacion.pregunta.score_teamwork"),
     "hint": _respaldo("evaluacion.ayuda.score_teamwork"),
     "kind": QuestionKind.rating_5, "order": 2, "required": True,
     "scale_min": 1, "scale_max": 5},
    {"key": "score_leadership", "label": _respaldo("evaluacion.pregunta.score_leadership"),
     "hint": _respaldo("evaluacion.ayuda.score_leadership"),
     "kind": QuestionKind.rating_5, "order": 3, "required": False,
     "scale_min": 1, "scale_max": 5},
    {"key": "score_innovation", "label": _respaldo("evaluacion.pregunta.score_innovation"),
     "hint": _respaldo("evaluacion.ayuda.score_innovation"),
     "kind": QuestionKind.rating_5, "order": 4, "required": False,
     "scale_min": 1, "scale_max": 5},
    {"key": "strengths",        "label": _respaldo("evaluacion.pregunta.strengths"),
     "hint": _respaldo("evaluacion.ayuda.strengths"),
     "kind": QuestionKind.text_long, "order": 5, "required": False,
     "scale_min": None, "scale_max": None},
    {"key": "improvements",     "label": _respaldo("evaluacion.pregunta.improvements"),
     "hint": _respaldo("evaluacion.ayuda.improvements"),
     "kind": QuestionKind.text_long, "order": 6, "required": False,
     "scale_min": None, "scale_max": None},
    {"key": "goals_next",       "label": _respaldo("evaluacion.pregunta.goals_next"),
     "hint": _respaldo("evaluacion.ayuda.goals_next"),
     "kind": QuestionKind.text_long, "order": 7, "required": False,
     "scale_min": None, "scale_max": None},
]


def list_cycles(db: Session, *, limit: int = 50, offset: int = 0):
    q = db.query(ReviewCycle).order_by(ReviewCycle.created_at.desc())
    total = q.count()
    items = q.limit(limit).offset(offset).all()
    return items, total


def create_cycle(db: Session, created_by: str, *, seed_default_questions: bool = True,
                 clone_questions_from_cycle_id: str | None = None,
                 organization_id: str | None = None,
                 **kwargs) -> ReviewCycle:
    """Crea un ciclo de evaluacion.

    Auditoria 2026-08: `organization_id` no se ponia **en ninguna** de las nueve
    creaciones de este modulo, y la columna existe y es la que usa la guarda de
    tenant. Efecto medido: un ciclo creado por el endpoint quedaba con
    `organization_id = NULL`, y como el filtro de `TenantSession` es
    `organization_id == org`, una fila NULL no la ve nadie salvo un superadmin.
    Es decir, **se creaba el ciclo y desaparecia**: `GET /performance/cycles`
    devolvia cero a su propio creador. El modulo entero de evaluaciones estaba
    muerto en un despliegue con tenant, y no habia error en ningun log.

    Un ciclo no tiene fila padre de la que heredarla, asi que la trae quien
    llama. Las preguntas, evaluaciones y campañas la heredan de su ciclo.
    """
    c = ReviewCycle(id=str(_uuid.uuid4()), created_by=created_by,
                    organization_id=organization_id, **kwargs)
    db.add(c)
    db.flush()
    # Si se pide clonar de un ciclo previo, copiamos preguntas (ignorando defaults).
    if clone_questions_from_cycle_id:
        clone_questions(db, source_cycle_id=clone_questions_from_cycle_id, dest_cycle=c)
    elif seed_default_questions:
        seed_default_questions_for_cycle(db, c)
    db.commit()
    db.refresh(c)
    return c


# ── Questions CRUD ────────────────────────────────────────────────────────────

def list_questions(db: Session, cycle_id: str) -> list[PreguntaDeCiclo]:
    c = db.get(ReviewCycle, cycle_id)
    return motor.preguntas(db, c) if c is not None else []


def seed_default_questions_for_cycle(db: Session, cycle: ReviewCycle) -> None:
    # 24-11-2026 (barrido de traducciones): las preguntas se escriben en el idioma de la
    # empresa (`evaluacion.pregunta.<clave>` en textos_de_salida); castellano si falta.
    # import tardío: los tests sustituyen `idioma`
    from app.services.formato_regional import idioma
    lengua = idioma(db, org_id=cycle.organization_id)

    def _texto(clave: str, respaldo: str) -> str:
        return (TEXTOS.get(clave) or {}).get(lengua) or respaldo

    def _todos(clave: str, respaldo: str) -> dict:
        # Cierre de F7: el texto en cada idioma que tenga el catálogo (y el de la empresa siempre).
        textos = {k: v for k, v in (TEXTOS.get(clave) or {}).items() if isinstance(v, str) and v.strip()}
        textos.setdefault(lengua or IDIOMA_DE_RESPALDO, respaldo)
        return textos

    for q in DEFAULT_QUESTIONS:
        motor.escribir_pregunta(db, cycle, {
            "key": q["key"], "label": _texto(f"evaluacion.pregunta.{q['key']}", q["label"]),
            "hint": _texto(f"evaluacion.ayuda.{q['key']}", q["hint"]),
            "textos": _todos(f"evaluacion.pregunta.{q['key']}", q["label"]),
            "ayudas": _todos(f"evaluacion.ayuda.{q['key']}", q["hint"]),
            "kind": getattr(q["kind"], "value", q["kind"]), "order": q["order"], "required": q["required"],
            "scale_min": q["scale_min"], "scale_max": q["scale_max"],
        }, pregunta_id=str(_uuid.uuid4()))


def clone_questions(db: Session, *, source_cycle_id: str, dest_cycle: ReviewCycle) -> int:
    src = list_questions(db, source_cycle_id)
    for q in src:
        motor.escribir_pregunta(db, dest_cycle, {
            "key": q.key, "label": q.label, "hint": q.hint, "kind": q.kind, "order": q.order,
            "required": q.required, "scale_min": q.scale_min, "scale_max": q.scale_max,
            "textos": q.textos or None, "ayudas": q.ayudas,
        }, pregunta_id=str(_uuid.uuid4()))
    return len(src)


def _exigir_borrador(cycle: ReviewCycle) -> None:
    if cycle is None or cycle.status != ReviewCycleStatus.draft:
        raise ErrorConCodigo("preguntas_solo_borrador", detail="Las preguntas solo se pueden modificar en ciclos en borrador")


def add_question(db: Session, cycle: ReviewCycle, data: dict) -> PreguntaDeCiclo:
    _exigir_borrador(cycle)
    # Asignamos un order incremental si no llega
    if data.get("order") is None:
        max_order = max((q.order or 0 for q in list_questions(db, cycle.id)), default=-1)
        data["order"] = max_order + 1
    fila = motor.escribir_pregunta(db, cycle, dict(data), pregunta_id=str(_uuid.uuid4()))
    return motor.a_pregunta(fila, cycle)


def _fila(db: Session, question: PreguntaDeCiclo):
    ciclo = db.get(ReviewCycle, question.cycle_id)
    fila, cycle = motor.pregunta_por_id(db, ciclo.organization_id if ciclo is not None else None, question.id)
    if fila is None:
        raise error(404, "no_encontrado", detail="Pregunta no encontrada", que="pregunta")
    return fila, cycle


def update_question(db: Session, question: PreguntaDeCiclo, updates: dict) -> PreguntaDeCiclo:
    fila, cycle = _fila(db, question)
    _exigir_borrador(cycle)
    fila = motor.escribir_pregunta(db, cycle, dict(updates), fila=fila)
    return motor.a_pregunta(fila, cycle)


def delete_question(db: Session, question: PreguntaDeCiclo) -> None:
    fila, cycle = _fila(db, question)
    _exigir_borrador(cycle)
    db.delete(fila)
    db.flush()


# ── Las mismas operaciones, como las piden los endpoints: validan y confirman ─

def anadir_pregunta(db: Session, cycle_id: str, data: dict) -> PreguntaDeCiclo:
    c = get_cycle(db, cycle_id)
    if not c:
        raise error(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    try:
        q = add_question(db, c, data)
    except ValueError as e:
        from app.core.codigos_de_error import desde_valor
        raise desde_valor(400, e)
    db.commit()
    return q


def actualizar_pregunta(db: Session, user, question_id: str, updates: dict) -> PreguntaDeCiclo:
    q = pregunta_propia(db, user, question_id)
    try:
        q = update_question(db, q, updates)
    except ValueError as e:
        from app.core.codigos_de_error import desde_valor
        raise desde_valor(400, e)
    db.commit()
    return q


def borrar_pregunta(db: Session, user, question_id: str) -> None:
    q = pregunta_propia(db, user, question_id)
    try:
        delete_question(db, q)
    except ValueError as e:
        from app.core.codigos_de_error import desde_valor
        raise desde_valor(400, e)
    db.commit()


def sembrar_preguntas_por_defecto(db: Session, cycle_id: str) -> None:
    c = get_cycle(db, cycle_id)
    if not c:
        raise error(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    if c.status != ReviewCycleStatus.draft:
        raise error(400, "preguntas_solo_borrador", detail="Solo se pueden añadir preguntas a ciclos en borrador")
    seed_default_questions_for_cycle(db, c)
    db.commit()


def clonar_preguntas(db: Session, cycle_id: str, source_cycle_id: str) -> int:
    dest = get_cycle(db, cycle_id)
    if not dest:
        raise error(404, "no_encontrado", detail="Ciclo destino no encontrado", que="ciclo_destino")
    if dest.status != ReviewCycleStatus.draft:
        raise error(400, "preguntas_solo_borrador", detail="Solo se pueden añadir preguntas a ciclos en borrador")
    src = get_cycle(db, source_cycle_id)
    if not src:
        raise error(404, "no_encontrado", detail="Ciclo origen no encontrado", que="ciclo_origen")
    n = clone_questions(db, source_cycle_id=source_cycle_id, dest_cycle=dest)
    db.commit()
    return n


def _ciclo_propio(db: Session, user, cycle_id: str) -> ReviewCycle:
    """El ciclo de la organización de quien llama (404 si no es suyo)."""
    # import tardío: ciclo con app.services.performance_service.guardas
    from app.services.performance_service.guardas import _org_de
    c = db.query(ReviewCycle).filter(ReviewCycle.id == cycle_id,
                                     ReviewCycle.organization_id == _org_de(user)).first()
    if c is None:
        raise error(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    return c


def formulario_del_ciclo(db: Session, user, cycle_id: str) -> dict:
    """El cuestionario del ciclo para el constructor común (definición del motor, editable o congelado)."""
    return motor.formulario(db, _ciclo_propio(db, user, cycle_id))


def guardar_cuestionario(db: Session, user, cycle_id: str, preguntas: list) -> dict:
    """Escribe el cuestionario entero desde el constructor común (cierre de F7). Solo en borrador: un ciclo
    activo o cerrado está congelado (400 `preguntas_solo_borrador`, como las rutas de una en una)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    c = _ciclo_propio(db, user, cycle_id)
    _exigir_borrador(c)
    antes = [serialize_question(q) for q in list_questions(db, c.id)]
    try:
        motor.guardar_formulario(db, c, preguntas, getattr(user, "id", None))
    except ValueError as e:
        from app.core.codigos_de_error import desde_valor
        raise desde_valor(400, e)
    despues = [serialize_question(q) for q in list_questions(db, c.id)]
    audit_log(db, user, "UPDATE", "review_cycle_questions", c.id, c.name,
              old_values={"preguntas": antes}, new_values={"preguntas": despues})
    db.commit()
    return motor.formulario(db, c)


def traducir_cuestionario(db: Session, user, cycle_id: str, preguntas: list, *, origen: Optional[str] = None,
                          destinos: Optional[list] = None, usar_servicio: bool = False) -> dict:
    """Propuesta de traducción del cuestionario (no guarda): el constructor la enseña y la persona guarda."""
    c = _ciclo_propio(db, user, cycle_id)
    _exigir_borrador(c)
    return traducir_definicion(db, user, {"secciones": [{"clave": motor.SECCION, "titulos": {},
                                                         "preguntas": preguntas or []}]},
                               origen=origen or motor._idioma(db, c), destinos=destinos, usar_servicio=usar_servicio,
                               que="review_cycle_questions", ident=c.id)


def get_cycle(db: Session, cycle_id: str):
    return db.query(ReviewCycle).filter(ReviewCycle.id == cycle_id).first()


def update_cycle(db: Session, actor, cycle_id: str, cambios: dict) -> ReviewCycle:
    """Corrige nombre, descripción y fechas mientras el ciclo no esté cerrado (PENDIENTE 88)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    c = get_cycle(db, cycle_id)
    if not c:
        raise error(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    if c.status == ReviewCycleStatus.closed:
        raise error(400, "ciclo_evaluacion_cerrado")
    if cambios.get("name") is None:
        cambios.pop("name", None)
    inicio, fin = cambios.get("start_date", c.start_date), cambios.get("end_date", c.end_date)
    if inicio and fin and fin < inicio:
        raise error(422, "fecha_fin_anterior_a_inicio")
    antes = {k: str(getattr(c, k)) for k in cambios}
    for k, v in cambios.items():
        setattr(c, k, v)
    audit_log(db, actor, "UPDATE", "review_cycle", c.id, c.name, old_values=antes,
              new_values={k: str(v) for k, v in cambios.items()})
    db.commit()
    return c


def activate_cycle(db: Session, c: ReviewCycle) -> ReviewCycle:
    c.status = ReviewCycleStatus.active
    motor.activar(db, c)   # F7: el cuestionario queda publicado y congelado
    db.commit()
    return c


def close_cycle(db: Session, c: ReviewCycle) -> ReviewCycle:
    c.status = ReviewCycleStatus.closed
    db.commit()
    return c


def serialize_question(q: PreguntaDeCiclo) -> dict:
    return {
        "id": q.id, "cycle_id": q.cycle_id,
        "key": q.key, "label": q.label, "hint": q.hint,
        "kind": q.kind.value if hasattr(q.kind, "value") else q.kind,
        "order": q.order, "required": q.required,
        "scale_min": q.scale_min, "scale_max": q.scale_max,
        # Cierre de F7: el texto y la ayuda en cada idioma (el formulario los pinta en el de quien responde).
        "textos": dict(getattr(q, "textos", None) or {}) or None, "ayudas": getattr(q, "ayudas", None) or None,
    }
