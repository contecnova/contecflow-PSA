"""Asistente único del portal de clientes (PENDIENTE 91; docs/portal/PORTAL_DE_VALOR.md §8).

Antes había tres asistentes en el portal, cada uno con su servidor: «Pregunta a tu cuenta» (`/portal/valor/asistente`),
la pestaña «Asistente» de Soporte (`/sd/portal-assistant/*`) y la burbuja flotante (`/portal/ai-chat`). Ahora hay uno,
como NexusAssist en el backoffice, con un único punto de entrada (`/portal/asistente`, app/api/v1/endpoints/
portal_asistente.py) que reutiliza los servicios de siempre:

1. **Soporte** (`service_desk.asistente_del_portal.interpretar`): estado de SUS tickets, artículos publicados y públicos
   de la base de conocimiento, y la petición del catálogo o el restablecimiento de contraseña PROPUESTOS. Con la IA
   de la ruta `portal_assistant` (si la empresa la tiene: `SD_PORTAL_ASSISTANT_AI`) o por palabras.
2. **Su cuenta** cuando no es de soporte (`portal_valor.asistente.responder`): herramientas de SOLO LECTURA acotadas a
   la empresa cliente y a los permisos del usuario del portal (`can_view_budget` para gasto y facturas), sus
   proyectos (lo que contestaba el chat flotante) y el contexto de la base de conocimiento pública
   (`kb_calidad.contexto`: la pregunta sin artículo queda como hueco, origen `portal_chat`). Puede PROPONER una
   petición (`can_request_changes`). Sin IA, tarjetas de datos.
3. **Documentación con cita** (`conocimiento.portal.preguntar_portal`), si la empresa la tiene activa
   (`CONOCIMIENTO_PORTAL_ACTIVO`) y la cuenta no ha dado respuesta propia (sin IA o sin herramientas).

Nada que escriba se crea sin la confirmación del cliente (`PortalAssistantAction`, caduca a los
`SD_PORTAL_ASSISTANT_ACTION_TTL_MINUTES`). La conversación se guarda en `ai_client_chat_sessions/messages` (las del
antiguo chat flotante; sin migración): historial entre páginas y 👍/👎 (`valoracion_de_respuestas`). IA agnóstica:
cada parte llama a `call_ai` con su ruta del Hub de IA; ningún proveedor ni modelo fijo.

Rastro en la cadena HMAC (`audit_logs`): cada pregunta (`ask`, recurso `portal_asistente`: motor, intención,
herramientas y tipo de propuesta; nunca el texto), cada valoración (`rate`) y, en los servicios de siempre, cada
propuesta, confirmación y descarte.
"""
from __future__ import annotations

import logging
from typing import Optional

from app.core.codigos_de_error import error
from app.core.errores import ErrorDeDominio
from app.services.portal_valor import asistente as cuenta
from app.services.portal_valor import comun

logger = logging.getLogger(__name__)

RECURSO = "portal_asistente"
#: Intenciones de soporte que ya son la respuesta; con `none` la pregunta pasa a la cuenta.
INTENCIONES_DE_SOPORTE = frozenset({"ticket_status", "kb_answer", "catalog_request", "password_reset",
                                    "password_reset_unavailable", "catalog_no_match"})
#: Intenciones de soporte que además pasan a la cuenta: lo que no está en el catálogo puede ser una petición nueva.
TAMBIEN_A_LA_CUENTA = frozenset({"catalog_no_match"})
#: Tipo de propuesta (lo que el portal enseña) por la acción guardada en `sd_portal_assistant_actions`.
TIPO_DE_PROPUESTA = {"catalog_request": "catalogo", "password_reset": "contrasena", "feature_request": "peticion"}


# ── Conversación ────────────────────────────────────────────────────────────────────────────────────────────────────
def _sesion(db, cliente, sesion_id: Optional[str]):
    """La conversación del cliente (la suya y de su empresa) o una nueva."""
    from app.models.ai_chat import AIClientChatSession
    sesion = None
    if sesion_id:
        sesion = db.query(AIClientChatSession).filter(
            AIClientChatSession.id == sesion_id, AIClientChatSession.organization_id == cliente.organization_id,
            AIClientChatSession.client_user_id == cliente.id).first()
    if sesion is None:
        sesion = AIClientChatSession(organization_id=cliente.organization_id, client_user_id=cliente.id)
        db.add(sesion)
        db.flush()
    return sesion


def _turnos(db, sesion) -> list[dict]:
    """Los últimos turnos de la conversación como contexto de la IA (el primero, del cliente)."""
    from app.models.ai_chat import AIClientChatMessage as M
    from app.services.service_desk.asistente_del_portal_ia import MAX_TURNOS, _historial
    filas = (db.query(M.role, M.content).filter(M.organization_id == sesion.organization_id, M.session_id == sesion.id)
             .order_by(M.created_at.desc()).limit(MAX_TURNOS * 2).all())
    return _historial([{"role": r, "content": c} for r, c in reversed(filas)])


def _guardar(db, sesion, rol: str, texto: str):
    from app.models.ai_chat import AIClientChatMessage
    fila = AIClientChatMessage(organization_id=sesion.organization_id, session_id=sesion.id, role=rol,
                               content=(texto or "—")[:8000])
    db.add(fila)
    db.flush()
    return fila


def _texto_para_guardar(r: dict) -> str:
    """Lo que queda en el historial: la respuesta o, sin ella, lo que se enseñó (códigos y títulos, nunca ids)."""
    if r["respuesta"]:
        return r["respuesta"]
    partes = [f"{t['numero']} {t['titulo']}" for t in r["tickets"]]
    partes += [f"{a['numero']} {a['titulo']}".strip() for a in r["articulos"]]
    partes += [c.get("titulo") or "" for c in r["citas"]]
    if r["propuesta"]:
        partes.append(r["propuesta"]["titulo"])
    return " · ".join(p for p in partes if p) or "—"


# ── Partes ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _soporte(db, cliente, mensaje: str, idioma: str, historial: list) -> dict:
    from app.services.service_desk import asistente_del_portal as sd
    return sd.interpretar(db, cliente, mensaje, idioma, historial)


def _de_soporte(r: dict) -> dict:
    """La respuesta del asistente de soporte en la forma del asistente único (sin ids de tickets ni artículos)."""
    resultado = r.get("result") or {}
    accion = r.get("action")
    return {
        "respuesta": r.get("reply") or None,
        "tickets": [{"numero": t["number"], "titulo": t["title"], "estado": t["status"]}
                    for t in resultado.get("tickets") or []],
        "ticket_pedido": resultado.get("asked_number"),
        "articulos": [{"numero": a.get("number"), "titulo": a.get("title"), "resumen": a.get("summary")}
                      for a in r.get("articles") or []],
        "propuesta": {"accion": accion["id"], "tipo": TIPO_DE_PROPUESTA.get(accion["action"], accion["action"]),
                      "titulo": (accion.get("params") or {}).get("service_name") or "",
                      "caduca": accion.get("expires_at")} if accion else None,
    }


def _empresa(db, cliente) -> bool:
    """¿Tiene empresa cliente? Sin ella solo se ofrecen sus proyectos (las demás herramientas acotan por empresa)."""
    try:
        comun.cliente_de(db, cliente)
        return True
    except ErrorDeDominio:
        return False


def _documentacion(db, cliente, mensaje: str, idioma: str) -> Optional[dict]:
    """Respuesta con cita sobre lo publicado para el cliente, si la empresa la tiene activa (None si no)."""
    from app.services.conocimiento import portal as conocimiento
    if not conocimiento.activo(db, cliente.organization_id):
        return None
    try:
        # El hueco ya lo apuntó `kb_calidad.contexto` (origen `portal_chat`): no contar dos veces la misma pregunta.
        r = conocimiento.preguntar_portal(db, cliente, mensaje, lang=idioma, apuntar_hueco=False)
    except ErrorDeDominio:
        logger.info("asistente del portal: documentación no disponible", exc_info=True)
        return None
    return None if r.get("abstencion") else r


def _general(db, cliente, texto: str, historial: list, idioma: str, r: dict) -> str:
    """Cuenta, proyectos y base de conocimiento pública; documentación con cita si no hay respuesta propia.

    Completa `r` y devuelve el motor (`ia` | `reglas`)."""
    from app.services.service_desk.kb_calidad import contexto as contexto_kb
    kb = contexto_kb(db, texto, solo_publico=True, origen="portal_chat")
    de_cuenta = cuenta.responder(db, cliente, texto, historial, idioma, con_empresa=_empresa(db, cliente),
                                 contexto=kb["prompt"])
    motor = de_cuenta["motor"]
    r["respuesta"] = de_cuenta["respuesta"] or r["respuesta"]
    r["propuesta"] = r["propuesta"] or de_cuenta["propuesta"]
    r.update({k: de_cuenta[k] for k in ("datos", "herramientas")})
    r["fuentes"] = [{"numero": f["number"], "titulo": f["title"]} for f in kb["sources"]]
    if motor == "ia" and de_cuenta["herramientas"]:
        return motor
    doc = _documentacion(db, cliente, texto, idioma)
    if doc:
        r["citas"] = doc.get("citas") or []
        if motor == "reglas" or not r["respuesta"]:
            r["respuesta"] = doc.get("respuesta") or r["respuesta"]
    return motor


def preguntar(db, cliente, mensaje: str, sesion_id: Optional[str] = None, idioma: Optional[str] = None) -> dict:
    """Responde al cliente con lo que haga falta (soporte, cuenta, proyectos, base de conocimiento, documentación)."""
    from app.services.service_desk.asistente_del_portal import idioma_de_la_respuesta
    texto = (mensaje or "").strip()[:2000]
    if not texto:
        raise error(422, "mensaje_vacio")
    # El interruptor «portal_ai» de Gobierno de IA apaga el asistente del portal (403 `modulo_ia_desactivado`).
    from app.core.modulos_ia import comprobar_modulo
    comprobar_modulo(db, cliente.organization_id, "portal_ai")
    idioma = idioma_de_la_respuesta(cliente, idioma)
    sesion = _sesion(db, cliente, sesion_id)
    historial = _turnos(db, sesion)
    _guardar(db, sesion, "user", texto)

    soporte = _soporte(db, cliente, texto, idioma, historial)
    intencion = soporte.get("intent") or "none"
    r = {"respuesta": None, "tickets": [], "ticket_pedido": None, "articulos": [], "propuesta": None,
         "datos": {}, "herramientas": [], "citas": [], "fuentes": []}
    motor = "ia" if soporte.get("engine") == "ai" else "reglas"
    if intencion in INTENCIONES_DE_SOPORTE:
        r.update(_de_soporte(soporte))
    # Por palabras, «¿cómo va…?» o «estado» sin número de ticket también puede ser de la cuenta o del proyecto:
    # se enseñan sus tickets abiertos y, además, las tarjetas de la cuenta.
    general = intencion not in INTENCIONES_DE_SOPORTE or intencion in TAMBIEN_A_LA_CUENTA or (
        motor == "reglas" and intencion == "ticket_status" and not r["ticket_pedido"])
    if general:
        motor = _general(db, cliente, texto, historial, idioma, r)
    fila = _guardar(db, sesion, "assistant", _texto_para_guardar(r))
    comun.auditar_cliente(db, cliente, "ask", RECURSO, sesion.id, "pregunta", {
        "motor": motor, "intencion": intencion, "herramientas": r["herramientas"],
        "propuesta": (r["propuesta"] or {}).get("tipo"), "citas": len(r["citas"]), "fuentes": len(r["fuentes"])})
    db.commit()
    return {"sesion": sesion.id, "mensaje": fila.id, "idioma": idioma, "motor": motor, "intencion": intencion,
            "aviso": "ia_no_disponible" if motor == "reglas" and soporte.get("notice") == "ai_unavailable" else None,
            **r}


# ── Propuestas, historial y valoración ──────────────────────────────────────────────────────────────────────────────
def confirmar(db, cliente, accion_id: str) -> dict:
    """El cliente confirma lo propuesto: petición (cuenta) o petición del catálogo / contraseña (soporte).

    Cada servicio comprueba que la propuesta es suya, sigue abierta y no ha caducado, su política y sus permisos, y
    deja su rastro en la cadena (`portal_asistente_cuenta` o `PORTAL_ASSISTANT`)."""
    from app.services.service_desk import asistente_del_portal as sd
    fila = sd._accion_del_cliente(db, cliente, accion_id)
    tipo = TIPO_DE_PROPUESTA.get(fila.action)
    if tipo is None:
        raise error(422, "accion_desconocida")
    if tipo == "peticion":
        hecho = cuenta.confirmar(db, cliente, accion_id)
        return {"tipo": tipo, "codigo": hecho.get("codigo"), "pendiente_de_aprobacion": False}
    hecho = sd.confirmar(db, cliente, accion_id)
    return {"tipo": tipo, "codigo": hecho.get("ticket_number"),
            "pendiente_de_aprobacion": hecho.get("approval_status") == "pending"}


def cancelar(db, cliente, accion_id: str) -> dict:
    from app.services.service_desk import asistente_del_portal as sd
    return {"estado": sd.cancelar(db, cliente, accion_id)["status"]}


def historial(db, cliente, sesion_id: str) -> list:
    """Los mensajes de SU conversación (vacío si no es suya o ya no existe)."""
    from app.services.ai_modules.client_portal import list_client_chat_messages
    return list_client_chat_messages(db, cliente, sesion_id)


def valorar(db, cliente, mensaje_id: str, util: bool, comentario: Optional[str] = None) -> dict:
    """👍/👎 de una respuesta suya; un 👎 apunta la pregunta en «Preguntas sin respuesta» de la base."""
    from app.services.valoracion_de_respuestas import valorar_del_portal
    try:
        hecho = valorar_del_portal(db, cliente, mensaje_id, util, comentario)
    except LookupError:
        raise error(404, "respuesta_no_encontrada")
    comun.auditar_cliente(db, cliente, "rate", RECURSO, mensaje_id, "valoracion",
                          {"util": bool(util), "comentario": bool((comentario or "").strip())})
    db.commit()
    return {"util": hecho["helpful"]}


# ── RGPD del usuario del portal (PENDIENTE 91) ──────────────────────────────────────────────────────────────────────
# Lo que se guarda de las conversaciones: `ai_client_chat_sessions` (quién y cuándo) y `ai_client_chat_messages`
# (preguntas y respuestas en texto). Retención: política de «Retención de datos» de tipo `ai_client_chats`
# (`app/db/bloqueo_legal.py`, respeta el bloqueo legal). Copia (art. 15/20) y supresión (art. 17) entran por
# `cab_service/gdpr.py` para las cuentas del portal del titular. Las propuestas (`sd_portal_assistant_actions`) y las
# valoraciones (`ai_answer_feedback`) tienen su propio tratamiento.
def _ids(cuentas: list) -> list[str]:
    return [getattr(c, "id", c) for c in cuentas if c]


def rgpd_copia(db, cuentas: list, org) -> dict:
    """Sus conversaciones con el asistente del portal (preguntas y respuestas), para la copia del titular."""
    from app.models.ai_chat import AIClientChatMessage as M, AIClientChatSession as S
    ids = _ids(cuentas)
    if not ids:
        return {}
    sesiones = db.query(S).filter(S.organization_id == org, S.client_user_id.in_(ids)).order_by(S.created_at).all()
    if not sesiones:
        return {}
    mensajes: dict = {}
    for m in db.query(M).filter(M.organization_id == org,
                                M.session_id.in_([s.id for s in sesiones])).order_by(M.created_at):
        mensajes.setdefault(m.session_id, []).append({"rol": m.role, "texto": m.content,
                                                      "fecha": comun.iso(m.created_at)})
    return {"portal_assistant": [{"inicio": comun.iso(s.created_at), "mensajes": mensajes.get(s.id, [])}
                                 for s in sesiones]}


def rgpd_suprimir(db, cuentas: list, org) -> dict:
    """Borra sus conversaciones; las retenidas por un bloqueo legal (tipo `ai_client_chats`) se quedan."""
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.models.ai_chat import AIClientChatSession as S
    ids = _ids(cuentas)
    if not ids:
        return {}
    bloqueos = bloqueos_activos(db, org)
    borradas = retenidas = 0
    for s in db.query(S).filter(S.organization_id == org, S.client_user_id.in_(ids)).all():
        if bloqueos and _bloqueo_de("ai_client_chats", s, bloqueos):
            retenidas += 1
            continue
        db.delete(s)   # sus mensajes caen en cascada
        borradas += 1
    return {"erased": borradas, "retained_by_legal_hold": retenidas}
