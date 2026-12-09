"""PIR: la IA PROPONE respuestas del cuestionario (PENDIENTE 49, 09-12-2026; docs/PIR.md §11).

Opcional por empresa (`pir_configuracion.ia_activada`, migración 281, apagada de fábrica). Solo quien puede editar la
PIR y mientras está abierta. La propuesta usa el servicio común `formularios.ia_respuestas` (bloqueo por uso, regla
D6, `call_ai` con tope de gasto y `AIUsageLog`, rastro en la cadena) con la función `pir` del Hub de IA. No guarda
nada: la persona acepta o edita en la ficha y guarda por `PATCH /pir/{id}` (con `ia`, que deja la decisión en la
cadena).

Contexto que se manda (minimización y RGPD): el origen (cambio o proyecto: referencia, título, descripción, tipo,
riesgo, planes y fechas), los datos de la PIR (resultado, objetivos, marcha atrás, resumen, KPIs, beneficios y la
MEDIA de satisfacción) y las incidencias provocadas. **Sin nombres de personas** (ni responsable, ni participantes,
ni interesados). Las incidencias cuyo solicitante está fuera de la finalidad IA (`rgpd_tratamiento`: limitación o sin
consentimiento) no se mandan, y queda en la cadena cuántas se quitaron.
"""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error

MODULO_IA = "pir"
CLASIFICACION = "interno"
USO = "pir"
_MAX_CAMPO = 3000


def _lista(raw) -> list:
    from app.services.pir.servicio import _json
    v = _json(raw, [])
    return v if isinstance(v, list) else []


def _valor(x):
    return getattr(x, "value", x)


def _corto(v) -> str:
    return str(v or "").strip()[:_MAX_CAMPO]


def _origen(db: Session, pir) -> list[str]:
    from app.services.pir import servicio
    o = servicio._origen(db, pir)
    if o is None:
        return []
    if pir.origen_tipo == "change":
        return [f"Cambio {o.number}: {_corto(o.title)}", f"Tipo: {_valor(o.change_type)} · Riesgo: {_valor(o.risk)} · "
                f"Estado: {_valor(o.status)}", f"Descripción: {_corto(o.description)}",
                f"Plan de implantación: {_corto(o.implementation_plan)}", f"Plan de marcha atrás: {_corto(o.rollback_plan)}",
                f"Plan de pruebas: {_corto(o.test_plan)}", f"Impacto: {_corto(o.impact_description)}",
                f"Inicio/fin previstos: {o.planned_start} → {o.planned_end} · reales: {o.actual_start} → {o.actual_end}",
                f"Parada (min): {o.downtime_minutes or 0}"]
    return [f"Proyecto {getattr(o, 'code', '')}: {_corto(getattr(o, 'name', ''))}",
            f"Estado: {_valor(getattr(o, 'status', None))}", f"Descripción: {_corto(getattr(o, 'description', ''))}"]


def _incidencias(db: Session, usuario, pir) -> list[str]:
    from app.models.service_desk import Ticket
    from app.services import rgpd_tratamiento
    ids = [str(i) for i in _lista(pir.incidencias)]
    if not ids:
        return []
    filas = db.query(Ticket).filter(Ticket.organization_id == pir.organization_id, Ticket.id.in_(ids)).all()
    quedan = [t for t in filas if not rgpd_tratamiento.bloqueado_ticket(db, t, rgpd_tratamiento.IA, "pir.ia", usuario)]
    return [f"- {t.number}: {_corto(t.title)} ({_valor(t.status)})" for t in quedan]


def contexto(db: Session, usuario, pir) -> str:
    lineas = [f"# PIR {pir.codigo}: {_corto(pir.titulo)}", f"Motivo: {pir.motivo} · Estado: {pir.estado}"]
    lineas += _origen(db, pir)
    lineas += [f"Resultado global: {pir.resultado or '-'} · Objetivos cumplidos: {pir.objetivos_cumplidos or '-'}",
               f"Hubo marcha atrás: {pir.hubo_marcha_atras if pir.hubo_marcha_atras is not None else '-'}"
               + (f" — {_corto(pir.marcha_atras_detalle)}" if pir.marcha_atras_detalle else ""),
               f"Resumen: {_corto(pir.resumen) or '-'}"]
    kpis = _lista(pir.kpis)
    if kpis:
        lineas.append("KPIs: " + json.dumps([{k: x.get(k) for k in ("nombre", "unidad", "antes", "despues", "objetivo")}
                                             for x in kpis if isinstance(x, dict)], ensure_ascii=False))
    beneficios = _lista(pir.beneficios)
    if beneficios:
        lineas.append("Beneficios: " + json.dumps(
            [{k: x.get(k) for k in ("nombre", "unidad", "previsto", "conseguido")} for x in beneficios
             if isinstance(x, dict)], ensure_ascii=False))
    if pir.satisfaccion_media is not None:
        lineas.append(f"Satisfacción media de los interesados (1-5): {pir.satisfaccion_media}")
    incid = _incidencias(db, usuario, pir)
    if incid:
        lineas += ["Incidencias provocadas:"] + incid
    return "\n".join(lineas)


def proponer(db: Session, usuario, pir_id: str, idioma: Optional[str] = None, todas: bool = False) -> dict:
    """Respuestas propuestas para las preguntas sin responder del cuestionario de la PIR (no guarda nada)."""
    from app.services.formularios import ia_respuestas, modulos
    from app.services.pir import servicio
    from app.services.pir.plantillas import config
    pir = servicio.cargar(db, usuario, pir_id)
    if not servicio.puede_editar(db, usuario, pir):
        raise error(409 if pir.estado not in servicio.ABIERTOS else 403, "pir_no_editable", estado=pir.estado)
    if not bool(getattr(config(db, pir.organization_id), "ia_activada", False)):
        raise error(409, "pir_ia_desactivada")
    e = modulos.envio(db, pir.organization_id, servicio.ORIGEN_FRM, pir.id)
    if e is None:
        return {"propuestas": [], "descartadas": 0, "token": None, "propuesta": True}
    from app.services.formato_regional import idioma_de_salida
    lengua = (idioma or "")[:5] or idioma_de_salida(db, user_id=usuario.id, org_id=pir.organization_id)
    return ia_respuestas.proponer(
        db, usuario, uso=USO, org=pir.organization_id, definicion=modulos.definicion_de_envio(db, e),
        respuestas=e.respuestas or {}, contexto=contexto(db, usuario, pir), clasificacion=CLASIFICACION,
        idioma=lengua, modulo_ia=MODULO_IA, recurso="pir", ident=pir.id, nombre=pir.codigo, todas=todas,
        secciones_con_comentario={"criterios"})
