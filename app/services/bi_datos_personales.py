"""Datos personales en los bloques JSON de BI guardados en `app_settings` (PENDIENTE 25, 06-12-2026).

Medido: once servicios `bi_*` guardan su estado como JSON en `app_settings` (claves `bi.*`). Varios son COPIAS de
datos con personas: el uso de Microsoft 365 por persona (`bi.o365.data.*`: nombre, correo, actividad), los datos
traídos por los conectores (`bi.etl.sync_data.*`), las versiones guardadas de esos datos (`bi.versioning.data.*`) y
el registro de envíos de informes (`bi.delivery.log`, con los destinatarios). Ni la copia del art. 15, ni la
supresión del art. 17 (que reescribe columnas cuyo valor ES el correo o el nombre, no textos JSON), ni la retención
los alcanzaban.

- **Copia (art. 15)** — `copia(db, user)`: de cada bloque `bi.*` de sus empresas, los registros (objetos JSON) que
  la identifican: un valor igual a su correo (sin distinguir mayúsculas) o a su id, o su nombre o usuario bajo una
  clave de identidad (`Display Name`, `owner`, `recipient`…). Tope por bloque, con aviso.
- **Supresión (art. 17)** — `suprimir(db, user, empresas, originales)`: mismas reglas que `supresion_service`
  (correo en cualquier valor; nombre y usuario solo bajo claves de identidad), con los mismos seudónimos, dentro
  del JSON. El id se queda (como en las tablas).
- **Retención** — tipo `bi_instantaneas_de_datos` (`app/db/bloqueo_legal.py`, ya cubría versiones y datos de
  conectores; ahora también el uso de Microsoft 365): las filas de `COPIAS_CON_PERSONAS` por antigüedad de su última
  escritura, con su política por empresa (nace apagada) y el bloqueo legal común. El registro de envíos
  (`bi.delivery.log`) es una lista con tope que se reescribe en cada envío: no caduca por antigüedad, pero entra en
  la copia y la supresión como todos los bloques `bi.*`.
- Microsoft 365: al desactivar el conector se borran sus copias (`bi_o365_service.save_config`), sin finalidad.

Fuera, con motivo: los registros técnicos de sincronización (`bi.*.sync_log`, recuentos y errores), la
configuración y las reglas (sin personas), y los consentimientos (`bi.gdpr.consent*`: son la evidencia del
consentimiento; la supresión los seudonimiza igual que el resto, la retención no los borra).
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
import json
import logging
import re
from typing import Any, Iterable, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session
from app.db.session import sin_filtro_de_tenant

logger = logging.getLogger(__name__)

PREFIJO_BI = "bi."
#: Bloques que son copias de datos que pueden llevar personas (los que cubre la retención por antigüedad).
COPIAS_CON_PERSONAS: tuple[str, ...] = ("bi.o365.data.", "bi.etl.sync_data.", "bi.versioning.data.")
#: Registros como máximo por bloque en la copia del art. 15.
TOPE_POR_BLOQUE = 2000
#: Claves JSON donde el nombre o el usuario son la persona (normalizadas a minúsculas con `_`).
_CLAVE_DE_IDENTIDAD = re.compile(
    r"(^|_)(name|nombre|full_name|display_name|username|user_name|user|usuario|author|autor|owner|requester|"
    r"solicitante|assignee|asignado|reporter|creator|created_by|updated_by|approver|reviewer|contact|contacto|"
    r"employee|empleado|participant|recipient|recipients|destinatario|destinatarios|sender|remitente|to|email|"
    r"correo|principal|actor|by)($|_)", re.I)


def _normalizar_clave(clave: Any) -> str:
    return re.sub(r"[^0-9a-z]+", "_", str(clave).lower()).strip("_")


def _es_de_identidad(clave: Optional[str]) -> bool:
    return bool(clave) and bool(_CLAVE_DE_IDENTIDAD.search(_normalizar_clave(clave)))


def _cargar(valor: Optional[str]) -> Any:
    try:
        return json.loads(valor) if valor else None
    except (TypeError, ValueError):
        return None


def _identifica(valor: Any, clave: Optional[str], persona: dict) -> bool:
    if not isinstance(valor, str) or not valor:
        return False
    if persona["email"] and valor.strip().lower() == persona["email"]:
        return True
    if persona["id"] and valor == persona["id"]:
        return True
    return valor in persona["identidad"] and _es_de_identidad(clave)


def _registros_suyos(nodo: Any, persona: dict, salida: list, clave: Optional[str] = None) -> None:
    """Objetos JSON que contienen un valor que la identifica (el más interno que lo contiene)."""
    if isinstance(nodo, dict):
        if any(_identifica(v, k, persona) or (isinstance(v, list) and any(_identifica(x, k, persona) for x in v))
               for k, v in nodo.items()):
            salida.append(nodo)
            return
        for k, v in nodo.items():
            _registros_suyos(v, persona, salida, k)
    elif isinstance(nodo, list):
        for x in nodo:
            _registros_suyos(x, persona, salida, clave)


def _persona(user) -> dict:
    identidad = {v for v in (getattr(user, "full_name", None), getattr(user, "username", None))
                 if v and len(v.strip()) >= 3}
    return {"id": str(user.id) if getattr(user, "id", None) else None,
            "email": (getattr(user, "email", None) or "").strip().lower() or None,
            "identidad": identidad}


def _filas(db: Session, empresas: Iterable[str], pistas: Iterable[str]):
    """Filas `bi.*` de esas empresas cuyo texto contiene alguna pista (filtro previo barato en SQL)."""
    # import tardío: ciclo con app.models.settings
    from app.models.settings import AppSetting
    pistas = [p for p in pistas if p]
    empresas = sorted(e for e in empresas if e)
    if not pistas or not empresas:
        return []
    return (db.query(AppSetting)
            .filter(AppSetting.key.like(PREFIJO_BI + "%"), AppSetting.organization_id.in_(empresas),
                    or_(*[contiene(AppSetting.value, p) for p in pistas]))
            .order_by(AppSetting.key).all())


def copia(db: Session, user) -> dict:
    """Art. 15: lo suyo en los bloques JSON de BI de sus empresas, por bloque (`clave` → registros)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.supresion_service import _empresas_de
    persona = _persona(user)
    salida: dict[str, Any] = {}
    with sin_filtro_de_tenant(db):
        for fila in _filas(db, _empresas_de(db, user), [persona["email"], persona["id"], *persona["identidad"]]):
            encontrados: list = []
            _registros_suyos(_cargar(fila.value), persona, encontrados)
            if encontrados:
                salida[fila.key] = {"records": encontrados[:TOPE_POR_BLOQUE],
                                    **({"truncated": len(encontrados)} if len(encontrados) > TOPE_POR_BLOQUE else {})}
    return {"bi_settings_records": salida}


def _reescribir(nodo: Any, persona: dict, originales: dict, clave: Optional[str] = None) -> tuple[Any, int]:
    """Copia de `nodo` con sus valores sustituidos por el seudónimo; y cuántos."""
    if isinstance(nodo, dict):
        total, nuevo = 0, {}
        for k, v in nodo.items():
            nuevo[k], n = _reescribir(v, persona, originales, k)
            total += n
        return nuevo, total
    if isinstance(nodo, list):
        total, nuevo = 0, []
        for x in nodo:
            y, n = _reescribir(x, persona, originales, clave)
            nuevo.append(y)
            total += n
        return nuevo, total
    if isinstance(nodo, str) and nodo:
        if persona["email"] and nodo.strip().lower() == persona["email"]:
            return originales.get("__email__", nodo), 1
        if nodo in persona["identidad"] and _es_de_identidad(clave):
            return originales.get(nodo, nodo), 1
    return nodo, 0


def suprimir(db: Session, user, empresas: Iterable[str], originales: dict) -> dict:
    """Art. 17: seudonimiza su correo, nombre y usuario dentro de los bloques `bi.*` de sus empresas.

    `originales`: lo que `supresion_service.suprimir_persona` pone en las tablas (correo → seudónimo; nombre y
    usuario → `[ERASED]`). Devuelve `{clave: sustituciones}`. No confirma; se llama ANTES de seudonimizar la ficha.
    """
    persona = _persona(user)
    mapa = dict(originales)
    if user.email and user.email in originales:
        mapa["__email__"] = originales[user.email]
    informe: dict[str, int] = {}
    with sin_filtro_de_tenant(db):
        for fila in _filas(db, empresas, [persona["email"], *persona["identidad"]]):
            datos = _cargar(fila.value)
            if datos is None:
                continue
            nuevo, n = _reescribir(datos, persona, mapa)
            if n:
                fila.value = json.dumps(nuevo, ensure_ascii=False, default=str)
                informe[f"{fila.key}@{fila.organization_id}"] = n
    if informe:
        db.flush()
    return informe


def borrar_copias(db: Session, org_id: Optional[str], prefijo: str) -> int:
    """Borra las filas de un prefijo de `COPIAS_CON_PERSONAS` de una empresa, fila a fila (el bloqueo legal del
    tipo `bi_instantaneas_de_datos` las protege: `comprobar_borrados` devuelve 409). No confirma."""
    # import tardío: ciclo con app.models.settings
    from app.models.settings import AppSetting
    if not org_id or not prefijo.startswith(COPIAS_CON_PERSONAS):
        return 0
    filas = db.query(AppSetting).filter(AppSetting.organization_id == org_id,
                                        AppSetting.key.like(prefijo + "%")).all()
    for fila in filas:
        db.delete(fila)
    return len(filas)
