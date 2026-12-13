"""Vistas semánticas `ana_v_*` del motor analítico, generadas desde la semilla (docs/MOTOR_ANALITICO.md §3).

La lista de vistas y sus columnas sale de `app/data/analitica/entidades.yaml`, no del
código. Este módulo solo depende de la biblioteca estándar y de PyYAML: lo importa la
migración `215_motor_analitico` y se puede ejecutar a mano cuando cambie la semilla:

    python -m app.services.analitica.catalogo.vistas      # rehace vistas y permisos del rol

Cada vista:
- expone SOLO las columnas descritas, con nombres de negocio estables, más
  `organization_id` (siempre);
- en PostgreSQL es `security_barrier` y filtra por la empresa de la transacción
  (`app.tenant`, la misma GUC que la RLS de `app/db/rls.py`). Sin empresa en la
  transacción NO devuelve filas (fallo en cerrado). Así el aislamiento actúa aunque la
  aplicación conecte con un rol que se salte la RLS (medido en `rls.py`), y no depende
  de `security_invoker` (PostgreSQL 15+): con `security_invoker` el rol de solo lectura
  necesitaría SELECT sobre las tablas base, que es justo lo que no debe tener;
- en SQLite (desarrollo y pruebas) es una vista simple: el filtro de empresa lo pone la
  política del SQL (`sql/politica.py`), que se aplica SIEMPRE, en los dos motores.

El rol `contecflow_analitica` (sin login) solo tiene SELECT sobre estas vistas; la sesión
de ejecución hace `SET LOCAL ROLE` a él (`sql/sesion.py`).

Las expresiones de columna (`expr`) son SQL de la semilla de producto (revisada en código),
no de la empresa: la empresa renombra, describe, oculta y marca sensibilidad en
`analitica_columnas`, pero no cambia el DDL.
"""
from __future__ import annotations
import logging

import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

DIR_SEMILLA = Path(__file__).resolve().parents[3] / "data" / "analitica"
PREFIJO_VISTA = "ana_v_"
ROL_ANALITICA = "contecflow_analitica"
GUC_EMPRESA = "app.tenant"
_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class SemillaNoValida(Exception):
    """La semilla de producto trae un identificador que no es SQL seguro (error de desarrollo, no de usuario)."""


@lru_cache(maxsize=8)
def _leer(nombre: str) -> dict:
    """La semilla leída una vez por proceso. PENDIENTE 78 (13-12-2026): con el cargador en C de libyaml si está
    (`CSafeLoader`, las mismas reglas que `safe_load`): la primera consulta de analítica de cada worker tardaba
    ~0,8 s solo en leer esta semilla con el cargador en Python."""
    import yaml
    cargador = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    with open(DIR_SEMILLA / f"{nombre}.yaml", encoding="utf-8") as f:
        return yaml.load(f, Loader=cargador) or {}  # noqa: S506 - cargador seguro (Safe), en C si está


def semilla(nombre: str = "entidades") -> dict:
    """La semilla `app/data/analitica/<nombre>.yaml` (entidades, metricas o glosario)."""
    return _leer(nombre)


def nombre_de_vista(clave: str) -> str:
    if not _IDENT.match(clave or ""):
        raise SemillaNoValida(clave)
    return f"{PREFIJO_VISTA}{clave}"


def _comprobar(ident: str, que: str) -> str:
    if not _IDENT.match(ident or ""):
        raise SemillaNoValida(f"{que}: {ident!r}")
    return ident


def columnas_de(entidad: dict, dialecto: Optional[str] = None) -> list[tuple[str, str]]:
    """[(columna, expresión SQL)] de una entidad de la semilla, con `organization_id` primero.

    F6 de Auditorías (30-11-2026): una columna puede traer `expr_<dialecto>` (`expr_postgresql`, `expr_sqlite`)
    cuando la expresión no se escribe igual en los dos motores (p. ej. leer un texto de un JSON por idioma).
    """
    salida = [("organization_id", "t.organization_id")]
    for c in entidad.get("columnas") or []:
        col = _comprobar(c["columna"], "nombre de columna")
        if col == "organization_id":
            continue
        salida.append((col, (c.get(f"expr_{dialecto}") if dialecto else None) or c.get("expr") or f"t.{col}"))
    return salida


def tablas_de(entidad: dict) -> list[str]:
    """Tablas que necesita la vista: la base y las de `requiere` (subconsultas de sus columnas)."""
    return [_comprobar(entidad["tabla"], "tabla"),
            *(_comprobar(x, "tabla requerida") for x in entidad.get("requiere") or [])]


def solo_con_tablas(datos: dict, existentes: set) -> dict:
    """La semilla con solo las entidades cuyas tablas existen ya (F6 de Auditorías, 30-11-2026).

    La migración 215 crea las vistas con la semilla VIGENTE: desde cero, una entidad sobre tablas que nacen después
    (las de Auditorías, migración 225) aún no se puede crear; la crea la migración que la trae (239). Las relaciones
    se quedan (no son DDL).
    """
    return {**datos, "entidades": [e for e in datos.get("entidades") or []
                                   if all(t in existentes for t in tablas_de(e))]}


def _select(entidad: dict, dialecto: str) -> str:
    tabla = _comprobar(entidad["tabla"], "tabla")
    columnas = ",\n  ".join(f"{expr} AS {col}" for col, expr in columnas_de(entidad, dialecto))
    condiciones = []
    if entidad.get("filtro"):
        condiciones.append(f"({entidad['filtro']})")
    if dialecto == "postgresql":
        condiciones.append(f"t.organization_id::text = NULLIF(current_setting('{GUC_EMPRESA}', true), '')")
    where = f"\nWHERE {' AND '.join(condiciones)}" if condiciones else ""
    return f"SELECT\n  {columnas}\nFROM {tabla} t{where}"


def ddl_de_vistas(dialecto: str, datos: Optional[dict] = None) -> list[str]:
    """Sentencias que (re)crean todas las vistas (DROP + CREATE: Postgres no deja cambiar columnas)."""
    datos = datos or semilla("entidades")
    salida: list[str] = []
    for e in datos.get("entidades") or []:
        vista = nombre_de_vista(e["clave"])
        salida.append(f"DROP VIEW IF EXISTS {vista}")
        if dialecto == "postgresql":
            salida.append(f"CREATE VIEW {vista} WITH (security_barrier = true) AS\n{_select(e, dialecto)}")
        else:
            salida.append(f"CREATE VIEW {vista} AS\n{_select(e, dialecto)}")
    return salida


def drop_de_vistas(datos: Optional[dict] = None) -> list[str]:
    datos = datos or semilla("entidades")
    return [f"DROP VIEW IF EXISTS {nombre_de_vista(e['clave'])}" for e in datos.get("entidades") or []]


def vistas_de_semilla(datos: Optional[dict] = None) -> list[str]:
    datos = datos or semilla("entidades")
    return [nombre_de_vista(e["clave"]) for e in datos.get("entidades") or []]


# ── Rol de solo lectura (Postgres) ───────────────────────────────────────────

def sentencias_del_rol(miembros: list[str], datos: Optional[dict] = None) -> list[str]:
    """Rol sin login con SELECT solo sobre las vistas; se concede a los roles que lo usan.

    Se ejecuta sentencia a sentencia en un SAVEPOINT: un despliegue sin permiso para crear
    roles sigue funcionando (capas 2 y 3 de la defensa) y Admin lo avisa.
    """
    salida = [
        f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROL_ANALITICA}') THEN "
        f"CREATE ROLE {ROL_ANALITICA} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE; END IF; END $$",
        f"GRANT USAGE ON SCHEMA public TO {ROL_ANALITICA}",
    ]
    for vista in vistas_de_semilla(datos):
        salida.append(f"GRANT SELECT ON {vista} TO {ROL_ANALITICA}")
    for m in miembros:
        if m and _IDENT.match(m):
            salida.append(f'GRANT {ROL_ANALITICA} TO "{m}"')
    return salida


def aplicar(conexion, datos: Optional[dict] = None) -> int:
    """(Re)crea las vistas y, en Postgres, el rol. Devuelve cuántas vistas. No confirma."""
    from sqlalchemy import inspect, text
    dialecto = conexion.dialect.name
    # F6 de Auditorías: solo las entidades cuyas tablas ya existen (la 215 corre antes que las tablas de la 225).
    datos = solo_con_tablas(datos or semilla("entidades"), set(inspect(conexion).get_table_names()))
    n = 0
    for sentencia in ddl_de_vistas(dialecto, datos):
        conexion.execute(text(sentencia))
        n += sentencia.startswith("CREATE")
    if dialecto == "postgresql":
        miembros = [conexion.execute(text("SELECT current_user")).scalar()]
        try:
            from app.core.config import settings
            if (settings.APP_DB_USER or "").strip():
                miembros.append(settings.APP_DB_USER.strip())
        except Exception:  # noqa: BLE001  la migración también corre sin la app configurada
            logging.getLogger(__name__).debug("aplicar: excepcion ignorada", exc_info=True)
        for sentencia in sentencias_del_rol(miembros, datos):
            punto = conexion.begin_nested()
            try:
                conexion.execute(text(sentencia))
                punto.commit()
            except Exception:  # noqa: BLE001  sin permiso para roles: se sigue con las otras capas
                logging.getLogger(__name__).warning("aplicar: excepcion ignorada", exc_info=True)
                punto.rollback()
    return n


def main() -> int:
    from sqlalchemy import create_engine
    from app.core.config import settings
    motor = create_engine(settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL)
    with motor.begin() as conexion:
        print(f"analitica: {aplicar(conexion)} vistas semánticas listas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
