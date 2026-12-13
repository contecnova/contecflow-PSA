"""Lo que prepara el equipo para el portal de valor de una cuenta (PENDIENTE 76; FDE → pestaña «Portal»).

Con la capacidad `fde.trabajo` y acceso a la cuenta (`fde.comun.exigir_cuenta`, como el resto del FDE):

- **mantenimientos** que verá el cliente (`maintenance_windows` con `visible_en_portal`, impacto y nota en lenguaje
  de negocio), del cliente o de uno de sus despliegues;
- **riesgos** que se enseñan y con qué texto (`risks.visible_en_portal` + `descripcion_cliente`; nunca el interno);
- **demo** de cada entrega (`deliverables.demo_url`, solo http/https).

Los informes y las aprobaciones tienen su propio servicio (`informes.py`, `aprobaciones.py`). Todo cambio, a la cadena
HMAC.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.core.codigos_de_error import error
from app.services.audit import audit_log
from app.services.portal_valor import comun


def _cuenta(db, user, client_id: str):
    from app.services.fde.comun import exigir_cuenta
    return exigir_cuenta(db, user, client_id)


def _proyectos(db, org: str, client_id: str) -> dict:
    from app.models.project import Project
    return {p.id: p for p in db.query(Project).filter(Project.organization_id == org, Project.client_id == client_id)}


def _aware(d: Optional[datetime]) -> Optional[datetime]:
    return d.replace(tzinfo=timezone.utc) if d is not None and d.tzinfo is None else d


def vista(db, user, client_id: str) -> dict:
    """Mantenimientos, riesgos y entregas de la cuenta, con lo que ve el cliente de cada uno."""
    from app.models.cab import MaintenanceWindow as W
    from app.models.fde import ClienteDespliegue as D
    from app.models.pipeline import Risk
    from app.models.resources import Deliverable as E
    from app.services.risk_scoring import risk_level, risk_score
    org = user.organization_id
    _cuenta(db, user, client_id)
    proyectos = _proyectos(db, org, client_id)
    despliegues = db.query(D).filter(D.organization_id == org, D.client_id == client_id).order_by(D.codigo).all()
    nombres = {d.id: f"{d.codigo} · {d.nombre}" for d in despliegues}
    ventanas = (db.query(W).filter(W.organization_id == org, (W.client_id == client_id) | W.despliegue_id.in_(
        list(nombres) or [""])).order_by(W.start_dt.desc()).limit(100).all())
    riesgos = (db.query(Risk).filter(Risk.organization_id == org, Risk.project_id.in_(list(proyectos) or [""]),
                                     Risk.is_active.isnot(False)).order_by(Risk.code).all())
    entregas = (db.query(E).filter(E.organization_id == org, E.project_id.in_(list(proyectos) or [""]))
                .order_by(E.planned_date, E.code).all())

    def proyecto(pid):
        p = proyectos.get(pid)
        return {"codigo": p.code, "nombre": p.name} if p else None

    return {
        "despliegues": [{"codigo": d.codigo, "nombre": d.nombre} for d in despliegues],
        "mantenimientos": [{"id": w.id, "nombre": w.name, "inicio": comun.iso(w.start_dt), "fin": comun.iso(w.end_dt),
                            "despliegue": nombres.get(w.despliegue_id),
                            "despliegue_codigo": next((d.codigo for d in despliegues if d.id == w.despliegue_id), None),
                            "impacto": w.impacto, "nota": w.nota_cliente, "visible": bool(w.visible_en_portal)}
                           for w in ventanas],
        "riesgos": [{"codigo": r.code, "titulo": r.title, "proyecto": proyecto(r.project_id),
                     "nivel": risk_level(r.risk_score if r.risk_score is not None else risk_score(
                         getattr(r.probability, "value", r.probability), getattr(r.impact, "value", r.impact))),
                     "estado": getattr(r.status, "value", r.status), "visible": bool(r.visible_en_portal),
                     "descripcion_cliente": r.descripcion_cliente} for r in riesgos],
        "entregas": [{"codigo": e.code, "nombre": e.name, "proyecto": proyecto(e.project_id),
                      "estado": getattr(e.status, "value", e.status), "fecha": comun.iso(e.planned_date),
                      "demo_url": e.demo_url} for e in entregas],
    }


def guardar_mantenimiento(db, user, client_id: str, datos: dict, ident: Optional[str] = None) -> dict:
    from app.models.cab import MaintenanceWindow as W
    from app.models.fde import ClienteDespliegue as D
    from app.models.portal_valor import IMPACTOS_DE_MANTENIMIENTO
    org = user.organization_id
    _cuenta(db, user, client_id)
    inicio, fin = _aware(datos["inicio"]), _aware(datos["fin"])
    if fin <= inicio:
        raise error(422, "valor_no_valido", campo="fin")
    if datos.get("impacto") and datos["impacto"] not in IMPACTOS_DE_MANTENIMIENTO:
        raise error(422, "valor_no_valido", campo="impacto")
    despliegue_id = None
    if datos.get("despliegue"):
        d = db.query(D).filter(D.organization_id == org, D.client_id == client_id,
                               D.codigo == datos["despliegue"]).first()
        if d is None:
            raise error(404, "no_encontrado", que="despliegue")
        despliegue_id = d.id
    if ident:
        w = db.query(W).filter(W.organization_id == org, W.id == ident).first()
        if w is None or (w.client_id != client_id and w.despliegue_id not in {
                i for (i,) in db.query(D.id).filter(D.organization_id == org, D.client_id == client_id)}):
            raise error(404, "no_encontrado", que="ventana_de_mantenimiento")
        antes = {"nombre": w.name, "inicio": comun.iso(w.start_dt), "fin": comun.iso(w.end_dt),
                 "visible": w.visible_en_portal}
    else:
        w = W(organization_id=org, created_by=user.id, environment="production")
        db.add(w)
        antes = None
    w.name, w.start_dt, w.end_dt = datos["nombre"].strip(), inicio, fin
    w.client_id, w.despliegue_id = client_id, despliegue_id
    w.impacto, w.nota_cliente = datos.get("impacto") or None, (datos.get("nota") or "").strip() or None
    w.visible_en_portal = bool(datos.get("visible", True))
    db.flush()
    audit_log(db, user, "update" if antes else "create", "maintenance_windows", w.id, w.name, old_values=antes,
              new_values={"nombre": w.name, "inicio": comun.iso(w.start_dt), "fin": comun.iso(w.end_dt),
                          "impacto": w.impacto, "visible": w.visible_en_portal, "portal": True})
    db.commit()
    return vista(db, user, client_id)


def riesgo_en_portal(db, user, client_id: str, proyecto: str, codigo: str, visible: bool,
                     descripcion: Optional[str]) -> dict:
    from app.models.pipeline import Risk
    org = user.organization_id
    _cuenta(db, user, client_id)
    pids = {p.id for p in _proyectos(db, org, client_id).values() if p.code == proyecto}
    r = db.query(Risk).filter(Risk.organization_id == org, Risk.project_id.in_(pids or {""}), Risk.code == codigo).first()
    if r is None:
        raise error(404, "no_encontrado", que="riesgo")
    texto = (descripcion or "").strip() or None
    if visible and not texto:
        raise error(422, "campo_obligatorio", campo="descripcion_cliente")
    antes = {"visible": r.visible_en_portal, "descripcion_cliente": r.descripcion_cliente}
    r.visible_en_portal, r.descripcion_cliente = bool(visible), texto
    audit_log(db, user, "update", "risks", r.id, f"{r.code} · {r.title}", old_values=antes,
              new_values={"visible": r.visible_en_portal, "descripcion_cliente": texto, "portal": True})
    db.commit()
    return vista(db, user, client_id)


def demo_de_entrega(db, user, client_id: str, proyecto: str, codigo: str, url: Optional[str]) -> dict:
    from app.models.resources import Deliverable as E
    org = user.organization_id
    _cuenta(db, user, client_id)
    pids = {p.id for p in _proyectos(db, org, client_id).values() if p.code == proyecto}
    e = db.query(E).filter(E.organization_id == org, E.project_id.in_(pids or {""}), E.code == codigo).first()
    if e is None:
        raise error(404, "no_encontrado", que="entregable")
    url = (url or "").strip() or None
    if url and not url.lower().startswith(("https://", "http://")):
        raise error(422, "valor_no_valido", campo="demo_url")
    antes = e.demo_url
    e.demo_url = url
    audit_log(db, user, "update", "deliverables", e.id, f"{e.code} · {e.name}", old_values={"demo_url": antes},
              new_values={"demo_url": url, "portal": True})
    db.commit()
    return vista(db, user, client_id)
