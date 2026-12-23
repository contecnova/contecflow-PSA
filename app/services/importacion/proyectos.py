"""Proyectos y tareas desde Excel (PENDIENTE 98).

Una fila es un proyecto (por su código) y, si trae título de tarea, una de sus tareas. Varias filas con el mismo
código añaden varias tareas al mismo proyecto; sus datos (nombre, cliente, responsable, fechas, presupuesto) se
toman de la primera fila. El proyecto ya está si su código existe en la empresa (también dado de baja): no se
duplica, pero sus tareas nuevas sí se añaden. Una tarea ya está si su proyecto tiene otra con el mismo título.

El cliente se indica por su nombre o su NIF; los responsables, por su correo. Altas con los servicios de
siempre: `project_service.save_new_project` (código propio único, cupo de proyectos del plan, PM, equipo y
canal, evento de alta) y `task_service.create_task_record` (pertenencia al proyecto, numeración TSK,
asignación, planificador).
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.topes_de_texto import largo_de_columna
from app.services.importacion import referencias as ref
from app.services.importacion.motor import Columna, Fila, auditar_alta, fechas_en_orden, normalizar, resolver
from app.models.task import Task
from app.schemas.projects import ProjectCreate
from app.schemas.tasks import TaskCreate
from app.services.task_service import create_task_record

TIPO = "proyectos"
CAPACIDAD = "proyectos.dirigir"
ESTADOS = ("planning", "active", "on_hold", "paused", "completed", "closed", "cancelled")
_COLUMNAS_DE_TAREA = ("tarea_titulo", "tarea_responsable", "tarea_inicio", "tarea_fin", "tarea_horas")
_HORAS = ("horas_presupuestadas", "presupuesto", "tarea_horas")


def _l(columna: str) -> int:
    return largo_de_columna(columna)


class Proyectos:
    tipo = TIPO
    capacidad = CAPACIDAD
    columnas = (
        Columna("proyecto_codigo", obligatoria=True, largo=_l("projects.code"), ejemplo="PRJ-IMP-01"),
        Columna("proyecto_nombre", largo=_l("projects.name"), ejemplo="importar.ejemplo.proyectos.nombre"),
        Columna("cliente", largo=_l("clients.name"), ejemplo="importar.ejemplo.clientes.nombre"),
        Columna("responsable", tipo="correo", largo=_l("users.email"), ejemplo="pm@empresa.example"),
        Columna("estado", tipo="opcion", opciones=ESTADOS, ejemplo="importar.opcion.proyectos.estado.planning"),
        Columna("inicio", tipo="fecha", ejemplo="2027-01-11"),
        Columna("fin", tipo="fecha", ejemplo="2027-06-30"),
        Columna("horas_presupuestadas", tipo="numero", ejemplo=800),
        Columna("presupuesto", tipo="numero", ejemplo=60000),
        Columna("descripcion"),
        Columna("tarea_titulo", largo=_l("tasks.title"), ejemplo="importar.ejemplo.proyectos.tarea"),
        Columna("tarea_responsable", tipo="correo", largo=_l("users.email"), ejemplo="ana.garcia@empresa.example"),
        Columna("tarea_inicio", tipo="fecha", ejemplo="2027-01-11"),
        Columna("tarea_fin", tipo="fecha", ejemplo="2027-01-29"),
        Columna("tarea_horas", tipo="numero", ejemplo=40),
    )

    # ── Vista previa ─────────────────────────────────────────────────────────

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        proyectos = ref.proyectos_por_codigo(db, ref.valores(filas, "proyecto_codigo"))
        clientes, ambiguos = ref.clientes_por_nombre_o_nif(db, ref.valores(filas, "cliente"))
        personas = ref.personas_por_correo(db, ref.valores(filas, "responsable", "tarea_responsable"))
        tareas = _tareas_existentes(db, {pid for pid, _ in proyectos.values()}, ref.valores(filas, "tarea_titulo"))
        nuevos: set[str] = set()
        for fila in filas:
            _comprobar_fila(fila)
            # Todos los errores de la fila a la vez (no solo el primero); con alguno no se importa nada.
            if not fila.valores.get("proyecto_codigo"):
                continue
            _preparar_proyecto(fila, proyectos, nuevos, (clientes, ambiguos, personas))
            _preparar_tarea(fila, tareas, personas)

    # ── Alta ─────────────────────────────────────────────────────────────────

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        creados: dict[str, int] = {}
        pid = fila.datos.get("proyecto_id") or memoria.get(fila.datos["clave"])
        if "proyecto" in fila.acciones:
            pid = memoria[fila.datos["clave"]] = _crear_proyecto(db, usuario, fila)
            creados["proyectos"] = 1
        if "tarea" in fila.acciones:
            _crear_tarea(db, usuario, fila, pid)
            creados["tareas"] = 1
        return creados

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        return None


def _tareas_existentes(db: Session, proyectos: set[str], titulos: set[str]) -> set[tuple[str, str]]:
    """{(proyecto, título normalizado)} de las tareas activas con esos títulos en esos proyectos (una consulta)."""
    if not proyectos or not titulos:
        return set()
    filas = db.query(Task.project_id, Task.title).filter(
        Task.project_id.in_(sorted(proyectos)), Task.is_active.is_(True),
        func.lower(Task.title).in_(sorted(t.lower() for t in titulos))).all()
    return {(pid, normalizar(t)) for pid, t in filas}


def _comprobar_fila(fila: Fila) -> None:
    fechas_en_orden(fila, "inicio", "fin")
    fechas_en_orden(fila, "tarea_inicio", "tarea_fin")
    for col in _HORAS:
        if fila.valores.get(col) is not None and fila.valores[col] <= 0:
            fila.error(col, "importar_numero_no_valido", valor=fila.vistos.get(col, ""))
    tiene_tarea = any(fila.valores.get(c) not in (None, "") for c in _COLUMNAS_DE_TAREA)
    if tiene_tarea and not fila.valores.get("tarea_titulo"):
        fila.error("tarea_titulo", "importar_obligatorio")


def _preparar_proyecto(fila: Fila, proyectos: dict, nuevos: set[str], indices: tuple) -> None:
    clave = normalizar(fila.valores["proyecto_codigo"])
    existente = proyectos.get(clave)
    fila.datos["clave"] = clave
    fila.datos["proyecto_id"] = existente[0] if existente else None
    if existente is not None or clave in nuevos:
        return
    nuevos.add(clave)
    if not fila.valores.get("proyecto_nombre"):
        fila.error("proyecto_nombre", "importar_obligatorio")
        return
    clientes, ambiguos, personas = indices
    fila.datos["cliente"] = resolver(fila, "cliente", clientes, ambiguos=ambiguos)
    fila.datos["pm_id"] = resolver(fila, "responsable", personas)
    fila.acciones.append("proyecto")


def _preparar_tarea(fila: Fila, tareas: set[tuple[str, str]], personas: dict[str, str]) -> None:
    titulo = fila.valores.get("tarea_titulo")
    if not titulo:
        return
    clave = (fila.datos["proyecto_id"] or f"nuevo:{fila.datos['clave']}", normalizar(titulo))
    if clave in tareas:
        return
    tareas.add(clave)
    fila.datos["assignee_id"] = resolver(fila, "tarea_responsable", personas)
    fila.acciones.append("tarea")


def _crear_proyecto(db: Session, usuario, fila: Fila) -> str:
    # import tardío: los tests sustituyen `save_new_project`
    from app.services.project_service import save_new_project
    v, cliente = fila.valores, fila.datos.get("cliente")
    datos = {"code": v["proyecto_codigo"], "name": v["proyecto_nombre"], "description": v.get("descripcion"),
             "pm_id": fila.datos.get("pm_id"), "start_date": v.get("inicio"), "end_date_planned": v.get("fin"),
             "budget_hours": v.get("horas_presupuestadas"), "budget_amount": v.get("presupuesto"),
             "client_id": cliente[0] if cliente else None, "client_name": cliente[1] if cliente else None}
    if v.get("estado"):
        datos["status"] = v["estado"]
    proyecto = save_new_project(db, ProjectCreate(**datos), usuario)
    auditar_alta(db, usuario, "project", proyecto.id, f"{proyecto.code} · {proyecto.name}", fila.numero)
    return proyecto.id


def _crear_tarea(db: Session, usuario, fila: Fila, proyecto_id: str) -> None:
    v = fila.valores
    tarea = create_task_record(db, TaskCreate(
        project_id=proyecto_id, title=v["tarea_titulo"], assignee_id=fila.datos.get("assignee_id"),
        start_date=v.get("tarea_inicio"), due_date=v.get("tarea_fin"), estimated_hours=v.get("tarea_horas")),
        usuario)
    auditar_alta(db, usuario, "task", tarea.id, f"{tarea.code} · {tarea.title}", fila.numero)


DEFINICION = Proyectos()
