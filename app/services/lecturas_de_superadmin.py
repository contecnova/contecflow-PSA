"""Registro agregado de las lecturas del superadmin (30-11-2026; decisión A3 del 29-11-2026).

Docs: docs/seguridad/multitenant.md §5.1 y §7.3. Antes quedaba registrado lo que el
superadmin MODIFICA (`SUPERADMIN_ACTION`) y lo que hace «entrando como», pero no lo que
LEE: una empresa no podía saber si el personal de plataforma había leído sus datos
(ISO 27001 A.8.15, SOC 2 CC6/CC7, cláusulas de encargado del tratamiento).

Registrar cada lectura llenaría la cadena de auditoría con el sondeo de la interfaz. Se
agrega: **una entrada por (superadmin, empresa, grupo de ruta, franja)** con el recuento,
en la auditoría DE LA EMPRESA leída (acción `SUPERADMIN_READ`), visible para su
administración.

1. Cada GET/HEAD del superadmin con empresa elegida (fuera de las rutas de plataforma y
   de las excluidas) suma 1 en `lecturas_de_superadmin` (empresa, superadmin, grupo,
   inicio de franja). Es un contador, no un registro.
2. Al cerrar la franja, `volcar` escribe UNA entrada `SUPERADMIN_READ` con el recuento,
   la primera y la última lectura, y borra el contador. Lo hace la tarea periódica
   `volcar_lecturas_de_superadmin` (cada 15 min, por empresa) y, de paso, la primera
   lectura de la franja siguiente.

Ajustes (plataforma, Configuración › Sistema › Config. dinámica › `tenants`):
`SUPERADMIN_READS_WINDOW_MINUTES` (franja, divisor de 1440), `SUPERADMIN_READS_GROUP_DEPTH`
(segmentos de ruta que forman el grupo) y `SUPERADMIN_READS_EXCLUDED_PREFIXES` (rutas de
sondeo que no cuentan). Nada de esto se puede apagar del todo: excluir rutas sí, dejar de
registrar no.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.codigos_de_error import ErrorConCodigo
from app.db.contexto_de_tenant import con_empresa, fijar_contexto
from app.models.acceso_de_superadmin import AccesoDeSuperadmin as A, LecturaDeSuperadmin as L
from app.models.enterprise import AuditLog
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger("contecflow.superadmin")

ACCION = "SUPERADMIN_READ"
METODOS_DE_LECTURA = frozenset({"GET", "HEAD"})

#: Franjas válidas (minutos que dividen el día): la franja empieza a una hora redonda.
FRANJAS_VALIDAS = (5, 10, 15, 20, 30, 60, 120, 180, 240, 360, 480, 720, 1440)
FRANJA_POR_DEFECTO = 60
PROFUNDIDAD_POR_DEFECTO = 1
#: Sondeo de la interfaz y configuración del armazón: no son lecturas de datos de negocio.
EXCLUSIONES_POR_DEFECTO = (
    "/ws,/notifications,/client-errors,/settings/app-translations,/settings/general,"
    "/settings/org-defaults,/imputations/timer"
)

AJUSTES = frozenset({
    "SUPERADMIN_ACCESS_DEFAULT_MINUTES", "SUPERADMIN_ACCESS_MAX_MINUTES", "SUPERADMIN_ACCESS_RETENTION_DAYS",
    "SUPERADMIN_READS_WINDOW_MINUTES", "SUPERADMIN_READS_GROUP_DEPTH", "SUPERADMIN_READS_EXCLUDED_PREFIXES",
})
_RANGOS = {
    "SUPERADMIN_ACCESS_DEFAULT_MINUTES": (5, 1440),
    "SUPERADMIN_ACCESS_MAX_MINUTES": (5, 1440),
    "SUPERADMIN_ACCESS_RETENTION_DAYS": (30, 3650),
    "SUPERADMIN_READS_GROUP_DEPTH": (1, 3),
}

_PARECE_ID = re.compile(r"^(\d+|[0-9a-fA-F-]{16,}|[0-9a-zA-Z_-]{24,})$")


def _no_valido(clave: str, valor, esperado: str) -> ErrorConCodigo:
    return ErrorConCodigo("ajuste_valor_no_valido", detail=f"invalid value for {clave}: {valor!r} (expected {esperado})",
                          clave=clave, esperado=esperado)


def validar_ajuste(clave: str, guardado: str) -> str:
    """El valor normalizado de un ajuste de este módulo, o `ajuste_valor_no_valido`."""
    if clave == "SUPERADMIN_READS_WINDOW_MINUTES":
        if int(guardado) not in FRANJAS_VALIDAS:
            raise _no_valido(clave, guardado, "one of " + ", ".join(str(f) for f in FRANJAS_VALIDAS))
        return str(int(guardado))
    if clave == "SUPERADMIN_READS_EXCLUDED_PREFIXES":
        partes = [p.strip() for p in str(guardado or "").split(",") if p.strip()]
        if any(not p.startswith("/") or len(p) > 120 or " " in p for p in partes):
            raise _no_valido(clave, guardado, "comma-separated paths under /api/v1 starting with /")
        return ",".join(partes)
    if clave in _RANGOS:
        minimo, maximo = _RANGOS[clave]
        if not (minimo <= int(guardado) <= maximo):
            raise _no_valido(clave, guardado, f"{minimo}..{maximo}")
    return guardado


# ── Configuración efectiva ──────────────────────────────────────────────────

def franja_minutos(db) -> int:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.settings_service.runtime import get_runtime_int
    valor = get_runtime_int(db, "SUPERADMIN_READS_WINDOW_MINUTES", None, default=FRANJA_POR_DEFECTO)
    return int(valor) if valor in FRANJAS_VALIDAS else FRANJA_POR_DEFECTO


def profundidad(db) -> int:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.settings_service.runtime import get_runtime_int
    valor = get_runtime_int(db, "SUPERADMIN_READS_GROUP_DEPTH", None, default=PROFUNDIDAD_POR_DEFECTO)
    return max(1, min(int(valor or PROFUNDIDAD_POR_DEFECTO), 3))


def exclusiones(db) -> tuple[str, ...]:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.settings_service.runtime import get_runtime_str
    texto = get_runtime_str(db, "SUPERADMIN_READS_EXCLUDED_PREFIXES", None, default=EXCLUSIONES_POR_DEFECTO)
    if texto is None:
        texto = EXCLUSIONES_POR_DEFECTO
    return tuple(p.strip().rstrip("/") for p in texto.split(",") if p.strip())


def _resto(ruta: str) -> Optional[str]:
    # import tardío: ciclo con app.services.acceso_de_superadmin
    from app.services.acceso_de_superadmin import _prefijo_api
    base = _prefijo_api()
    ruta = (ruta or "").split("?", 1)[0]
    return ruta[len(base):] if ruta.startswith(base + "/") else None


def excluida(ruta: str, prefijos) -> bool:
    resto = _resto(ruta)
    if resto is None:
        return True
    return any(resto == p or resto.startswith(p + "/") for p in prefijos if p)


def grupo_de(ruta: str, niveles: int = PROFUNDIDAD_POR_DEFECTO) -> str:
    """'/api/v1/projects/<uuid>/tasks' → 'projects' (1) o 'projects/tasks' (2): sin ids."""
    resto = _resto(ruta) or ruta or ""
    segmentos = [s for s in resto.split("/") if s and not _PARECE_ID.match(s)]
    return ("/".join(segmentos[:max(1, niveles)]) or "/")[:120]


def inicio_de_franja(momento: datetime, minutos: int) -> datetime:
    """La franja empieza en un múltiplo de `minutos` desde la medianoche UTC."""
    momento = momento.astimezone(timezone.utc)
    medianoche = momento.replace(hour=0, minute=0, second=0, microsecond=0)
    transcurridos = int((momento - medianoche).total_seconds() // 60)
    return medianoche + timedelta(minutes=transcurridos - transcurridos % minutos)


def _utc(valor):
    if valor is not None and valor.tzinfo is None:
        return valor.replace(tzinfo=timezone.utc)
    return valor


# ── Anotar ───────────────────────────────────────────────────────────────────

def anotar(db, user, request, org: str, acceso_id: Optional[str] = None, *,
           ahora: Optional[datetime] = None) -> bool:
    """Suma 1 a la franja en curso si la petición es una lectura que cuenta. Nunca rompe la petición.

    Va en una sesión aparte (fijada a la empresa) y se confirma en el acto: cuenta
    aunque la petición falle después.
    """
    metodo = (getattr(request, "method", "") or "").upper()
    if metodo not in METODOS_DE_LECTURA or not org:
        return False
    ruta = request.url.path if getattr(request, "url", None) is not None else ""
    try:
        from app.services.acceso_de_superadmin import es_ruta_de_plataforma
        if es_ruta_de_plataforma(ruta) or excluida(ruta, exclusiones(db)):
            return False
        return _sumar(user, org, acceso_id, grupo_de(ruta, profundidad(db)), franja_minutos(db), ahora)
    except Exception:  # el registro no debe tumbar la petición; se ve en el log
        logger.warning("no se pudo anotar la lectura del superadmin", exc_info=True)
        return False


def _sumar(user, org: str, acceso_id: Optional[str], grupo: str, minutos: int,
           ahora: Optional[datetime] = None) -> bool:
    # import tardío: los tests sustituyen `SessionLocal`
    from app.db.session import SessionLocal
    ahora = ahora or datetime.now(timezone.utc)
    inicio = inicio_de_franja(ahora, minutos)
    db = SessionLocal()
    try:
        fijar_contexto(db, org, "superadmin: lecturas")
        clave = (L.organization_id == org, L.user_id == user.id, L.grupo == grupo, L.franja_inicio == inicio)
        cambios = {L.recuento: L.recuento + 1, L.ultima: ahora, L.acceso_id: acceso_id}
        if db.query(L).filter(*clave).update(cambios, synchronize_session=False):
            db.commit()
            return True
        try:
            db.add(L(organization_id=org, user_id=user.id, user_name=getattr(user, "full_name", None),
                     acceso_id=acceso_id, grupo=grupo, franja_inicio=inicio, franja_minutos=minutos,
                     recuento=1, primera=ahora, ultima=ahora))
            db.commit()
        except IntegrityError:  # otro proceso abrió la misma franja a la vez
            db.rollback()
            db.query(L).filter(*clave).update(cambios, synchronize_session=False)
            db.commit()
            return True
        # Primera lectura de una franja nueva: las cerradas de esta empresa se vuelcan ya.
        volcar(db, org, ahora=ahora)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ── Volcar en la auditoría de la empresa ────────────────────────────────────

def volcar(db, org_id: str, *, ahora: Optional[datetime] = None) -> int:
    """Una entrada `SUPERADMIN_READ` por contador de franja cerrada de la empresa; borra el contador.

    El contador se borra ANTES de escribir la entrada y solo se escribe si el borrado
    lo ha hecho esta llamada: dos procesos que vuelcan a la vez no duplican la entrada.
    No confirma (lo hace quien llama: la tarea periódica confirma por empresa).
    """
    ahora = ahora or datetime.now(timezone.utc)
    escritas = 0
    with con_empresa(db, org_id):
        filas = db.query(L).filter(L.organization_id == org_id, L.franja_inicio <= ahora).all()
        for fila in filas:
            inicio = _utc(fila.franja_inicio)
            fin = inicio + timedelta(minutes=int(fila.franja_minutos or FRANJA_POR_DEFECTO))
            if fin > ahora:
                continue
            datos = {"grupo": fila.grupo, "recuento": int(fila.recuento or 0), "franja_inicio": inicio.isoformat(),
                     "franja_fin": fin.isoformat(), "franja_minutos": fila.franja_minutos,
                     "primera": _utc(fila.primera).isoformat() if fila.primera else None,
                     "ultima": _utc(fila.ultima).isoformat() if fila.ultima else None,
                     "acceso_id": fila.acceso_id}
            usuario, nombre = fila.user_id, fila.user_name
            borradas = db.query(L).filter(L.id == fila.id).delete(synchronize_session=False)
            if not borradas:
                continue
            db.add(AuditLog(organization_id=org_id, user_id=usuario, user_name=nombre, action=ACCION,
                            resource="lecturas", resource_id=None, resource_name=fila.grupo[:255],
                            metadata_=json.dumps(datos, default=str)))
            db.flush()
            escritas += 1
    return escritas


def tarea_por_empresa(db, org_id: str) -> dict:
    """La tarea periódica (`volcar_lecturas_de_superadmin`): vuelca las franjas cerradas,
    cierra los accesos caducados y purga los cerrados antiguos de la empresa."""
    # import tardío: ciclo con app.services.acceso_de_superadmin
    from app.services.acceso_de_superadmin import cerrar_caducados_y_purgar
    volcadas = volcar(db, org_id)
    return {"volcadas": volcadas, **cerrar_caducados_y_purgar(db, org_id)}


# ── Informe de cumplimiento: control de acceso privilegiado ─────────────────

def controles(db, org: str, _control) -> list[dict]:
    """`platform_privileged_access`: lo que el personal de plataforma ha hecho en la empresa
    en los últimos 30 días (accesos con motivo, lecturas agregadas, «entrar como») y si
    queda algún acceso caducado sin cerrar. ISO 27001 A.8.2/A.8.15, SOC 2 CC6.1/CC6.3."""
    ahora = datetime.now(timezone.utc)
    desde = ahora - timedelta(days=30)
    accesos = db.query(A).filter(A.organization_id == org, A.created_at >= desde)
    n_accesos = accesos.count()
    personas = accesos.with_entities(func.count(func.distinct(A.user_id))).scalar() or 0
    abiertos = db.query(A).filter(A.organization_id == org, A.closed_at.is_(None))
    caducados_abiertos = abiertos.filter(A.expires_at <= ahora).count()
    sin_motivo = accesos.filter((A.motivo.is_(None)) | (func.length(func.trim(A.motivo)) < 3)).count()
    lecturas = db.query(AuditLog).filter(AuditLog.organization_id == org, AuditLog.action == ACCION,
                                         AuditLog.created_at >= desde)
    entrar_como = db.query(AuditLog).filter(AuditLog.organization_id == org,
                                            AuditLog.action == "IMPERSONATION_START",
                                            AuditLog.created_at >= desde).count()
    medido = {"accesses_30d": n_accesos, "superadmins_30d": int(personas), "open_now": abiertos.count(),
              "expired_not_closed": caducados_abiertos, "without_reason": sin_motivo,
              "aggregated_read_entries_30d": lecturas.count(), "impersonations_30d": entrar_como,
              "reads_window_minutes": franja_minutos(db)}
    estado = "pass" if caducados_abiertos == 0 and sin_motivo == 0 else "attention"
    return [_control("platform_privileged_access", estado, medido,
                     "accesos_de_superadmin + audit_logs (SUPERADMIN_READ, IMPERSONATION_START)",
                     ("ISO27001 A.8.2", "ISO27001 A.8.15", "SOC2 CC6.1", "SOC2 CC6.3"))]
