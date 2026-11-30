"""Auditorías F3: trabajos de fondo del planificador y del escalado (docs/AUDITORIAS.md §12.6, docs/WORKER_TASKS.md).

Los llama el planificador COMÚN, una vez por empresa activa (`trabajos_de_fondo.en_cada_organizacion`, con su
contexto de tenant): Celery beat en producción o su réplica APScheduler sin Redis. Nunca un hilo de la API.

- `planificar(db, org)` (`auditorias_planificar`, diaria): genera las auditorías de los planes activos hasta su
  antelación (idempotente por la clave de ocurrencia) y manda el aviso previo al auditor (una vez).
- `escalar(db, org)` (`auditorias_escalar`, cada hora): evalúa las reglas de escalado (`escalado.evaluar`).

Cada uno respeta su interruptor por empresa (`aud_configuracion.planificador_activo` / `escalado_activo`). Un plan
que falla (p. ej. su plantilla dejó de estar publicada) no para a los demás: se deshace lo suyo y queda en el log.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.models.auditorias import AudPlan
from app.services.auditorias.datos import config

logger = logging.getLogger("contecflow.auditorias")


def planificar(db: Session, org: str) -> dict:
    from app.services.auditorias.planificacion import avisos_previos, generar_plan
    informe = {"planes": 0, "creadas": 0, "sin_auditor": 0, "fallidos": 0, "avisos": 0}
    if not config(db, org).planificador_activo:
        return informe
    for plan_id in [p for (p,) in db.query(AudPlan.id).filter(AudPlan.organization_id == org,
                                                              AudPlan.activo.is_(True)).order_by(AudPlan.codigo)]:
        plan = db.get(AudPlan, plan_id)
        try:
            r = generar_plan(db, plan)
            db.commit()
        except Exception:
            db.rollback()
            informe["fallidos"] += 1
            logger.warning("Auditorías: el plan %s no se pudo generar", plan_id, exc_info=True)
            continue
        informe["planes"] += 1
        informe["creadas"] += r["creadas"]
        informe["sin_auditor"] += r["sin_auditor"]
    informe["avisos"] = avisos_previos(db, org)
    db.commit()
    return informe


def escalar(db: Session, org: str) -> dict:
    from app.services.auditorias.escalado import evaluar
    return evaluar(db, org)
