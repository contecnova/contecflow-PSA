import json
from typing import Optional

from sqlalchemy.orm import Session

from app.models.billing_reports import ImportJob, WorkflowExecution
from app.core.paginacion import ConCabeceras, paginar_y_exponer
import logging

logger = logging.getLogger(__name__)


def _errores_de(job: ImportJob) -> list[dict]:
    """Las filas que fallaron (al importar se guardan como mucho 50)."""
    try:
        filas = json.loads(job.errors or "[]")
    except ValueError:
        return []
    return [f for f in filas if isinstance(f, dict)] if isinstance(filas, list) else []


def _resultado_de(job: ImportJob) -> dict:
    """`{creados, repetidas}` de una importación desde Excel (PENDIENTE 99); los trabajos antiguos no lo tienen."""
    try:
        datos = json.loads(job.result_data or "{}")
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


def get_import_jobs(db: Session, page: int, page_size: int, response: Optional[ConCabeceras] = None) -> list[dict]:
    """El historial de importaciones (PENDIENTE 99: lo escribe la importación desde Excel), con el nombre de quien
    importó (una consulta con la página: `joinedload`)."""
    from sqlalchemy.orm import joinedload
    q = db.query(ImportJob).options(joinedload(ImportJob.creator)).order_by(ImportJob.started_at.desc())
    jobs = paginar_y_exponer(q, page, page_size, response, "import_jobs").items
    salida = []
    for j in jobs:
        resultado = _resultado_de(j)
        salida.append({
            "id": j.id,
            "entity_type": j.entity_type,
            "filename": j.filename,
            "status": j.status,
            "total_rows": j.total_rows,
            "succeeded": j.succeeded,
            "failed_rows": j.failed_rows,
            "started_at": str(j.started_at)[:16],
            "completed_at": str(j.completed_at)[:16] if j.completed_at else None,
            "created_by_name": j.creator.full_name if j.creator else None,
            "creados": resultado.get("creados") or {},
            "repetidas": int(resultado.get("repetidas") or 0),
            "errors": _errores_de(j),
        })
    return salida


def get_workflow_executions(
    db: Session,
    wf_id: str,
    page: int,
    page_size: int,
    response: Optional[ConCabeceras] = None,
) -> list[dict]:
    """Historial de ejecuciones de un flujo de automatización (misma forma de siempre).

    FLUJOS_EN_BPM P4 (30-11-2026): las ejecuciones son instancias BPMN; mientras el motor viejo no se
    retira (P6) se mezclan con las suyas (`workflow_executions`), las más recientes primero."""
    from app.services.flujos_comunes import en_bpmn
    return en_bpmn.m4_historial(db, wf_id, page, page_size, response)


def historial_del_motor_viejo(
    db: Session,
    wf_id: str,
    page: int,
    page_size: int,
    response: Optional[ConCabeceras] = None,
) -> list[dict]:
    """Solo el historial del motor viejo (`workflow_executions`), con la forma de siempre (consulta y soporte;
    la pantalla usa `get_workflow_executions`, que lo mezcla con las instancias BPMN mientras conviven)."""
    q = db.query(WorkflowExecution).filter(
        WorkflowExecution.workflow_id == wf_id
    ).order_by(WorkflowExecution.started_at.desc())
    execs = paginar_y_exponer(q, page, page_size, response, "workflow_executions").items
    return [{
        "id": e.id,
        "status": e.status,
        "current_step": e.current_step,
        "steps_log": json.loads(e.steps_log) if e.steps_log else [],
        "error": e.error,
        "started_at": str(e.started_at)[:16],
        "completed_at": str(e.completed_at)[:16] if e.completed_at else None,
    } for e in execs]
