"""Referencias de la importación, resueltas en lote (PENDIENTE 98).

Una consulta por tipo de referencia para todo el fichero, nunca una por fila. Se busca por lo que escribe una
persona (correo, código, nombre o NIF), nunca por identificador. La sesión filtra por empresa (RLS): lo de otra
empresa no existe para la importación.
"""
from __future__ import annotations

from typing import Iterable

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.services.importacion.motor import Fila, normalizar


def valores(filas: list[Fila], *columnas: str) -> set[str]:
    """Los valores escritos en esas columnas (tal cual, sin vacíos)."""
    return {str(f.valores[c]).strip() for f in filas for c in columnas if f.valores.get(c) not in (None, "")}


def _minusculas(textos: Iterable[str]) -> list[str]:
    return sorted({t.lower() for t in textos})


def personas_por_correo(db: Session, correos: set[str]) -> dict[str, str]:
    """{correo normalizado: id} de las personas de la empresa con esos correos."""
    if not correos:
        return {}
    from app.models.user import User
    filas = db.query(User.id, User.email).filter(func.lower(User.email).in_(_minusculas(correos))).all()
    return {normalizar(email): uid for uid, email in filas}


def proyectos_por_codigo(db: Session, codigos: set[str]) -> dict[str, tuple[str, str]]:
    """{código normalizado: (id, código)} de los proyectos de la empresa, también los dados de baja (el código
    no se puede repetir)."""
    if not codigos:
        return {}
    from app.models.project import Project
    filas = db.query(Project.id, Project.code).filter(func.lower(Project.code).in_(_minusculas(codigos))).all()
    return {normalizar(code): (pid, code) for pid, code in filas}


def clientes_por_nombre_o_nif(db: Session, textos: set[str]) -> tuple[dict[str, tuple[str, str]], frozenset]:
    """({nombre o NIF normalizado: (id, nombre)}, ambiguos): los clientes activos de la empresa.

    Un nombre que tienen dos clientes es ambiguo (la fila tiene que usar el NIF).
    """
    if not textos:
        return {}, frozenset()
    from app.models.clients import Client
    bajas = _minusculas(textos)
    filas = db.query(Client.id, Client.name, Client.tax_id).filter(
        Client.is_active.is_(True), or_(func.lower(Client.name).in_(bajas), func.lower(Client.tax_id).in_(bajas)),
    ).all()
    indice: dict[str, tuple[str, str]] = {}
    ambiguos: set[str] = set()
    for cid, nombre, nif in filas:
        for clave in {normalizar(nombre), normalizar(nif)} - {""}:
            if clave in indice and indice[clave][0] != cid:
                ambiguos.add(clave)
            indice[clave] = (cid, nombre)
    return indice, frozenset(ambiguos)


def proyectos_con_ficha(db: Session, codigos: set[str]) -> dict[str, object]:
    """{código normalizado: Project} de los proyectos de la empresa con esos códigos (PENDIENTE 99: imputaciones y
    gastos necesitan la ficha para aplicar las reglas del alta: pertenencia y estado)."""
    if not codigos:
        return {}
    from app.models.project import Project
    filas = db.query(Project).filter(func.lower(Project.code).in_(_minusculas(codigos))).all()
    return {normalizar(p.code): p for p in filas}


def tareas_por_codigo(db: Session, codigos: set[str]) -> dict[str, object]:
    """{código normalizado: Task} de las tareas activas de la empresa con esos códigos (TSK-…)."""
    if not codigos:
        return {}
    from app.models.task import Task
    filas = db.query(Task).filter(func.lower(Task.code).in_(_minusculas(codigos)), Task.is_active.is_(True)).all()
    return {normalizar(t.code): t for t in filas}
