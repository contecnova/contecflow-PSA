"""UN catálogo de acciones de los flujos (FLUJOS_EN_BPM.md, fase P5).

Antes cada motor traía su copia de las mismas acciones (medido el 30-11-2026):

| Acción | Copias | Implementación única |
|---|---|---|
| Llamar a un webhook | reglas `call_webhook` (urllib), flujos de automatización `webhook` (httpx), diseñador `http_call` (httpx) | `llamar_webhook` (guardia de salida central `cliente_httpx`: cada petición, redirección e IP final validadas) |
| Crear un ticket | BPMN `ticket`, diseñador `create_ticket` | `crear_ticket` (numeración del SD `next_ticket_number`) |
| Crear una tarea | reglas `create_task`, demanda `create_task` | `crear_tarea` (numeración común `next_numbered_code("task", "TSK")`) |
| Avisar | BPMN `notify`, reglas `notify_*`, flujos `notify`, diseñador `notify`, demanda, aprobaciones | ya era una: la mensajería única (`notifications.notify_user` / `notify_role`, bloque 1 de duplicados) |
| Abrir una aprobación | BPMN `approval`, reglas `create_approval`, demanda (paso con flujo) | ya era una: `approval_engine.fuentes.abrir` |
| Evaluar una política | BPMN `policy`, aprobaciones, demanda | ya era una: `politicas.motor.evaluar` |
| Esperar | BPMN temporizador, flujos `wait`, diseñador `wait` | el reloj común (`flujos_comunes.reloj`) |

Cada motor conserva su configuración (lo que guarda su editor) y la forma de su resultado (lo
que pintan sus pantallas); traduce y llama aquí. `CATALOGO` es la lista que lee el BPM.

La demanda crea sus tickets con `ticket_creation_service.build_internal_ticket` (el alta del
portal: SLA, enrutado, eventos) porque los crea a nombre de un solicitante real; BPMN y el
diseñador crean el ticket «de sistema» sin esos efectos, como siempre. Se documenta y no se
fuerza (FLUJOS_EN_BPM.md §6.5): pasarlos al alta del portal cambiaría su SLA y su asignación.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional
from app.core.errores import ErrorDeDominio
from app.models.service_desk import Ticket, TicketPriority, TicketType
from app.models.task import Task, TaskPriority
from app.services.numbering import next_numbered_code

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Accion:
    clave: str
    implementacion: str
    motores: tuple


#: El catálogo común (clave → implementación única y motores que la usan).
CATALOGO: dict[str, Accion] = {a.clave: a for a in (
    Accion("avisar", "app.services.notifications:notify_user|notify_role",
           ("bpmn", "aprobacion", "automatizacion_regla", "automatizacion_flujo", "disenador_sd", "demanda")),
    Accion("webhook", "app.services.flujos_comunes.acciones:llamar_webhook",
           ("automatizacion_regla", "automatizacion_flujo", "disenador_sd")),
    Accion("crear_ticket", "app.services.flujos_comunes.acciones:crear_ticket", ("bpmn", "disenador_sd")),
    Accion("crear_tarea", "app.services.flujos_comunes.acciones:crear_tarea", ("automatizacion_regla", "demanda")),
    Accion("aprobacion", "app.services.approval_engine.fuentes:abrir", ("bpmn", "automatizacion_regla", "demanda")),
    Accion("politica", "app.services.politicas.motor:evaluar", ("bpmn", "aprobacion", "demanda")),
    Accion("esperar", "app.services.flujos_comunes.reloj:RELOJES", ("bpmn", "automatizacion_flujo", "disenador_sd")),
    # FLUJOS_EN_BPM P4 (30-11-2026): los pasos de M4 y los nodos automáticos de M5 son acciones BPMN
    # (`bpmn_acciones`: `flujo_paso`, `sd_nodo`) que llaman a la implementación única de cada motor.
    Accion("paso_de_flujo", "app.services.bookings_service.cola_de_flujos:resultado_del_paso",
           ("bpmn", "automatizacion_flujo")),
    Accion("nodo_del_disenador", "app.services.service_desk.workflow_engine:_execute_node",
           ("bpmn", "disenador_sd")),
)}


# ── Webhook ──────────────────────────────────────────────────────────────────

@dataclass
class RespuestaWebhook:
    """Lo que pasó al llamar. `bloqueada`: la URL no podía salir (SSRF); no se llamó."""
    ok: bool
    status: Optional[int] = None
    texto: str = ""
    error: Optional[str] = None
    bloqueada: bool = False


def llamar_webhook(url: Optional[str], *, metodo: str = "POST", cabeceras: Optional[dict] = None,
                   json: Any = None, contenido: Any = None, timeout: float = 10.0,
                   https_obligatorio: bool = True, campo: str = "url") -> RespuestaWebhook:
    """Una llamada saliente de un flujo, con el guardia central de salida.

    Primero se valida la URL (`validate_outbound_url`: redes prohibidas, HTTPS si se exige) y
    después se llama con `cliente_httpx`, que vuelve a comprobar cada redirección y la IP a la que
    se conecta (DNS rebinding). Nunca lanza: el error va en la respuesta y cada motor decide qué
    rama toma. `ok` = respuesta 2xx.
    """
    # import tardío: los tests sustituyen `cliente_httpx`
    from app.core.outbound_url import cliente_httpx, validate_outbound_url
    if not url:
        return RespuestaWebhook(ok=False, error="url_obligatoria", bloqueada=True)
    try:
        validate_outbound_url(url, field=campo, require_https=https_obligatorio)
    except (ErrorDeDominio, ValueError) as exc:
        return RespuestaWebhook(ok=False, error=str(getattr(exc, "detail", None) or exc), bloqueada=True)
    try:
        with cliente_httpx(timeout=timeout) as cliente:
            r = cliente.request((metodo or "POST").upper(), url, headers=cabeceras or None,
                                json=json, content=contenido)
        return RespuestaWebhook(ok=200 <= r.status_code < 300, status=r.status_code, texto=r.text or "",
                                error=None if 200 <= r.status_code < 300 else f"HTTP {r.status_code}")
    except Exception as exc:  # un fallo de red es una rama del flujo, no una excepción
        logger.warning("webhook de flujo fallido (%s)", url, exc_info=True)
        # PENDIENTE 112: el texto de la excepción (red, DNS, TLS) queda en el registro; al flujo, el del catálogo.
        from app.core.resumen_de_error import resumen_de_error
        return RespuestaWebhook(ok=False, error=resumen_de_error(exc, codigo="servicio_externo_fallido",
                                                                 servicio=url)["error"])


# ── Ticket ───────────────────────────────────────────────────────────────────

def crear_ticket(db, *, org: Optional[str], titulo: str, descripcion: Optional[str], origen: str,
                 tipo: Optional[str] = None, prioridad: Optional[str] = None, proyecto_id: Optional[str] = None,
                 solicitante=None):
    """Un ticket creado por un flujo (sin SLA ni enrutado del alta del portal, como siempre).

    `tipo` y `prioridad` desconocidos caen en petición de servicio / P3. La descripción, que es
    obligatoria, cae al título. Hace `flush` y devuelve el ticket.
    """
    # import tardío: los tests sustituyen `next_ticket_number`
    from app.services.sla_service import next_ticket_number
    try:
        ttype = TicketType(tipo or TicketType.service_request.value)
    except ValueError:
        ttype = TicketType.service_request
    try:
        prio = TicketPriority(prioridad or TicketPriority.p3_medium.value)
    except ValueError:
        prio = TicketPriority.p3_medium
    t = Ticket(organization_id=org, number=next_ticket_number(ttype.value, db, org), ticket_type=ttype,
               title=(titulo or "")[:500], description=descripcion or titulo, status="new", priority=prio,
               source=origen, project_id=proyecto_id or None)
    if solicitante is not None:
        t.requester_user_id = solicitante.id
        t.requester_name = getattr(solicitante, "full_name", None)
        t.created_by_user_id = solicitante.id
    db.add(t)
    db.flush()
    return t


# ── Tarea ────────────────────────────────────────────────────────────────────

def crear_tarea(db, *, org: Optional[str], proyecto_id: str, titulo: str, descripcion: Optional[str] = None,
                asignado_id: Optional[str] = None, prioridad: Optional[str] = None, vence=None):
    """Una tarea creada por un flujo, con la numeración común de tareas (TSK-00001). `flush`."""
    datos = dict(organization_id=org, code=next_numbered_code(db, "task", prefix="TSK", padding=5),
                 project_id=proyecto_id, title=(titulo or "")[:500], description=descripcion,
                 assignee_id=asignado_id)
    if prioridad:
        datos["priority"] = TaskPriority(prioridad)
    if vence is not None:
        datos["due_date"] = vence
    t = Task(**datos)
    db.add(t)
    db.flush()
    return t
