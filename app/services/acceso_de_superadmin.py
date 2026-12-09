"""El superadmin con «empresa elegida» (30-11-2026; decisión B2 del 29-11-2026).

Docs: docs/seguridad/multitenant.md §5.1 y §7. Antes, el superadmin no tenía empresa:
su sesión estaba siempre en estado `libre` (sin filtro del ORM, RLS abierta, sin guarda
de escrituras) y una lectura o un cambio por error alcanzaba a todas las empresas.

Ahora:

- **Rutas de plataforma** (`RUTAS_DE_PLATAFORMA`, cerrada y con motivo por ruta): la
  sesión sigue en `libre`, como antes. Son las que cruzan empresas por definición.
- **Cualquier otra ruta** (datos de empresa): el superadmin necesita una empresa
  elegida en ESTA sesión (`accesos_de_superadmin`, motivo obligatorio y caducidad).
  Con ella, la sesión queda en estado `empresa` (filtro, sellado, guarda de escrituras
  entre empresas y RLS), con su propia identidad: no suplanta a nadie y todo lo que
  hace queda a su nombre en la auditoría de esa empresa. Sin ella, **409
  `empresa_requerida`** y la interfaz abre el selector de empresa. Nunca se elige una
  empresa por él.
- «Entrar como» un usuario sigue aparte (`entrada_service.entrar_como`), con sus
  garantías (motivo, sesión corta, rutas vedadas).

La elección va atada a la sesión (`sid`, la clave estable de `user_sessions`), no al
token: sobrevive a la rotación del refresco, muere al caducar o al cerrar sesión, y
cada petición la vuelve a leer (cerrarla o revocarla corta en la petición siguiente).
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Iterator, Optional

from app.core.codigos_de_error import error

logger = logging.getLogger("contecflow.superadmin")

#: Rutas en las que el superadmin trabaja SIN filtro de empresa (estado `libre`).
#: Lista cerrada a propósito (no es un ajuste): ampliarla abre datos de todas las
#: empresas. La vigila `tests/test_acceso_de_superadmin_2026_11_30.py`.
#: Cada entrada: (prefijo bajo `API_V1_STR`, motivo).
RUTAS_DE_PLATAFORMA: tuple[tuple[str, str], ...] = (
    ("/auth", "La identidad de la propia persona (perfil, MFA, passkeys, sesiones abiertas, renovar, salir, "
              "cambiar de empresa): no son datos de una empresa y hacen falta antes de elegirla."),
    ("/plataforma", "La propia elección de empresa (elegir, cambiar, salir) y la lista de empresas entre las "
                    "que elegir; y las actualizaciones de la instalación (PENDIENTE 53: la versión es de la "
                    "plataforma, no de una empresa; sucesos en la cadena sin empresa)."),
    ("/organizations", "Consola de empresas: alta, límites, suspensión, baja, exportación completa, token SCIM y "
                       "«Entrar como». Operan sobre el modelo Organization (sin columna de empresa) y cruzan "
                       "empresas por definición; cada acción se audita en la empresa afectada (baja, exportación, "
                       "entrar como) y en `SUPERADMIN_ACTION`."),
    ("/ws/notifications/stats", "Métrica de plataforma: conexiones vivas de todas las empresas (solo superadmin)."),
)

#: Fuera de la API autenticada (no pasan por aquí): `/health`, `/ready`, `/metrics` (token propio),
#: `/status` y la documentación. No hay en el producto licencias «de plataforma» con API propia
#: (las licencias de ALM son datos de cada empresa).

#: Duración por defecto y tope de una elección (minutos) si no hay ajuste.
MINUTOS_POR_DEFECTO = 60
MINUTOS_MAXIMO = 480
#: Días que se conservan las filas de accesos ya cerrados (el rastro está en la auditoría).
DIAS_DE_RETENCION = 365

AUDIT_ELEGIDA = "SUPERADMIN_EMPRESA_ELEGIDA"
AUDIT_SALIDA = "SUPERADMIN_EMPRESA_SALIDA"
AUDIT_CADUCADA = "SUPERADMIN_EMPRESA_CADUCADA"

_AUSENTE = object()


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _utc(valor: Optional[datetime]) -> Optional[datetime]:
    """SQLite devuelve fechas sin zona: se leen como UTC."""
    if valor is not None and valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor


def _prefijo_api() -> str:
    from app.core.config import settings
    return (getattr(settings, "API_V1_STR", "/api/v1") or "/api/v1").rstrip("/")


def es_ruta_de_plataforma(ruta: str) -> bool:
    """True si `ruta` (ruta completa de la petición) es de plataforma (`RUTAS_DE_PLATAFORMA`)."""
    base = _prefijo_api()
    ruta = (ruta or "").split("?", 1)[0]
    if not ruta.startswith(base + "/"):
        return False
    resto = ruta[len(base):]
    return any(resto == p or resto.startswith(p + "/") for p, _ in RUTAS_DE_PLATAFORMA)


# ── Ajustes ──────────────────────────────────────────────────────────────────

def minutos_permitidos(db, pedidos: Optional[int]) -> int:
    """Los minutos de una elección: los pedidos (o el defecto), entre 5 y el tope del ajuste."""
    from app.services.settings_service.runtime import get_runtime_int
    tope = get_runtime_int(db, "SUPERADMIN_ACCESS_MAX_MINUTES", None, default=MINUTOS_MAXIMO) or MINUTOS_MAXIMO
    defecto = get_runtime_int(db, "SUPERADMIN_ACCESS_DEFAULT_MINUTES", None,
                              default=MINUTOS_POR_DEFECTO) or MINUTOS_POR_DEFECTO
    valor = int(pedidos) if pedidos else int(defecto)
    return max(5, min(valor, int(tope)))


def configuracion(db) -> dict:
    from app.services.settings_service.runtime import get_runtime_int
    return {
        "minutos_por_defecto": minutos_permitidos(db, None),
        "minutos_maximo": get_runtime_int(db, "SUPERADMIN_ACCESS_MAX_MINUTES", None,
                                          default=MINUTOS_MAXIMO) or MINUTOS_MAXIMO,
    }


# ── Leer la elección de la sesión ───────────────────────────────────────────

def _modelo():
    from app.models.acceso_de_superadmin import AccesoDeSuperadmin
    return AccesoDeSuperadmin


@contextmanager
def _sistema(db, motivo: str) -> Iterator:
    """Lectura entre empresas con motivo declarado (la sesión puede venir en estado `empresa`:
    la elección se lee antes de publicar la empresa y la tarea periódica corre por empresa)."""
    from app.db.contexto_de_tenant import contexto_de_sistema
    claves = ("organization_id", "is_superadmin")
    previo = {k: db.info.get(k, _AUSENTE) for k in claves}
    db.info.pop("is_superadmin", None)
    db.info["organization_id"] = None
    try:
        with contexto_de_sistema(db, motivo):
            yield db
    finally:
        for k, v in previo.items():
            if v is _AUSENTE:
                db.info.pop(k, None)
            else:
                db.info[k] = v


def _abierto(db, user_id: str, session_key: str):
    Acceso = _modelo()
    with _sistema(db, "superadmin: empresa elegida de la sesión"):
        return (db.query(Acceso)
                .filter(Acceso.user_id == user_id, Acceso.session_key == session_key, Acceso.closed_at.is_(None))
                .order_by(Acceso.created_at.desc()).first())


@contextmanager
def fila_de_plataforma(db) -> Iterator:
    """La sesión escribe una fila GLOBAL (cadena de la plataforma, `organization_id` NULL)
    durante el bloque: estado `libre` y `fila_global` (sin esto, el sellado deduciría la
    empresa de la ficha del superadmin por `user_id`)."""
    claves = ("organization_id", "is_superadmin", "fila_global")
    previo = {k: db.info.get(k, _AUSENTE) for k in claves}
    db.info["organization_id"], db.info["is_superadmin"], db.info["fila_global"] = None, True, True
    try:
        yield db
    finally:
        for k, v in previo.items():
            if v is _AUSENTE:
                db.info.pop(k, None)
            else:
                db.info[k] = v


def _auditar(db, user, accion: str, acceso, *, cierre: Optional[str] = None, ip: Optional[str] = None) -> None:
    """La misma entrada en la auditoría de la empresa elegida y en la de la plataforma."""
    from app.db.contexto_de_tenant import con_empresa
    from app.models.enterprise import AuditLog
    import json
    meta = {"acceso_id": acceso.id, "motivo": acceso.motivo, "minutos": acceso.minutos,
            "expira": _utc(acceso.expires_at).isoformat() if acceso.expires_at else None,
            **({"cierre": cierre} if cierre else {})}
    nombre = getattr(user, "full_name", None) or acceso.user_name
    for org in (acceso.organization_id, None):
        fila = AuditLog(organization_id=org, user_id=getattr(user, "id", None) or acceso.user_id, user_name=nombre,
                        action=accion, resource="organizations", resource_id=acceso.organization_id,
                        resource_name=(acceso.motivo or "")[:255], metadata_=json.dumps(meta, default=str),
                        ip_address=ip or acceso.ip_address)
        if org:
            with con_empresa(db, org):
                db.add(fila)
                db.flush()
        else:
            with fila_de_plataforma(db):
                db.add(fila)
                db.flush()


def _cerrar(db, user, acceso, cierre: str, accion: str) -> None:
    from app.db.contexto_de_tenant import con_empresa
    with con_empresa(db, acceso.organization_id):
        acceso.closed_at = _ahora()
        acceso.cierre = cierre
        db.flush()
    _auditar(db, user, accion, acceso, cierre=cierre)


def vigente(db, user, session_key: Optional[str]):
    """El acceso abierto y sin caducar de esta sesión, o None.

    Uno caducado se cierra aquí (`caducado`, auditado) y se confirma en una sesión
    aparte: queda aunque la petición termine en 409.
    """
    if not session_key or not getattr(user, "is_superadmin", False):
        return None
    acceso = _abierto(db, user.id, session_key)
    if acceso is None:
        return None
    if _utc(acceso.expires_at) > _ahora():
        return acceso
    _cerrar_caducado(acceso.id, user)
    return None


def _cerrar_caducado(acceso_id: str, user) -> None:
    from app.db.session import SessionLocal
    from app.db.contexto_de_tenant import declarar_sistema
    db = SessionLocal()
    try:
        declarar_sistema(db, "superadmin: cerrar la empresa elegida caducada")
        acceso = db.get(_modelo(), acceso_id)
        if acceso is not None and acceso.closed_at is None:
            _cerrar(db, user, acceso, "caducado", AUDIT_CADUCADA)
            db.commit()
    except Exception:  # cerrar es accesorio: la petición ya se trata como sin empresa
        db.rollback()
        logger.warning("no se pudo cerrar el acceso caducado %s", acceso_id, exc_info=True)
    finally:
        db.close()


# ── Elegir, cambiar y salir ─────────────────────────────────────────────────

def elegir(db, user, session_key: Optional[str], organization_id: str, motivo: str,
           minutos: Optional[int] = None, ip: Optional[str] = None):
    """Abre la empresa elegida de esta sesión (cierra la anterior como `cambio`). Confirma."""
    from app.models.mfa import Organization
    if not getattr(user, "is_superadmin", False):
        raise error(403, "solo_superadmin")
    if not session_key:
        raise error(409, "acceso_superadmin_sin_sesion")
    motivo = (motivo or "").strip()
    if len(motivo) < 3:
        raise error(422, "motivo_obligatorio", detail="Indica el motivo")
    with _sistema(db, "superadmin: elegir empresa"):
        org = db.get(Organization, organization_id) if organization_id else None
    if org is None:
        raise error(404, "no_encontrado", que="empresa")
    if not org.is_active:
        raise error(403, "empresa_desactivada")
    anterior = _abierto(db, user.id, session_key)
    if anterior is not None:
        _cerrar(db, user, anterior, "cambio", AUDIT_SALIDA)
    duracion = minutos_permitidos(db, minutos)
    Acceso = _modelo()
    from app.db.contexto_de_tenant import con_empresa
    with con_empresa(db, org.id):
        acceso = Acceso(organization_id=org.id, user_id=user.id, user_name=getattr(user, "full_name", None),
                        session_key=session_key, motivo=motivo[:500], minutos=duracion, ip_address=ip,
                        expires_at=_ahora() + timedelta(minutes=duracion))
        db.add(acceso)
        db.flush()
    _auditar(db, user, AUDIT_ELEGIDA, acceso, ip=ip)
    db.commit()
    return acceso


def salir(db, user, session_key: Optional[str], cierre: str = "salida") -> bool:
    """Cierra la empresa elegida de esta sesión. Devuelve si había una. Confirma."""
    if not session_key:
        return False
    acceso = _abierto(db, user.id, session_key)
    if acceso is None:
        return False
    _cerrar(db, user, acceso, cierre, AUDIT_SALIDA)
    db.commit()
    return True


def resumen(db, acceso) -> Optional[dict]:
    if acceso is None:
        return None
    from app.models.mfa import Organization
    with _sistema(db, "superadmin: nombre de la empresa elegida"):
        org = db.get(Organization, acceso.organization_id)
    return {"id": acceso.id, "organization_id": acceso.organization_id,
            "organization_name": getattr(org, "name", None), "organization_slug": getattr(org, "slug", None),
            "motivo": acceso.motivo, "minutos": acceso.minutos,
            "desde": _utc(acceso.created_at).isoformat() if acceso.created_at else None,
            "expira": _utc(acceso.expires_at).isoformat() if acceso.expires_at else None}


def empresas_para_elegir(db) -> list[dict]:
    from app.models.mfa import Organization
    with _sistema(db, "superadmin: empresas entre las que elegir"):
        filas = (db.query(Organization).filter(Organization.is_active == True)  # noqa: E712
                 .order_by(Organization.name).all())
    return [{"id": o.id, "name": o.name, "slug": o.slug} for o in filas]


# ── En cada petición ─────────────────────────────────────────────────────────

def aplicar_a_la_peticion(db, user, request, session_key: Optional[str], *,
                          empresa_fija: Optional[str] = None) -> Optional[str]:
    """Publica en la sesión lo que toca a un superadmin en esta ruta y devuelve la empresa (o None).

    - Ruta de plataforma → `libre` (como antes).
    - Otra ruta con empresa elegida (o `empresa_fija`, la de una credencial delegada) →
      estado `empresa` en esa empresa, `user.organization_id` en memoria y lectura
      anotada en el registro agregado.
    - Otra ruta sin empresa → 409 `empresa_requerida`.
    """
    estado = getattr(request, "state", None)
    if estado is not None:
        estado.sesion_sid = session_key   # para elegir/salir (`sid_de_la_peticion`)
    ruta = request.url.path if getattr(request, "url", None) is not None else ""
    if es_ruta_de_plataforma(ruta):
        db.info["organization_id"] = None
        db.info["is_superadmin"] = True
        if estado is not None:
            estado.superadmin_modo = "plataforma"
        return None
    org, acceso_id = None, None
    if empresa_fija:
        org = empresa_fija
    else:
        acceso = vigente(db, user, session_key)
        if acceso is not None:
            org, acceso_id = acceso.organization_id, acceso.id
    if not org:
        if estado is not None:
            estado.superadmin_modo = "sin_empresa"
        raise error(409, "empresa_requerida", detail="Elige una empresa para ver o cambiar sus datos",
                    motivo="superadmin")
    from app.db.session import exigir_organizacion_activa
    from app.services.entrada_service import _fijar_en_memoria
    db.info["organization_id"] = org
    db.info["is_superadmin"] = False
    db.info["superadmin_en_empresa"] = acceso_id or "credencial"
    _fijar_en_memoria(user, org)
    user._empresa_elegida = org   # lo lee `deps.get_current_org_id`
    exigir_organizacion_activa(db, org)
    if estado is not None:
        estado.superadmin_modo = "empresa"
        estado.superadmin_empresa = org
        estado.superadmin_acceso = acceso_id
    from app.services.lecturas_de_superadmin import anotar
    anotar(db, user, request, org, acceso_id)
    return org


def acceso_vigente_en(db, user_id: Optional[str], organization_id: Optional[str]) -> bool:
    """¿Tiene el superadmin `user_id` una elección ABIERTA y sin caducar de `organization_id`?

    Para las conexiones abiertas (WebSocket): el ticket se emite desde una petición con
    empresa elegida, pero no lleva la sesión; se comprueba por (superadmin, empresa). No
    cierra los caducados (lo hace la petición siguiente o la tarea periódica).
    """
    if not user_id or not organization_id:
        return False
    Acceso = _modelo()
    with _sistema(db, "superadmin: empresa elegida de una conexión abierta"):
        filas = (db.query(Acceso.expires_at)
                 .filter(Acceso.user_id == user_id, Acceso.organization_id == organization_id,
                         Acceso.closed_at.is_(None)).all())
    ahora = _ahora()
    return any(_utc(expira) and _utc(expira) > ahora for (expira,) in filas)


def aplicar_a_la_conexion(db, user, organization_id: Optional[str]) -> Optional[str]:
    """La empresa de una conexión abierta (WebSocket) de un superadmin, como en HTTP.

    30-11-2026 (multitenant.md §7.5, cierre del resto «WebSockets del superadmin»): la
    conexión abría al superadmin en estado `libre` (sin filtro). Ahora:

    - con `organization_id` (la empresa del ticket, emitido con empresa elegida) y una
      elección abierta y sin caducar de esa empresa → `user` en memoria en esa empresa
      (`_empresa_elegida`), y `publicar_contexto_de_tenant` deja la sesión en estado
      `empresa`;
    - sin ella → «ninguna empresa» (`_sin_empresa_elegida`): la sesión queda en estado
      `empresa` sin empresa, que no devuelve filas, y la revalidación cierra la conexión.

    Devuelve la empresa aplicada o None. No toca a quien no es superadmin.
    """
    if not getattr(user, "is_superadmin", False):
        return getattr(user, "organization_id", None)
    from app.services.entrada_service import _fijar_en_memoria
    org = organization_id if acceso_vigente_en(db, user.id, organization_id) else None
    if org is not None:
        from app.services.entrada_service import pertenece_a_activa
        if not pertenece_a_activa(db, org):
            org = None
    _fijar_en_memoria(user, org)
    user._empresa_elegida = org
    user._sin_empresa_elegida = org is None
    return org


def sid_de_la_peticion(request) -> Optional[str]:
    """La clave de sesión (`sid`) de la petición de un superadmin, o None (clave de API)."""
    estado = getattr(request, "state", None)
    return getattr(estado, "sesion_sid", None) if estado is not None else None


@contextmanager
def modo_plataforma(db) -> Iterator:
    """Para una operación de plataforma dentro de una ruta de datos (un ajuste de plataforma
    en Configuración): la sesión pasa a `libre` solo durante el bloque, y solo para un
    superadmin. Vuelve a la empresa elegida al salir."""
    sujeto = (db.info or {}).get("current_user")
    if not getattr(sujeto, "is_superadmin", False):
        raise error(403, "solo_superadmin")
    previo = {k: db.info.get(k) for k in ("organization_id", "is_superadmin")}
    db.info["organization_id"], db.info["is_superadmin"] = None, True
    try:
        yield db
    finally:
        db.info["organization_id"], db.info["is_superadmin"] = previo["organization_id"], previo["is_superadmin"]


# ── Limpieza (tarea periódica, por empresa) ─────────────────────────────────

def cerrar_caducados_y_purgar(db, org_id: str) -> dict:
    """Cierra (auditado) los accesos caducados de la empresa y borra los cerrados hace más
    de `SUPERADMIN_ACCESS_RETENTION_DAYS` (el rastro sigue en la auditoría)."""
    from app.services.settings_service.runtime import get_runtime_int
    Acceso = _modelo()
    ahora = _ahora()
    cerrados = 0
    for acceso in (db.query(Acceso).filter(Acceso.organization_id == org_id, Acceso.closed_at.is_(None),
                                           Acceso.expires_at <= ahora).all()):
        _cerrar(db, None, acceso, "caducado", AUDIT_CADUCADA)
        cerrados += 1
    dias = get_runtime_int(db, "SUPERADMIN_ACCESS_RETENTION_DAYS", None,
                           default=DIAS_DE_RETENCION) or DIAS_DE_RETENCION
    # 30-11-2026 (inventario GRC/BPM): lo que coincide con un bloqueo legal (tipo `superadmin_accesses`
    # de app/db/bloqueo_legal.py) no se purga; el borrado masivo no pasa por el `before_flush`.
    from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
    bloqueos = bloqueos_activos(db, org_id)
    borrados = (db.query(Acceso).filter(Acceso.organization_id == org_id, Acceso.closed_at.isnot(None),
                                        Acceso.closed_at < ahora - timedelta(days=int(dias)),
                                        ~_condicion_bloqueada("superadmin_accesses", Acceso, bloqueos))
                .delete(synchronize_session=False))
    return {"caducados": cerrados, "purgados": int(borrados or 0)}
