"""Cobertura RGPD de todas las tablas con datos personales (30-11-2026, inventario GRC/BPM).

Medido en el inventario (docs/auditoria/2026-11-22/INVENTARIO_GRC_BPM.md §4): 359
tablas tienen columnas que identifican a una persona (`*_user_id`, correo,
teléfono, autor, responsable…). La copia del art. 15/20
(`cab_service/gdpr.py::_gdpr_portability_export`) se armaba módulo a módulo y
dejaba fuera la mayoría: ausencias, gastos, partes, evaluaciones, formación,
competencias, tareas asignadas, contratos, oportunidades, riesgos, OKR, ALM,
conversaciones con la IA, avisos, actividad… La supresión (art. 17) ya era
genérica (`supresion_service.suprimir_persona`: seudónimo de la ficha, copias
exactas del correo y del nombre y credenciales fuera).

Aquí la copia también es genérica y sin lista de tablas a mano:

- **Columnas de persona** de una tabla: las que apuntan a `users.id`, las de
  texto cuyo nombre es de persona (`user_id`, `*_user_id`, `*_by`, `*_por_id`,
  `owner_id`, `assignee_id`, `autor_id`, `responsable_id`…), las de correo y
  las de teléfono.
- **Copia genérica**: cada modelo con columnas de persona aporta las filas en
  las que alguna es la persona (su id, su correo o su teléfono). Va por la
  sesión de la petición, así que el filtro de empresa (`TenantSession`) la
  acota a la empresa que tramita la solicitud. Sin secretos (contraseñas,
  huellas, tokens, claves, vectores) ni binarios. Tope por tabla con aviso.
- **Fuera, con motivo** (`SIN_COPIA_GENERICA`): la ficha `users` (va como
  `user`), el registro de auditoría (evidencia encadenada; art. 17.3.b/e), las
  credenciales (se borran en la supresión) y lo que no es una persona usuaria.

`tests/test_vigilantes_grc_bpm_2026_11_30.py` falla si aparece una tabla con
columnas de persona que la copia genérica no alcanza y no está en la lista.
"""
from __future__ import annotations

import enum
import logging
import re
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import LargeBinary, String, Text, or_

logger = logging.getLogger(__name__)

#: Nombre de columna de texto que guarda el id de una persona usuaria.
_ID_DE_PERSONA = re.compile(
    r"^(user_id|.+_user_id|.+_by|.+_by_id|.+_por|.+_por_id|"
    r"(owner|assignee|assigned_to|requester|reporter|approver|reviewer|author|autor|solicitante|responsable|"
    r"auditor|auditado|persona|empleado|employee|signer|firmante|creator|manager|titular|revisor|aprobador)(_id)?)$",
    re.I)
_CORREO = re.compile(r"(^|_)(email|correo|e_mail)(_|$)", re.I)
_TELEFONO = re.compile(r"(^|_)(phone|telefono|mobile|movil)(_|$)", re.I)
#: Columnas que nunca salen en la copia.
_SECRETO = re.compile(r"password|hash|secret|token|(^|_)key$|api_key|salt|cipher|cifrad|otp|totp|private|"
                      r"embedding|vector|credential|credencial", re.I)
#: Las mismas tablas de credenciales que borra la supresión (`supresion_service._CREDENCIALES`).
_CREDENCIALES = re.compile(r"mfa|passkey|webauthn|oauth_token|api_key|user_session|push_subscription|refresh_token"
                           r"|password_history|trusted_device|vinculos_de_bot|codigos_de_verificacion")

#: Tablas con columnas de persona que la copia genérica no recorre, con su motivo.
SIN_COPIA_GENERICA: dict[str, str] = {
    "users": "la ficha de la persona va aparte, como `user`, sin secretos",
    "audit_logs": "registro de auditoría encadenado: evidencia que se conserva (RGPD art. 17.3.b/e); "
                  "se entrega, si se pide, desde la exportación firmada",
    "organizations": "ficha de la empresa, no de la persona",
    "gdpr_requests": "la propia solicitud RGPD (su copia cifrada no se copia dentro de sí misma)",
    "client_user_projects": "asociación de un usuario del PORTAL (cliente) con proyectos; los datos de los "
                            "contactos y usuarios del portal los cubre datos_personales_de_contactos",
}

TOPE_POR_TABLA = 1000


def es_de_credenciales(tabla: str) -> bool:
    return bool(_CREDENCIALES.search(tabla))


def _a_users(col) -> bool:
    return any(fk.column.table.name == "users" and fk.column.name == "id" for fk in col.foreign_keys)


def columnas_de_persona(tabla) -> dict[str, list]:
    """{"ids": [...], "correos": [...], "telefonos": [...]} de una `Table`."""
    ids, correos, telefonos = [], [], []
    for c in tabla.columns:
        texto = isinstance(c.type, (String, Text))
        if _a_users(c) or (texto and _ID_DE_PERSONA.match(c.name)):
            ids.append(c)
        elif texto and _CORREO.search(c.name):
            correos.append(c)
        elif texto and _TELEFONO.search(c.name):
            telefonos.append(c)
    return {"ids": ids, "correos": correos, "telefonos": telefonos}


def tiene_datos_personales(tabla) -> bool:
    return any(columnas_de_persona(tabla).values())


def modelos_de_la_copia() -> dict[str, type]:
    """Tabla → clase de los modelos que recorre la copia genérica."""
    import app.models  # noqa: F401 - registra todos los modelos
    from app.db.base import Base
    salida: dict[str, type] = {}
    for m in Base.registry.mappers:
        tabla = getattr(m.class_, "__table__", None)
        if tabla is None or getattr(tabla, "name", None) is None or m.inherits is not None:
            continue
        if tabla.name in SIN_COPIA_GENERICA or es_de_credenciales(tabla.name):
            continue
        if tiene_datos_personales(tabla):
            salida[tabla.name] = m.class_
    return salida


def _valor(v):
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, enum.Enum):
        return v.value
    if isinstance(v, (dict, list)):
        return v
    return str(v)


def _clave(Modelo, columna):
    """Nombre del atributo ORM de una columna (puede no ser el de la columna: `metadata_`)."""
    try:
        return Modelo.__mapper__.get_property_by_column(columna).key
    except Exception:  # noqa: BLE001 - columna sin atributo mapeado
        logger.debug("_clave: excepcion ignorada", exc_info=True)
        return None


def _atributos(Modelo, columnas) -> list:
    return [getattr(Modelo, k) for k in (_clave(Modelo, c) for c in columnas) if k]


def _fila(obj, Modelo, tabla) -> dict:
    fila = {}
    for c in tabla.columns:
        clave = _clave(Modelo, c)
        if clave is None or _SECRETO.search(c.name) or isinstance(c.type, LargeBinary):
            continue
        valor = getattr(obj, clave, None)
        if not isinstance(valor, (bytes, bytearray, memoryview)):
            fila[c.name] = _valor(valor)
    return fila


def copia_generica(db, user, *, tope: int = TOPE_POR_TABLA) -> dict:
    """Las filas de cada tabla con datos personales en las que aparece la persona.

    Va por la sesión de quien tramita: el filtro de empresa acota a su empresa. Cada tabla en su
    propio punto de guardado (una que falle no estropea la transacción de la solicitud).
    """
    valores_id = [v for v in {getattr(user, "id", None)} if v]
    correo = (getattr(user, "email", None) or "").strip()
    telefono = (getattr(user, "phone", None) or "").strip()
    tablas: dict[str, list] = {}
    recortadas: list[str] = []
    fallidas: list[str] = []
    for nombre, Modelo in sorted(modelos_de_la_copia().items()):
        tabla = Modelo.__table__
        cols = columnas_de_persona(tabla)
        condiciones = [a == v for a in _atributos(Modelo, cols["ids"]) for v in valores_id]
        if correo:
            condiciones += [a == correo for a in _atributos(Modelo, cols["correos"])]
        if telefono:
            condiciones += [a == telefono for a in _atributos(Modelo, cols["telefonos"])]
        if not condiciones:
            continue
        try:
            with db.begin_nested():
                filas = db.query(Modelo).filter(or_(*condiciones)).limit(tope + 1).all()
        except Exception:  # noqa: BLE001 - se informa en la copia; no rompe la solicitud
            logger.warning("copia RGPD genérica: no se pudo leer %s", nombre, exc_info=True)
            fallidas.append(nombre)
            continue
        if not filas:
            continue
        if len(filas) > tope:
            recortadas.append(nombre)
            filas = filas[:tope]
        tablas[nombre] = [_fila(f, Modelo, tabla) for f in filas]
    return {"tables": tablas, "truncated": recortadas, "failed": fallidas, "max_rows_per_table": tope}
