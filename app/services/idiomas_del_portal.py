"""Idiomas del portal de clientes por empresa (PENDIENTE 97, 21-12-2026, docs/DECISIONES.md §14).

El portal tiene 8 idiomas (`traduccion.idiomas.IDIOMAS_DEL_PORTAL`). Cada empresa elige cuáles ofrece a sus
clientes (al menos uno) y cuál es el de por defecto (uno de los activos). Los idiomas de operador (es/en/zh) de la
aplicación interna no se tocan: siempre activos.

Dos ajustes por empresa del grupo `portal_idiomas` (sin migración: filas de `app_settings`):

- `PORTAL_LANGUAGES`: CSV de los activos; vacío = los 8 (lo de fábrica, nada cambia para quien no elige).
- `PORTAL_DEFAULT_LANGUAGE`: el de por defecto; vacío = el idioma de la empresa (`DEFAULT_LANGUAGE`) si está
  activo y, si no, el primero activo.

Lectura con la caché de ajustes (`get_runtime_str`, foto por empresa de 60 s): ninguna consulta extra por petición
del portal. Escritura de los dos a la vez (`guardar`), validada (422 con código) y auditada (`audit_log`).

Quién lo usa:
- el portal (`client_portal_service.clientes.idiomas_del_portal`): la ficha del cliente lleva `idiomas_activos` e
  `idioma_por_defecto`; el selector solo enseña los activos y un idioma guardado que se desactivó cae al de por
  defecto;
- los avisos y correos al cliente (`idioma_para_el_cliente`): su idioma si está activo; si no, el de por defecto.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from app.core.codigos_de_error import error
from app.services.traduccion.idiomas import IDIOMAS_DEL_PORTAL, normalizar
from app.models.settings import AppSetting

GRUPO = "portal_idiomas"
CLAVE_ACTIVOS = "PORTAL_LANGUAGES"
CLAVE_POR_DEFECTO = "PORTAL_DEFAULT_LANGUAGE"
CLAVES = (CLAVE_ACTIVOS, CLAVE_POR_DEFECTO)


def _ss():
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.settings_service import runtime
    return runtime


def _lista(crudo: Any) -> list[str]:
    """CSV o lista → idiomas del portal admitidos, sin repetir, en el orden del catálogo."""
    if crudo is None:
        return []
    partes = crudo.split(",") if isinstance(crudo, str) else list(crudo)
    elegidos = {normalizar(str(p).strip()) for p in partes if str(p).strip()}
    return [c for c in IDIOMAS_DEL_PORTAL if c in elegidos]


def _no_admitidos(crudo: Any) -> list[str]:
    partes = crudo.split(",") if isinstance(crudo, str) else list(crudo or [])
    return [str(p).strip() for p in partes if str(p).strip() and normalizar(str(p).strip()) not in IDIOMAS_DEL_PORTAL]


def activos(db, org_id: Optional[str]) -> list[str]:
    """Los idiomas que la empresa ofrece en su portal (vacío o ilegible: los 8)."""
    crudo = _ss().get_runtime_str(db, "PORTAL_LANGUAGES", org_id) if db is not None else ""
    return _lista(crudo) or list(IDIOMAS_DEL_PORTAL)


def por_defecto(db, org_id: Optional[str], lista: Optional[list[str]] = None) -> str:
    """El idioma por defecto del portal de la empresa: siempre uno de los activos."""
    lista = lista or activos(db, org_id)
    if db is not None:
        elegido = normalizar(_ss().get_runtime_str(db, "PORTAL_DEFAULT_LANGUAGE", org_id))
        if elegido in lista:
            return elegido
        empresa = normalizar(_ss().get_runtime_str(db, "DEFAULT_LANGUAGE", org_id))
        if empresa in lista:
            return empresa
    return lista[0]


def ficha(db, org_id: Optional[str]) -> dict:
    """`{"idiomas_activos": [...], "idioma_por_defecto": "xx"}` para el portal y para Ajustes."""
    lista = activos(db, org_id)
    return {"idiomas_activos": lista, "idioma_por_defecto": por_defecto(db, org_id, lista)}


def elegir(candidatos: Iterable[Optional[str]], datos: dict) -> str:
    """El primero de `candidatos` que esté activo; si ninguno, el de por defecto (`datos` es `ficha(...)`)."""
    for candidato in candidatos:
        codigo = normalizar(candidato)
        if codigo in datos["idiomas_activos"]:
            return codigo
    return datos["idioma_por_defecto"]


def idioma_para_el_cliente(db, cliente, pedido: Optional[str] = None) -> str:
    """Idioma de un aviso o correo a un usuario del portal: el pedido o el suyo si está activo; si no, el de
    por defecto del portal de su empresa."""
    org = getattr(cliente, "organization_id", None)
    return elegir((pedido, getattr(cliente, "language", None)), ficha(db, org))


# ── Validación y escritura ───────────────────────────────────────────────────

def validar(lista_pedida: Any, defecto_pedido: Optional[str]) -> tuple[list[str], str]:
    """`(activos, por defecto)` normalizados, o 422 con código si no valen."""
    raros = _no_admitidos(lista_pedida)
    if raros:
        raise error(422, "portal_idioma_no_admitido", idioma=raros[0])
    lista = _lista(lista_pedida)
    if not lista:
        raise error(422, "portal_idiomas_sin_activos")
    defecto = normalizar(defecto_pedido)
    if not defecto or defecto not in lista:
        raise error(422, "portal_idioma_por_defecto_inactivo", idioma=defecto_pedido or "")
    return lista, defecto


def validar_clave(db, clave: str, valor: str, org_id: Optional[str]) -> str:
    """Para `PUT /settings/runtime/portal_idiomas/{clave}` (un ajuste suelto): la misma regla contra el otro."""
    if clave == CLAVE_ACTIVOS:
        if not (valor or "").strip():
            return ""  # vacío = los 8: siempre válido
        # El de por defecto ELEGIDO tiene que seguir activo; sin elegir, se recalcula entre los nuevos.
        elegido = normalizar(_ss().get_runtime_str(db, "PORTAL_DEFAULT_LANGUAGE", org_id))
        nuevos = _lista(valor)
        lista, _ = validar(valor, elegido or (por_defecto(db, org_id, nuevos) if nuevos else None))
        return ",".join(lista)
    if not (valor or "").strip():
        return ""  # vacío = el de la empresa si está activo, si no el primero
    _, defecto = validar(activos(db, org_id), valor)
    return defecto


def guardar(db, org_id: str, lista_pedida: Any, defecto_pedido: Optional[str], *, usuario=None,
            ip: Optional[str] = None, agente: Optional[str] = None) -> dict:
    """Guarda los dos ajustes JUNTOS (una transacción), deja rastro en la cadena y limpia la caché."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    lista, defecto = validar(lista_pedida, defecto_pedido)
    antes = ficha(db, org_id)
    nuevos = {CLAVE_ACTIVOS: ",".join(lista), CLAVE_POR_DEFECTO: defecto}
    filas = {f.key: f for f in db.query(AppSetting).filter(AppSetting.organization_id == org_id,
                                                           AppSetting.key.in_(CLAVES))}
    for clave, valor in nuevos.items():
        fila = filas.get(clave)
        if fila is None:
            db.add(AppSetting(key=clave, value=valor, organization_id=org_id))
        else:
            fila.value = valor
    despues = {"idiomas_activos": lista, "idioma_por_defecto": defecto}
    audit_log(db, usuario, "UPDATE", "portal_idiomas", org_id, "Idiomas del portal",
              old_values=antes, new_values=despues, ip_address=ip, user_agent=agente, organization_id=org_id)
    db.commit()
    for clave in CLAVES:
        _ss().invalidate_cache(clave)
    return despues
