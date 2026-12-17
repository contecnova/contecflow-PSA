"""Fusión de CIs duplicados (PENDIENTE 88): lo que colgaba del duplicado pasa al que se conserva y el duplicado se retira.

Las referencias salen del propio modelo (toda clave ajena a `sd_configuration_items`), así una tabla nueva entra sola.
El duplicado no se borra: queda retirado y la auditoría de los dos dice con quién se fusionó.
"""
from __future__ import annotations

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.db.base import Base
from app.models.service_desk import CIRelation, CIStatus, ConfigurationItem
from app.services.service_desk.historial_del_ci import anotar

_CI = f"{ConfigurationItem.__tablename__}.id"


def _referencias():
    """`(clase, atributo)` de cada columna que apunta a un CI."""
    for mapper in Base.registry.mappers:
        if mapper.inherits is not None:
            continue
        for columna in mapper.local_table.columns:
            if any(fk.target_fullname == _CI for fk in columna.foreign_keys):
                yield mapper.class_, mapper.get_property_by_column(columna).key


def _listas_de_cis():
    """Las columnas de texto que guardan una lista de CIs."""
    from app.models.service_desk import ITSMChangeRequest, KnownError, Problem
    from app.models.service_desk.changes import StandardChangeModel
    return ((ITSMChangeRequest, "affected_cis"), (StandardChangeModel, "applies_to_ci_ids"),
            (Problem, "affected_services_json"), (KnownError, "affects_json"))


def _mover_referencias(db: Session, queda: ConfigurationItem, sobra: ConfigurationItem) -> None:
    for clase, atributo in _referencias():
        columna = getattr(clase, atributo)
        db.query(clase).filter(columna == sobra.id).update({atributo: queda.id}, synchronize_session=False)
    for clase, atributo in _listas_de_cis():
        columna = getattr(clase, atributo)
        db.query(clase).filter(clase.organization_id == queda.organization_id, columna.contains(sobra.id)).update(
            {atributo: func.replace(columna, sobra.id, queda.id)}, synchronize_session=False)
    db.expire_all()


def _limpiar_relaciones(db: Session, queda: ConfigurationItem) -> None:
    """Al juntarlos, una relación entre los dos apunta a sí misma y otras se repiten: fuera."""
    vistas: set[tuple] = set()
    for r in db.query(CIRelation).filter(CIRelation.organization_id == queda.organization_id,
                                         or_(CIRelation.source_ci_id == queda.id, CIRelation.target_ci_id == queda.id)):
        clave = (r.source_ci_id, r.target_ci_id, r.relation_type)
        if r.source_ci_id == r.target_ci_id or clave in vistas:
            db.delete(r)
        vistas.add(clave)


def fusionar(db: Session, queda: ConfigurationItem, sobra: ConfigurationItem, usuario=None) -> None:
    """Fusiona `sobra` en `queda`, de la misma empresa. No confirma."""
    if queda.id == sobra.id or queda.organization_id != sobra.organization_id:
        raise error(422, "ci_fusion_no_valida")
    if CIStatus.retired in (queda.status, sobra.status):
        raise error(409, "ci_ya_retirado")
    db.flush()
    _mover_referencias(db, queda, sobra)
    _limpiar_relaciones(db, queda)
    antes, sobra.status = sobra.status, CIStatus.retired
    actor = getattr(usuario, "id", None)
    anotar(db, sobra, "updated", "status", antes, CIStatus.retired, actor_id=actor,
           clave="historial.ci_fusionado_en", params={"ci": f"{queda.code} · {queda.name}"})
    anotar(db, queda, "updated", None, None, None, actor_id=actor,
           clave="historial.ci_absorbe", params={"ci": f"{sobra.code} · {sobra.name}"})
    db.flush()


def fusionar_por_id(db: Session, usuario, queda_id: str, sobra_id: str) -> dict:
    from app.services.service_desk.cmdb_service import get_scoped_ci_or_404
    queda, sobra = (get_scoped_ci_or_404(db, usuario, i) for i in (queda_id, sobra_id))
    fusionar(db, queda, sobra, usuario)
    db.commit()
    return {"id": queda.id, "code": queda.code, "name": queda.name}
