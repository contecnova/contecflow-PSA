"""Etiquetas legibles de los registros: nunca un identificador a la vista (30-11-2026).

Regla permanente: nada que vea una persona (pantallas, avisos, correos, errores,
exportaciones, respuestas de la IA) muestra UUID, ids internos ni nombres
técnicos. Se muestra «código · nombre» («PRJ-0001 · Rediseño web»,
«TCK-00042 · No arranca el portátil») o el nombre de la persona («Ana Torres»).

Este módulo resuelve esas etiquetas por empresa (multitenant: siempre filtra
por `organization_id`) y en bloque (`etiquetas`), para que los servicios
devuelvan la etiqueta JUNTO al id (campos nuevos, sin romper la API) y los
textos de error y de aviso usen el nombre, no el id.

Si el registro no existe o es de otra empresa devuelve None: quien llama pinta
su respaldo traducido («Proyecto no disponible»), nunca el id.

El motor analítico tiene su propia capa con política de columnas y seudónimos
(`app/services/analitica/salida/legible.py`, docs/MOTOR_ANALITICO.md §18); esto
es lo mínimo para el resto de la herramienta. Doc: docs/GUIA_DE_DISENO.md
«Nunca ids a la vista».
"""
from __future__ import annotations

import logging
from typing import Iterable, Optional

from sqlalchemy.orm import Session

_logger = logging.getLogger(__name__)


def _modelos() -> dict:
    """tipo → (modelo, atributo de código o None, atributo de nombre). Import perezoso."""
    from app.models.clients import Client
    from app.models.pipeline import Contract, Opportunity, Risk
    from app.models.project import Project
    from app.models.resources import ChangeRequest, Deliverable
    from app.models.service_desk.cmdb import ConfigurationItem
    from app.models.service_desk.problems import Problem
    from app.models.service_desk.tickets import Ticket
    from app.models.service_desk.changes import ITSMChangeRequest
    from app.models.task import Task
    from app.models.portfolio import PortfolioProposal
    from app.models.documents import Document
    from app.models.epics import Epic, WikiPage
    return {
        "project": (Project, "code", "name"),
        "task": (Task, "code", "title"),
        "ticket": (Ticket, "number", "title"),
        "problem": (Problem, "number", "title"),
        "itsm_change": (ITSMChangeRequest, "number", "title"),
        "client": (Client, None, "name"),
        "ci": (ConfigurationItem, "code", "name"),
        "opportunity": (Opportunity, "code", "name"),
        "contract": (Contract, "code", "name"),
        "risk": (Risk, "code", "title"),
        "change_request": (ChangeRequest, "code", "title"),
        "deliverable": (Deliverable, "code", "name"),
        "proposal": (PortfolioProposal, None, "title"),
        "document": (Document, None, "title"),
        "epic": (Epic, None, "title"),
        "wiki_page": (WikiPage, None, "title"),
    }


#: Sinónimos de tipo que usan los distintos módulos (entity_type, resource…).
_ALIAS = {
    "projects": "project", "proyecto": "project",
    "tasks": "task", "tarea": "task",
    "tickets": "ticket", "sd_ticket": "ticket", "incident": "ticket", "service_request": "ticket",
    "problems": "problem", "sd_problem": "problem",
    "change": "itsm_change", "sd_change": "itsm_change", "itsm_change_request": "itsm_change",
    "clients": "client", "cliente": "client",
    "cmdb": "ci", "configuration_item": "ci", "sd_ci": "ci",
    "opportunities": "opportunity", "oportunidad": "opportunity",
    "contracts": "contract",
    "risks": "risk", "riesgo": "risk",
    "change_requests": "change_request", "cr": "change_request",
    "deliverables": "deliverable",
    "portfolio_proposal": "proposal", "propuesta": "proposal",
    "documents": "document", "documento": "document",
    "epics": "epic",
    "users": "user", "usuario": "user", "persona": "user",
}


def tipo_normalizado(tipo: Optional[str]) -> Optional[str]:
    if not tipo:
        return None
    t = str(tipo).strip().lower()
    return _ALIAS.get(t, t)


def _unir(codigo: Optional[str], nombre: Optional[str]) -> Optional[str]:
    partes = [p for p in (codigo, nombre) if p]
    return " · ".join(partes) if partes else None


def _personas(db: Session, org: Optional[str], ids: list) -> dict:
    from app.models.user import User, UserOrganizationMembership
    q = db.query(User.id, User.full_name).filter(User.id.in_(ids))
    if org:
        miembros = db.query(UserOrganizationMembership.user_id).filter(
            UserOrganizationMembership.organization_id == org)
        q = q.filter((User.organization_id == org) | User.id.in_(miembros))
    return {i: n for i, n in q.all() if n}


def etiquetas(db: Session, org: Optional[str], tipo: Optional[str], ids: Iterable) -> dict:
    """{id: etiqueta} de los registros de `tipo` de la empresa `org`. Nunca lanza.

    Los ids que no se encuentran (borrados, de otra empresa o de un tipo que no
    se conoce) no salen en el diccionario: quien llama pinta su respaldo.
    """
    limpios = sorted({str(i) for i in ids if i})
    t = tipo_normalizado(tipo)
    if not limpios or not t:
        return {}
    try:
        if t == "user":
            return _personas(db, org, limpios)
        modelos = _modelos()
        if t not in modelos:
            return {}
        modelo, cod, nom = modelos[t]
        cols = [modelo.id, getattr(modelo, nom)] + ([getattr(modelo, cod)] if cod else [])
        q = db.query(*cols).filter(modelo.id.in_(limpios))
        if org and hasattr(modelo, "organization_id"):
            q = q.filter(modelo.organization_id == org)
        salida = {}
        for fila in q.all():
            etiqueta = _unir(fila[2] if cod else None, fila[1])
            if etiqueta:
                salida[str(fila[0])] = etiqueta
        return salida
    except Exception:  # noqa: BLE001 - una etiqueta nunca rompe la respuesta
        _logger.debug("etiquetas_legibles: no se pudo resolver %s", t, exc_info=True)
        return {}


def etiqueta(db: Session, org: Optional[str], tipo: Optional[str], ident) -> Optional[str]:
    """La etiqueta de un solo registro; None si no se encuentra."""
    if not ident:
        return None
    return etiquetas(db, org, tipo, [ident]).get(str(ident))


def etiqueta_proyecto(db: Session, org: Optional[str], project_id) -> Optional[str]:
    return etiqueta(db, org, "project", project_id)


def etiqueta_persona(db: Session, org: Optional[str], user_id) -> Optional[str]:
    return etiqueta(db, org, "user", user_id)


def anotar(db: Session, org: Optional[str], filas: list, campo_id: str, tipo: Optional[str] = None,
           *, campo_tipo: Optional[str] = None, destino: Optional[str] = None) -> list:
    """Añade a cada fila (dict) la etiqueta de `campo_id` en `destino` (por defecto `<campo>_label`).

    Con `campo_tipo`, el tipo sale de cada fila (registros polimórficos:
    `entity_type` + `entity_id`). Devuelve las mismas filas. Nunca lanza.
    """
    destino = destino or (campo_id[:-3] if campo_id.endswith("_id") else campo_id) + "_label"
    if campo_tipo:
        por_tipo: dict = {}
        for f in filas:
            por_tipo.setdefault(tipo_normalizado(f.get(campo_tipo)), []).append(f.get(campo_id))
        mapas = {t: etiquetas(db, org, t, ids) for t, ids in por_tipo.items() if t}
        for f in filas:
            f[destino] = mapas.get(tipo_normalizado(f.get(campo_tipo)), {}).get(str(f.get(campo_id) or ""))
        return filas
    mapa = etiquetas(db, org, tipo, [f.get(campo_id) for f in filas])
    for f in filas:
        f[destino] = mapa.get(str(f.get(campo_id) or ""))
    return filas


def nombre_de_fichero(*partes, extension: str = "") -> str:
    """Nombre de descarga legible («presupuesto-2027-marketing.csv»): ASCII, sin ids. Nunca vacío."""
    import re
    import unicodedata
    trozos = []
    for p in partes:
        if p is None or str(p).strip() == "":
            continue
        t = unicodedata.normalize("NFKD", str(p)).encode("ascii", "ignore").decode("ascii").lower()
        t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
        if t:
            trozos.append(t)
    base = "-".join(trozos)[:80].strip("-") or "documento"
    return f"{base}.{extension.lstrip('.')}" if extension else base
