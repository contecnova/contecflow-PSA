"""Particionado por tiempo de las tablas de solo añadir (PENDIENTE 79, pieza 3; migración 372, 14-12-2026).

Qué tablas y por qué (medido en la demo de 10 años y a ×10; tabla completa en docs/RENDIMIENTO.md §«Particionado»):
`security_events` y `ai_usage_logs`. Las dos son de solo añadir, no reciben claves ajenas, no tienen
más clave única que la primaria, tienen **retención por fecha** (`app/db/bloqueo_legal.py::TIPOS`) y crecen sin techo
con las personas y el uso. Lo que se gana no es velocidad de pantalla con el volumen de hoy (es pequeño), sino que
la retención borre un año entero con `DETACH` + `DROP` (instantáneo, sin hinchar la tabla ni el WAL) en vez de fila
a fila, y que el mantenimiento (vacío, índices) trabaje sobre trozos acotados.

Forma (PostgreSQL; en SQLite no hay particiones y nada de esto hace nada):

- `PARTITION BY RANGE (<clave>)`; clave primaria `(id, <clave>)` (PostgreSQL exige la columna de partición en las
  claves únicas; el ORM sigue usando `id` como identidad: los `uuid4` no se repiten).
- `<tabla>_historico`: la tabla de antes, enganchada con `ATTACH` como partición `(MINVALUE) TO (<corte>)`. Instantáneo:
  no se copia ninguna fila. Se borra entera cuando vence entera; mientras, su retención sigue fila a fila, como antes.
- `<tabla>_pAAAA` (o `_pAAAA_MM`): una por periodo (`PARTICIONES_PERIODO`), creadas con `PARTICIONES_ANTELACION`
  periodos de antelación por la migración, por cada `alembic upgrade` (`alembic/env.py`) y por la pasada diaria
  (`app.worker.aplicar_retencion`).
- `<tabla>_default`: la partición por defecto. Si algo cae ahí (la tarea no corrió), al crear su periodo se mueve.
- RLS: la política de la madre (`app/db/rls.py`) se copia a cada partición, para que tampoco se pueda leer una
  partición directamente saltándose el aislamiento.

Retención por particiones (`purgar_particiones_vencidas`): una partición entera se separa y se borra SOLO si TODAS sus
filas las borraría ya la retención fila a fila (`app/services/retencion.py::aplicar`): empresa con política activa,
fecha que cuenta del tipo anterior al corte de su política y **ningún bloqueo legal** que la retenga. Se comprueba
con `legal_holds` bloqueada (`SHARE`) en la misma transacción: nadie puede crear un bloqueo entre la comprobación y
el `DROP`. Si una sola fila no cumple, no se toca la partición (la retención fila a fila hace lo suyo). Cada partición
borrada deja una entrada `RETENTION_PARTITION_DROP` en la cadena de auditoría de cada empresa afectada.

Las operaciones de esquema necesitan al dueño de las tablas: se conecta con `DATABASE_MIGRATIONS_URL` (o
`DATABASE_URL` si no hay rol aparte), como `app/db/estadisticas.py`.

PENDIENTE 148 (migración 386, 22-12-2026): también `audit_logs` (por `created_at`), `notifications` (por `created_at`)
e `imputations` (por `date`), con copia por periodos (no `ATTACH` de la tabla vieja) y sin `_historico` salvo para
lo anterior a `PARTICIONADO_ANIOS_ATRAS`. Lo que impedía particionarlas (docs/RENDIMIENTO.md) se resuelve así:

- `audit_logs`: la cabeza de cada cadena ya no se busca recorriendo las particiones: la lleva
  `audit_log_chain_heads` (una fila por empresa, la mantiene un disparador en la misma transacción), y ese mismo
  disparador exige que `seq` crezca (sustituye al índice único `ux_audit_logs_cadena`, que PostgreSQL no admite en
  una tabla particionada sin la fecha). El disparador de sentencia que niega `TRUNCATE` se pone también en cada
  partición (`_proteger`). Sin retención: nunca se separa ni se borra una partición de la cadena.
- `notifications`: la clave única de deduplicación `(organization_id, canal, clave_unica)` la comprueba un
  disparador con un candado por clave (mismo error `unique_violation` que la restricción). Retención por particiones,
  como las de la 372.
- `imputations`: las dos claves ajenas que apuntaban a ella (`timer_sessions`, `sd_ticket_time_logs`) pasan a
  disparadores con la misma semántica (comprobación con `FOR KEY SHARE` y `ON DELETE SET NULL`). Sin retención.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import text

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Particionada:
    tabla: str
    clave: str                 # columna de partición (la fecha que cuenta para la retención o la más cercana)
    tipo_de_retencion: Optional[str] = None  # clave de `bloqueo_legal.TIPOS`; None = nunca se borra por particiones


#: Las tablas particionadas (migraciones 372 y 386). Añadir una aquí no la particiona: hace falta migración.
TABLAS: tuple[Particionada, ...] = (
    Particionada("security_events", "occurred_at", "security_events"),
    Particionada("ai_usage_logs", "created_at", "ai_usage_logs"),
    # PENDIENTE 148 (migración 386). `audit_logs` e `imputations` sin retención: la cadena es la evidencia y las
    # imputaciones son registro contable; sus particiones solo se crean, nunca se separan.
    Particionada("audit_logs", "created_at"),
    Particionada("notifications", "created_at", "notifications"),
    Particionada("imputations", "date"),
)
PERIODOS = ("anual", "mensual")
#: Lo que puede ser un nombre de tabla, partición o columna aquí (todos salen de `TABLAS` o del catálogo).
_IDENTIFICADOR = re.compile(r"[a-z_][a-z0-9_]{0,62}")


def _id(nombre: str) -> str:
    """El identificador entre comillas dobles, validado: los nombres no vienen de la persona (salen de `TABLAS` o del
    catálogo de PostgreSQL), pero se comprueban antes de ir al SQL (no se pueden pasar como parámetro)."""
    if not _IDENTIFICADOR.fullmatch(nombre or ""):
        raise ValueError(f"identificador no válido para el particionado: {nombre!r}")
    return f'"{nombre}"'


_HASTA = re.compile(r"TO \('([^']+)'\)")
_DESDE = re.compile(r"FROM \('([^']+)'\)")


# ── Parte pura (tests/test_particiones.py) ───────────────────────────────────

def periodo() -> str:
    from app.core.config import settings
    valor = (getattr(settings, "PARTICIONES_PERIODO", "anual") or "anual").strip().lower()
    return valor if valor in PERIODOS else "anual"


def antelacion() -> int:
    from app.core.config import settings
    return max(1, int(getattr(settings, "PARTICIONES_ANTELACION", 2) or 1))


def inicio_del_periodo(dia: date, cada: str) -> date:
    return date(dia.year, 1, 1) if cada == "anual" else date(dia.year, dia.month, 1)


def siguiente(dia: date, cada: str) -> date:
    """El inicio del periodo siguiente al que empieza en `dia` (alineado o no)."""
    dia = inicio_del_periodo(dia, cada)
    if cada == "anual":
        return date(dia.year + 1, 1, 1)
    return date(dia.year + (dia.month == 12), dia.month % 12 + 1, 1)


def nombre_de_particion(tabla: str, desde: date, cada: str) -> str:
    return f"{tabla}_p{desde:%Y}" if cada == "anual" else f"{tabla}_p{desde:%Y_%m}"


def limites(expresion: str) -> tuple[Optional[str], Optional[str]]:
    """(desde, hasta) de `pg_get_expr(relpartbound)`; None en MINVALUE o en la partición por defecto."""
    d, h = _DESDE.search(expresion or ""), _HASTA.search(expresion or "")
    return (d.group(1) if d else None), (h.group(1) if h else None)


def periodos_que_faltan(hasta_actual: date, hoy: date, cada: str, delante: int) -> list[tuple[date, date]]:
    """Los periodos [desde, hasta) que hay que crear para cubrir hasta `delante` periodos tras el actual."""
    objetivo = inicio_del_periodo(hoy, cada)
    for _ in range(delante + 1):
        objetivo = siguiente(objetivo, cada)
    salida, desde = [], hasta_actual
    while desde < objetivo:
        hasta = siguiente(desde, cada)
        salida.append((desde, hasta))
        desde = hasta
    return salida


# ── PostgreSQL ────────────────────────────────────────────────────────────────

def es_postgres(conexion) -> bool:
    return conexion.dialect.name == "postgresql"


def particionada(conexion, tabla: str) -> bool:
    if not es_postgres(conexion):
        return False
    return bool(conexion.execute(text(
        "SELECT 1 FROM pg_class WHERE relname = :t AND relkind = 'p' "
        "AND relnamespace = current_schema()::regnamespace"), {"t": tabla}).first())


def particiones(conexion, tabla: str) -> list[dict]:
    """Las particiones de `tabla` con sus límites, en orden."""
    filas = conexion.execute(text(
        "SELECT c.relname, pg_get_expr(c.relpartbound, c.oid) FROM pg_inherits i "
        "JOIN pg_class c ON c.oid = i.inhrelid WHERE i.inhparent = to_regclass(:t) ORDER BY 1"), {"t": tabla})
    salida = []
    for nombre, expr in filas:
        desde, hasta = limites(expr)
        salida.append({"nombre": nombre, "desde": desde, "hasta": hasta, "defecto": expr == "DEFAULT"})
    return salida


def copiar_rls(conexion, madre: str, hija: str) -> None:
    """La política de la madre, también en la partición (leerla directamente no se salta el aislamiento)."""
    conexion.execute(text(f'ALTER TABLE "{hija}" ENABLE ROW LEVEL SECURITY'))
    for nombre, permisiva, orden, roles, usar, comprobar in conexion.execute(text(
            "SELECT policyname, permissive, cmd, roles, qual, with_check FROM pg_policies "
            "WHERE schemaname = current_schema() AND tablename = :t"), {"t": madre}):
        conexion.execute(text(f'DROP POLICY IF EXISTS "{nombre}" ON "{hija}"'))
        partes = [f'CREATE POLICY "{nombre}" ON "{hija}" AS {permisiva} FOR {orden}']
        if roles and list(roles) != ["public"]:
            partes.append("TO " + ", ".join(f'"{r}"' for r in roles))
        if usar:
            partes.append(f"USING ({usar})")
        if comprobar:
            partes.append(f"WITH CHECK ({comprobar})")
        conexion.execute(text(" ".join(partes)))


def _crear_particion(conexion, t: Particionada, desde: date, hasta: date, cada: str) -> str:
    nombre = nombre_de_particion(t.tabla, desde, cada)
    rango = f"FROM ('{desde.isoformat()}') TO ('{hasta.isoformat()}')"
    defecto = f"{t.tabla}_default"
    hay_en_defecto = False
    if conexion.execute(text("SELECT to_regclass(:t)"), {"t": defecto}).scalar():
        # S608: los identificadores salen de `TABLAS` validados con `_id`; los valores van por parámetro.
        hay_en_defecto = conexion.execute(text(
            f"SELECT 1 FROM {_id(defecto)} WHERE {_id(t.clave)} >= :d AND {_id(t.clave)} < :h LIMIT 1"),  # noqa: S608
            {"d": desde, "h": hasta}).first() is not None
    if hay_en_defecto:
        # Lo que cayó en la partición por defecto se mueve a la suya (si no, PostgreSQL no deja crearla). La de por
        # defecto se separa mientras tanto (PENDIENTE 148): separada pierde los disparadores heredados de la madre
        # (en `audit_logs` niegan el DELETE) y la partición nueva no choca con ella; después vuelve a engancharse.
        conexion.execute(text(f"ALTER TABLE {_id(t.tabla)} DETACH PARTITION {_id(defecto)}"))
        conexion.execute(text(f'CREATE TABLE "{nombre}" (LIKE "{t.tabla}" INCLUDING DEFAULTS INCLUDING CONSTRAINTS)'))
        # S608: identificadores validados con `_id` (de `TABLAS`); los valores van por parámetro.
        conexion.execute(text(
            f"WITH m AS (DELETE FROM {_id(defecto)} WHERE {_id(t.clave)} >= :d AND {_id(t.clave)} < :h RETURNING *) "  # noqa: S608
            f"INSERT INTO {_id(nombre)} SELECT * FROM m"), {"d": desde, "h": hasta})
        conexion.execute(text(f'ALTER TABLE "{t.tabla}" ATTACH PARTITION "{nombre}" FOR VALUES {rango}'))
        conexion.execute(text(f"ALTER TABLE {_id(t.tabla)} ATTACH PARTITION {_id(defecto)} DEFAULT"))
    else:
        conexion.execute(text(f'CREATE TABLE "{nombre}" PARTITION OF "{t.tabla}" FOR VALUES {rango}'))
    copiar_rls(conexion, t.tabla, nombre)
    _proteger(conexion, t, nombre)
    return nombre


def _proteger(conexion, t: Particionada, nombre: str) -> None:
    """Lo que la madre no hereda a una partición nueva, según la tabla (PENDIENTE 148).

    `audit_logs`: el disparador de sentencia que niega `TRUNCATE` (los de sentencia no se heredan) y, al rol de la
    aplicación, sin DELETE ni TRUNCATE en la partición (los privilegios por defecto se los darían)."""
    if t.tabla == "audit_logs":
        from app.db.auditoria_inmutable import proteger_particion
        proteger_particion(conexion, nombre)


def asegurar_futuras(conexion, hoy: Optional[date] = None, cada: Optional[str] = None,
                     delante: Optional[int] = None) -> list[str]:
    """Crea las particiones que falten hasta `delante` periodos tras el actual (y la de por defecto). Idempotente."""
    if not es_postgres(conexion):
        return []
    hoy = hoy or datetime.now(timezone.utc).date()
    cada, delante = cada or periodo(), delante if delante is not None else antelacion()
    creadas = []
    for t in TABLAS:
        if not particionada(conexion, t.tabla):
            continue
        todas = particiones(conexion, t.tabla)
        hastas = [date.fromisoformat(p["hasta"][:10]) for p in todas if p["hasta"]]
        if not hastas:
            continue
        for desde, hasta in periodos_que_faltan(max(hastas), hoy, cada, delante):
            creadas.append(_crear_particion(conexion, t, desde, hasta, cada))
        if not any(p["defecto"] for p in todas):
            conexion.execute(text(f'CREATE TABLE "{t.tabla}_default" PARTITION OF "{t.tabla}" DEFAULT'))
            copiar_rls(conexion, t.tabla, f"{t.tabla}_default")
            _proteger(conexion, t, f"{t.tabla}_default")
            creadas.append(f"{t.tabla}_default")
    return creadas


# ── Retención por particiones ────────────────────────────────────────────────

def _instante(valor: str) -> datetime:
    v = datetime.fromisoformat(valor)
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


def _borrable(db, t: Particionada, p: dict, ahora: datetime) -> Optional[dict]:
    """{empresa: filas} si la retención fila a fila borraría TODAS las filas de la partición; si no (o si está vacía),
    None."""
    from app.db.bloqueo_legal import TIPOS, _condicion_bloqueada, bloqueos_activos
    from app.models.governance import RetentionPolicy
    tipo = TIPOS[t.tipo_de_retencion]
    M = tipo.modelo()
    clave = getattr(M, t.clave)
    rango = []
    if p["desde"]:
        rango.append(clave >= _instante(p["desde"]))
    rango.append(clave < _instante(p["hasta"]))
    # S608: el nombre de la partición sale del catálogo de PostgreSQL y se valida con `_id`.
    por_empresa = dict(db.execute(text(
        f"SELECT organization_id, count(*) FROM {_id(p['nombre'])} GROUP BY 1")).all())  # noqa: S608
    if not por_empresa or None in por_empresa:  # vacía: no se gana nada y dejaría un hueco en los rangos
        return None
    politicas = {r.organization_id: r for r in db.query(RetentionPolicy).filter(
        RetentionPolicy.entity == t.tipo_de_retencion, RetentionPolicy.is_active.is_(True),
        RetentionPolicy.organization_id.in_(list(por_empresa)))}
    for org, total in por_empresa.items():
        pol = politicas.get(org)
        if pol is None:
            return None
        q = db.query(M).filter(tipo.empresa(M) == org, *rango,
                               tipo.fecha(M) < ahora - timedelta(days=int(pol.keep_days)),
                               ~_condicion_bloqueada(t.tipo_de_retencion, M, bloqueos_activos(db, org)))
        if tipo.condicion:
            q = q.filter(tipo.condicion(M))
        if q.count() != total:
            return None
    return por_empresa


def purgar_particiones_vencidas(conexion, ahora: Optional[datetime] = None) -> dict:
    """Separa y borra las particiones enteras que la retención borraría fila a fila. Ver el docstring del módulo.

    `conexion`: del dueño de las tablas, dentro de una transacción (la que se confirma al final).
    """
    if not es_postgres(conexion):
        return {}
    from sqlalchemy.orm import Session
    from app.core.config import settings
    from app.services.audit import audit_log
    ahora = ahora or datetime.now(timezone.utc)
    informe: dict = {}
    db = Session(bind=conexion)
    try:
        conexion.execute(text(f"SET LOCAL lock_timeout = '{int(settings.PARTICIONES_ESPERA_BLOQUEO_MS)}ms'"))
        # Nadie crea un bloqueo legal entre la comprobación y el borrado.
        conexion.execute(text("LOCK TABLE legal_holds IN SHARE MODE"))
        for t in TABLAS:
            if t.tipo_de_retencion is None:  # `audit_logs`, `imputations`: sin retención (PENDIENTE 148)
                continue
            # Sin ninguna política activa del tipo no hay nada que mirar; con ellas, solo las particiones que acaban
            # antes del corte más generoso (así no se recorre cada noche una partición que aún no puede vencer).
            minimo = conexion.execute(text("SELECT min(keep_days) FROM retention_policies WHERE entity = :e "
                                           "AND is_active"), {"e": t.tipo_de_retencion}).scalar()
            if minimo is None or not particionada(conexion, t.tabla):
                continue
            for p in particiones(conexion, t.tabla):
                if p["defecto"] or not p["hasta"] or _instante(p["hasta"]) > ahora - timedelta(days=int(minimo)):
                    continue
                empresas = _borrable(db, t, p, ahora)
                if empresas is None:
                    continue
                conexion.execute(text(f'ALTER TABLE "{t.tabla}" DETACH PARTITION "{p["nombre"]}"'))
                conexion.execute(text(f'DROP TABLE "{p["nombre"]}"'))
                informe[p["nombre"]] = {"table": t.tabla, "rows": sum(empresas.values()), "by_org": empresas}
                for org, filas in empresas.items():
                    audit_log(db, None, "RETENTION_PARTITION_DROP", "retention", None, p["nombre"],
                              metadata={"table": t.tabla, "partition": p["nombre"], "rows": filas,
                                        "from": p["desde"], "to": p["hasta"]},
                              organization_id=org, user_name="system")
        db.flush()
    finally:
        db.close()
    return informe


# ── Mantenimiento (worker y alembic) ─────────────────────────────────────────

def _url_del_dueno() -> str:
    from app.core.config import settings
    return settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL


def mantener(url: Optional[str] = None) -> dict:
    """Pasada diaria: crea las particiones futuras y borra las vencidas. Nunca rompe la retención fila a fila."""
    from sqlalchemy import create_engine
    url = url or _url_del_dueno()
    if not url.startswith("postgresql"):
        return {}
    motor = create_engine(url, pool_pre_ping=True)
    salida: dict = {}
    try:
        with motor.begin() as conexion:
            salida["created"] = asegurar_futuras(conexion)
        with motor.begin() as conexion:
            salida["dropped"] = purgar_particiones_vencidas(conexion)
    except Exception as exc:  # la retención fila a fila sigue después
        logger.warning("particiones: mantenimiento no completado: %s", exc, exc_info=True)
        salida["error"] = str(exc)[:300]
    finally:
        motor.dispose()
    return salida
