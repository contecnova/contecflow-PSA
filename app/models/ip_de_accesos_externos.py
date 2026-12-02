"""IP de las consultas de los externos por enlace, fuera de la cadena de auditoría (01-12-2026, migración 260).

Docs: docs/seguridad/ip_de_accesos_externos.md.

Desde la migración 243 (D-15) cada consulta de un auditor externo por enlace (módulo de Auditorías y de
Certificaciones) es una entrada de la auditoría común encadenada (`audit_logs`), y la IP iba en esa entrada.
La IP entra en la huella de la cadena (`app.db.cadena_auditoria.CAMPOS`) y `audit_logs` es de solo añadir:
ni la supresión RGPD del auditor ni una retención podían quitarla sin romper la verificación.

Desde la 260 la IP en claro vive AQUÍ y la entrada de la cadena guarda solo la referencia (`ip_ref` = id de
esta fila) y una huella con clave (`ip_huella`, HMAC de la referencia y la IP). Así:

- la cadena sigue verificándose igual (lo sellado es la referencia y la huella, que no cambian);
- la IP se puede borrar: al vencer su plazo (`EXTERNAL_ACCESS_IP_RETENTION_DAYS`, pasada diaria de
  retención), al suprimir al auditor (RGPD art. 17) y en la baja de la empresa; siempre salvo bloqueo legal
  (tipo `ip_de_accesos_externos` de `app/db/bloqueo_legal.py`);
- mientras exista, se puede comprobar que no se ha cambiado (la huella la sella la cadena).

`organization_id` NOT NULL (filtro del ORM, sellado y RLS).
"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, func

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


#: De qué módulo es la consulta (el `resource` de la entrada de la cadena).
ORIGENES = ("auditorias", "certificaciones")


class IpDeAccesoExterno(Base):
    __tablename__ = "ip_de_accesos_externos"

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    #: `auditorias` o `certificaciones` (ORIGENES).
    origen = Column(String(20), nullable=False)
    #: El acceso por enlace (`aud_accesos.id` o `cert_accesos.id`); sin clave ajena: el acceso puede borrarse
    #: con su retención y la IP tiene la suya.
    acceso_id = Column(String(36), nullable=True, index=True)
    #: Quién: la clave del externo (`auditor:<id>`, `cliente:<org>:<id>`, `proveedor:<id>`). Por ella se borra
    #: al suprimir a la persona.
    externo = Column(String(120), nullable=True, index=True)
    ip = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
