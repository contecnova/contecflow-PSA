"""Conversaciones con memoria (`analitica_conversaciones`, docs/MOTOR_ANALITICO.md §11.6).

Una conversación es de UNA persona en UNA empresa: toda lectura filtra por
`organization_id` y por `user_id` (además del filtro de `TenantSession`). Pedir la de
otra persona u otra empresa da 404 (no se confirma que exista).

Turnos: las filas de `analitica_preguntas` de la conversación con `respuesta` no nula (la
fila final de cada pregunta). La memoria que ve el modelo son los últimos
`ANALITICA_MEMORIA_TURNOS` turnos: pregunta, resumen de la respuesta y plan (métrica y
filtros, o SQL del modelo), para entender seguimientos («¿y por cliente?») y respuestas a
una aclaración.

Borrar respeta el bloqueo legal (la conversación o cualquiera de sus preguntas): 409.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.analitica import AnaliticaConversacion, AnaliticaPregunta
from app.services.analitica.ajustes import cargar
from app.core.codigos_de_error import error
from app.db.bloqueo_legal import BloqueoLegalActivo, _bloqueo_de, bloqueos_activos
from app.models.analitica import AnaliticaRecibo, AnaliticaValoracion

CANALES_DE_CONVERSACION = ("pantalla", "nexus", "mcp", "informe", "api")


def _no_encontrada():
    return error(404, "analitica_conversacion_no_encontrada")


def obtener(db: Session, usuario, org: str, conversacion_id: str) -> AnaliticaConversacion:
    c = db.query(AnaliticaConversacion).filter(
        AnaliticaConversacion.organization_id == org, AnaliticaConversacion.id == conversacion_id,
        AnaliticaConversacion.user_id == usuario.id).first()
    if c is None:
        raise _no_encontrada()
    return c


def crear(db: Session, usuario, org: str, *, titulo: str = "", canal: str = "pantalla",
          idioma: Optional[str] = None) -> AnaliticaConversacion:
    if canal not in CANALES_DE_CONVERSACION:
        canal = "api"
    c = AnaliticaConversacion(organization_id=org, user_id=usuario.id, titulo=(titulo or "").strip()[:200],
                              canal=canal, idioma=idioma)
    db.add(c)
    db.flush()
    return c


def tocar(c: AnaliticaConversacion, pregunta: str) -> None:
    if not c.titulo:
        c.titulo = " ".join((pregunta or "").split())[:200]
    c.updated_at = datetime.now(timezone.utc)


def serializar(c: AnaliticaConversacion, turnos: Optional[list] = None) -> dict:
    datos = {"id": c.id, "titulo": c.titulo, "canal": c.canal, "idioma": c.idioma,
             "created_at": c.created_at.isoformat() if c.created_at else None,
             "updated_at": c.updated_at.isoformat() if c.updated_at else None}
    if turnos is not None:
        datos["turnos"] = turnos
    return datos


def listar(db: Session, usuario, org: str, page: int = 1, page_size: int = 30) -> dict:
    q = db.query(AnaliticaConversacion).filter(AnaliticaConversacion.organization_id == org,
                                               AnaliticaConversacion.user_id == usuario.id)
    total = q.count()
    filas = (q.order_by(AnaliticaConversacion.updated_at.desc(), AnaliticaConversacion.created_at.desc())
             .offset((page - 1) * page_size).limit(page_size).all())
    return {"items": [serializar(c) for c in filas], "total": total, "page": page, "page_size": page_size}


def _turnos(db: Session, org: str, conversacion_id: str, ultimos: Optional[int] = None) -> list[AnaliticaPregunta]:
    q = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                           AnaliticaPregunta.conversacion_id == conversacion_id,
                                           AnaliticaPregunta.respuesta.isnot(None))
    if ultimos is not None:
        filas = q.order_by(AnaliticaPregunta.created_at.desc()).limit(max(0, ultimos)).all()
        return list(reversed(filas))
    return q.order_by(AnaliticaPregunta.created_at).all()


def serializar_turno(p: AnaliticaPregunta) -> dict:
    """Un turno para el historial (la respuesta completa se guarda en `respuesta`, JSON)."""
    return {"pregunta_id": p.id, "pregunta": (cargar(p.plan, {}) or {}).get("pregunta_original") or p.pregunta,
            "estado": p.estado, "modo": p.modo, "respuesta": cargar(p.respuesta, {"texto": p.respuesta}),
            "metrica": p.metrica_clave, "version": p.metrica_version, "motor": p.motor,
            "frescura": p.frescura.isoformat() if p.frescura else None, "confianza": p.confianza,
            "grafico": cargar(p.grafico, None), "verificacion": cargar(p.verificacion, None),
            "recibo_id": p.recibo_id, "idioma": p.idioma,
            "created_at": p.created_at.isoformat() if p.created_at else None}


def ver(db: Session, usuario, org: str, conversacion_id: str) -> dict:
    c = obtener(db, usuario, org, conversacion_id)
    return serializar(c, [serializar_turno(p) for p in _turnos(db, org, c.id)])


def memoria(db: Session, org: str, conversacion_id: Optional[str], n: int) -> list[dict]:
    """Los últimos `n` turnos, compactos, para el prompt (sin filas de datos)."""
    if not conversacion_id or n <= 0:
        return []
    salida = []
    for p in _turnos(db, org, conversacion_id, ultimos=n):
        plan = cargar(p.plan, {}) or {}
        respuesta = cargar(p.respuesta, {}) or {}
        texto = respuesta.get("texto") if isinstance(respuesta, dict) else str(respuesta)
        if p.estado == "aclarar" and isinstance(respuesta, dict):
            dudas = [d.get("texto", "") for d in (respuesta.get("aclaracion") or {}).get("preguntas", [])]
            texto = "ACLARACIÓN PEDIDA: " + " | ".join(d for d in dudas if d)
        salida.append({"pregunta": plan.get("pregunta_original") or p.pregunta, "estado": p.estado,
                       "respuesta": (texto or "")[:600], "consulta": plan.get("consulta"),
                       "sql": plan.get("sql_modelo"), "metrica": p.metrica_clave})
    return salida


def historial(db: Session, usuario, org: str, page: int = 1, page_size: int = 30) -> dict:
    """Las preguntas propias (todas las conversaciones), de la más reciente a la más antigua."""
    q = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                           AnaliticaPregunta.user_id == usuario.id,
                                           AnaliticaPregunta.respuesta.isnot(None))
    total = q.count()
    filas = q.order_by(AnaliticaPregunta.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [{**serializar_turno(p), "conversacion_id": p.conversacion_id} for p in filas],
            "total": total, "page": page, "page_size": page_size}


def borrar(db: Session, usuario, org: str, conversacion_id: str) -> None:
    """Borra la conversación con sus preguntas y recibos, salvo bloqueo legal (409)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    c = obtener(db, usuario, org, conversacion_id)
    bloqueos = bloqueos_activos(db, org)
    preguntas = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                                   AnaliticaPregunta.conversacion_id == c.id).all()
    ids = [p.id for p in preguntas]
    valoraciones = db.query(AnaliticaValoracion).filter(AnaliticaValoracion.organization_id == org,
                                                        AnaliticaValoracion.pregunta_id.in_(ids)).all() if ids else []
    # Las preguntas, recibos y valoraciones caerían por la cascada de la base, que no pasa por
    # `before_flush` (el vigilante del bloqueo legal): se mira aquí cada una.
    b = _bloqueo_de("analitica_conversaciones", c, bloqueos)
    for p in preguntas:
        b = b or _bloqueo_de("analitica_preguntas", p, bloqueos)
    for v in valoraciones:
        b = b or _bloqueo_de("analitica_valoraciones", v, bloqueos)
    if b is not None:
        raise BloqueoLegalActivo(b.case_reference)
    audit_log(db, usuario, "DELETE", "analitica_conversaciones", c.id, c.titulo[:80] if c.titulo else c.id,
              metadata={"evento": "analitica.conversacion.borrar", "preguntas": len(ids)})
    if ids:
        # Explícito (y no solo la cascada): SQLite sin `foreign_keys` no la aplica.
        db.query(AnaliticaValoracion).filter(AnaliticaValoracion.organization_id == org,
                                             AnaliticaValoracion.pregunta_id.in_(ids)).delete(synchronize_session=False)
        db.query(AnaliticaRecibo).filter(AnaliticaRecibo.organization_id == org,
                                         AnaliticaRecibo.pregunta_id.in_(ids)).delete(synchronize_session=False)
        db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                           AnaliticaPregunta.id.in_(ids)).delete(synchronize_session=False)
    db.delete(c)
    db.commit()
