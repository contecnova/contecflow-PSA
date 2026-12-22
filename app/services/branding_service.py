"""Marca blanca por organización: leer, actualizar y restablecer.

Auditoría 2026-08 (hallazgo 22). Estas consultas vivían en
`endpoints/branding.py`. A diferencia de casi todo el resto del hallazgo, **aquí
las guardas ya estaban bien puestas**: los tres endpoints llaman a
`assert_org_id_is_own` antes de tocar nada, y sus comentarios explican por qué
—`org_id` llega por la ruta, `Organization` es el único modelo sin columna de
tenant, y el `SELECT` filtrado por sí solo dejaría caer un `PUT` en la rama de
creación, donde el `INSERT` no filtra—. Así que el trabajo aquí es mover las
consultas, no arreglar una guarda.
"""
from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from app.core.tenancy import assert_org_id_is_own
from app.core.codigos_de_error import error

#: Un nombre de variable CSS y su valor, acotados. Vienen del cliente y acaban
#: en una hoja de estilo: sin tope, una sola variable puede pesar megas.
MAX_LONGITUD_NOMBRE_CSS = 80
MAX_LONGITUD_VALOR_CSS = 100


def _organizacion(db: Session, org_id: str):
    from app.models.mfa import Organization

    fila = db.query(Organization).filter(Organization.id == org_id).first()
    if not fila:
        raise error(404, "no_encontrado", detail="Organization not found", que="organizacion")
    return fila


def _marca(db: Session, org_id: str):
    from app.models.white_label import OrgBranding

    return (
        db.query(OrgBranding)
        .filter(OrgBranding.organization_id == org_id)
        .first()
    )


def marca_de_la_organizacion(db: Session, user, org_id: str):
    """La marca de esa organización, o `None` si nunca se configuró.

    `org_id` llega por la ruta, así que se comprueba a mano: `Organization` es el
    único modelo sin columna de tenant y `TenantSession` no lo filtra.
    """
    assert_org_id_is_own(user, org_id, detail="Organization not found")
    _organizacion(db, org_id)
    return _marca(db, org_id)


def traducciones_del_portal(db: Session, org_id: str) -> dict:
    """Las traducciones personalizadas del portal de esa organizacion.

    Auditoria 2026-08 (hallazgo 22): las dos consultas estaban en
    `endpoints/client_portal.py`. El filtro **si** estaba y era correcto, asi
    que esto es un movimiento y no un arreglo — pero viven junto al resto de
    `OrgBranding`, que es donde se guardan.

    Un JSON ilegible se trata como «no hay traducciones» y no como un error: es
    el comportamiento que ya tenia, y es el correcto para una personalizacion
    que no debe tumbar el portal.
    """
    return _traducciones_de(_marca(db, org_id), org_id)


def _traducciones_de(marca, org_id: str) -> dict:
    """El JSON de traducciones de una fila de marca ya cargada."""
    if not marca or not marca.portal_translations:
        return {}
    try:
        return json.loads(marca.portal_translations)
    except (ValueError, TypeError):
        logging.getLogger(__name__).warning(
            "portal_translations de %s no es JSON valido; se devuelve vacio",
            org_id)
        return {}


def guardar_traducciones_del_portal(
    db: Session, user, org_id: str, cambios: dict
) -> dict:
    """Fusiona `cambios` sobre las traducciones que ya haya, y confirma.

    La fusion —y no el reemplazo— es el comportamiento del endpoint original,
    heredado a su vez de un `bucket.update` en memoria. Se conserva: guardar una
    sola clave no debe borrar las demas.

    Devuelve el diccionario resultante, que es lo que hace falta para poder
    comprobarlo sin volver a leer.
    """
    from app.models.white_label import OrgBranding

    marca = _marca(db, org_id)
    if not marca:
        marca = OrgBranding(
            organization_id=org_id,
            created_by=getattr(user, "id", None),
        )
        db.add(marca)

    # Se lee de la fila que ya se tiene, no con otra consulta: llamar aqui a
    # `traducciones_del_portal` dispararia el autoflush de la fila recien
    # anadida para volver a leerla, que es una consulta de mas y una sutileza
    # que no hace falta.
    # Revisión 2026-11: la fusión era de primer nivel, y guardar una clave de un
    # idioma borraba las demás de ese idioma. Ahora es por clave; vacío borra.
    actuales = fusionar_traducciones(_traducciones_de(marca, org_id), cambios or {})
    marca.portal_translations = json.dumps(actuales, ensure_ascii=False)
    db.commit()
    return actuales


def fusionar_traducciones(actuales: dict, cambios: dict) -> dict:
    """Fusión por clave a cualquier profundidad; un texto vacío quita la clave."""
    out = dict(actuales or {})
    for clave, valor in (cambios or {}).items():
        if isinstance(valor, dict):
            hijo = fusionar_traducciones(out.get(clave) if isinstance(out.get(clave), dict) else {}, valor)
            if hijo:
                out[clave] = hijo
            else:
                out.pop(clave, None)
        elif valor is None or (isinstance(valor, str) and not valor.strip()):
            out.pop(clave, None)
        else:
            out[clave] = str(valor)
    return out


# ── Traducciones del back-office (revisión 2026-11) ──────────────────────────
# Antes vivían en el localStorage del navegador del administrador: nadie más
# las veía. Ahora, por empresa, en `app_settings` (`{idioma: {módulo: {clave}}}`).
CLAVE_TRADUCCIONES_BACK_OFFICE = "app_translations"


def _fila_back_office(db: Session, org_id: str):
    from app.models.settings import AppSetting
    return (db.query(AppSetting)
            .filter(AppSetting.key == CLAVE_TRADUCCIONES_BACK_OFFICE, AppSetting.organization_id == org_id)
            .first())


def traducciones_del_back_office(db: Session, org_id: str) -> dict:
    fila = _fila_back_office(db, org_id)
    try:
        return json.loads(fila.value) if fila and fila.value else {}
    except (ValueError, TypeError):
        return {}


def guardar_traducciones_del_back_office(db: Session, org_id: str, cambios: dict) -> dict:
    from app.models.settings import AppSetting
    fila = _fila_back_office(db, org_id)
    if fila is None:
        fila = AppSetting(key=CLAVE_TRADUCCIONES_BACK_OFFICE, organization_id=org_id)
        db.add(fila)
    actuales = fusionar_traducciones(traducciones_del_back_office(db, org_id), cambios)
    fila.value = json.dumps(actuales, ensure_ascii=False)
    db.commit()
    return actuales


#: M70 (auditoría 22-11-2026): una variable CSS es un nombre `--[a-z0-9-]` y un
#: valor sin lo que permite salir de la declaración o cargar recursos ajenos.
_NOMBRE_CSS = __import__("re").compile(r"^--[A-Za-z0-9_-]+$")
_PROHIBIDO_EN_CSS = ("url(", "expression", "import", "javascript:", ";", "{", "}", "<", ">", "\\")


def _variables_css_seguras(valores: dict) -> dict:
    """Sólo variables CSS de verdad, con nombre y valor acotados y sin escapes."""
    return {
        clave: valor
        for clave, valor in (valores or {}).items()
        if isinstance(clave, str) and _NOMBRE_CSS.match(clave)
        and len(clave) < MAX_LONGITUD_NOMBRE_CSS
        and len(str(valor)) < MAX_LONGITUD_VALOR_CSS
        and not any(p in str(valor).lower() for p in _PROHIBIDO_EN_CSS)
    }


#: M70: lo que se puede cambiar de la marca (antes `setattr` de cualquier clave,
#: también `organization_id` o `created_by`).
_NO_EDITABLES = {"id", "organization_id", "created_by", "created_at", "updated_at",
                 # PENDIENTE 96: el logotipo subido solo cambia por su ruta (tipo validado, almacén y auditoría).
                 "logo_clave"}


def guardar_marca(db: Session, user, org_id: str, cambios: dict):
    """Crea o actualiza la marca de esa organización.

    La comprobación va **antes** del `SELECT`, y no es cosmético: sin ella un
    `org_id` ajeno devuelve `None` en el `SELECT` —eso sí lo filtra
    `TenantSession`— y se cae en la rama de creación, cuyo `INSERT` no filtra
    nada. Se escribiría la marca de otro cliente.
    """
    from app.models.white_label import OrgBranding

    assert_org_id_is_own(user, org_id, detail="Organization not found")
    _organizacion(db, org_id)

    fila = _marca(db, org_id)
    if not fila:
        fila = OrgBranding(organization_id=org_id, created_by=user.id)
        db.add(fila)

    columnas = {c.key for c in OrgBranding.__table__.columns} - _NO_EDITABLES
    if "custom_domain" in cambios:
        # 29-11-2026 (multitenant §6.1): el dominio propio enruta el portal y el login
        # hacia una empresa; el de otra se rechaza (409 `identificador_ya_reclamado`).
        from app.services.identificadores_reclamables import comprobar_dominio
        cambios["custom_domain"] = (cambios["custom_domain"] or "").strip().lower().rstrip(".") or None
        comprobar_dominio(db, cambios["custom_domain"], org_id)
    for campo, valor in cambios.items():
        if campo not in columnas:
            continue
        if campo == "custom_css_vars":
            setattr(fila, campo, json.dumps(_variables_css_seguras(valor)))
        else:
            setattr(fila, campo, valor)

    db.commit()
    db.refresh(fila)
    return fila


def restablecer_marca(db: Session, user, org_id: str) -> None:
    """Borra la marca para volver a la de por defecto. Idempotente.

    La guarda explícita está aquí porque el `SELECT` filtrado convertiría al
    filtro de sesión en el control de autorización, y ese filtro es una red de
    seguridad: en esta misma auditoría se comprobó que hay caminos donde no
    actúa.
    """
    assert_org_id_is_own(user, org_id, detail="Organization not found")
    fila = _marca(db, org_id)
    if fila:
        logotipo = getattr(fila, "logo_clave", None)
        db.delete(fila)
        db.commit()
        # PENDIENTE 96: con la fila se va el logotipo subido; su fichero no se queda huérfano en el almacén.
        from app.services.logotipo_de_empresa import al_restablecer_la_marca
        al_restablecer_la_marca(org_id, logotipo)

