"""Valoraciones de respuestas (`analitica_valoraciones`, docs/MOTOR_ANALITICO.md §11.7).

+1 o −1 y un comentario opcional, una por persona y pregunta (se sobrescribe). Solo valora
quien hizo la pregunta o quien tiene `analitica.auditar`. Auditado (`analitica.valorar`,
sin el comentario: puede llevar datos personales y vive en su tabla, con retención y RGPD).
Las negativas alimentan el proceso BPM `analytics_question_review` (F6) y, a mano, el banco
de ejemplos (corrección).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.analitica import AnaliticaPregunta, AnaliticaValoracion
from app.core.codigos_de_error import error


def valorar(db: Session, usuario, org: str, pregunta_id: str, valor: int, comentario: Optional[str],
            caps: set) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if valor not in (1, -1):
        raise error(422, "analitica_campo_no_valido", campo="valor")
    p = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                           AnaliticaPregunta.id == pregunta_id).first()
    if p is None or (p.user_id != usuario.id and "analitica.auditar" not in caps):
        raise error(404, "analitica_pregunta_no_encontrada")   # 404: no se confirma que exista
    v = db.query(AnaliticaValoracion).filter(AnaliticaValoracion.organization_id == org,
                                             AnaliticaValoracion.pregunta_id == p.id,
                                             AnaliticaValoracion.user_id == usuario.id).first()
    if v is None:
        v = AnaliticaValoracion(organization_id=org, pregunta_id=p.id, user_id=usuario.id, valor=valor)
        db.add(v)
    v.valor = valor
    v.comentario = (comentario or "").strip()[:2000] or None
    db.flush()
    audit_log(db, usuario, "UPDATE", "analitica_valoraciones", v.id, p.metrica_clave or p.modo,
              metadata={"evento": "analitica.valorar", "pregunta_id": p.id, "valor": valor,
                        "con_comentario": bool(v.comentario)})
    db.commit()
    return {"pregunta_id": p.id, "valor": v.valor, "comentario": v.comentario}


def resumen(db: Session, org: str) -> dict:
    """Recuento de valoraciones de la empresa (para la pantalla de auditoría de F3)."""
    filas = dict(db.query(AnaliticaValoracion.valor, func.count(AnaliticaValoracion.id)).filter(
        AnaliticaValoracion.organization_id == org).group_by(AnaliticaValoracion.valor).all())
    return {"positivas": int(filas.get(1, 0)), "negativas": int(filas.get(-1, 0))}
