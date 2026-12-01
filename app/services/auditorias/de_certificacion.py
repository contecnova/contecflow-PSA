"""Auditorías F6: las auditorías de Certificaciones por las rutas de Auditorías (D2, retirada de los alias).

Docs: docs/AUDITORIAS.md §15.2 y docs/integraciones/RUTAS_OBSOLETAS.md. Desde F0 las auditorías, hallazgos y acciones
de Certificaciones son filas `aud_*` con `origen = 'certificacion'` y su lógica es la fachada
`certificaciones/auditorias.py` (mismas reglas: no cerrar favorable con NC mayor abierta, quien corrige no cierra,
quien hace no verifica). Las 14 rutas `/certificaciones/auditorias|hallazgos|acciones` eran alias para no romper la
pantalla; en F6 la pantalla de Certificaciones usa `/auditorias` y esas rutas quedan OBSOLETAS (siguen respondiendo
para integraciones externas, fuera de OpenAPI y marcadas `deprecated`).

Este módulo es lo que faltaba en `/auditorias` para las filas de Certificaciones (lo demás —corregir, cerrar, acciones,
hecha, verificar— ya iba por la fachada desde F2, `hallazgos._de_certificacion`): listar las de un programa, crear,
editar el plan/estado y registrar un hallazgo, con la ficha de Certificaciones de siempre. Exige, además de la
capacidad de la ruta de Auditorías, la de Certificaciones que pedía el alias (`certificaciones.ver` para leer,
`certificaciones.auditar` para escribir). Sin lógica propia: todo va a la fachada.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import ORIGEN_CERTIFICACION, AudAuditoria
from app.services.auditorias.comun import exigir_capacidad, org_de

#: Campos de una auditoría que solo tienen sentido en las de Certificaciones (los ignora la ejecución del módulo).
CAMPOS_CERT = ("programa_cert_id", "marco", "entidad_id", "auditor_externo_id", "fecha_inicio", "fecha_fin", "plan",
               "agenda", "muestras", "resultado", "conclusion", "estado")


def _fachada():
    from app.services.certificaciones import auditorias as cert
    return cert


def es_de_certificacion(db: Session, usuario, auditoria_id: str) -> bool:
    """¿Es una auditoría de Certificaciones de la empresa? (La de otra empresa no lo es: la ruta del módulo da 404.)"""
    a = db.get(AudAuditoria, auditoria_id) if auditoria_id else None
    return a is not None and a.organization_id == org_de(usuario) and a.origen == ORIGEN_CERTIFICACION


def _a_la_fachada(datos: dict) -> dict:
    """Los nombres del módulo → los de la fachada (`programa_cert_id` → `programa_id`, `auditor_externo_id` →
    `auditor_id`). Lo que no viene, no se toca."""
    salida = {k: v for k, v in datos.items() if k in CAMPOS_CERT + ("tipo", "titulo", "responsable_id")}
    if "programa_cert_id" in salida:
        salida["programa_id"] = salida.pop("programa_cert_id")
    if "auditor_externo_id" in salida:
        salida["auditor_id"] = salida.pop("auditor_externo_id")
    salida.pop("titulo", None)             # las de Certificaciones no tienen título propio
    return salida


def solo_del_modulo(datos: dict) -> dict:
    """Quita los campos de Certificaciones (una auditoría del módulo no los usa)."""
    return {k: v for k, v in datos.items() if k not in CAMPOS_CERT}


def listar(db: Session, usuario, programa_id: Optional[str]) -> list[dict]:
    exigir_capacidad(db, usuario, "certificaciones.ver")
    return _fachada().listar(db, usuario, programa_id)


def hallazgos(db: Session, usuario, programa_id: Optional[str], *, solo_abiertos: bool = False) -> list[dict]:
    exigir_capacidad(db, usuario, "certificaciones.ver")
    return _fachada().hallazgos(db, usuario, programa_id=programa_id, solo_abiertos=solo_abiertos)


def crear(db: Session, usuario, datos: dict) -> dict:
    exigir_capacidad(db, usuario, "certificaciones.auditar")
    if not datos.get("programa_cert_id"):
        raise error(422, "aud_campo_no_valido", campo="programa_cert_id")
    return _fachada().crear(db, usuario, _a_la_fachada(datos))


def editar(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    exigir_capacidad(db, usuario, "certificaciones.auditar")
    cambios = _a_la_fachada(datos)
    cambios.pop("programa_id", None)       # una auditoría no cambia de programa
    return _fachada().editar(db, usuario, auditoria_id, cambios)


def crear_hallazgo(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    exigir_capacidad(db, usuario, "certificaciones.auditar")
    return _fachada().crear_hallazgo(db, usuario, auditoria_id, datos)
