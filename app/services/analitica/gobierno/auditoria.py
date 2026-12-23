"""Auditoría de preguntas y respuestas del motor analítico (docs/MOTOR_ANALITICO.md §7).

Cada consulta (compilada, calculada o SQL libre), con éxito o RECHAZADA por la política,
deja:
- una fila en `analitica_preguntas` (pregunta, modo, SQL, métrica y versión, motor,
  motivo del motor, frescura, alcance, filas, estado, motivo del rechazo, ms);
- un evento en el registro de auditoría encadenado (`audit_logs`: `analitica.consultar`,
  `analitica.preguntar` o `analitica.rechazo`), cuyo `seq` y huella van en el recibo;
- si hubo respuesta, su recibo firmado (`analitica_recibos`), con la huella de los datos
  y nunca filas.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.analitica import AnaliticaPregunta, AnaliticaRecibo
from app.services.analitica.ajustes import volcar
from app.services.analitica.ajustes import cargar
from app.services.analitica.salida import recibos
from datetime import datetime


def registrar(db: Session, usuario, org: str, *, canal: str, pregunta: str, modo: str, sql: Optional[str] = None,
              plan: Optional[dict] = None, metrica: Optional[dict] = None, decision: Optional[dict] = None,
              alcance: Optional[dict] = None, columnas: Optional[list] = None, filas: Optional[list] = None,
              estado: str = "ok", motivo_rechazo: Optional[str] = None, ms: Optional[int] = None,
              conversacion_id: Optional[str] = None, idioma: Optional[str] = None,
              con_recibo: bool = True, evento: Optional[str] = None,
              extra: Optional[dict] = None) -> tuple[AnaliticaPregunta, Optional[AnaliticaRecibo]]:
    """Guarda la pregunta, el evento encadenado y (si hay respuesta) el recibo firmado. No confirma."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    fila = AnaliticaPregunta(
        organization_id=org, conversacion_id=conversacion_id, user_id=getattr(usuario, "id", None), canal=canal,
        pregunta=(pregunta or "")[:20000], modo=modo, plan=volcar(plan), sql=sql,
        metrica_clave=(metrica or {}).get("clave"), metrica_version=(metrica or {}).get("version"),
        motor=(decision or {}).get("motor"), motivo_motor=(decision or {}).get("motivo"),
        alcance=volcar(alcance), filas=len(filas) if filas is not None else None, estado=estado,
        motivo_rechazo=(motivo_rechazo or None) and str(motivo_rechazo)[:2000], ms=ms, idioma=idioma)
    frescura = (decision or {}).get("frescura")
    if frescura:
        try:
            fila.frescura = datetime.fromisoformat(frescura)
        except ValueError:
            fila.frescura = None
    db.add(fila)
    db.flush()
    if getattr(usuario, "es_sistema", False):
        # 24-11-2026: ejecución de un proceso sin persona (gobierno/sistema.py): se dice quién.
        extra = {**(extra or {}), "identidad": "sistema", "proceso": usuario.proceso}
    evento = evento or {"rechazada": "analitica.rechazo", "error": "analitica.error"}.get(
        estado, "analitica.preguntar" if modo == "sql" else "analitica.consultar")
    entrada = audit_log(db, usuario, "REJECT" if estado == "rechazada" else "QUERY", "analitica_preguntas", fila.id,
                        (metrica or {}).get("clave") or modo,
                        metadata={"evento": evento, "motor": fila.motor, "motivo_motor": fila.motivo_motor,
                                  "metrica": fila.metrica_clave, "version": fila.metrica_version,
                                  "filas": fila.filas, "rechazo": fila.motivo_rechazo, "canal": canal,
                                  "conversacion_id": conversacion_id, "estado": estado, **(extra or {})})
    db.flush()
    recibo = None
    if con_recibo and estado in ("ok", "vacio"):
        payload = recibos.construir(
            org_id=org, usuario_id=getattr(usuario, "id", None), pregunta=fila.pregunta, modo=modo, sql=sql,
            decision=decision, alcance=alcance, columnas=list(columnas or []), filas=list(filas or []),
            metrica=metrica, auditoria={"seq": getattr(entrada, "seq", None),
                                        "entry_hash": getattr(entrada, "entry_hash", None)})
        firma, kid = recibos.firmar(payload)
        recibo = AnaliticaRecibo(organization_id=org, pregunta_id=fila.id, payload=volcar(payload), firma=firma,
                                 kid=kid, formato=recibos.FORMATO, huella_datos=payload["resultado"]["sha256"])
        db.add(recibo)
        db.flush()
        fila.recibo_id = recibo.id
    return fila, recibo


def serializar_pregunta(p: AnaliticaPregunta) -> dict[str, Any]:
    return {"id": p.id, "user_id": p.user_id, "canal": p.canal, "pregunta": p.pregunta, "modo": p.modo,
            "sql": p.sql, "metrica": p.metrica_clave, "version": p.metrica_version, "motor": p.motor,
            "motivo_motor": p.motivo_motor, "frescura": p.frescura.isoformat() if p.frescura else None,
            "alcance": cargar(p.alcance, {}), "filas": p.filas, "estado": p.estado, "motivo_rechazo": p.motivo_rechazo,
            "ms": p.ms, "recibo_id": p.recibo_id, "created_at": p.created_at.isoformat() if p.created_at else None,
            # F2: turno de conversación (lenguaje natural)
            "conversacion_id": p.conversacion_id, "confianza": p.confianza, "tokens": p.tokens, "coste": p.coste,
            "idioma": p.idioma, "turno": p.respuesta is not None}


def listar(db: Session, org: str, *, usuario_id: Optional[str] = None, estado: Optional[str] = None,
           metrica: Optional[str] = None, page: int = 1, page_size: int = 50) -> dict:
    q = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org)
    if usuario_id:
        q = q.filter(AnaliticaPregunta.user_id == usuario_id)
    if estado:
        q = q.filter(AnaliticaPregunta.estado == estado)
    if metrica:
        q = q.filter(AnaliticaPregunta.metrica_clave == metrica)
    total = q.count()
    filas = q.order_by(AnaliticaPregunta.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [serializar_pregunta(p) for p in filas], "total": total, "page": page, "page_size": page_size}
