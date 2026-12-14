"""Votación de peticiones (PENDIENTE 76, bloque 4; docs/portal/PORTAL_DE_VALOR.md §8).

El cliente ve las peticiones (`feature_requests`) de los proyectos de SU empresa y vota las que le importan (un voto
por usuario del portal y petición; votar otra vez lo quita). Los votos:

- alimentan el **peso de las necesidades de producto** del FDE (`fde.campo.peso`: × (1 + votos × `PORTAL_VOTOS_PESO`));
- cuando la petición se entrega (`done`), cada votante recibe un aviso en la campana del portal (una vez: `avisado_at`);
- se guardan `PORTAL_VOTOS_RETENCION_DIAS` días (dato personal: quién votó); luego se borran (`purgar`), salvo
  bloqueo legal (`app/db/bloqueo_legal.py`, tipo `portal_votos`).

Se identifica la petición por su código (`FR-…`), nunca por su id.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Iterable

from app.core.codigos_de_error import error
from app.services.portal_valor import comun

_OCULTAS = ("rejected",)


def contar(db, org: str, ids: Iterable[str]) -> dict:
    from sqlalchemy import func
    from app.models.portal_valor import VotoDelPortal as V
    ids = [i for i in ids if i]
    if not ids:
        return {}
    return dict(db.query(V.feature_request_id, func.count(V.id)).filter(
        V.organization_id == org, V.feature_request_id.in_(ids)).group_by(V.feature_request_id).all())


def _consulta(db, cliente):
    from app.models.client_portal import FeatureRequest as F, FeatureRequestStatus
    client_id = comun.cliente_de(db, cliente)
    proyectos = [p.id for p in comun.proyectos_de_la_empresa(db, cliente.organization_id, client_id)] or [""]
    return db.query(F).filter(F.organization_id == cliente.organization_id, F.project_id.in_(proyectos),
                              F.status.notin_([FeatureRequestStatus(s) for s in _OCULTAS]))


def listar(db, cliente) -> list[dict]:
    from app.models.portal_valor import VotoDelPortal as V
    filas = _consulta(db, cliente).limit(300).all()
    votos = contar(db, cliente.organization_id, [f.id for f in filas])
    mios = {i for (i,) in db.query(V.feature_request_id).filter(V.organization_id == cliente.organization_id,
                                                                V.client_user_id == cliente.id)}
    proyectos = comun.nombres_de_proyectos(db, cliente.organization_id, [f.project_id for f in filas])
    salida = [{"codigo": f.code, "titulo": f.title, "descripcion": (f.description or "")[:400],
               "estado": getattr(f.status, "value", f.status), "prioridad": getattr(f.priority, "value", f.priority),
               "proyecto": proyectos.get(f.project_id), "votos": votos.get(f.id, 0), "mio": f.id in mios,
               "creada": comun.iso(f.submitted_at), "propia": f.client_id == cliente.id} for f in filas]
    return sorted(salida, key=lambda x: (x["estado"] == "done", -x["votos"], x["codigo"]))


def detalle(db, cliente, codigo: str) -> dict:
    """Ficha de la petición `codigo` para el portal: explicación completa, respuesta del equipo y votos.

    Lo ven todos los usuarios de la empresa cliente (como la lista); las horas y el coste estimados, solo quien la
    pidió (`propia`), igual que en «Solicitudes y cambios». Nunca quién la pidió ni quién votó (dato personal).
    """
    from app.models.client_portal import FeatureRequest as F
    from app.models.portal_valor import VotoDelPortal as V
    f = _consulta(db, cliente).filter(F.code == codigo).first()
    if f is None:
        raise error(404, "no_encontrado", que="peticion")
    propia = f.client_id == cliente.id
    mio = db.query(V.id).filter(V.organization_id == cliente.organization_id, V.feature_request_id == f.id,
                                V.client_user_id == cliente.id).first() is not None
    return {"codigo": f.code, "titulo": f.title, "descripcion": f.description or "",
            "justificacion": f.business_justification or "", "area": f.affected_area or "",
            "estado": getattr(f.status, "value", f.status), "prioridad": getattr(f.priority, "value", f.priority),
            "proyecto": comun.nombres_de_proyectos(db, cliente.organization_id, [f.project_id]).get(f.project_id),
            "votos": contar(db, cliente.organization_id, [f.id]).get(f.id, 0), "mio": mio, "propia": propia,
            "creada": comun.iso(f.submitted_at), "actualizada": comun.iso(f.updated_at),
            "respuesta": f.pm_response or "", "semanas_estimadas": f.estimated_delivery_weeks,
            "horas_estimadas": f.estimated_hours if propia else None,
            "coste_estimado": (float(f.estimated_cost) if f.estimated_cost is not None else None) if propia else None}


def votar(db, cliente, codigo: str) -> dict:
    """Pone o quita el voto del usuario del portal en la petición `codigo`."""
    from app.models.client_portal import FeatureRequest as F
    from app.models.portal_valor import VotoDelPortal as V
    f = _consulta(db, cliente).filter(F.code == codigo).first()
    if f is None:
        raise error(404, "no_encontrado", que="peticion")
    if getattr(f.status, "value", f.status) == "done":
        raise error(409, "estado_no_valido_valor", estado="done")
    voto = db.query(V).filter(V.organization_id == cliente.organization_id, V.feature_request_id == f.id,
                              V.client_user_id == cliente.id).first()
    if voto is None:
        db.add(V(organization_id=cliente.organization_id, client_id=comun.cliente_de(db, cliente),
                 feature_request_id=f.id, client_user_id=cliente.id))
        accion = "vote"
    else:
        db.delete(voto)
        accion = "unvote"
    db.flush()
    comun.auditar_cliente(db, cliente, accion, "feature_request", f.id, f.code)
    db.commit()
    return {"codigo": f.code, "votos": contar(db, cliente.organization_id, [f.id]).get(f.id, 0),
            "mio": accion == "vote"}


def avisar_entregadas(db, org: str) -> int:
    """Aviso «ya está disponible» a quien votó una petición ya entregada (una vez por voto)."""
    from app.models.client_portal import ClientUser, FeatureRequest as F, FeatureRequestStatus
    from app.models.portal_valor import VotoDelPortal as V
    from app.services.avisos_del_portal import avisar_al_cliente
    from app.services.textos_de_salida import texto
    filas = (db.query(V, F.title, ClientUser.language).join(F, F.id == V.feature_request_id)
             .join(ClientUser, ClientUser.id == V.client_user_id)
             .filter(V.organization_id == org, V.avisado_at.is_(None), F.status == FeatureRequestStatus.done)
             .limit(1000).all())
    for voto, titulo, idioma in filas:
        avisar_al_cliente(db, organization_id=org, client_user_id=voto.client_user_id,
                          titulo=texto("pv.aviso.voto_hecho", idioma, titulo=titulo), tipo="system",
                          seccion="votaciones")
        voto.avisado_at = comun.ahora()
    return len(filas)


def purgar(db, org: str) -> int:
    """Retención: borra los votos más antiguos que `PORTAL_VOTOS_RETENCION_DIAS` (0 = no borrar)."""
    from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
    from app.models.portal_valor import VotoDelPortal as V
    dias = int(comun.ajustes(db, org).PORTAL_VOTOS_RETENCION_DIAS or 0)
    if dias <= 0:
        return 0
    return int(db.query(V).filter(V.organization_id == org, V.created_at < comun.ahora() - timedelta(days=dias),
                                  ~_condicion_bloqueada("portal_votos", V, bloqueos_activos(db, org)))
               .delete(synchronize_session=False) or 0)
