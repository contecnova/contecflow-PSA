"""Esquemas de respuesta de las rutas GET más usadas (PENDIENTE 149, 22-12-2026).

Cada esquema declara solo lo que el servicio da SIEMPRE y con su tipo real (leído del serializador que se cita); el
resto de claves sale igual gracias a `Salida` (``extra="allow"`` y la misma codificación JSON de antes, ver
`app/schemas/salida.py`). Declarar un campo de más o con otro tipo haría fallar la respuesta: antes de añadir uno,
leer el serializador.
"""
from __future__ import annotations

from typing import Any, List, Optional

from app.schemas._dinero import Dinero
from app.schemas.salida import Salida


# ── Service Desk ────────────────────────────────────────────────────────────────

class TicketSalida(Salida):
    """`sla_service.ticket_out` (y el detalle de `ticket_read_service`, que lo amplía)."""

    id: str
    number: str
    title: str
    status: Optional[str] = None
    status_label: Optional[str] = None
    priority: Optional[str] = None
    priority_label: Optional[str] = None
    ticket_type: Optional[str] = None
    requester_name: Optional[str] = None
    assigned_to_id: Optional[str] = None


class RegistroDeTiempoDeTicketSalida(Salida):
    """`ticket_ops_service.list_ticket_time`."""

    id: str
    user_id: Optional[str] = None
    user_name: Optional[str] = None


# ── Clientes ────────────────────────────────────────────────────────────────────

class ClienteSalida(Salida):
    """`client_service.get_client_detail` (recortada por `politica_de_visibilidad`)."""

    id: str
    name: Optional[str] = None


class ContactoDeClienteSalida(Salida):
    """`client_service.list_contacts` (al externo le llega sin email ni teléfono)."""

    id: Optional[str] = None
    full_name: Optional[str] = None


class ProyectoDeClienteSalida(Salida):
    """`client_service.list_client_projects`."""

    id: str
    code: Optional[str] = None
    name: Optional[str] = None


# ── Gastos ──────────────────────────────────────────────────────────────────────

class GastoSalida(Salida):
    """`expense_service.serialize_expense`."""

    id: str
    code: Optional[str] = None
    user_id: Optional[str] = None
    project_id: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[Dinero] = None
    currency: Optional[str] = None
    status: Optional[str] = None
    expense_date: Optional[str] = None


class TotalesDeGastosSalida(Salida):
    """`expense_service.totales_de_lista`: sobre todos los filtrados, no la página."""

    count: int
    total_amount: Dinero
    submitted_count: int


class JustificanteSalida(Salida):
    """`gastos_avanzados._adjunto_dict`."""

    id: str
    filename: Optional[str] = None
    content_type: Optional[str] = None
    document_type: Optional[str] = None


class JustificantesDeGastoSalida(Salida):
    items: List[JustificanteSalida]


class ParteDeGastoSalida(Salida):
    """`gastos_avanzados.reparto`."""

    project_id: Optional[str] = None
    project_name: Optional[str] = None


class RepartoDeGastoSalida(Salida):
    items: List[ParteDeGastoSalida]


class UrlFirmadaSalida(Salida):
    url: str


# ── Aprobaciones ────────────────────────────────────────────────────────────────

class FlujoDeAprobacionSalida(Salida):
    """`approval_engine._base.serialize_workflow`."""

    id: str
    name: Optional[str] = None
    description: Optional[str] = None
    entity_type: Optional[str] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    step_count: int


class SolicitudDeAprobacionSalida(Salida):
    """`approval_engine._base.serialize_approval_request` (en «pendientes de mí», con el paso)."""

    id: str
    workflow_id: Optional[str] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    entity_summary: Optional[str] = None
    requester_name: Optional[str] = None
    status: Optional[str] = None


class GrupoDeAprobadoresSalida(Salida):
    """`approval_engine.groups.serialize_approval_group`."""

    id: str
    name: Optional[str] = None
    description: Optional[str] = None
    member_ids: List[Any] = []


class PendientesDeMiSalida(Salida):
    pending_count: int


class AusenciaYDelegacionSalida(Salida):
    delegate_id: Optional[str] = None
    away_from: Optional[str] = None
    away_until: Optional[str] = None


class AuditoriaFinancieraSalida(Salida):
    request_id: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    entries: List[Any] = []


class SolicitudPorCorreoSalida(Salida):
    """`approval_engine.por_correo.resumen`."""

    request_id: str
    entity_type: Optional[str] = None
    summary: Optional[str] = None


# ── Personas ────────────────────────────────────────────────────────────────────

class CadenaDeAprobacionSalida(Salida):
    user_id: str
    user_name: Optional[str] = None
    chain: List[Any]
    direct_approver: Optional[Any] = None


# ── Notificaciones ──────────────────────────────────────────────────────────────

class NotificacionSalida(Salida):
    """El listado de `/notifications` (hoy una muestra fija)."""

    id: int
    message: str
    read: bool
