"""Sesión de ejecución de solo lectura en la base principal (PostgreSQL; SQLite en desarrollo).

Docs: docs/MOTOR_ANALITICO.md §5 (capa 3). Conexión propia por consulta y transacción, del pool
propio del motor (`motor_de_analitica`): en la réplica de lectura si la hay y va al día
(`ANALITICA_DATABASE_URL` o `DATABASE_READ_URL`, PENDIENTE 79 pieza 8; si no, la principal):

- `SET TRANSACTION READ ONLY`;
- `statement_timeout` local (ajuste `ANALITICA_TIEMPO_MAX_MS` de la empresa);
- `app.tenant` local con la empresa: las vistas `ana_v_*` y la RLS filtran por ella;
- `SET LOCAL ROLE contecflow_analitica` si el despliegue lo tiene (SELECT solo sobre las
  vistas). Sin él se ejecuta igual con la política (capa 2) y el filtro de las vistas, y
  `estado_del_rol` lo dice para que Admin lo enseñe;
- coste: `EXPLAIN (FORMAT JSON)` antes de ejecutar; por encima de `ANALITICA_COSTE_MAX`
  se rechaza con motivo legible (`sql/coste.py`).

En SQLite (desarrollo y pruebas) se ejecuta en la conexión de la sesión con
`PRAGMA query_only` (rechaza cualquier escritura); sin tiempo máximo ni coste.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import text
from app.services.textos_de_salida import texto

logger = logging.getLogger("contecflow.analitica")

_ROL_DISPONIBLE: dict[str, bool] = {}


@dataclass
class Resultado:
    columnas: list[str]
    filas: list[list[Any]]
    truncado: bool
    ms: int
    motor: str
    coste: Optional[float] = None
    avisos: list[str] = field(default_factory=list)


def _tiempo_agotado(ms: int):
    from app.core.codigos_de_error import error
    return error(408, "analitica_tiempo_agotado", segundos=round(ms / 1000, 1))


def _rol_disponible(conexion) -> bool:
    from app.services.analitica.catalogo.vistas import ROL_ANALITICA
    clave = str(conexion.engine.url)
    if clave not in _ROL_DISPONIBLE:
        try:
            fila = conexion.execute(text(
                "SELECT pg_has_role(current_user, rolname, 'MEMBER') FROM pg_roles WHERE rolname = :r"),
                {"r": ROL_ANALITICA}).first()
            _ROL_DISPONIBLE[clave] = bool(fila and fila[0])
        except Exception:  # noqa: BLE001
            logger.warning("_rol_disponible: excepcion ignorada", exc_info=True)
            _ROL_DISPONIBLE[clave] = False
    return _ROL_DISPONIBLE[clave]


def estado_del_rol(db) -> dict:
    """¿Tiene el despliegue el rol de solo lectura del motor? (aviso de Admin)."""
    bind = db.get_bind()
    if bind.dialect.name != "postgresql":
        return {"rol": False, "motivo": texto("sql.sesion.no_postgres")}
    with bind.connect() as c:
        ok = _rol_disponible(c)
    return {"rol": ok, "motivo": None if ok else texto("sql.sesion.sin_rol")}


def _escapar(conexion, sql: str) -> str:
    """Con controladores `pyformat` (psycopg) un `%` literal se escribe `%%`."""
    if conexion.dialect.paramstyle in ("pyformat", "format"):
        return sql.replace("%", "%%")
    return sql


def _leer(resultado, limite: int) -> tuple[list[str], list[list[Any]], bool]:
    columnas = list(resultado.keys())
    filas = [list(f) for f in resultado.fetchmany(limite + 1)]
    truncado = len(filas) > limite
    return columnas, filas[:limite], truncado


def ejecutar_principal(db, sql: str, org_id: str, *, limite: int, tiempo_max_ms: int,
                       coste_max: Optional[float]) -> Resultado:
    """Ejecuta un SQL YA VALIDADO por la política. Devuelve columnas y filas (como mucho `limite`)."""
    bind = db.get_bind()
    inicio = time.monotonic()
    if bind.dialect.name != "postgresql":
        conexion = db.connection()
        if bind.dialect.name == "sqlite":
            conexion.exec_driver_sql("PRAGMA query_only = ON")
        try:
            columnas, filas, truncado = _leer(conexion.exec_driver_sql(sql), limite)
        finally:
            if bind.dialect.name == "sqlite":
                conexion.exec_driver_sql("PRAGMA query_only = OFF")
        return Resultado(columnas, filas, truncado, int((time.monotonic() - inicio) * 1000), bind.dialect.name,
                         avisos=["desarrollo: SQLite sin tiempo máximo ni control de coste"])
    from app.services.analitica.catalogo.vistas import GUC_EMPRESA, ROL_ANALITICA
    from app.services.analitica.sql.coste import comprobar_coste
    from sqlalchemy.exc import TimeoutError as PoolAgotado
    from app.db.session import motor_de_analitica
    from sqlalchemy.exc import OperationalError
    avisos: list[str] = []
    try:
        motor = motor_de_analitica()
        try:
            conexion_ctx = motor.connect()
        except OperationalError as exc:
            # PENDIENTE 79 (pieza 8): la réplica cae entre comprobaciones → a la principal, con aviso.
            if motor is motor_de_analitica(principal=True):
                raise
            from app.db import lectura
            lectura.marcar_caida(motor, "analitica", exc)
            conexion_ctx = motor_de_analitica(principal=True).connect()
    except PoolAgotado as exc:
        # Pool propio de analítica lleno: se rechaza esta consulta y el resto de la app sigue.
        from app.core.codigos_de_error import error
        raise error(503, "analitica_ocupada") from exc
    with conexion_ctx as conexion:
        transaccion = conexion.begin()
        try:
            conexion.exec_driver_sql("SET TRANSACTION READ ONLY")
            conexion.execute(text("SELECT set_config('statement_timeout', :t, true)"), {"t": str(int(tiempo_max_ms))})
            conexion.execute(text(f"SELECT set_config('{GUC_EMPRESA}', :o, true)"), {"o": org_id})
            if _rol_disponible(conexion):
                conexion.exec_driver_sql(f"SET LOCAL ROLE {ROL_ANALITICA}")
            else:
                avisos.append(texto("sql.sesion.sin_rol_aviso"))
            coste = comprobar_coste(conexion, _escapar(conexion, sql), coste_max)
            try:
                columnas, filas, truncado = _leer(conexion.exec_driver_sql(_escapar(conexion, sql)), limite)
            except Exception as exc:
                if "statement timeout" in str(exc).lower() or "57014" in str(getattr(exc, "orig", "")):
                    raise _tiempo_agotado(tiempo_max_ms) from exc
                raise
        finally:
            transaccion.rollback()   # solo lectura: nunca hay nada que confirmar
    return Resultado(columnas, filas, truncado, int((time.monotonic() - inicio) * 1000), "postgres", coste, avisos)
