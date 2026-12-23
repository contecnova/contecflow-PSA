"""Tareas recurrentes: definicion y materializacion de ocurrencias.

Parte de `app.services.activity_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.activity import RecurringTask, RecurringFreqType
from app.models.task import Task
from app.core import timeutil
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.models.project import Project
from app.services.numbering import next_numbered_code


TaskModel = Task


# ═══════════════════════════════════════════════════════════════════════════════
# RECURRING TASKS
# ═══════════════════════════════════════════════════════════════════════════════

#: Cuántos días se miran hacia delante para la «próxima vez» de la lista (un año y un poco: cubre `monthly` y
#: cualquier `custom` razonable sin recorrer sin fin una regla con máscara imposible).
_HORIZONTE_PROXIMA = 400


def frecuencias_recurrentes() -> list[str]:
    """Los valores que acepta `freq`, leídos del enumerado (la pantalla no los escribe a mano)."""
    return [f.value for f in RecurringFreqType]


def _proxima_ocurrencia(rt, hoy) -> Optional[date]:
    """El primer día desde hoy (o desde el siguiente a la última generada) en que dispara la regla, o None."""
    if not rt.is_active:
        return None
    dia = max(hoy, rt.start_date, (rt.last_generated + timedelta(days=1)) if rt.last_generated else rt.start_date)
    dispara = _DISPARA_EN.get(RecurringFreqType(rt.freq))
    for _ in range(_HORIZONTE_PROXIMA):
        if rt.end_date and dia > rt.end_date:
            return None
        if dispara(rt, dia) and _pasa_la_mascara_de_dias(rt, dia):
            return dia
        dia += timedelta(days=1)
    return None


def _fila_recurrente(r, codigo, nombre, responsable, hoy) -> dict:
    proxima = _proxima_ocurrencia(r, hoy)
    return {
        "id": r.id, "project_id": r.project_id, "project_code": codigo, "project_name": nombre,
        "title": r.title, "description": r.description,
        "freq": RecurringFreqType(r.freq).value, "interval_days": r.interval_days, "weekday_mask": r.weekday_mask,
        "start_date": str(r.start_date), "end_date": str(r.end_date) if r.end_date else None,
        "last_generated": str(r.last_generated) if r.last_generated else None,
        "next_date": str(proxima) if proxima else None,
        "is_active": r.is_active, "priority": r.priority,
        "assignee_id": r.assignee_id, "assignee_name": responsable, "due_offset_days": r.due_offset_days,
        "estimated_hours": r.estimated_hours, "story_points": r.story_points,
    }


def list_recurring_tasks_payload(
    db: Session,
    project_id: Optional[str],
    is_active: Optional[bool],
) -> list:
    # PENDIENTE 90: el código y el nombre del proyecto van en la misma consulta y los nombres de las personas en otra
    # sola (la pantalla no pide nada por fila). Las personas aparte porque el filtro de empresa de la sesión sobre
    # `users` iría al WHERE y quitaría las reglas sin responsable de un OUTER JOIN.
    q = (db.query(RecurringTask, Project.code, Project.name)
         .join(Project, Project.id == RecurringTask.project_id))
    if project_id:
        q = q.filter(RecurringTask.project_id == project_id)
    if is_active is not None:
        q = q.filter(RecurringTask.is_active == is_active)
    filas = q.order_by(RecurringTask.start_date).all()
    ids = {r.assignee_id for r, _, _ in filas if r.assignee_id}
    nombres = dict(db.query(User.id, User.full_name).filter(User.id.in_(ids)).all()) if ids else {}
    hoy = timeutil.today()
    return [_fila_recurrente(r, codigo, nombre, nombres.get(r.assignee_id), hoy) for r, codigo, nombre in filas]


def _exigir_proyecto_y_persona(db: Session, project_id: Optional[str], assignee_id: Optional[str]) -> None:
    """PENDIENTE 90: el proyecto y la persona tienen que ser de la empresa (la sesión filtra; si no se ve, 404)."""
    if project_id and not db.query(Project.id).filter(Project.id == project_id).first():
        raise ErrorDeDominio(404)
    if assignee_id and not db.query(User.id).filter(User.id == assignee_id).first():
        raise ErrorDeDominio(404)


def _valores_de_auditoria(rt) -> dict:
    return {"project_id": rt.project_id, "title": rt.title, "freq": RecurringFreqType(rt.freq).value,
            "interval_days": rt.interval_days, "start_date": str(rt.start_date),
            "end_date": str(rt.end_date) if rt.end_date else None, "is_active": rt.is_active,
            "priority": rt.priority, "assignee_id": rt.assignee_id, "due_offset_days": rt.due_offset_days}


def create_recurring_task_record(db: Session, payload, current_user: User) -> dict:
    try:
        RecurringFreqType(payload.freq)
    except ValueError:
        raise error(400, "frecuencia_no_valida", detail=f"Invalid freq: {payload.freq}. Use: {', '.join(frecuencias_recurrentes())}", opciones=", ".join(frecuencias_recurrentes()), frecuencia=payload.freq)
    try:
        start = date.fromisoformat(payload.start_date)
    except ValueError:
        raise error(400, "fecha_no_valida", detail="start_date must be YYYY-MM-DD")
    try:
        end = date.fromisoformat(payload.end_date) if payload.end_date else None
    except ValueError:
        raise error(400, "fecha_no_valida", detail="end_date must be YYYY-MM-DD")
    _exigir_proyecto_y_persona(db, payload.project_id, payload.assignee_id)
    rt = RecurringTask(
        **{k: v for k, v in payload.model_dump().items() if k not in ("start_date", "end_date")},
        start_date=start,
        end_date=end,
        created_by=current_user.id,
    )
    db.add(rt)
    db.flush()
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, current_user, "CREATE", "recurring_tasks", rt.id, rt.title, new_values=_valores_de_auditoria(rt))
    db.commit()
    db.refresh(rt)
    return {"id": rt.id, "title": rt.title}


def update_recurring_task_record(db: Session, rt_id: str, payload, current_user: Optional[User] = None) -> dict:
    rt = db.query(RecurringTask).filter(RecurringTask.id == rt_id).first()
    if not rt:
        raise ErrorDeDominio(404)
    cambios = payload.model_dump(exclude_unset=True)
    # PENDIENTE 90: como en el alta, una frecuencia o una fecha mal escrita es un 400 (antes, 500 o una regla que el
    # materializador no sabía disparar).
    if "freq" in cambios:
        try:
            RecurringFreqType(cambios["freq"])
        except ValueError:
            raise error(400, "frecuencia_no_valida", opciones=", ".join(frecuencias_recurrentes()), frecuencia=cambios["freq"])
    for k in ("start_date", "end_date"):
        if k in cambios:
            try:
                cambios[k] = date.fromisoformat(cambios[k]) if cambios[k] or k == "start_date" else None
            except ValueError:
                raise error(400, "fecha_no_valida", detail=f"{k} must be YYYY-MM-DD")
    _exigir_proyecto_y_persona(db, cambios.get("project_id"), cambios.get("assignee_id"))
    antes = _valores_de_auditoria(rt)
    for k, v in cambios.items():
        setattr(rt, k, v)
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, current_user, "UPDATE", "recurring_tasks", rt.id, rt.title,
              old_values=antes, new_values=_valores_de_auditoria(rt))
    db.commit()
    return {"ok": True}


def delete_recurring_task_record(db: Session, rt_id: str, current_user: Optional[User] = None) -> dict:
    rt = db.query(RecurringTask).filter(RecurringTask.id == rt_id).first()
    if not rt:
        raise ErrorDeDominio(404)
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, current_user, "DELETE", "recurring_tasks", rt.id, rt.title, old_values=_valores_de_auditoria(rt))
    db.delete(rt)
    db.commit()
    return {"ok": True}


# ── Tareas recurrentes ───────────────────────────────────────────────────────
#
# Auditoría 2026-08 (hallazgo 18). `materialize_recurring_tasks_cmd` estaba en
# complejidad 16 y hacía cuatro cosas a la vez: numerar códigos, decidir qué
# días toca disparar, aplicar la máscara de días de la semana y crear filas.
# Separadas, la de decidir qué días toca es una **tabla de frecuencias** y las
# otras tres son de una línea cada una.

# Qué días dispara cada frecuencia, contando siempre desde `start_date`. Ojo a
# `monthly`: compara el número de día del mes, así que una recurrencia que
# empieza un día 31 **no dispara en febrero**. Es el comportamiento que había y
# no se cambia aquí —hacerlo es una decisión de producto (¿último día del mes?
# ¿el 28?)—, pero merece quedar escrito en vez de esconderse en un `elif`.
_DISPARA_EN = {
    RecurringFreqType.daily:   lambda rt, dia: True,
    RecurringFreqType.weekly:  lambda rt, dia: (dia - rt.start_date).days % 7 == 0,
    RecurringFreqType.monthly: lambda rt, dia: dia.day == rt.start_date.day,
    RecurringFreqType.custom:  lambda rt, dia: (
        (dia - rt.start_date).days % max(rt.interval_days, 1) == 0),
}


def _pasa_la_mascara_de_dias(rt, dia) -> bool:
    """La máscara de días de la semana, si la recurrencia tiene una.

    Es un mapa de bits con el lunes en el bit 0 (`date.weekday()`). Sin máscara
    —el caso normal— no filtra nada.
    """
    if not rt.weekday_mask:
        return True
    return bool(rt.weekday_mask & (1 << dia.weekday()))


def _ocurrencias_pendientes(rt, hoy) -> list:
    """Los días que esta recurrencia debería haber generado y no ha generado.

    Se recorre día a día desde el siguiente a `last_generated` —o al día
    anterior a `start_date` la primera vez— hasta hoy. Recorrer día a día en vez
    de saltar de ocurrencia en ocurrencia es deliberado: la máscara de días de
    la semana y el `monthly` por número de día no se expresan como un salto
    fijo, y el coste es proporcional a los días que el trabajo lleve sin correr.
    """
    ultima = rt.last_generated or (rt.start_date - timedelta(days=1))
    dia = ultima + timedelta(days=1)
    dispara = _DISPARA_EN.get(rt.freq)
    fechas = []
    while dia <= hoy:
        if dispara and dispara(rt, dia) and _pasa_la_mascara_de_dias(rt, dia):
            fechas.append(dia)
        dia += timedelta(days=1)
    return fechas


def _siguiente_codigo_de_tarea(session) -> str:
    """`TSK-00001`, `TSK-00002`… a partir del máximo que haya.

    Se conserva tal cual, con su carrera de condición incluida: dos procesos
    materializando a la vez pueden calcular el mismo número. La tabla tiene el
    código como único, así que el segundo falla en lugar de duplicar — que es
    exactamente lo que hace `create_task_record`, que captura el `IntegrityError`
    y devuelve 409. Aquí no hay quien lo reintente, y queda anotado.
    """
    # Auditoría 22-11-2026 (M37): la MISMA secuencia bloqueada que el alta de
    # tareas (`task_service.create_task_record`), no `max(code)` de texto.
    return next_numbered_code(session, "task", prefix="TSK", padding=5)


def _fecha_de_titulo(db: Session, rt, dia, current_user: User) -> str:
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import formatear_fecha, idioma_de_salida
    org = getattr(rt, "organization_id", None) or getattr(current_user, "organization_id", None)
    return formatear_fecha(dia, idioma_de_salida(db, org_id=org))


def _tarea_de_la_recurrencia(db: Session, rt, dia, current_user: User) -> None:
    """Crea la tarea de una ocurrencia y apunta la fecha en la recurrencia."""
    tarea = TaskModel(
        code=_siguiente_codigo_de_tarea(db),
        project_id=rt.project_id,
        # 18-11-2026: la fecha en el formato del idioma de la empresa (antes `%d/%m/%Y` fijo).
        title=f"{rt.title} [{_fecha_de_titulo(db, rt, dia, current_user)}]",
        description=rt.description,
        priority=rt.priority,
        assignee_id=rt.assignee_id,
        estimated_hours=rt.estimated_hours,
        story_points=rt.story_points,
        start_date=dia,
        due_date=dia + timedelta(days=rt.due_offset_days),
        created_by=current_user.id,
    )
    db.add(tarea)
    db.flush()
    rt.last_generated = dia


def materialize_recurring_tasks_cmd(db: Session, dry_run: bool, current_user: User) -> dict:
    hoy = timeutil.today()
    activas = db.query(RecurringTask).filter(
        RecurringTask.is_active == True,
        RecurringTask.start_date <= hoy,
    ).all()

    created = 0
    for rt in activas:
        # Una recurrencia caducada se desactiva aquí, y por eso el `dry_run` no
        # es del todo seco: esta escritura ocurre igual. Estaba así antes y se
        # conserva — el `commit` final sí que se salta, de modo que en `dry_run`
        # la desactivación se descarta con la sesión.
        if rt.end_date and rt.end_date < hoy:
            rt.is_active = False
            continue

        # M37 (auditoría 22-11-2026): tope de recuperación. Una recurrencia
        # parada un año creaba 365 tareas en una transacción; ahora solo las
        # `RECURRING_TASKS_MAX_CATCHUP` más recientes (las anteriores se dan por
        # pasadas, como hacen Jira o Asana con las repeticiones atrasadas), y cada
        # recurrencia se confirma por separado.
        # import tardío: los tests sustituyen `get_runtime_int`
        from app.services.settings_service import get_runtime_int
        tope = int(get_runtime_int(db, "RECURRING_TASKS_MAX_CATCHUP", getattr(rt, "organization_id", None)) or 0)
        pendientes = list(_ocurrencias_pendientes(rt, hoy))
        if tope and len(pendientes) > tope:
            pendientes = pendientes[-tope:]
        for dia in pendientes:
            if not dry_run:
                _tarea_de_la_recurrencia(db, rt, dia, current_user)
            created += 1
        if not dry_run and pendientes:
            db.commit()

    if not dry_run:
        db.commit()
    return {"ok": True, "dry_run": dry_run, "tasks_created": created}
