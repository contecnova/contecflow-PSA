"""Busquedas guardadas y sugerencias de mencion.

Parte de `app.services.collaboration.workspaces` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from app.db.buscar_texto import contiene, escapar_like
from typing import Optional
from sqlalchemy import or_, func
from sqlalchemy.orm import Session
from app.models.collaboration import CollaborationChannel, CollaborationTeamMember
from app.core.timeutil import utcnow
from app.models.user import User
from app.services.collaboration._permissions import _org
from app.core.codigos_de_error import error


# ── Busquedas guardadas ──────────────────────────────────────────────────────
# D-20 (docs/propuestas/DUPLICADOS.md, 30-11-2026, migración 229): las búsquedas guardadas del
# chat son filas de `saved_filters` (la tabla única de vistas guardadas) con `entity_type =
# "colaboracion"`; antes, `collaboration_saved_searches` (copiada con los mismos ids). El
# texto va en `nql_query`; la consulta interpretada, la fijación y el uso, en `config`
# (`parsed`, `is_pinned`, `use_count`, `last_used_at`). Son siempre privadas (`is_shared`
# falso). Misma API y misma respuesta que antes.

def _busquedas(db: Session, user):
    from app.models.epics import SavedFilter
    from app.services.vistas_guardadas import AMBITO_COLABORACION
    return db.query(SavedFilter).filter(
        SavedFilter.entity_type == AMBITO_COLABORACION,
        SavedFilter.created_by == user.id,
        SavedFilter.is_active.is_(True),
    )


def list_saved_searches(db: Session, user) -> list[dict]:
    """Las busquedas guardadas: primero las fijadas, luego por uso reciente."""
    from app.services.vistas_guardadas import config_de
    salida = []
    filas = _busquedas(db, user).all()
    # Por último uso (las nunca usadas, «» , al final) y, estable, las fijadas delante.
    filas.sort(key=lambda r: str(config_de(r).get("last_used_at") or ""), reverse=True)
    filas.sort(key=lambda r: not config_de(r).get("is_pinned"))
    for r in filas:
        cfg = config_de(r)
        salida.append({
            "id": r.id, "name": r.name, "query": r.nql_query,
            "parsed": cfg.get("parsed") or {}, "is_pinned": bool(cfg.get("is_pinned")),
            "use_count": int(cfg.get("use_count") or 0), "last_used_at": cfg.get("last_used_at"),
        })
    return salida


def save_search(db: Session, user, *, name: str, query: str, is_pinned: bool) -> dict:
    from app.models.epics import SavedFilter
    from app.services.collaboration._search_query import parse as parse_query
    from app.services.vistas_guardadas import AMBITO_COLABORACION, poner_config

    name = (name or "").strip()
    query = (query or "").strip()
    if not name or not query:
        raise error(400, "nombre_y_consulta_obligatorios", detail="name + query requeridos")
    parsed = parse_query(query).to_dict()
    fila = SavedFilter(
        organization_id=_org(user), created_by=user.id, entity_type=AMBITO_COLABORACION,
        name=name[:120], nql_query=query[:500], is_shared=False, is_active=True,
    )
    poner_config(fila, {"parsed": parsed, "is_pinned": bool(is_pinned), "use_count": 0, "last_used_at": None})
    db.add(fila)
    db.commit()
    return {"id": fila.id, "name": fila.name, "query": fila.nql_query, "parsed": parsed}


def delete_saved_search(db: Session, user, saved_id: str) -> None:
    """Borra una busqueda guardada del usuario (borrado físico, como antes).

    No lanza si no existe: borrar dos veces lo mismo no es un error, y el
    endpoint ya se comportaba asi.
    """
    from app.models.epics import SavedFilter
    fila = _busquedas(db, user).filter(SavedFilter.id == saved_id).first()
    if fila:
        db.delete(fila)
        db.commit()


def registrar_uso_de_busqueda(db: Session, user, saved_id: str) -> str:
    """Suma un uso a la busqueda guardada y devuelve su texto de consulta."""
    from app.models.epics import SavedFilter
    from app.services.vistas_guardadas import config_de, poner_config
    fila = _busquedas(db, user).filter(SavedFilter.id == saved_id).first()
    if not fila:
        raise error(404, "no_encontrado_generico", detail="No encontrada")
    cfg = config_de(fila)
    cfg["use_count"] = int(cfg.get("use_count") or 0) + 1
    cfg["last_used_at"] = utcnow().isoformat()
    poner_config(fila, cfg)
    db.commit()
    return fila.nql_query


# ── Sugerencias de mencion ───────────────────────────────────────────────────

#: Cuantos usuarios se traen de base antes de filtrar por pertenencia al canal.
#: Se piden mas de los que se devuelven porque el filtro por miembros del equipo
#: se aplica en memoria: si se pidieran justo `limit`, un canal pequeño dentro de
#: una organizacion grande devolveria menos sugerencias de las que hay.
_CANDIDATOS_A_MENCIONAR = 50

#: Los tres grupos especiales, con su etiqueta. Se ofrecen cuando lo que se ha
#: escrito es prefijo de su nombre.
GRUPOS_DE_MENCION = (
    ("here", "@here · personas online"),
    ("channel", "@channel · todo el canal"),
    ("everyone", "@everyone · toda la conversación"),
)


def mention_suggestions(
    db: Session, user, *, q: str = "", conversation_id: Optional[str] = None,
    limit: int = 8,
) -> dict:
    """Usuarios mencionables y grupos especiales.

    Si se pasa `conversation_id` y es un canal, las sugerencias se limitan a los
    miembros de su equipo. Y **se excluye a quien pregunta**: nadie se menciona a
    si mismo.
    """
    org = _org(user)
    ids_permitidos: Optional[set] = None
    if conversation_id:
        ch = (
            db.query(CollaborationChannel)
            .filter(CollaborationChannel.conversation_id == conversation_id)
            .first()
        )
        if ch:
            ids_permitidos = {
                r[0] for r in db.query(CollaborationTeamMember.user_id).filter(
                    CollaborationTeamMember.team_id == ch.team_id
                ).all()
            }

    from app.services import politica_de_visibilidad as _vis
    # Segunda auditoría 2026-11: el subcontratado solo menciona a la gente de
    # sus proyectos, y sin ver su correo.
    consulta = _vis.acotar_personas(db.query(User).filter(User.organization_id == org), db, user)
    ve_contacto = _vis.ve_contacto_ajeno(user)
    if q:
        ql = q.lstrip("@").lower()
        consulta = consulta.filter(or_(
            func.lower(User.username).like(f"{escapar_like(ql)}%", escape="\\"),
            contiene(User.full_name, ql),
            *([func.lower(User.email).like(f"{escapar_like(ql)}%", escape="\\")] if ve_contacto else []),
        ))
    filas = consulta.limit(_CANDIDATOS_A_MENCIONAR).all()
    if ids_permitidos is not None:
        filas = [u for u in filas if u.id in ids_permitidos]
    filas = [u for u in filas if u.id != user.id]

    usuarios = [
        {
            "id": u.id,
            "username": getattr(u, "username", None),
            "full_name": getattr(u, "full_name", None) or getattr(u, "username", None),
            "email": u.email if ve_contacto else None,
        }
        for u in filas[:limit]
    ]
    qm = (q or "").lstrip("@").lower()
    grupos = [
        {"id": tag, "username": tag, "full_name": label, "is_group": True}
        for tag, label in GRUPOS_DE_MENCION
        if not qm or tag.startswith(qm)
    ]
    return {"users": usuarios, "groups": grupos}


# ── Busqueda global ──────────────────────────────────────────────────────────

#: Tope de resultados de una busqueda guardada. Tiene su propia constante y no
#: reusa `MAX_NOTIFICACIONES` aunque hoy valgan lo mismo: son dos limites de
#: cosas distintas, y compartir la constante haria que cambiar el tope del buzon
#: cambiara en silencio el de las busquedas.
MAX_RESULTADOS_DE_BUSQUEDA = 200
