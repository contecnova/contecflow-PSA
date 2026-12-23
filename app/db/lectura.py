"""Lecturas pesadas en una réplica de lectura (PENDIENTE 79, pieza 8 de docs/propuestas/ESCALA_20_ANIOS.md).

Docs: docs/RENDIMIENTO.md («Réplica de lectura») y docs/DESPLIEGUE.md («Réplica de lectura»).

`DATABASE_READ_URL` (opcional) apunta a una réplica de PostgreSQL (en streaming). Si está, el BI, los informes y las
exportaciones pesadas leen de ella con `sesion_de_lectura(db, motivo)`; si no está, ese bloque recibe la misma sesión
`db` de la petición y todo va a la principal, exactamente como antes.

La sesión de lectura:

- es una `TenantSession` (las tres capas del filtro de empresa y RLS con `app.tenant`), con el MISMO contexto que la
  sesión de la petición (empresa, superadmin, persona, contexto de sistema), copiado al abrirla;
- abre cada transacción con `SET TRANSACTION READ ONLY` (en SQLite, `PRAGMA query_only`), y además corta en el flush:
  por ella nunca se escribe. Lo que una lectura escriba de rebote (auditoría de la exportación, recibos, cachés en
  base) va por la sesión `db` de la petición, a la principal;
- solo se usa si la réplica responde y su retraso es como mucho `DATABASE_READ_MAX_LAG_S`; si no, el bloque recibe
  `db` (la principal) y queda un aviso en el registro. La comprobación se guarda `DATABASE_READ_CHECK_S` segundos
  por proceso (una consulta cada tanto, no una por petición).

El motor analítico (`app/services/analitica/sql/sesion.py`) usa la misma comprobación con su propio pool
(`motor_de_analitica` en `app/db/session.py`).
"""
from __future__ import annotations

import logging
import threading
import time
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine, event

from app.core.config import settings
from app.core.consultas_por_peticion import registrar_motor
from app.db import tiempos_limite

logger = logging.getLogger("contecflow.lectura")

#: Claves de `session.info` que deciden el filtro de empresa y RLS (`contexto_de_tenant.estado`, `rls.tenant_de`) y
#: lo que la petición sabe de quién lee. Se copian a la sesión de lectura.
CLAVES_DE_CONTEXTO = ("organization_id", "is_superadmin", "current_user", "current_client", "bypass_tenant_filter",
                      "contexto_de_sistema")

#: Retraso de la réplica en segundos. 0 si no es réplica (`ANALITICA_DATABASE_URL` puede apuntar a la principal) o si
#: ya aplicó todo lo recibido con el receptor de WAL conectado (una principal sin escrituras no «atrasa» la réplica);
#: si no, desde la última transacción aplicada. NULL (nunca aplicó nada) cuenta como atrasada.
SQL_RETRASO = (
    "SELECT CASE WHEN NOT pg_is_in_recovery() THEN 0 "
    "WHEN pg_last_wal_receive_lsn() IS NOT DISTINCT FROM pg_last_wal_replay_lsn() "
    "AND EXISTS (SELECT 1 FROM pg_stat_wal_receiver WHERE pid IS NOT NULL) THEN 0 "
    "ELSE EXTRACT(EPOCH FROM now() - pg_last_xact_replay_timestamp()) END"
)

_motor = None
_cerrojo = threading.Lock()
#: id(motor) -> (válido hasta [monotonic], disponible, motivo)
_estado: dict[int, tuple[float, bool, str]] = {}


def configurada() -> bool:
    return bool((settings.DATABASE_READ_URL or "").strip())


def crear_motor(url: str, *, nombre: str, pool_size: int, max_overflow: int, pool_timeout: int):
    """Motor hacia una réplica: pool propio y limitado, tiempo de conexión corto y su `application_name`."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.db.session import _nombre_de_conexion
    if url.startswith("sqlite"):
        motor = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(motor, "connect")
        def _solo_lectura_sqlite(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA query_only = ON")
            cur.close()
    else:
        connect_args = {**_nombre_de_conexion(nombre), "connect_timeout": int(settings.DATABASE_READ_CONNECT_TIMEOUT_S)}
        motor = create_engine(url, pool_size=pool_size, max_overflow=max_overflow, pool_timeout=pool_timeout,
                              pool_pre_ping=True, pool_recycle=settings.DB_POOL_RECYCLE, connect_args=connect_args)
        tiempos_limite.instalar(motor)   # PENDIENTE 100: los mismos tiempos límite que la principal
    registrar_motor(motor)   # las consultas de la réplica cuentan en la línea de la petición
    return motor


def motor_de_lectura():
    """Motor de `DATABASE_READ_URL` (uno por proceso, perezoso). None si no hay réplica."""
    global _motor
    if not configurada():
        return None
    if _motor is None:
        with _cerrojo:
            if _motor is None:
                _motor = crear_motor(settings.DATABASE_READ_URL.strip(),
                                     nombre=f"{settings.DB_APPLICATION_NAME}-lectura",
                                     pool_size=settings.DATABASE_READ_POOL_SIZE,
                                     max_overflow=settings.DATABASE_READ_MAX_OVERFLOW,
                                     pool_timeout=settings.DATABASE_READ_POOL_TIMEOUT)
    return _motor


def retraso_s(conexion) -> Optional[float]:
    """Retraso de la réplica (s) por esa conexión; None si no se sabe (cuenta como atrasada)."""
    if conexion.dialect.name != "postgresql":
        return 0.0
    valor = conexion.exec_driver_sql(SQL_RETRASO).scalar()
    return None if valor is None else float(valor)


#: Motivo para el log de operación (no llega a la persona): la réplica aún no ha aplicado nada.
MOTIVO_SIN_TRANSACCIONES = "retraso desconocido (no ha aplicado ninguna transacción)"


def _comprobar(motor) -> tuple[bool, str]:
    try:
        with motor.connect() as conexion:
            retraso = retraso_s(conexion)
            conexion.rollback()
    except Exception as exc:  # no responde: se lee de la principal
        logger.debug("réplica de lectura: la comprobación falló", exc_info=True)  # el motivo lo registra quien llama
        return False, f"no responde ({type(exc).__name__}: {str(exc).splitlines()[0][:160] if str(exc) else ''})"
    maximo = float(settings.DATABASE_READ_MAX_LAG_S)
    if retraso is None:
        return False, MOTIVO_SIN_TRANSACCIONES
    if retraso > maximo:
        return False, f"retraso {retraso:.1f} s > {maximo:g} s"
    return True, f"retraso {retraso:.1f} s"


def disponible(motor, quien: str = "lectura") -> bool:
    """¿Se puede leer ya de este motor? Guarda la respuesta `DATABASE_READ_CHECK_S` s; avisa al caer a la principal."""
    ahora = time.monotonic()
    guardado = _estado.get(id(motor))
    if guardado and guardado[0] > ahora:
        return guardado[1]
    ok, motivo = _comprobar(motor)
    previo = guardado[1] if guardado else None
    _estado[id(motor)] = (ahora + max(0, int(settings.DATABASE_READ_CHECK_S)), ok, motivo)
    if not ok:
        logger.warning("réplica de lectura (%s) sin usar: %s; se lee de la principal", quien, motivo)
    elif previo is False:
        logger.warning("réplica de lectura (%s) de nuevo en uso: %s", quien, motivo)
    return ok


def marcar_caida(motor, quien: str, exc: BaseException) -> None:
    """Un fallo al conectar fuera de la comprobación: se deja de usar hasta la siguiente."""
    _estado[id(motor)] = (time.monotonic() + max(0, int(settings.DATABASE_READ_CHECK_S)), False, type(exc).__name__)
    logger.warning("réplica de lectura (%s) sin usar: %s: %s; se lee de la principal", quien, type(exc).__name__,
                   str(exc).splitlines()[0][:160] if str(exc) else "")


def olvidar_estado() -> None:
    """Para las pruebas: vuelve a comprobar en la siguiente lectura."""
    _estado.clear()


def _clase_de_sesion():

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.db.session import TenantSession
    class SesionDeLectura(TenantSession):
        """`TenantSession` de solo lectura contra la réplica (RLS y filtro de empresa como la de la petición)."""

    @event.listens_for(SesionDeLectura, "after_begin")
    def _transaccion_de_solo_lectura(session, transaction, connection) -> None:
        if connection.dialect.name == "postgresql":
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")

    @event.listens_for(SesionDeLectura, "before_flush")
    def _nunca_se_escribe(session, flush_context, instances) -> None:
        if session.new or session.dirty or session.deleted:
            raise RuntimeError(f"sesión de solo lectura ({session.info.get('solo_lectura')}): las escrituras van por "
                               "la sesión de la petición")

    return SesionDeLectura


_SesionDeLectura = None


def es_de_lectura(sesion) -> bool:
    return "solo_lectura" in getattr(sesion, "info", {})


@contextmanager
def sesion_de_lectura(db, motivo: str) -> Iterator:
    """La sesión para una lectura pesada: la de la réplica si está al día, si no `db` (la principal).

    Uso, tras resolver a la persona (su empresa ya está en `db.info`)::

        with sesion_de_lectura(db, "dashboard.kpis") as lectura:
            datos = calcular(lectura, ...)      # leer y montar la respuesta DENTRO del bloque
        auditar(db, ...)                        # lo que se escriba, por `db`

    Los objetos leídos son de la sesión de lectura: no se pasan a `db.add` ni se usan fuera del bloque.
    """
    global _SesionDeLectura
    if not motivo:
        raise ValueError("sesion_de_lectura necesita un motivo")
    motor = motor_de_lectura()
    if motor is None or es_de_lectura(db) or not disponible(motor, motivo):
        yield db
        return
    if _SesionDeLectura is None:
        _SesionDeLectura = _clase_de_sesion()
    lectura = _SesionDeLectura(bind=motor, autoflush=False)
    for clave in CLAVES_DE_CONTEXTO:
        if clave in db.info:
            lectura.info[clave] = db.info[clave]
    lectura.info["solo_lectura"] = motivo
    try:
        lectura.connection()   # coge la conexión ya: si la réplica cae o su pool está lleno, a la principal
    except Exception as exc:
        lectura.close()
        marcar_caida(motor, motivo, exc)
        lectura = None
    if lectura is None:
        yield db
        return
    try:
        yield lectura
    finally:
        lectura.rollback()
        lectura.close()
