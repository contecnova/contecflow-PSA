"""Almacén analítico DuckDB POR EMPRESA (D1) y su carga incremental (docs/MOTOR_ANALITICO.md §6).

Un fichero por empresa (`<ANALITICA_ALMACEN_DIR>/<organization_id>.duckdb`): nunca hay
filas de dos empresas en el mismo fichero. Dentro, una tabla por entidad de la capa
semántica con el MISMO nombre y las MISMAS columnas que la vista `ana_v_*` (misma capa
semántica ⇒ mismo SQL compilado ⇒ misma cifra en los dos motores). Además, la política
del SQL reescribe igualmente el filtro `organization_id = '<empresa>'` en cada referencia.

Carga (adaptada del ETL OLAP existente: transacción única, recarga completa por defecto,
resultado apuntado):
- se lee de las vistas `ana_v_*` de la base principal con la empresa en la transacción
  (las vistas no devuelven filas de otra empresa) y en solo lectura;
- COMPLETA si no hay una completa reciente (`ANALITICA_CARGA_COMPLETA_HORAS`), si la
  entidad no tiene columna de fecha o si cambiaron las columnas: vacía y recarga;
- INCREMENTAL si no: borra y vuelve a leer desde `marca − ANALITICA_CARGA_SOLAPE_DIAS`
  (recoge las ediciones tardías). Lo borrado o editado antes de esa ventana se corrige
  en la siguiente completa: por eso el enrutador mide la frescura de lo histórico con la
  última COMPLETA y la de lo reciente con la última carga;
- todo en una transacción de DuckDB: si algo falla, se queda lo que había;
- el estado por entidad (`almacen_*` de `analitica_entidades`) es lo que leen el
  enrutador y el panel de frescura, sin abrir el fichero.

Lectura: conexión `read_only` con acceso externo y extensiones desactivados
(`enable_external_access=false`): aunque algo se colara en la política, DuckDB no puede
leer ficheros ni red. Tiempo máximo con `interrupt()`.
"""
from __future__ import annotations

import logging
import os
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import text

from app.services.analitica.ajustes import ajuste, empresa_valida

logger = logging.getLogger("contecflow.analitica")

TIPOS_DUCKDB = {"texto": "VARCHAR", "numero": "DOUBLE", "entero": "BIGINT", "fecha": "DATE",
                "fecha_hora": "TIMESTAMP", "booleano": "BOOLEAN"}
_LOTE = 5000
_CONFIG_LECTURA = {"enable_external_access": False, "autoinstall_known_extensions": False,
                   "autoload_known_extensions": False}


class AlmacenNoDisponible(Exception):
    pass


def disponible() -> bool:
    try:
        import duckdb  # noqa: F401
        return True
    except ImportError:
        return False


def directorio() -> Path:
    from app.core.config import settings
    if (settings.ANALITICA_ALMACEN_DIR or "").strip():
        base = Path(settings.ANALITICA_ALMACEN_DIR.strip())
    elif (settings.DUCKDB_PATH or "").strip():
        base = Path(settings.DUCKDB_PATH.strip()).parent / "analitica"
    else:
        preferida = Path("/var/contecflow/analitica")
        try:
            preferida.mkdir(parents=True, exist_ok=True)
            base = preferida if os.access(preferida, os.W_OK) else None
        except OSError:
            base = None
        if base is None:
            from app.core.comprobacion_de_produccion import es_entorno_real
            base = Path(tempfile.gettempdir()) / "contecflow" / "analitica"
            (logger.error if es_entorno_real() else logger.warning)(
                "Motor analítico: ANALITICA_ALMACEN_DIR vacío; uso %s, TEMPORAL", base)
    base.mkdir(parents=True, exist_ok=True)
    return base


def ruta(org_id: str) -> Path:
    return directorio() / f"{empresa_valida(org_id)}.duckdb"


def abrir_lectura(org_id: str):
    """Conexión de solo lectura al fichero de la empresa. `AlmacenNoDisponible` si no se puede."""
    if not disponible():
        raise AlmacenNoDisponible("duckdb no instalado")
    import duckdb
    fichero = ruta(org_id)
    if not fichero.exists():
        raise AlmacenNoDisponible("la empresa aún no tiene almacén")
    try:
        return duckdb.connect(str(fichero), read_only=True, config=dict(_CONFIG_LECTURA))
    except Exception as exc:  # noqa: BLE001  bloqueado por una carga en curso, corrupto…
        raise AlmacenNoDisponible(f"no se puede abrir: {type(exc).__name__}") from exc


def ejecutar(org_id: str, sql: str, *, limite: int, tiempo_max_ms: int):
    """Ejecuta un SQL YA VALIDADO por la política (dialecto duckdb) en el almacén de la empresa."""
    from app.services.analitica.sql.sesion import Resultado
    inicio = time.monotonic()
    conexion = abrir_lectura(org_id)
    temporizador = threading.Timer(max(0.1, tiempo_max_ms / 1000), conexion.interrupt)
    temporizador.start()
    try:
        try:
            cursor = conexion.execute(sql)
        except Exception as exc:
            if "interrupt" in str(exc).lower():
                from app.core.codigos_de_error import error
                raise error(408, "analitica_tiempo_agotado", segundos=round(tiempo_max_ms / 1000, 1)) from exc
            raise
        columnas = [d[0] for d in cursor.description or []]
        filas = [list(f) for f in cursor.fetchmany(limite + 1)]
    finally:
        temporizador.cancel()
        conexion.close()
    return Resultado(columnas, filas[:limite], len(filas) > limite, int((time.monotonic() - inicio) * 1000), "duckdb")


# ── Carga ─────────────────────────────────────────────────────────────────────

def _normalizar(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime) and v.tzinfo is not None:
        return v.astimezone(timezone.utc).replace(tzinfo=None)
    if hasattr(v, "value") and not isinstance(v, (str, bytes, int, float, bool)):
        return getattr(v, "value")
    return v


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _con_zona(v: Optional[datetime]) -> Optional[datetime]:
    if v is None:
        return None
    return v if v.tzinfo is not None else v.replace(tzinfo=timezone.utc)


def _columnas_tipadas(db, entidad) -> list[tuple[str, str]]:
    from app.models.analitica import AnaliticaColumna
    cols = (db.query(AnaliticaColumna).filter(AnaliticaColumna.organization_id == entidad.organization_id,
                                              AnaliticaColumna.entidad_id == entidad.id)
            .order_by(AnaliticaColumna.columna).all())
    # Todas las de la vista (también las ocultas o sensibles: la política decide al leer).
    return [("organization_id", "VARCHAR")] + [(c.columna, TIPOS_DUCKDB.get(c.tipo, "VARCHAR")) for c in cols]


def _leer_origen(db, entidad, columnas: list[str], org: str, desde: Optional[str]):
    """Filas de la vista de la empresa en la base principal, por lotes (generador)."""
    lista = ", ".join(columnas)
    sql = f"SELECT {lista} FROM {entidad.vista} WHERE organization_id = :org"  # noqa: S608 (identificadores del catálogo)
    params: dict = {"org": org}
    if desde and entidad.columna_fecha:
        sql += f" AND {entidad.columna_fecha} >= :desde"
        params["desde"] = desde
    bind = db.get_bind()
    if bind.dialect.name == "postgresql":
        from app.services.analitica.catalogo.vistas import GUC_EMPRESA
        with bind.connect() as c:
            t = c.begin()
            try:
                c.exec_driver_sql("SET TRANSACTION READ ONLY")
                c.execute(text(f"SELECT set_config('{GUC_EMPRESA}', :o, true)"), {"o": org})
                res = c.execute(text(sql), params)
                while True:
                    lote = res.fetchmany(_LOTE)
                    if not lote:
                        break
                    yield [[_normalizar(v) for v in f] for f in lote]
            finally:
                t.rollback()
    else:
        res = db.connection().execute(text(sql), params)
        while True:
            lote = res.fetchmany(_LOTE)
            if not lote:
                break
            yield [[_normalizar(v) for v in f] for f in lote]


def _asegurar_tabla(conexion, vista: str, columnas: list[tuple[str, str]]) -> bool:
    """Crea la tabla si falta o la rehace si cambiaron sus columnas. True = hay que cargar completa."""
    existentes = conexion.execute(
        "SELECT column_name, data_type FROM information_schema.columns WHERE table_name = ? ORDER BY ordinal_position",
        [vista]).fetchall()
    deseadas = [(c, t) for c, t in columnas]
    if existentes and sorted((c.lower(), t.upper()) for c, t in existentes) == sorted(
            (c.lower(), t.upper()) for c, t in deseadas):
        return False
    conexion.execute(f'DROP TABLE IF EXISTS "{vista}"')
    definicion = ", ".join(f'"{c}" {t}' for c, t in deseadas)
    conexion.execute(f'CREATE TABLE "{vista}" ({definicion})')
    return True


def _insertar(conexion, vista: str, columnas: list[tuple[str, str]], filas: list[list]) -> int:
    if not filas:
        return 0
    import pandas as pd
    nombres = [c for c, _ in columnas]
    marco = pd.DataFrame(filas, columns=nombres)
    conexion.register("_lote_ana", marco)
    try:
        seleccion = ", ".join(f'TRY_CAST("{c}" AS {t})' for c, t in columnas)
        conexion.execute(f'INSERT INTO "{vista}" SELECT {seleccion} FROM _lote_ana')
    finally:
        conexion.unregister("_lote_ana")
    return len(filas)


def cargar_empresa(db, org_id: Optional[str] = None, completa: bool = False) -> dict:
    """Carga (incremental o completa) el almacén de la empresa. Confirma el estado. Encolable.

    `segundo_plano.encolar(cargar_empresa, _organizacion=org)` abre la sesión con la empresa.
    """
    from app.models.analitica import AnaliticaEntidad
    from app.services.analitica.catalogo.semilla import asegurar
    org = empresa_valida(org_id or (getattr(db, "info", {}) or {}).get("organization_id"))
    if not disponible():
        return {"status": "sin_duckdb"}
    import duckdb
    asegurar(db, org)
    entidades = (db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org,
                                                   AnaliticaEntidad.activa.is_(True)).all())
    horas_completa = int(ajuste(db, "ANALITICA_CARGA_COMPLETA_HORAS", org))
    solape = int(ajuste(db, "ANALITICA_CARGA_SOLAPE_DIAS", org))
    inicio_carga = _ahora()
    informe: dict = {"status": "ok", "entidades": {}}
    try:
        conexion = duckdb.connect(str(ruta(org)))
    except Exception as exc:  # noqa: BLE001  otra carga en curso (bloqueo de escritura)
        return {"status": "ocupado", "error": f"{type(exc).__name__}: {exc}"[:300]}
    try:
        for e in entidades:
            columnas = _columnas_tipadas(db, e)
            ultima_completa = _con_zona(e.almacen_completa_en)
            hace_falta_completa = (completa or not e.columna_fecha or ultima_completa is None
                                   or inicio_carga - ultima_completa > timedelta(hours=horas_completa)
                                   or e.almacen_estado != "ok" or not e.almacen_marca)
            try:
                conexion.execute("BEGIN TRANSACTION")
                rehecha = _asegurar_tabla(conexion, e.vista, columnas)
                modo = "completa" if (hace_falta_completa or rehecha) else "incremental"
                desde = None
                if modo == "completa":
                    conexion.execute(f'DELETE FROM "{e.vista}"')
                else:
                    desde = (date.fromisoformat(e.almacen_marca[:10]) - timedelta(days=solape)).isoformat()
                    conexion.execute(f'DELETE FROM "{e.vista}" WHERE "{e.columna_fecha}" >= ?', [desde])
                leidas = 0
                for lote in _leer_origen(db, e, [c for c, _ in columnas], org, desde):
                    leidas += _insertar(conexion, e.vista, columnas, lote)
                total = conexion.execute(f'SELECT count(*) FROM "{e.vista}"').fetchone()[0]
                conexion.execute("COMMIT")
                e.almacen_estado, e.almacen_error = "ok", None
                e.almacen_cargado_en = inicio_carga
                if modo == "completa":
                    e.almacen_completa_en = inicio_carga
                e.almacen_marca = inicio_carga.date().isoformat()
                e.almacen_filas = int(total)
                informe["entidades"][e.clave] = {"modo": modo, "leidas": leidas, "filas": int(total)}
            except Exception as exc:  # noqa: BLE001  una entidad no tumba las demás
                try:
                    conexion.execute("ROLLBACK")
                except Exception:  # noqa: BLE001
                    logger.debug("almacén: rollback sin transacción", exc_info=True)
                e.almacen_estado, e.almacen_error = "error", f"{type(exc).__name__}: {exc}"[:500]
                informe["entidades"][e.clave] = {"modo": "error", "error": e.almacen_error}
                informe["status"] = "parcial"
                logger.warning("almacén %s/%s: carga fallida", org, e.clave, exc_info=True)
    finally:
        conexion.close()
    informe["segundos"] = round((_ahora() - inicio_carga).total_seconds(), 2)
    db.commit()
    return informe


def cargar_todas(db) -> dict:
    """Trabajo programado: carga el almacén de cada empresa con el almacén activo."""
    from app.db.contexto_de_tenant import con_empresa
    from app.db.session import sin_filtro_de_tenant
    from app.models.mfa import Organization
    with sin_filtro_de_tenant(db):
        orgs = [o for (o,) in db.query(Organization.id).all()]
    hechas = {}
    for org in orgs:
        try:
            with con_empresa(db, org):
                if not bool(ajuste(db, "ANALITICA_ALMACEN_ACTIVO", org)):
                    continue
                hechas[org] = cargar_empresa(db, org).get("status")
        except Exception:  # noqa: BLE001
            db.rollback()
            logger.warning("almacén: no se pudo cargar %s", org, exc_info=True)
            hechas[org] = "error"
    return {"empresas": len(hechas), "estados": hechas}


def estado_empresa(db, org_id: str) -> dict:
    """Panel de frescura de la empresa: estado por entidad y del fichero."""
    from app.models.analitica import AnaliticaEntidad
    org = empresa_valida(org_id)
    fichero = ruta(org) if disponible() else None
    entidades = (db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org)
                 .order_by(AnaliticaEntidad.clave).all())
    ahora = _ahora()
    return {
        "activo": bool(ajuste(db, "ANALITICA_ALMACEN_ACTIVO", org)),
        "duckdb": disponible(),
        "fichero": bool(fichero and fichero.exists()),
        "tamano_bytes": fichero.stat().st_size if fichero and fichero.exists() else 0,
        "entidades": [{
            "clave": e.clave, "estado": e.almacen_estado, "filas": e.almacen_filas,
            "cargado_en": e.almacen_cargado_en.isoformat() if e.almacen_cargado_en else None,
            "completa_en": e.almacen_completa_en.isoformat() if e.almacen_completa_en else None,
            "antiguedad_min": round((ahora - _con_zona(e.almacen_cargado_en)).total_seconds() / 60)
            if e.almacen_cargado_en else None,
            "error": e.almacen_error,
        } for e in entidades],
    }
