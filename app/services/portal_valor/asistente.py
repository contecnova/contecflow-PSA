"""Herramientas de la cuenta del asistente del portal (PENDIENTE 76, bloque 4; docs/portal/PORTAL_DE_VALOR.md §8).

Preguntas como «¿cuántas incidencias críticas llevamos este trimestre?», «¿cuánto llevamos gastado en la fase 2?» o
«¿qué decidimos en la última reunión?». PENDIENTE 91: ya no tiene ruta propia; lo usa el asistente único del portal
(`app/services/portal_valor/asistente_unico.py`, `POST /portal/asistente`), que le pasa la pregunta cuando no es de
soporte y guarda la conversación:

- **Herramientas de solo lectura** acotadas a la empresa cliente del usuario (`comun.cliente_de`) y a sus permisos
  (`can_view_budget` para gasto y facturas): incidencias, valor, gasto por fase, decisiones de reuniones con el
  cliente, aprobaciones y facturas. Cada una está en `POLITICAS_DEL_PORTAL` (sin política, no se ejecuta: falla
  cerrado) y valida sus argumentos con el mismo esquema que las herramientas MCP (`mcp_herramientas.validar`).
- **Una escritura con confirmación**: abrir una petición (`feature_request`), propuesta como `PortalAssistantAction`
  (la misma tabla y caducidad del asistente del portal) y creada solo cuando el cliente la confirma.
- **IA del catálogo** (función `portal_valor`, `call_ai`; nunca un proveedor fijo): elige las herramientas y redacta
  la respuesta SOLO con sus datos. Sin IA (o con el tratamiento con IA limitado por RGPD) responde con las tarjetas de
  datos de las herramientas básicas (incidencias, aprobaciones y valor), sin texto inventado.
- Rastro: cada propuesta y confirmación van a la cadena HMAC; la pregunta la audita el asistente único.
- PENDIENTE 91: `cuenta_proyectos` (sus proyectos, avance y tareas abiertas; lo que contestaba el chat flotante)
  no necesita empresa cliente; las demás sí (`cliente_de`), y sin ella no se ofrecen.
"""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from typing import Optional

from app.core.codigos_de_error import error
from app.models.service_desk._enums import PRIORIDADES_DE_TICKET
from app.services.portal_valor import comun

logger = logging.getLogger(__name__)

TOPE_DE_FILAS = 20
_SISTEMA_ELEGIR = (
    "Eres el asistente del portal de un cliente. Elige qué herramientas de SOLO LECTURA hacen falta para responder "
    "a su pregunta y, si pide abrir una petición o mejora, propónla. Responde SOLO con JSON: "
    '{{"herramientas": [{{"nombre": "...", "args": {{...}}}}], "peticion": null | {{"titulo": "...", '
    '"descripcion": "..."}}}}. Herramientas disponibles: {catalogo}')
_SISTEMA_REDACTAR = (
    "Responde a la pregunta del cliente en {idioma}, en 1-4 frases, usando SOLO estos datos (JSON). Si no están, di "
    "que no lo sabes. Sin identificadores técnicos. Datos: {datos}")


# ── Herramientas (solo lectura) ─────────────────────────────────────────────────────────────────────────────────────
def _desde(args: dict):
    return comun.ahora() - timedelta(days=int(args.get("dias") or 90))


def _incidencias(db, cliente, client_id: str, args: dict) -> dict:
    from app.models.service_desk import Ticket, TicketType
    q = db.query(Ticket).filter(Ticket.organization_id == cliente.organization_id, Ticket.client_id == client_id,
                                Ticket.ticket_type == TicketType.incident, Ticket.created_at >= _desde(args))
    if args.get("prioridad"):
        q = q.filter(Ticket.priority == args["prioridad"])
    filas = q.order_by(Ticket.created_at.desc()).all()
    por_prioridad: dict = {}
    for t in filas:
        clave = getattr(t.priority, "value", t.priority)
        por_prioridad[clave] = por_prioridad.get(clave, 0) + 1
    return {"dias": int(args.get("dias") or 90), "total": len(filas), "por_prioridad": por_prioridad,
            "abiertas": sum(1 for t in filas if t.resolved_at is None),
            "ultimas": [{"numero": t.number, "titulo": t.title, "prioridad": getattr(t.priority, "value", t.priority),
                         "estado": getattr(t.status, "value", t.status), "abierta": comun.iso(t.created_at)}
                        for t in filas[:TOPE_DE_FILAS]]}


def _gasto(db, cliente, client_id: str, args: dict) -> dict:
    from app.services.portal_valor.proyecto import gasto_por_fase
    return {"proyectos": gasto_por_fase(db, cliente)}


def _decisiones(db, cliente, client_id: str, args: dict) -> dict:
    from sqlalchemy import or_
    from app.models.ai_chat import AIMeeting
    proyectos = [p.id for p in comun.proyectos_visibles(db, cliente)] or [""]
    filas = (db.query(AIMeeting).filter(AIMeeting.organization_id == cliente.organization_id,
                                        or_(AIMeeting.client_id == client_id, AIMeeting.project_id.in_(proyectos)),
                                        AIMeeting.decisions.isnot(None))
             .order_by(AIMeeting.meeting_date.desc()).limit(int(args.get("reuniones") or 3)).all())
    salida = []
    for m in filas:
        try:
            decisiones = json.loads(m.decisions or "[]")
        except ValueError:
            decisiones = []
        salida.append({"reunion": m.title, "fecha": comun.iso(m.meeting_date),
                       "decisiones": [d if isinstance(d, str) else (d.get("text") or d.get("decision") or "")
                                      for d in decisiones][:TOPE_DE_FILAS]})
    return {"reuniones": salida}


def _aprobaciones(db, cliente, client_id: str, args: dict) -> dict:
    from app.services.portal_valor.aprobaciones import listar_del_cliente
    filas = listar_del_cliente(db, cliente, args.get("estado"))
    return {"aprobaciones": [{k: a[k] for k in ("codigo", "titulo", "tipo", "estado", "importe", "moneda",
                                                 "fecha_limite", "decidida")} for a in filas[:TOPE_DE_FILAS]]}


def _facturas(db, cliente, client_id: str, args: dict) -> dict:
    from app.services.portal_valor.facturas import listar
    datos = listar(db, cliente)
    return {"resumen": datos["resumen"], "prevision": datos["prevision"][:TOPE_DE_FILAS],
            "facturas": [{k: f[k] for k in ("numero", "total", "moneda", "emitida", "vence", "cobro")}
                         for f in datos["facturas"][:TOPE_DE_FILAS]]}


def _valor(db, cliente, client_id: str, args: dict) -> dict:
    from app.services.portal_valor.portada import valor
    datos = valor(db, cliente)
    return {"indicadores": datos["indicadores"],
            "resultados": [{k: r[k] for k in ("indicador", "unidad", "estado", "objetivo", "real", "progreso")}
                           for r in datos["resultados"]]}


def _proyectos(db, cliente, client_id: Optional[str], args: dict) -> dict:
    from app.services.ai_modules.client_portal import get_client_project_data
    return get_client_project_data(cliente, db)


def _herramientas() -> dict:
    from app.services.ai_chat.tool_execution.politica import POLITICAS_DEL_PORTAL
    from app.services.mcp_herramientas import Herramienta
    dias = {"type": "integer", "minimum": 1, "maximum": 3650, "default": 90}
    defs = [
        ("cuenta_incidencias", "Incidencias de la cuenta en los últimos N días (por prioridad, abiertas, últimas).",
         {"dias": dias, "prioridad": {"type": "string", "enum": list(PRIORIDADES_DE_TICKET)}},
         _incidencias, None),
        ("cuenta_gasto", "Horas previstas y consumidas por proyecto y fase.", {}, _gasto, "can_view_budget"),
        ("cuenta_decisiones", "Decisiones de las últimas reuniones con el cliente.",
         {"reuniones": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3}}, _decisiones, None),
        ("cuenta_aprobaciones", "Aprobaciones pedidas al cliente y su estado.",
         {"estado": {"type": "string", "enum": ["pendiente", "aprobada", "rechazada", "retirada"]}},
         _aprobaciones, None),
        ("cuenta_facturas", "Facturas, cobro pendiente y previsión de facturación.", {}, _facturas,
         "can_view_budget"),
        ("cuenta_valor", "Resultados de negocio conseguidos (valor) y su avance.", {}, _valor, None),
        ("cuenta_proyectos", "Sus proyectos: estado, avance, fechas y tareas abiertas.", {}, _proyectos, None),
    ]
    return {n: Herramienta(nombre=n, titulo=n, descripcion=d, propiedades=p, politica=POLITICAS_DEL_PORTAL.get(n),
                           escribe=False, manejador=f,
                           extra={"permiso": perm, "empresa": n not in SIN_EMPRESA_CLIENTE})
            for n, d, p, f, perm in defs}


#: Herramientas que no necesitan empresa cliente (el resto acota por ella).
SIN_EMPRESA_CLIENTE = frozenset({"cuenta_proyectos"})
#: Las que se enseñan sin IA (tarjetas de datos), en este orden.
POR_DEFECTO = ("cuenta_incidencias", "cuenta_aprobaciones", "cuenta_valor", "cuenta_proyectos")


def disponibles(cliente, con_empresa: bool = True) -> dict:
    """Las herramientas que este usuario del portal puede usar (por sus permisos y si tiene empresa cliente)."""
    return {n: h for n, h in _herramientas().items()
            if (not h.extra["permiso"] or getattr(cliente, h.extra["permiso"], False))
            and (con_empresa or not h.extra["empresa"])}


def ejecutar(db, cliente, nombre: str, args: Optional[dict]) -> dict:
    """Una herramienta: política del portal (falla cerrado), permiso del usuario y argumentos validados."""
    from app.services.ai_chat.tool_execution.politica import codigo_de_denegacion_del_portal
    from app.services.mcp_herramientas import ArgumentosNoValidos, validar
    h = _herramientas().get(nombre)
    motivo = codigo_de_denegacion_del_portal(db, cliente, nombre)
    if h is None or motivo:
        codigo, datos = motivo or ("herramienta_sin_politica", {"herramienta": nombre})
        raise error(403, codigo, **datos)
    if h.extra["permiso"]:
        comun.exigir(cliente, h.extra["permiso"])
    try:
        limpios = validar(h, args or {})
    except ArgumentosNoValidos:
        raise error(422, "valor_no_valido", campo="args")
    return h.manejador(db, cliente, comun.cliente_de(db, cliente) if h.extra["empresa"] else None, limpios)


# ── Conversación ────────────────────────────────────────────────────────────────────────────────────────────────────
def _ia(db, cliente, mensajes: list, sistema: str) -> Optional[str]:
    from app.services import rgpd_tratamiento as rt
    from app.services.ai_provider_service import call_ai, es_aviso_de_ia
    if rt.bloqueado(db, cliente.organization_id, rt.IA, "ia/portal-asistente-de-cuenta",
                    email=getattr(cliente, "email", None)):
        return None
    tope = int(comun.ajustes(db, cliente.organization_id).PORTAL_ASISTENTE_CUENTA_MAX_TOKENS or 700)
    try:
        texto = call_ai(db, mensajes, system=sistema, module=comun.MODULO_IA, max_tokens=tope,
                        organization_id=cliente.organization_id)
    except Exception:
        logger.info("asistente de la cuenta: IA no disponible", exc_info=True)
        return None
    return None if not texto or es_aviso_de_ia(texto) else texto


def _json(texto: Optional[str]) -> Optional[dict]:
    from app.services.service_desk.asistente_del_portal_ia import _json as leer
    return leer(texto or "")


def _proponer_peticion(db, cliente, peticion: dict) -> Optional[dict]:
    from app.services.service_desk.asistente_del_portal import _proponer
    if not getattr(cliente, "can_request_changes", False):
        return None
    titulo = str(peticion.get("titulo") or "").strip()[:255]
    if not titulo:
        return None
    propuesta = _proponer(db, cliente, "feature_request",
                          {"title": titulo, "description": str(peticion.get("descripcion") or titulo)[:4000]},
                          engine="ai")
    comun.auditar_cliente(db, cliente, "propose", "portal_asistente_cuenta", propuesta["id"], "feature_request",
                          {"titulo": titulo})
    db.commit()
    return {"accion": propuesta["id"], "tipo": "peticion", "titulo": titulo, "caduca": propuesta["expires_at"]}


def responder(db, cliente, mensaje: str, historial: list, idioma: str, *, con_empresa: bool = True,
              contexto: str = "") -> dict:
    """La parte de la cuenta del asistente único: herramientas, respuesta y propuesta de petición.

    `respuesta` None = solo tarjetas de datos (sin IA). `contexto`: lo que se añade a la redacción (artículos públicos
    de la base de conocimiento, `kb_calidad.contexto`). No audita ni guarda la conversación: lo hace quien llama.
    """
    utiles = disponibles(cliente, con_empresa)
    catalogo = json.dumps([{"nombre": h.nombre, "descripcion": h.descripcion, "args": h.propiedades}
                           for h in utiles.values()], ensure_ascii=False)
    mensajes = [*historial, {"role": "user", "content": mensaje[:2000]}]
    plan = _json(_ia(db, cliente, mensajes, _SISTEMA_ELEGIR.format(catalogo=catalogo)))
    datos, usadas, motor = {}, [], "ia" if plan else "reglas"
    pedidas = (plan or {}).get("herramientas") or []
    if not plan:
        pedidas = [{"nombre": n, "args": {}} for n in POR_DEFECTO]
    for p in pedidas[:4]:
        nombre = (p or {}).get("nombre") if isinstance(p, dict) else None
        if nombre not in utiles:
            continue
        try:
            datos[nombre] = ejecutar(db, cliente, nombre, p.get("args") if isinstance(p.get("args"), dict) else {})
            usadas.append(nombre)
        except Exception:
            logger.info("asistente de la cuenta: %s no disponible", nombre, exc_info=True)
    respuesta = None
    if plan:
        respuesta = _ia(db, cliente, [{"role": "user", "content": mensaje[:2000]}],
                        _SISTEMA_REDACTAR.format(idioma=idioma,
                                                 datos=json.dumps(datos, ensure_ascii=False, default=str)[:8000])
                        + (contexto or ""))
    propuesta = _proponer_peticion(db, cliente, plan["peticion"]) \
        if plan and isinstance(plan.get("peticion"), dict) else None
    return {"respuesta": respuesta.strip() if respuesta else None, "motor": motor, "datos": datos,
            "herramientas": usadas, "propuesta": propuesta}


def confirmar(db, cliente, accion_id: str) -> dict:
    """El cliente confirma la petición propuesta: se crea como desde el portal (`create_feature_request`)."""
    from datetime import datetime, timezone
    from pydantic import BaseModel
    from app.services.client_portal_service.peticiones import create_feature_request
    from app.services.service_desk.asistente_del_portal import _accion_del_cliente
    fila = _accion_del_cliente(db, cliente, accion_id)
    if fila.action != "feature_request":
        raise error(422, "accion_desconocida")
    comun.exigir(cliente, "can_request_changes")
    params = json.loads(fila.params_json or "{}")

    class _Peticion(BaseModel):
        title: str
        description: str

    fr = create_feature_request(_Peticion(title=params["title"], description=params["description"]), cliente, db)
    fila.status, fila.decided_at = "executed", datetime.now(timezone.utc)
    fila.result_json = json.dumps({"codigo": fr.get("code")})
    comun.auditar_cliente(db, cliente, "confirm", "portal_asistente_cuenta", fila.id, "feature_request",
                          {"codigo": fr.get("code")})
    db.commit()
    return {"codigo": fr.get("code"), "titulo": fr.get("title")}


def cancelar(db, cliente, accion_id: str) -> dict:
    from app.services.service_desk.asistente_del_portal import cancelar as cancelar_del_portal
    return cancelar_del_portal(db, cliente, accion_id)
