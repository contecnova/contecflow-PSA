"""Imputaciones de horas desde Excel (PENDIENTE 99).

Una fila es una imputación **de quien importa**, como el alta a mano (`POST /imputations` solo imputa horas
propias: nadie imputa en nombre de otro): fecha, proyecto (su código), tarea (su código, opcional), horas,
descripción, facturable y tipo de trabajo.

Repetida (ya existe: no se duplica) si la persona ya tiene una imputación activa ese día en esa tarea o, sin tarea,
en ese proyecto: la misma regla de duplicados que el alta. Dos filas así en el mismo fichero son un error
(`imputacion_duplicada`), porque el alta tampoco admite la segunda.

La vista previa aplica sin guardar las reglas del alta que no dependen de lo ya imputado: la fecha (cierre de
periodo y fecha futura, `regla_de_fecha`, con el cierre leído una vez), el proyecto y la tarea (pertenencia y
estados, `comprobar_proyecto_y_tarea`, una vez por pareja) y las horas (> 0 y como mucho el tope diario). Al
confirmar, cada fila pasa por el alta entera (`crear_imputacion_validada`: tarifa, topes diario y semanal con las
filas anteriores ya contadas, horas extra, coste con la tarifa congelada y la hoja semanal que va a aprobación);
si una falla, no entra ninguna.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.topes_de_texto import largo_de_columna
from app.services.importacion import referencias as ref
from app.services.importacion.motor import Columna, Fila, aplicar_regla, auditar_alta, resolver

TIPO = "imputaciones"
#: La misma que el alta a mano (`POST /imputations`): cualquier persona con sesión imputa sus horas.
CAPACIDAD = None


def _l(columna: str) -> int:
    return largo_de_columna(columna)


class Imputaciones:
    tipo = TIPO
    capacidad = CAPACIDAD
    columnas = (
        Columna("fecha", obligatoria=True, tipo="fecha", ejemplo="2027-01-11"),
        Columna("proyecto", obligatoria=True, largo=_l("projects.code"), ejemplo="PRJ-IMP-01"),
        Columna("tarea", largo=_l("tasks.code"), ejemplo="TSK-0001"),
        Columna("horas", obligatoria=True, tipo="numero", ejemplo=4),
        Columna("descripcion", ejemplo="importar.ejemplo.imputaciones.descripcion"),
        Columna("facturable", tipo="si_no", ejemplo="importar.si"),
        Columna("tipo_de_trabajo", largo=_l("imputations.work_type"),
                ejemplo="importar.ejemplo.imputaciones.tipo_de_trabajo"),
    )

    # ── Vista previa ─────────────────────────────────────────────────────────

    def preparar(self, db: Session, usuario, filas: list[Fila]) -> None:
        from app.services.imputation_service.alta import regla_de_fecha
        proyectos = ref.proyectos_con_ficha(db, ref.valores(filas, "proyecto"))
        tareas = ref.tareas_por_codigo(db, ref.valores(filas, "tarea"))
        existentes = _imputaciones_existentes(db, usuario, filas)
        fecha_valida = regla_de_fecha(usuario, db)
        reglas: dict[tuple, list[dict]] = {}
        vistas: set[tuple] = set()
        for fila in filas:
            _comprobar_horas(fila)
            if fila.valores.get("fecha"):
                aplicar_regla(fila, "fecha", fecha_valida, fila.valores["fecha"])
            proyecto, tarea = _resolver_proyecto_y_tarea(fila, proyectos, tareas)
            if fila.errores:
                continue
            _comprobar_reglas(db, usuario, fila, (proyecto, tarea), reglas)
            if not fila.errores:
                _marcar(fila, proyecto, tarea, existentes, vistas)

    # ── Alta ─────────────────────────────────────────────────────────────────

    def crear(self, db: Session, usuario, fila: Fila, memoria: dict) -> dict[str, int]:
        from app.services.imputation_service.alta import crear_imputacion_validada
        v = fila.valores
        imputacion = crear_imputacion_validada(
            usuario, db, project_id=fila.datos["proyecto_id"], task_id=fila.datos.get("tarea_id"), fecha=v["fecha"],
            horas=v["horas"], description=v.get("descripcion") or None, is_billable=v.get("facturable"),
            work_type=v.get("tipo_de_trabajo") or None)
        auditar_alta(db, usuario, "imputation", imputacion.id,
                     f"{fila.vistos.get('proyecto', '')} · {v['fecha'].isoformat()} · {v['horas']:g} h", fila.numero)
        return {"imputaciones": 1}

    def finalizar(self, db: Session, usuario, memoria: dict) -> None:
        return None


def _clave(proyecto, tarea, fecha) -> tuple:
    """La regla de duplicados del alta: con tarea, la tarea y el día; sin tarea, el proyecto y el día."""
    return ("tarea", tarea.id, fecha) if tarea is not None else ("proyecto", proyecto.id, fecha)


def _imputaciones_existentes(db: Session, usuario, filas: list[Fila]) -> set[tuple]:
    """Las claves de las imputaciones activas de quien importa en las fechas del fichero (una consulta)."""
    fechas = {f.valores["fecha"] for f in filas if f.valores.get("fecha")}
    if not fechas:
        return set()
    from app.models.imputation import Imputation
    filas_bd = db.query(Imputation.project_id, Imputation.task_id, Imputation.date).filter(
        Imputation.user_id == usuario.id, Imputation.is_active.is_(True), Imputation.date.in_(sorted(fechas))).all()
    return {("tarea", tid, d) if tid else ("proyecto", pid, d) for pid, tid, d in filas_bd}


def _comprobar_horas(fila: Fila) -> None:
    from app.services.imputation_service.alta import TOPE_DIARIO_HORAS
    horas = fila.valores.get("horas")
    if horas is None:
        return
    if horas <= 0:
        fila.error("horas", "importar_numero_no_valido", valor=fila.vistos.get("horas", ""))
    elif horas > TOPE_DIARIO_HORAS:
        fila.error("horas", "imputar_mas_de_24h", horas=horas)


def _resolver_proyecto_y_tarea(fila: Fila, proyectos: dict, tareas: dict) -> tuple:
    proyecto = resolver(fila, "proyecto", proyectos)
    tarea = resolver(fila, "tarea", tareas)
    if proyecto is not None and tarea is not None and tarea.project_id != proyecto.id:
        fila.error("tarea", "tarea_no_en_proyecto")
    return proyecto, tarea


def _comprobar_reglas(db: Session, usuario, fila: Fila, pareja: tuple, reglas: dict) -> None:
    """Pertenencia y estados, una vez por pareja proyecto-tarea (no una consulta por fila)."""
    from app.services.imputation_service.alta import comprobar_proyecto_y_tarea
    proyecto, tarea = pareja
    clave = (proyecto.id, tarea.id if tarea is not None else None)
    if clave not in reglas:
        prueba = Fila(numero=fila.numero)
        aplicar_regla(prueba, "proyecto", comprobar_proyecto_y_tarea, usuario, db, proyecto, tarea)
        reglas[clave] = prueba.errores
    fila.errores.extend(dict(e) for e in reglas[clave])


def _marcar(fila: Fila, proyecto, tarea, existentes: set[tuple], vistas: set[tuple]) -> None:
    """Nueva, repetida (ya está en la base) o error (la misma imputación dos veces en el fichero)."""
    clave = _clave(proyecto, tarea, fila.valores["fecha"])
    fila.datos["proyecto_id"] = proyecto.id
    fila.datos["tarea_id"] = tarea.id if tarea is not None else None
    if clave in vistas:
        fila.error("fecha", "imputacion_duplicada")
    elif clave not in existentes:
        vistas.add(clave)
        fila.acciones.append("imputacion")


DEFINICION = Imputaciones()
