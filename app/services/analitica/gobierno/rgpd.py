"""RGPD del motor analítico: copia (art. 15/20) y supresión (art. 17) de una persona (docs/MOTOR_ANALITICO.md §7).

Datos personales: sus conversaciones, sus preguntas (el texto puede llevar datos) y sus
valoraciones. Los recibos guardan la HUELLA de los datos, nunca filas, y se van con su
pregunta (cascada). La capa semántica y las métricas son configuración: no se tocan,
salvo que `propietario_id`/`creada_por`/`certificada_por` apuntan a la ficha ya
seudonimizada (claves ajenas `SET NULL` si se borra).

- `copia`: todo lo suyo, en todas sus empresas (o en una).
- `suprimir`: borra conversaciones (con sus preguntas y recibos), preguntas sueltas y
  valoraciones; lo que está bajo bloqueo legal (tipos `analitica_conversaciones`,
  `analitica_preguntas`, `analitica_valoraciones`) se queda ANONIMIZADO (`user_id` a NULL)
  y se cuenta en `held`. Se llama desde `supresion_service.suprimir_persona` y no confirma.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.analitica import AnaliticaConversacion, AnaliticaPregunta, AnaliticaValoracion


def _texto_de_respuesta(raw) -> Optional[str]:
    from app.services.analitica.ajustes import cargar
    datos = cargar(raw, None)
    if isinstance(datos, dict):
        return datos.get("texto") or (datos.get("error") or {}).get("codigo")
    return raw


def copia(db: Session, user_id: str, org: Optional[str] = None) -> dict:
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        def _q(M):
            q = db.query(M).filter(M.user_id == user_id)
            return q.filter(M.organization_id == org) if org else q
        conversaciones = _q(AnaliticaConversacion).order_by(AnaliticaConversacion.created_at).all()
        preguntas = _q(AnaliticaPregunta).order_by(AnaliticaPregunta.created_at).all()
        valoraciones = _q(AnaliticaValoracion).order_by(AnaliticaValoracion.created_at).all()
    return {
        "analytics_conversations": [{"id": c.id, "title": c.titulo, "channel": c.canal,
                                     "created_at": str(c.created_at)[:19] if c.created_at else None}
                                    for c in conversaciones],
        "analytics_questions": [{"id": p.id, "conversation_id": p.conversacion_id, "question": p.pregunta,
                                 "mode": p.modo, "metric": p.metrica_clave, "status": p.estado, "rows": p.filas,
                                 # F2: el texto de la respuesta (o la aclaración) que se le dio; nunca filas.
                                 "answer": _texto_de_respuesta(p.respuesta), "language": p.idioma,
                                 "engine": p.motor, "created_at": str(p.created_at)[:19] if p.created_at else None}
                                for p in preguntas],
        "analytics_feedback": [{"question_id": v.pregunta_id, "value": v.valor, "comment": v.comentario,
                                "created_at": str(v.created_at)[:19] if v.created_at else None}
                               for v in valoraciones],
    }


def suprimir(db: Session, user) -> dict:
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.db.session import sin_filtro_de_tenant
    informe = {"conversaciones": 0, "preguntas": 0, "valoraciones": 0, "held": 0}
    bloqueos: dict = {}

    def bloqueado(clave: str, obj) -> bool:
        org = obj.organization_id
        if org not in bloqueos:
            bloqueos[org] = bloqueos_activos(db, org)
        return _bloqueo_de(clave, obj, bloqueos[org]) is not None

    with sin_filtro_de_tenant(db):
        for v in db.query(AnaliticaValoracion).filter(AnaliticaValoracion.user_id == user.id).all():
            if bloqueado("analitica_valoraciones", v):
                v.user_id, v.comentario = None, None
                informe["held"] += 1
            else:
                db.delete(v)
                informe["valoraciones"] += 1
        conversaciones = db.query(AnaliticaConversacion).filter(AnaliticaConversacion.user_id == user.id).all()
        retenidas = set()
        for c in conversaciones:
            preguntas = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.conversacion_id == c.id).all()
            if bloqueado("analitica_conversaciones", c) or any(bloqueado("analitica_preguntas", p) for p in preguntas):
                c.user_id = None
                for p in preguntas:
                    p.user_id = None
                retenidas.add(c.id)
                informe["held"] += 1
            else:
                db.delete(c)
                informe["conversaciones"] += 1
        db.flush()
        for p in db.query(AnaliticaPregunta).filter(AnaliticaPregunta.user_id == user.id).all():
            if p.conversacion_id in retenidas or bloqueado("analitica_preguntas", p):
                p.user_id = None
                informe["held"] += 1
            else:
                db.delete(p)
                informe["preguntas"] += 1
        db.flush()
    return informe
