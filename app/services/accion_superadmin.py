"""Registro de lo que hace el superadministrador de la plataforma (29-11-2026).

Carencia del producto medida en el programa «contecflow como proveedor» (docs/propuestas/
CERTIFICACIONES.md §5, «acceso privilegiado: … registro de lo que hace un superadmin»; ISO 27001
A.8.2/A.8.15, TISAX 4.2.1, SOX ITGC de accesos privilegiados, IEC 62443-3-3 SR 2.8).

El superadmin trabaja sin filtro de empresa y no todos los servicios auditan sus cambios. Aquí se
apunta **cada petición que modifica** (POST, PUT, PATCH, DELETE) que hace con su sesión o con una
credencial delegada suya: método, ruta (sin la cadena de consulta, que puede llevar tokens), IP,
y navegador. Va en una sesión aparte y se confirma
en el acto, así que queda aunque la petición falle o se deshaga: es el registro del intento.

Acción `SUPERADMIN_ACTION`, recurso `plataforma`, en la cadena global (sin empresa) del registro de
auditoría a prueba de manipulación. Se exporta al SIEM con severidad 7 (app/services/auditoria_siem.py).
Las lecturas no se registran (el sondeo del frontend llenaría la cadena); la elevación temporal de
privilegios y la grabación de sesión quedan como tarea del programa (PAM).
"""
from __future__ import annotations

import json
import logging

logger = logging.getLogger(__name__)

METODOS_QUE_MODIFICAN = frozenset({"POST", "PUT", "PATCH", "DELETE"})
ACCION = "SUPERADMIN_ACTION"


def registrar(request, user) -> None:
    """Apunta la petición si es de un superadmin y modifica. Nunca rompe la petición."""
    if not getattr(user, "is_superadmin", False):
        return
    metodo = (getattr(request, "method", "") or "").upper()
    if metodo not in METODOS_QUE_MODIFICAN:
        return
    estado = getattr(request, "state", None)
    if estado is not None and getattr(estado, "superadmin_registrado", False):
        return
    try:
        from app.db.contexto_de_tenant import declarar_sistema
        from app.db.session import SessionLocal
        from app.models.enterprise import AuditLog
        ruta = request.url.path if getattr(request, "url", None) is not None else ""
        cabeceras = getattr(request, "headers", {}) or {}
        cliente = getattr(request, "client", None)
        delegada = getattr(estado, "credencial_delegada", None) if estado is not None else None
        # 30-11-2026: con la empresa elegida de la sesión, si la hay (multitenant.md §5.1).
        meta = {"metodo": metodo, "ruta": ruta[:500],
                "credencial": (delegada or {}).get("tipo") if isinstance(delegada, dict) else None,
                "empresa": getattr(estado, "superadmin_empresa", None) if estado is not None else None}
        db = SessionLocal()
        try:
            declarar_sistema(db, "registro de acciones del superadmin")
            # 30-11-2026: fila de la cadena GLOBAL a propósito; sin `fila_global` el sellado
            # deducía por `user_id` la empresa de la ficha del superadmin.
            db.info["fila_global"] = True
            db.add(AuditLog(organization_id=None, user_id=user.id, user_name=getattr(user, "full_name", None),
                            action=ACCION, resource="plataforma", resource_name=f"{metodo} {ruta}"[:255],
                            metadata_=json.dumps({k: v for k, v in meta.items() if v}, default=str),
                            ip_address=(cliente.host if cliente else None),
                            user_agent=(cabeceras.get("user-agent") or "")[:500] or None))
            db.commit()
        finally:
            db.close()
        if estado is not None:
            estado.superadmin_registrado = True
    except Exception:  # el registro no debe tumbar la petición; se ve en el log
        logger.warning("no se pudo registrar la acción del superadmin", exc_info=True)
