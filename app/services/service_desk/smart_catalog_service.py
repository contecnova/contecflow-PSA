"""
Smart Service Catalog Service — Fase 3 ITSM Scale
==================================================
Sprint 21-22: Catálogo de servicios inteligente con recomendaciones IA,
popularidad, y sugerencias de formulario dinámico.

Capacidades:
  1. get_smart_recommendations()  — sugiere servicios relevantes al usuario
     basándose en histórico, rol y keywords del problema.
  2. get_popular_services()       — servicios más solicitados en las últimas N semanas.
  3. (retirada el 23-11-2026: `enrich_catalog_with_stats` no tenía llamantes).
  4. suggest_service_for_query()  — dado un texto libre, recomienda el servicio
     más apropiado (keyword-match + IA fallback).
  5. update_service_popularity()  — recalcula conteos (no hay tarea de Celery
     que la llame ni columna donde guardarlos; ver la función).
  6. auto_prefill_request_form()  — pre-rellena campos de formulario a partir de
     la descripción del usuario.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.config import settings
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.service_desk import (
    ServiceItem,
    Ticket,
    TicketPriority,
    TicketUrgency,
)
from app.core.resumen_de_error import resumen_de_error
from app.core.codigos_de_error import error
from app.models.service_desk import TicketComment
from app.services.service_desk.historial_del_ticket import anotar
from app.services.textos_guardados import en_idioma, por_clave
from app.services.traduccion.salida import publicar_texto_del_operador

logger = logging.getLogger(__name__)

# ── Popularity window ─────────────────────────────────────────────────────────
_POPULARITY_WEEKS = 4


# ── Helpers ───────────────────────────────────────────────────────────────────

def _text_score(text: str, keywords: list[str]) -> int:
    """Case-insensitive keyword hit count."""
    t = text.lower()
    return sum(1 for kw in keywords if kw.lower() in t)


def _get_all_active_services(db: Session) -> list[ServiceItem]:
    return (
        db.query(ServiceItem)
        .filter(ServiceItem.is_active.is_(True))
        .options(joinedload(ServiceItem.category))
        .all()
    )


# ── Popularity ────────────────────────────────────────────────────────────────

def get_popular_services(db: Session, weeks: int = _POPULARITY_WEEKS, limit: int = 10) -> list[dict]:
    """Return top *limit* service items by ticket volume in last *weeks* weeks.

    Returns::

        [{"service_id", "service_name", "category_name", "ticket_count", "avg_csat"}, ...]
    """
    since = datetime.now(tz=timezone.utc) - timedelta(weeks=weeks)

    rows = (
        db.query(
            Ticket.service_item_id,
            func.count(Ticket.id).label("ticket_count"),
            func.avg(Ticket.csat_score).label("avg_csat"),
        )
        .filter(
            Ticket.service_item_id.isnot(None),
            Ticket.created_at >= since,
        )
        .group_by(Ticket.service_item_id)
        .order_by(func.count(Ticket.id).desc())
        .limit(limit)
        .all()
    )

    result = []
    for service_id, count, avg_csat in rows:
        svc = db.query(ServiceItem).filter(ServiceItem.id == service_id).first()
        if svc:
            result.append({
                "service_id": service_id,
                "service_name": svc.name,
                "category_name": svc.category.name if svc.category else None,
                "ticket_count": count,
                "avg_csat": round(avg_csat, 2) if avg_csat else None,
            })

    return result


def update_service_popularity(db: Session) -> dict:
    """Recalculate popularity scores and write them to ServiceItem.popularity_score.

    Only writes if the column exists (Phase 3 migration required).
    Does NOT commit — caller must commit.

    Returns:
        {"updated": 0, "persisted": False, "top_service": str, "scores": [...]}

    `updated` es siempre cero y `persisted` siempre falso: la puntuacion no se
    guarda porque no hay columna donde hacerlo. Ver el comentario de abajo.
    """
    popular = get_popular_services(db, weeks=_POPULARITY_WEEKS, limit=999)

    max_count = popular[0]["ticket_count"] if popular else 1
    top_service = popular[0]["service_name"] if popular else ""

    # Auditoria 2026-08 (hallazgo 22). Este bucle recorria los servicios mas
    # pedidos para guardarles una puntuacion de popularidad en
    # `svc.popularity_score`, y esa columna **no existe** en `sd_service_items`.
    #
    # El `hasattr` es **correcto**, y por eso el defecto era invisible: la
    # condicion daba `False` siempre, el cuerpo no se ejecutaba nunca, y la
    # funcion devolvia `{"updated": 0}` sin un solo error. Es el mismo patron
    # que apago el filtro de organizacion del listado de CMDB y que dejaba la
    # sincronizacion de Salesforce duplicando oportunidades: una defensa bien
    # escrita sobre una columna ausente es un interruptor de apagado.
    #
    # **No se inventa la columna.** La popularidad se calcula aqui mismo a
    # partir del recuento de tickets, asi que guardarla seria un cache que hay
    # que invalidar. Lo que se hace es **devolverla**, que es lo que el
    # consumidor puede usar hoy, y decir que no se persiste.
    puntuaciones = [
        {
            "service_id": entry["service_id"],
            "service_name": entry.get("service_name"),
            "ticket_count": entry["ticket_count"],
            "popularity_score": round(
                entry["ticket_count"] / max_count * 100, 1),
        }
        for entry in popular
    ]

    return {
        # Se conserva la clave: era API publicada. Y ahora dice la verdad —
        # cero filas actualizadas, porque no hay donde guardarlo.
        "updated": 0,
        "persisted": False,
        "top_service": top_service,
        "scores": puntuaciones,
    }


# ── User-specific recommendations ────────────────────────────────────────────

def get_smart_recommendations(
    db: Session,
    user_id: str,
    query: Optional[str] = None,
    limit: int = 5,
) -> list[dict]:
    """Suggest service items most relevant to *user_id* and optional *query* text.

    Logic (layered):
      1. Services the user has requested before (personal history)
      2. Popular services matching query keywords
      3. All active services scored by query keyword match

    Returns::

        [{"service_id", "service_name", "category_name", "reason", "score"}, ...]
    """
    services = _get_all_active_services(db)

    # ── 1. Personal history ────────────────────────────────────────────────────
    personal_counts: Counter = Counter()
    user_tickets = (
        db.query(Ticket.service_item_id)
        .filter(
            Ticket.requester_user_id == user_id,
            Ticket.service_item_id.isnot(None),
        )
        .limit(200)
        .all()
    )
    for (sid,) in user_tickets:
        personal_counts[sid] += 1

    # ── 2. Score each service ─────────────────────────────────────────────────
    scored: list[tuple[float, ServiceItem, str]] = []

    for svc in services:
        score: float = 0.0
        reason = texto("catalogo.motivo.disponible")

        # Personal history bonus
        personal_hits = personal_counts.get(svc.id, 0)
        if personal_hits:
            score += min(40.0, personal_hits * 8.0)
            reason = texto("catalogo.motivo.historial", n=personal_hits)

        # Keyword match on query
        if query:
            search_text = f"{svc.name} {svc.description or ''}"
            query_keywords = query.split()
            hits = _text_score(search_text, query_keywords)
            if hits:
                score += hits * 15.0
                reason = texto("catalogo.motivo.busqueda", n=hits)

        # Popularity bonus (if column exists)
        if hasattr(svc, "popularity_score") and svc.popularity_score:
            score += float(svc.popularity_score) * 0.3

        scored.append((score, svc, reason))

    scored.sort(key=lambda x: -x[0])

    return [
        {
            "service_id": svc.id,
            "service_name": svc.name,
            "category_name": svc.category.name if svc.category else None,
            "ticket_type": str(svc.ticket_type),
            "default_priority": str(svc.default_priority),
            "requires_approval": svc.requires_approval,
            "reason": reason,
            "score": round(sc, 1),
        }
        for sc, svc, reason in scored[:limit]
        if sc > 0 or not query
    ]


# ── AI-based service suggestion from free text ────────────────────────────────

def suggest_service_for_query(
    db: Session,
    query: str,
    use_ai: bool = True,
    user_id: str | None = None,
) -> dict:
    """Given free-text *query*, return the best matching service + reasoning.

    Tries keyword match first (fast, no AI cost). Falls back to AI if enabled
    and no clear match found.

    Returns::

        {
          "service_id": str | None,
          "service_name": str | None,
          "category_name": str | None,
          "confidence": "high"|"medium"|"low",
          "method": "keyword"|"ai"|"none",
          "alternatives": [...]  # up to 3 other options
        }
    """
    services = _get_all_active_services(db)
    query_words = query.lower().split()

    keyword_scored: list[tuple[int, ServiceItem]] = []
    for svc in services:
        search_text = f"{svc.name} {svc.description or ''}".lower()
        hits = sum(1 for w in query_words if w in search_text)
        if hits:
            keyword_scored.append((hits, svc))

    keyword_scored.sort(key=lambda x: -x[0])

    if keyword_scored and keyword_scored[0][0] >= 2:
        best = keyword_scored[0][1]
        alternatives = [
            {"service_id": s.id, "service_name": s.name}
            for _, s in keyword_scored[1:4]
        ]
        return {
            "service_id": best.id,
            "service_name": best.name,
            "category_name": best.category.name if best.category else None,
            "confidence": "high" if keyword_scored[0][0] >= 3 else "medium",
            "method": "keyword",
            "alternatives": alternatives,
        }

    # AI fallback
    if use_ai and services:
        try:
            from app.services.ai_provider_service import call_ai

            catalog_summary = "\n".join(
                f"- {svc.id}: {svc.name} ({svc.description or ''})"
                for svc in services[:40]
            )
            system_prompt = (
                "Eres un asistente de soporte IT. A continuación tienes una lista de servicios "
                "disponibles en el catálogo (id: nombre — descripción). "
                "Devuelve SOLO el id del servicio más apropiado para la consulta del usuario, "
                "sin texto adicional."
            )
            messages = [
                {
                    "role": "user",
                    "content": f"Catálogo:\n{catalog_summary}\n\nConsulta: {query}",
                }
            ]
            # Auditoria 2026-11-22 (4.3): con el usuario (sus politicas de IA
            # y su consumo), no como llamada anonima.
            ai_id = (call_ai(db, messages=messages, system=system_prompt, module="service_desk",
                             user_id=user_id, organization_id=db.info.get("organization_id"),
                             max_tokens=settings.AI_SHORT_ANSWER_MAX_TOKENS) or "").strip()

            matched = next((s for s in services if s.id == ai_id), None)
            if matched:
                return {
                    "service_id": matched.id,
                    "service_name": matched.name,
                    "category_name": matched.category.name if matched.category else None,
                    "confidence": "medium",
                    "method": "ai",
                    "alternatives": [],
                }
        except Exception as exc:
            logger.warning("suggest_service_for_query AI call failed: %s", exc)

    # Low-confidence fallback
    if keyword_scored:
        best = keyword_scored[0][1]
        return {
            "service_id": best.id,
            "service_name": best.name,
            "category_name": best.category.name if best.category else None,
            "confidence": "low",
            "method": "keyword",
            "alternatives": [],
        }

    return {
        "service_id": None,
        "service_name": None,
        "category_name": None,
        "confidence": "low",
        "method": "none",
        "alternatives": [],
    }


# ── Auto-prefill form ─────────────────────────────────────────────────────────

def auto_prefill_request_form(
    db: Session,
    description: str,
    service_id: Optional[str] = None,
) -> dict:
    """Pre-fill ticket creation form fields based on free-text description.

    Uses pattern matching + optional AI to suggest title, priority, and
    custom field values.

    Returns::

        {
          "suggested_title": str,
          "suggested_priority": str,
          "suggested_urgency": str,
          "custom_fields": dict,
          "method": "pattern"|"ai",
        }
    """
    # Pattern-based priority hints
    # Auditoria 2026-11-22 (§6): urgencias del enum (`TicketUrgency`); antes
    # "u1_critical"... que no existen y el alta fallaba o las descartaba.
    priority = TicketPriority.p3_medium.value
    urgency = TicketUrgency.medium.value

    desc_lower = description.lower()

    # Critical signals
    if any(w in desc_lower for w in ("urgente", "urgent", "producción caída", "caída total",
                                      "down", "fuera de servicio", "p1", "bloqueando")):
        priority = TicketPriority.p1_critical.value
        urgency = TicketUrgency.critical.value
    elif any(w in desc_lower for w in ("importante", "impacto alto", "p2", "afecta al equipo",
                                        "muchos usuarios")):
        priority = TicketPriority.p2_high.value
        urgency = TicketUrgency.high.value
    elif any(w in desc_lower for w in ("cuando puedas", "no urgente", "baja prioridad", "p4")):
        priority = TicketPriority.p4_low.value
        urgency = TicketUrgency.low.value

    # Title: first sentence / first 100 chars
    first_sentence = description.split(".")[0].strip()[:100]
    suggested_title = first_sentence or description[:80]

    # Custom fields from service definition
    custom_fields: dict = {}
    if service_id:
        svc = db.query(ServiceItem).filter(ServiceItem.id == service_id).first()
        if svc and svc.custom_fields:
            try:
                schema = json.loads(svc.custom_fields)
                # Pre-fill fields where we can infer values
                for field in schema if isinstance(schema, list) else []:
                    fname = field.get("name", "")
                    if "nombre" in fname.lower() or "name" in fname.lower():
                        custom_fields[fname] = ""
            # intentional: best-effort fallback, log noise outweighs diagnostic value
            except (json.JSONDecodeError, TypeError):  # motivo: valor no JSON: se ignora
                pass

    return {
        "suggested_title": suggested_title,
        "suggested_priority": priority,
        "suggested_urgency": urgency,
        "custom_fields": custom_fields,
        "method": "pattern",
    }


# ── Catalog enriched with stats ───────────────────────────────────────────────


# ── Configuración de aprovisionamiento y su rastro, movidos del endpoint ─────
#
# Auditoria 2026-08 (hallazgo 22). Estaban en
# `endpoints/service_desk/smart_catalog.py`. Las dos consultas de configuracion
# ya estaban bien acotadas por organizacion; lo que faltaba es que las filas que
# el aprovisionamiento **crea** —el comentario del ticket y las entradas de
# historial— no llevaban `organization_id`.
#
# Con el sellado de `app/db/session.py` la recibirian en una peticion, pero aqui
# se pone explicita: la fila cuelga de un ticket que ya se comprobo, asi que la
# organizacion se sabe sin depender de la sesion, y el aprovisionamiento tambien
# se dispara desde caminos de fondo.

import json as _json_prov
import uuid as _uuid_prov

from sqlalchemy.orm import Session as _SesionProv

from app.models.settings import AppSetting as _AjusteProv
from app.services.textos_de_salida import texto

#: Prefijo de la clave de configuracion por servicio del catalogo.
PREFIJO_CLAVE_APROVISIONAMIENTO = "sd.catalog.provisioning."

#: Los pasos que sabe ejecutar `ejecutar_pasos_de_aprovisionamiento` (PENDIENTE 90: la ruta guardaba cualquier
#: `type` y el paso desconocido solo fallaba al ejecutarse; la pantalla los lee de aquí).
TIPOS_DE_PASO_LOCALES = ("comment", "status_change", "assign_group")
TIPOS_DE_PASO = TIPOS_DE_PASO_LOCALES + (
    "provision_identity", "create_ad_user", "disable_ad_user", "assign_license", "revoke_license",
    "terraform", "terraform_apply", "terraform_destroy", "terraform_plan", "ansible", "ansible_playbook",
)

#: Cuanto se guarda del resultado de un paso en el historial. El resultado de un
#: proveedor externo puede traer una respuesta larga y esto es un campo de
#: auditoria, no un almacen de respuestas.
MAX_CARACTERES_DEL_RESULTADO = 1000


def _clave_de_aprovisionamiento(service_item_id: str) -> str:
    return f"{PREFIJO_CLAVE_APROVISIONAMIENTO}{service_item_id}"


def _fila_de_configuracion(db: _SesionProv, service_item_id: str, org_id):
    return (
        db.query(_AjusteProv)
        .filter(
            _AjusteProv.key == _clave_de_aprovisionamiento(service_item_id),
            _AjusteProv.organization_id == org_id,
        )
        .first()
    )


def configuracion_de_aprovisionamiento(
    db: _SesionProv, service_item_id: str, org_id,
) -> dict:
    """La configuracion de aprovisionamiento de ese servicio, o vacia.

    Una configuracion ilegible devuelve `{}`, que desactiva el
    aprovisionamiento: es preferible no aprovisionar a aprovisionar a medias con
    un JSON roto.
    """
    fila = _fila_de_configuracion(db, service_item_id, org_id)
    if not fila or not fila.value:
        return {}
    try:
        return _json_prov.loads(fila.value)
    except (ValueError, TypeError):
        return {}


def guardar_configuracion_de_aprovisionamiento(
    db: _SesionProv, service_item_id: str, org_id, config: dict, user=None,
) -> None:
    # PENDIENTE 90: el servicio tiene que ser de la empresa (antes se guardaba para cualquier id) y el cambio
    # deja rastro; en la auditoría van los tipos de paso, no su contenido (puede llevar credenciales).
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    servicio = db.query(ServiceItem).filter(ServiceItem.id == service_item_id,
                                            ServiceItem.organization_id == org_id).first()
    if servicio is None:
        raise error(404, "no_encontrado", detail="Servicio no encontrado", que="servicio")
    fila = _fila_de_configuracion(db, service_item_id, org_id)
    audit_log(db, user, "UPDATE", "sd.catalog.provisioning", service_item_id, servicio.name,
              new_values={"enabled": bool(config.get("enabled")),
                          "notify_on_provision": bool(config.get("notify_on_provision")),
                          "steps": [str(p.get("type")) for p in config.get("steps") or []]},
              organization_id=org_id)
    valor = _json_prov.dumps(config, ensure_ascii=False)
    if fila:
        fila.value = valor
    else:
        db.add(_AjusteProv(
            key=_clave_de_aprovisionamiento(service_item_id),
            organization_id=org_id,
            value=valor,
            description=f"Provisioning config for service {service_item_id}",
        ))
    db.commit()


def anotar_comentario_de_aprovisionamiento(
    db: _SesionProv, ticket, autor, cuerpo: str, *, nombre_del_bot: str,
) -> None:
    """El comentario que el aprovisionamiento deja en el ticket.

    16-11-2026: el texto lo escribio un operador al configurar el servicio; sale
    en el idioma del cliente por el mismo camino que una respuesta publica
    (`traduccion.salida.preparar`: solo si la empresa traduce y hay presupuesto;
    si no, el original)."""

    publicar_texto_del_operador(db, ticket, autor, cuerpo, lambda texto, idioma: TicketComment(
        id=str(_uuid_prov.uuid4()),
        organization_id=ticket.organization_id,
        ticket_id=ticket.id,
        body=texto,
        language=idioma,
        is_public=True,
        is_solution=False,
        author_user_id=autor.id,
        author_name=nombre_del_bot,
    ))


def anotar_en_el_historial_del_ticket(
    db: _SesionProv, ticket, autor, *, campo: str,
    valor_anterior=None, valor_nuevo=None, clave=None, datos=None,
) -> None:
    """Una entrada de historial del ticket, con su organizacion.

    La organizacion sale del ticket, que el endpoint ya comprobo: asi la fila
    queda acotada aunque esto se llame desde un camino sin sesion de peticion.
    Migracion 256: la linea va a la auditoria comun encadenada.
    """

    # Migracion 192: texto del sistema por clave (se pinta en el idioma de quien mira).
    anotar(db, ticket, campo, valor_anterior, valor_nuevo, autor.id, clave=clave, params=datos)


def resumen_de_paso(tipo: str, resultado: dict) -> str:
    """Lo que se guarda en el historial de un paso de proveedor externo."""
    return _json_prov.dumps(
        {
            "type": tipo,
            "ok": bool(resultado.get("ok", False)),
            "provider": resultado.get("provider"),
            "status_code": resultado.get("status_code"),
            "exit_code": resultado.get("exit_code"),
        },
        ensure_ascii=False,
    )[:MAX_CARACTERES_DEL_RESULTADO]


# ── La ejecucion de los pasos (estaba en el endpoint; auditoria 2026-11, #21) ─

def _render_context(ticket, current_user, service_item_id: str) -> dict:
    return {
        "ticket_id": ticket.id,
        "ticket_number": ticket.number,
        "ticket_title": ticket.title,
        "ticket_description": ticket.description,
        "service_item_id": service_item_id,
        "requester_name": ticket.requester_name or "",
        "requester_email": ticket.requester_email or "",
        "requester_user_id": ticket.requester_user_id or "",
        "assignee_user_id": ticket.assigned_to_user_id or "",
        "current_user_id": current_user.id,
        "project_id": ticket.project_id,
        "organization_id": ticket.organization_id,   # A13: carpeta de aprovisionamiento de la empresa
    }


def _execute_step(step: dict, context: dict) -> dict:
    from app.services import bookings_service as _provision_exec

    step_type = str(step.get("type", "")).lower()
    if step_type in {
        "provision_identity",
        "create_ad_user",
        "disable_ad_user",
        "assign_license",
        "revoke_license",
    }:
        cfg = dict(step)
        if step_type != "provision_identity":
            cfg["operation"] = step_type
        out = _provision_exec._execute_provision_action(cfg, context)
        return {"type": step_type, "provider": "ad", **out}

    if step_type in {"terraform", "terraform_apply", "terraform_destroy", "terraform_plan"}:
        cfg = dict(step)
        if step_type != "terraform":
            cfg["command"] = step_type.replace("terraform_", "")
        out = _provision_exec._execute_terraform_action(cfg, context)
        return {"type": step_type, "provider": "terraform", **out}

    if step_type in {"ansible", "ansible_playbook"}:
        out = _provision_exec._execute_ansible_action(step, context)
        return {"type": step_type, "provider": "ansible", **out}

    return {"type": step_type, "status": "unknown"}


def ejecutar_pasos_de_aprovisionamiento(db: _SesionProv, ticket, current_user, service_item_id: str,
                                        config: dict, *, nombre_del_bot: str) -> list[dict]:
    """Ejecuta los pasos configurados sobre el ticket, deja historial y confirma.

    Un paso que falla queda como `error` en la lista y no detiene los demas.
    """
    steps_done = []
    context = _render_context(ticket, current_user, service_item_id)
    for step in config.get("steps", []):
        step_type = step.get("type", "")
        step_content = step.get("content", "")
        try:
            if step_type == "comment":
                anotar_comentario_de_aprovisionamiento(
                    db, ticket, current_user, step_content,
                    nombre_del_bot=nombre_del_bot)
                steps_done.append({"type": step_type, "status": "ok"})
            elif step_type == "status_change":
                # 23-11-2026 (A-SD11): por la via central (valida el estado,
                # historial, SLA y auditoria); antes `ticket.status = <texto>`.
                from app.services.service_desk.ticket_update_service import (
                    cambiar_estado_por_automatismo,
                )
                destino = step.get("target_status")
                if destino:
                    cambiar_estado_por_automatismo(db, ticket, destino, actor=current_user,
                                                   origen="catalogo_aprovisionamiento")
                steps_done.append({"type": step_type, "status": "ok"})
            elif step_type == "assign_group":
                # 18-12-2026 (PENDIENTE 90): asignaba un texto a la relación `assigned_group` y el paso fallaba
                # siempre. Ahora el grupo se busca en la empresa del ticket (por id o, en configuraciones antiguas,
                # por nombre) y se asigna por `assigned_group_id`; si no existe, el paso queda en error.
                from app.models.service_desk.agents import AgentGroup
                valor = str(step.get("group") or "").strip()
                grupo = db.query(AgentGroup).filter(
                    AgentGroup.organization_id == ticket.organization_id,
                    (AgentGroup.id == valor) | (AgentGroup.name == valor)).first() if valor else None
                if grupo is not None:
                    ticket.assigned_group_id = grupo.id
                steps_done.append({"type": step_type, "status": "ok" if grupo is not None else "error"})
            else:
                if str(step_type).lower() in ("assign_license", "revoke_license"):
                    # Fase 4 de licencias y hardware: el paso actualiza ALM y, si
                    # trae `url`, tambien llama al sistema externo como antes.
                    from app.services.alm_integracion.catalogo import paso_de_catalogo
                    provider_result = paso_de_catalogo(db, step, ticket, current_user)
                else:
                    provider_result = _execute_step(step, context)
                step_ok = bool(provider_result.get("ok", False))
                steps_done.append({
                    "type": step_type,
                    "status": "ok" if step_ok else "error",
                    "provider": provider_result.get("provider"),
                    "result": provider_result,
                })

                anotar_en_el_historial_del_ticket(
                    db, ticket, current_user, campo="provisioning_step",
                    valor_nuevo=resumen_de_paso(step_type, provider_result))
        except Exception as exc:
            logger.warning("ejecutar_pasos_de_aprovisionamiento: excepcion ignorada", exc_info=True)
            steps_done.append({"type": step_type, "status": "error", **resumen_de_error(exc)})

    if config.get("notify_on_provision"):
        # Migracion 192: antes en ingles fijo y con el id del servicio; ahora por
        # clave, con el nombre del servicio, en el idioma de quien mira.
        # import tardío: los tests sustituyen `idioma_de_salida`
        from app.services.formato_regional import idioma_de_salida
        servicio = getattr(getattr(ticket, "service_item", None), "name", None) or (ticket.number or "")
        datos_aprov = {"servicio": servicio, "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
        clave_aprov, params_aprov = por_clave("historial.aprovisionado", **datos_aprov)
        anotar_en_el_historial_del_ticket(
            db, ticket, current_user, campo="provisioning",
            valor_nuevo=en_idioma(clave_aprov, idioma_de_salida(db, org_id=ticket.organization_id),
                                  **datos_aprov)[:500],
            clave=clave_aprov, datos=params_aprov)

    db.commit()
    return steps_done
