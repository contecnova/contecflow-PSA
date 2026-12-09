"""RGPD de la colaboración de paneles de BI: comentarios y reacciones (30-11-2026, F5b).

Docs: docs/MOTOR_ANALITICO.md §17.6. Cierra el hueco anotado en §15.8: el borrado y la copia de una
persona no recorrían lo que escribió o marcó en los paneles.

- **Comentarios** (`dashboard_comments` y, si quedan, los del JSON heredado `bi.phase1.comments`):
  la copia lleva los que escribió (panel, elemento, texto, fecha, resuelto); el borrado tacha el texto
  y el nombre (`[ERASED]`) y quita el autor. El comentario se queda como hueco en el hilo (las respuestas
  de otros siguen teniendo sentido). Si alguien lo resolvió poniendo su nombre, también se tacha.
- **Reacciones** (`bi.collab.reactions`, JSON por empresa con ids de persona): la copia lleva sus
  reacciones (objetivo y emoji); el borrado quita su id y la reacción que se queda sin personas.

Bloqueo legal: `suprimir_persona` ya para con 409 antes de tocar nada si hay uno activo sobre la persona;
un comentario bajo bloqueo de su tabla se anonimiza (sin autor) pero conserva el texto. No confirma
(lo hace quien llama).
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.bi_collaboration import DashboardComment
from app.models.settings import AppSetting

logger = logging.getLogger(__name__)

CLAVE_COMENTARIOS_JSON = "bi.phase1.comments"
CLAVE_REACCIONES = "bi.collab.reactions"
BORRADO = "[ERASED]"


def _filas_json(db: Session, clave: str) -> list[AppSetting]:
    return db.query(AppSetting).filter(AppSetting.key == clave).all()


def _cargar(fila: AppSetting, defecto: Any) -> Any:
    try:
        return json.loads(fila.value) if fila.value else defecto
    except (TypeError, ValueError):
        logger.warning("rgpd paneles: JSON no legible en %s (%s)", fila.key, fila.organization_id)
        return defecto


def _iso(valor) -> Optional[str]:
    return str(valor)[:19] if valor else None


def copia(db: Session, user_id: str) -> dict:
    """Sus comentarios y reacciones en paneles de BI (todas sus empresas)."""
    from app.db.session import sin_filtro_de_tenant
    comentarios: list[dict] = []
    reacciones: list[dict] = []
    with sin_filtro_de_tenant(db):
        for c in (db.query(DashboardComment).filter(DashboardComment.author_id == user_id)
                  .order_by(DashboardComment.created_at).all()):
            comentarios.append({"id": c.id, "dashboard": c.dashboard_key, "widget": c.widget_id,
                                "message": c.message, "resolved": bool(c.resolved), "created_at": _iso(c.created_at)})
        for fila in _filas_json(db, CLAVE_COMENTARIOS_JSON):
            for c in _cargar(fila, []) or []:
                if isinstance(c, dict) and c.get("author_id") == user_id:
                    comentarios.append({"id": c.get("id"), "dashboard": c.get("dashboard_key"),
                                        "widget": c.get("widget_id"), "message": c.get("message"),
                                        "resolved": bool(c.get("resolved")), "created_at": c.get("created_at")})
        for fila in _filas_json(db, CLAVE_REACCIONES):
            for r in (_cargar(fila, {}) or {}).values():
                if isinstance(r, dict) and user_id in (r.get("users") or []):
                    reacciones.append({"target_type": r.get("target_type"), "target_id": r.get("target_id"),
                                       "emoji": r.get("emoji")})
    return {"dashboard_comments": comentarios, "dashboard_reactions": reacciones}


def _empresas_de_la_persona(db: Session, user) -> set:
    """Las empresas de la persona: la de su ficha y las de sus pertenencias (sin vacías)."""
    from app.models.user import UserOrganizationMembership
    suyas = {o for (o,) in db.query(UserOrganizationMembership.organization_id).filter(
        UserOrganizationMembership.user_id == user.id).all()}
    suyas.add(getattr(user, "organization_id", None))
    return {o for o in suyas if o}


def _tachar_comentarios_de_tabla(db: Session, user, nombre: str, suyas: set, informe: dict) -> None:
    """`dashboard_comments`: tacha texto y autor (bajo bloqueo legal solo quita el autor) y el «resuelto por»."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    bloqueos: dict = {}

    def bloqueado(obj) -> bool:
        org = obj.organization_id
        if org not in bloqueos:
            bloqueos[org] = bloqueos_activos(db, org)
        return _bloqueo_de("dashboard_comments", obj, bloqueos[org]) is not None

    for c in db.query(DashboardComment).filter(DashboardComment.author_id == user.id).all():
        retenido = bloqueado(c)   # antes de quitar el autor: un bloqueo puede ser por `author_id`
        c.author_id, c.author_name = None, BORRADO
        if retenido:
            informe["held"] += 1
        else:
            c.message = BORRADO
            informe["comentarios"] += 1
    if nombre:
        for c in db.query(DashboardComment).filter(DashboardComment.resolved_by == nombre,
                                                   DashboardComment.organization_id.in_(suyas or [""])).all():
            c.resolved_by = BORRADO


def _tachar_comentario_json(c, user_id: str, nombre: str, de_la_persona: bool, informe: dict) -> bool:
    """Tacha un comentario del JSON heredado si es suyo o lo resolvió ella. Devuelve si cambió."""
    if not isinstance(c, dict):
        return False
    if c.get("author_id") == user_id:
        c.update(author_id=None, author_name=BORRADO, message=BORRADO)
        informe["comentarios"] += 1
        return True
    if nombre and c.get("resolved_by") == nombre and de_la_persona:
        c["resolved_by"] = BORRADO
        return True
    return False


def _tachar_comentarios_json(db: Session, user, nombre: str, suyas: set, informe: dict) -> None:
    """Comentarios del JSON heredado `bi.phase1.comments`."""
    for fila in _filas_json(db, CLAVE_COMENTARIOS_JSON):
        filas = _cargar(fila, [])
        cambiado = False
        for c in filas if isinstance(filas, list) else []:
            if _tachar_comentario_json(c, user.id, nombre, fila.organization_id in suyas, informe):
                cambiado = True
        if cambiado:
            fila.value = json.dumps(filas, ensure_ascii=False, separators=(",", ":"))


def _quitar_reacciones(db: Session, user, informe: dict) -> None:
    """Quita su id de cada reacción y la reacción que se queda sin personas."""
    for fila in _filas_json(db, CLAVE_REACCIONES):
        todas = _cargar(fila, {})
        if not isinstance(todas, dict):
            continue
        cambiado = False
        for clave in list(todas):
            r = todas[clave]
            usuarios = (r.get("users") or []) if isinstance(r, dict) else []
            if user.id not in usuarios:
                continue
            usuarios = [u for u in usuarios if u != user.id]
            informe["reacciones"] += 1
            cambiado = True
            if usuarios:
                r["users"], r["count"] = usuarios, len(usuarios)
            else:
                todas.pop(clave)
        if cambiado:
            fila.value = json.dumps(todas, ensure_ascii=False, separators=(",", ":"))


def suprimir(db: Session, user) -> dict:
    """Tacha sus comentarios de panel y quita sus reacciones. No confirma."""
    from app.db.session import sin_filtro_de_tenant
    informe = {"comentarios": 0, "reacciones": 0, "held": 0}
    nombre = (user.full_name or "").strip()
    with sin_filtro_de_tenant(db):
        # 01-12-2026 (línea base multitenant): «resuelto por» guarda un NOMBRE, no un id. Se tacha solo en
        # las empresas de la persona (ficha y pertenencias); antes, sin filtro, se tachaba también el de
        # un homónimo de otra empresa.
        suyas = _empresas_de_la_persona(db, user)
        _tachar_comentarios_de_tabla(db, user, nombre, suyas, informe)
        _tachar_comentarios_json(db, user, nombre, suyas, informe)
        _quitar_reacciones(db, user, informe)
        db.flush()
    return informe
