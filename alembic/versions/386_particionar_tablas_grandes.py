"""Particionado por fecha de `audit_logs`, `notifications` e `imputations` (PENDIENTE 148, 22-12-2026).

Qué y por qué: `app/db/particiones.py` (docstring) y docs/RENDIMIENTO.md §«Particionado de audit_logs, notifications e
imputations». Mismo mecanismo que la 372 (`PARTITION BY RANGE`, partición por periodo `PARTICIONES_PERIODO` —anual—,
`PARTICIONES_ANTELACION` por delante, partición por defecto, RLS copiada a cada partición, creación diaria de las
futuras en `app.worker.aplicar_retencion`), pero **copiando** las filas por periodos en vez de enganchar la tabla
vieja entera: así cada año queda en su partición y la retención de `notifications` puede borrar años enteros.

**DESTRUCTIVA en el sentido de que reescribe las tres tablas y BORRA la tabla anterior** (tras comprobar, dentro de la
misma transacción, recuento y suma de comprobación de los `id` idénticos; si no casan, se deshace todo). Con
`PARTICIONES_CONSERVAR_TABLA_ANTERIOR=1` la anterior se queda como `<tabla>_antes_386` (sin claves ajenas entrantes
ni vistas; hay que borrarla a mano: guarda una copia de los datos personales fuera de la retención y de la purga).
Reversible con `downgrade` (reconstruye las tablas normales copiando las filas; sin perder ninguna).

**Ventana de mantenimiento**: la migración bloquea la ESCRITURA de las tres tablas (`LOCK ... IN SHARE MODE`) desde que
empieza hasta que confirma; como toda acción escribe en `audit_logs`, en la práctica la aplicación no puede guardar
nada mientras dura. Pararla (api, worker y beat) antes de `alembic upgrade`. Medido (CHANGELOG, «Avisos al
actualizar»; PostgreSQL 16 en Docker, 2,3 millones de filas): 45-59 s la subida y 33-42 s la bajada, es decir 15-25 s por
millón de filas (copia + índices + claves ajenas + comprobación); contar con hasta 1 minuto por millón en un servidor
con disco lento. El espacio en disco de las tres tablas se duplica mientras dura (la vieja se borra al final).

Por tabla, todo en la transacción de la migración (solo PostgreSQL; en SQLite no hace nada):

1. Escrituras bloqueadas; la columna de partición sin nulos (en `notifications` se rellenan con la fecha de envío o
   lectura o ahora; en `audit_logs` una fila encadenada sin fecha para la migración: cambiarla rompería su huella).
2. Se guardan las definiciones (índices, claves ajenas salientes y entrantes, permisos, vistas que dependen de ella)
   y se apartan: vistas y claves ajenas entrantes fuera, índices y tabla renombrados con sufijo `_antes_386`.
3. Madre nueva con el mismo nombre (`LIKE` la vieja, `PARTITION BY RANGE`), una partición por periodo desde el de la
   fila más antigua (lo anterior a `PARTICIONES_ANIOS_AL_MIGRAR` años, en `<tabla>_historico`), las futuras y la de por
   defecto.
4. Copia por lotes: un `INSERT ... SELECT` por partición (rango de fechas), con el progreso en el log.
5. Comprobación: recuento y `sum(hashtext(id))` iguales en la vieja y en la nueva; si no, error y vuelta atrás.
6. Clave primaria `(id, <fecha>)`, los mismos índices con sus nombres, las mismas claves ajenas salientes, permisos y
   RLS (también en cada partición).
7. Lo que PostgreSQL no admite en una particionada, sustituido por disparadores con la misma semántica:
   - `audit_logs`: `ux_audit_logs_cadena` (único sin la fecha) → `audit_log_chain_heads` y su disparador (el `seq` de
     cada cadena solo crece); disparadores de solo añadir en la madre (se copian a cada partición) y el de `TRUNCATE`
     en cada partición; función de purga del dueño rehecha (también borra la cabeza).
   - `notifications`: `uq_notifications_clave_unica` → índice normal `ix_notifications_clave_unica` + disparador con
     candado por clave que da el mismo error (`unique_violation`, mismo nombre de restricción).
   - `imputations`: las claves ajenas de `timer_sessions.imputation_id` y `sd_ticket_time_logs.imputation_id` →
     disparadores (comprobación con `FOR KEY SHARE` y `ON DELETE SET NULL`, sin confundir un cambio de fecha que
     mueve la fila de partición con un borrado).
8. Las vistas (p. ej. `ana_v_imputaciones`) se rehacen con su definición, opciones, dueño y permisos.
9. La vieja se borra (o se conserva, ver arriba) y `ANALYZE`.

Revision ID: 386_particionar_tablas_grandes
Revises: 385_resumenes_precalculados
"""
from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "386_particionar_tablas_grandes"
down_revision = "385_resumenes_precalculados"
branch_labels = None
depends_on = None

_log = logging.getLogger("alembic.runtime.migration")

#: Copia congelada de `app.db.auditoria_inmutable._funcion_de_purga_pg()` en esta revisión (como la 383): la migración
#: no depende de cómo quede el código después. Diferencia con la de la 383: también borra la cabeza de la cadena
#: (`audit_log_chain_heads`, si existe). `tests/test_auditoria_sin_borrado_107.py` exige que sea la del código.
FUNCION_DE_PURGA = "purgar_auditoria_de_empresa"
_FUNCION_DE_PURGA_SQL = f"""CREATE OR REPLACE FUNCTION {FUNCION_DE_PURGA}(p_org text) RETURNS bigint
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
        DECLARE n bigint;
        BEGIN
            IF p_org IS NULL OR p_org = '' OR NOT EXISTS (
                    SELECT 1 FROM organizations o
                    WHERE o.id = p_org
                      AND o.deletion_purge_after IS NOT NULL AND o.deletion_purge_after <= now())
               OR EXISTS (SELECT 1 FROM legal_holds h WHERE h.organization_id = p_org AND h.is_active) THEN
                RAISE EXCEPTION 'purga de audit_logs denegada: la empresa no tiene la baja vencida o tiene un bloqueo legal activo' USING ERRCODE = 'insufficient_privilege';
            END IF;
            DELETE FROM audit_log_purge_permits WHERE organization_id = p_org;
            INSERT INTO audit_log_purge_permits (organization_id, reason, created_at, uses, active)
                VALUES (p_org, 'tenant_purge', now(), 0, true);
            DELETE FROM audit_logs WHERE organization_id = p_org;
            GET DIAGNOSTICS n = ROW_COUNT;
            DELETE FROM audit_log_purge_permits WHERE organization_id = p_org;
            -- PENDIENTE 148: sin filas no hay cabeza (si no, la cadena de la empresa seguiría tras la purgada).
            IF to_regclass('audit_log_chain_heads') IS NOT NULL THEN
                EXECUTE 'DELETE FROM audit_log_chain_heads WHERE org_key = $1' USING p_org;
            END IF;
            RETURN n;
        END;
        $$"""  # noqa: S608 - DDL con constantes del módulo, sin datos de fuera


def _instalar_purga(cx) -> None:
    """La función de la purga del dueño (copia congelada) y solo para quien la reciba, como `instalar_purga`."""
    _q(cx, _FUNCION_DE_PURGA_SQL)
    _q(cx, f"REVOKE ALL ON FUNCTION {FUNCION_DE_PURGA}(text) FROM PUBLIC")

#: (tabla, columna de partición, ¿la columna admitía nulos antes?). Congelado aquí (no cambia con el módulo).
TABLAS = (("audit_logs", "created_at", True), ("notifications", "created_at", True), ("imputations", "date", False))
SUFIJO = "_antes_386"
SUFIJO_BAJADA = "_part_386"
#: Lo único que no lleva la fecha y PostgreSQL no admite en una particionada: con qué se sustituye en la subida y cómo
#: se rehace en la bajada.
#: {nombre: (tabla, sustituto en la particionada o None, cómo se rehace en la bajada)}.
UNICO_SUSTITUIDO = {
    "ux_audit_logs_cadena": ("audit_logs", None,
                             "CREATE UNIQUE INDEX IF NOT EXISTS ux_audit_logs_cadena "
                             "ON audit_logs (COALESCE(organization_id, ''), seq) WHERE seq IS NOT NULL"),
    "uq_notifications_clave_unica": (
        "notifications",
        "CREATE INDEX IF NOT EXISTS ix_notifications_clave_unica ON notifications (organization_id, canal, clave_unica)",
        "ALTER TABLE notifications ADD CONSTRAINT uq_notifications_clave_unica UNIQUE (organization_id, canal, "
        "clave_unica)"),
}
#: Índices que solo existen en la versión particionada (la bajada no los rehace).
SOLO_PARTICIONADA = {"ix_notifications_clave_unica"}
_IDENT = re.compile(r"[a-z_][a-z0-9_]{0,62}")

_DEDUP_SQL = """CREATE OR REPLACE FUNCTION notifications_clave_unica() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
        -- Un candado por clave hasta el final de la transacción: dos altas a la vez no pasan las dos la comprobación.
        PERFORM pg_advisory_xact_lock(hashtext('notifications:' || NEW.organization_id || ':' || NEW.canal || ':'
                                               || NEW.clave_unica));
        IF EXISTS (SELECT 1 FROM notifications n WHERE n.organization_id = NEW.organization_id
                   AND n.canal = NEW.canal AND n.clave_unica = NEW.clave_unica AND n.id <> NEW.id) THEN
            RAISE EXCEPTION 'duplicate key value violates unique constraint "uq_notifications_clave_unica"'
                USING ERRCODE = 'unique_violation', CONSTRAINT = 'uq_notifications_clave_unica',
                      TABLE = 'notifications';
        END IF;
        RETURN NEW;
    END;
    $$"""
_DEDUP_TRIGGER = ("CREATE TRIGGER notifications_clave_unica BEFORE INSERT OR UPDATE OF organization_id, canal, "
                  "clave_unica ON notifications FOR EACH ROW WHEN (NEW.clave_unica IS NOT NULL) "
                  "EXECUTE FUNCTION notifications_clave_unica()")


def _q(cx, sql: str, **p):
    return cx.execute(sa.text(sql), p)


def _id(nombre: str) -> str:
    if not _IDENT.fullmatch(nombre or ""):
        raise ValueError(f"386: identificador no válido: {nombre!r}")
    return f'"{nombre}"'


def _con_sufijo(nombre: str, sufijo: str) -> str:
    return nombre[:63 - len(sufijo)] + sufijo


def _existe(cx, tabla: str) -> bool:
    return bool(_q(cx, "SELECT to_regclass(:t)", t=tabla).scalar())


def _particionada(cx, tabla: str) -> bool:
    return bool(_q(cx, "SELECT 1 FROM pg_class WHERE relname = :t AND relkind = 'p' "
                       "AND relnamespace = current_schema()::regnamespace", t=tabla).first())


# ── Lo que se guarda de la tabla antes de apartarla ──────────────────────────

def _indices(cx, tabla: str) -> list[dict]:
    """Índices de la tabla (sin los de sus particiones), con la restricción que sostienen si la hay."""
    return [dict(f._mapping) for f in _q(cx, """
        SELECT c.relname AS nombre, pg_get_indexdef(i.indexrelid) AS definicion, i.indisunique AS unico,
               i.indisprimary AS primario, con.conname AS restriccion, con.contype AS tipo
        FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
        LEFT JOIN pg_constraint con ON con.conindid = i.indexrelid AND con.conrelid = i.indrelid
                                    AND con.contype IN ('p', 'u', 'x')
        WHERE i.indrelid = to_regclass(:t) ORDER BY 1""", t=tabla)]


def _claves_salientes(cx, tabla: str) -> list[tuple[str, str]]:
    return [tuple(f) for f in _q(cx, "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
                                     "WHERE conrelid = to_regclass(:t) AND contype = 'f' AND conparentid = 0 "
                                     "ORDER BY 1", t=tabla)]


def _claves_entrantes(cx, tabla: str) -> list[dict]:
    """Claves ajenas de OTRAS tablas que apuntan a esta (en las particionadas pasan a disparadores)."""
    filas = [dict(f._mapping) for f in _q(cx, """
        SELECT con.conname AS nombre, con.conrelid::regclass::text AS tabla, con.confdeltype AS al_borrar,
               pg_get_constraintdef(con.oid) AS definicion,
               (SELECT array_agg(a.attname ORDER BY a.attnum) FROM pg_attribute a
                 WHERE a.attrelid = con.conrelid AND a.attnum = ANY(con.conkey)) AS columnas
        FROM pg_constraint con
        WHERE con.confrelid = to_regclass(:t) AND con.contype = 'f' AND con.conrelid <> con.confrelid
          AND con.conparentid = 0
        ORDER BY 2, 1""", t=tabla)]
    for f in filas:
        if len(f["columnas"]) != 1 or f["al_borrar"] not in ("n", "c", "a", "r"):
            raise RuntimeError(f"386: la clave ajena {f['nombre']} de {f['tabla']} hacia {tabla} no es de una columna "
                               "con ON DELETE SET NULL/CASCADE/NO ACTION/RESTRICT; no se puede sustituir")
        f["tabla"] = f["tabla"].strip('"')
        f["columna"] = f["columnas"][0]
    return filas


def _permisos(cx, tabla: str) -> list[tuple[str, str]]:
    dueno = _q(cx, "SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = to_regclass(:t)", t=tabla).scalar()
    return [tuple(f) for f in _q(cx, "SELECT grantee, string_agg(privilege_type, ', ') "
                                     "FROM information_schema.role_table_grants WHERE table_schema = current_schema() "
                                     "AND table_name = :t AND grantee <> :d GROUP BY 1 ORDER BY 1", t=tabla, d=dueno)]


def _vistas(cx, tabla: str) -> list[dict]:
    """Vistas (normales y materializadas) que dependen de la tabla, directa o indirectamente, de dentro a fuera."""
    filas = [dict(f._mapping) for f in _q(cx, """
        WITH RECURSIVE dep(oid, nivel) AS (
            SELECT DISTINCT r.ev_class, 1 FROM pg_depend d JOIN pg_rewrite r ON r.oid = d.objid
             WHERE d.refobjid = to_regclass(:t) AND r.ev_class <> to_regclass(:t)
            UNION
            SELECT r.ev_class, dep.nivel + 1 FROM dep JOIN pg_depend d ON d.refobjid = dep.oid
              JOIN pg_rewrite r ON r.oid = d.objid WHERE r.ev_class <> dep.oid AND dep.nivel < 20)
        SELECT c.relname AS nombre, c.relkind AS tipo, max(dep.nivel) AS nivel,
               pg_get_viewdef(c.oid, true) AS definicion, c.reloptions AS opciones,
               pg_get_userbyid(c.relowner) AS dueno
        FROM dep JOIN pg_class c ON c.oid = dep.oid WHERE c.relkind IN ('v', 'm')
        GROUP BY c.oid, c.relname, c.relkind, c.reloptions, c.relowner ORDER BY 3, 1""", t=tabla)]
    for v in filas:
        v["permisos"] = _permisos(cx, v["nombre"])
        v["indices"] = [d for (d,) in _q(cx, "SELECT pg_get_indexdef(indexrelid) FROM pg_index "
                                             "WHERE indrelid = to_regclass(:v)", v=v["nombre"])]
    return filas


def _quitar_vistas(cx, vistas: list[dict]) -> None:
    for v in sorted(vistas, key=lambda x: -x["nivel"]):
        clase = "MATERIALIZED VIEW" if v["tipo"] == "m" else "VIEW"
        _q(cx, f"DROP {clase} IF EXISTS {_id(v['nombre'])}")


def _rehacer_vistas(cx, vistas: list[dict]) -> None:
    yo = _q(cx, "SELECT current_user").scalar()
    for v in sorted(vistas, key=lambda x: x["nivel"]):
        cuerpo = v["definicion"].strip().rstrip(";")
        if v["tipo"] == "m":
            _q(cx, f"CREATE MATERIALIZED VIEW {_id(v['nombre'])} AS {cuerpo}")
            for d in v["indices"]:
                _q(cx, d)
        else:
            opciones = f" WITH ({', '.join(v['opciones'])})" if v["opciones"] else ""
            _q(cx, f"CREATE VIEW {_id(v['nombre'])}{opciones} AS {cuerpo}")
        if v["dueno"] and v["dueno"] != yo:
            _q(cx, f'ALTER TABLE {_id(v["nombre"])} OWNER TO "{v["dueno"]}"')
        for rol, privilegios in v["permisos"]:
            _q(cx, f'GRANT {privilegios} ON {_id(v["nombre"])} TO "{rol}"')


def _columnas(cx, tabla: str) -> str:
    return ", ".join(f'"{c}"' for (c,) in _q(
        cx, "SELECT attname FROM pg_attribute WHERE attrelid = to_regclass(:t) AND attnum > 0 AND NOT attisdropped "
            "ORDER BY attnum", t=tabla))


def _huella(cx, tabla: str) -> tuple[int, int]:
    # S608: `tabla` sale de `TABLAS` (constantes) validada con `_id`.
    n, s = _q(cx, f"SELECT count(*), coalesce(sum(hashtext(id::text)::bigint), 0) FROM {_id(tabla)}").first()  # noqa: S608
    return int(n), int(s)


# ── Subida ───────────────────────────────────────────────────────────────────

def _sin_nulos(cx, tabla: str, clave: str) -> None:
    nulos = _q(cx, f"SELECT count(*) FROM {_id(tabla)} WHERE {_id(clave)} IS NULL").scalar() or 0  # noqa: S608
    if not nulos:
        return
    if tabla == "notifications":
        _log.warning("386: %d avisos sin created_at; se les pone la fecha de envío, de lectura o la de ahora", nulos)
        _q(cx, "UPDATE notifications SET created_at = COALESCE(enviado_en, read_at, now()) WHERE created_at IS NULL")
    elif tabla == "audit_logs":
        encadenadas = _q(cx, "SELECT count(*) FROM audit_logs WHERE created_at IS NULL AND seq IS NOT NULL").scalar()
        if encadenadas:
            raise RuntimeError(f"386: {encadenadas} filas encadenadas de audit_logs sin created_at; ponerles fecha "
                               "rompería su huella. Revisarlas a mano antes de migrar (docs/DESPLIEGUE.md)")
        # Sin encadenar: la huella aún no existe (se calcula al encadenar, con esta fecha).
        _q(cx, "UPDATE audit_logs SET created_at = now() WHERE created_at IS NULL AND seq IS NULL")
    else:
        raise RuntimeError(f"386: {nulos} filas de {tabla} sin {clave}")


def _crear_particiones(cx, tabla: str, clave: str, vieja: str, hoy: date) -> None:
    from app.core.config import settings
    from app.db import particiones
    cada = particiones.periodo()
    minimo = _q(cx, f"SELECT min({_id(clave)}) FROM {_id(vieja)}").scalar()  # noqa: S608
    if isinstance(minimo, datetime):
        minimo = minimo.date()
    actual = particiones.inicio_del_periodo(hoy, cada)
    anios = max(1, int(getattr(settings, "PARTICIONES_ANIOS_AL_MIGRAR", 25) or 1))
    tope = particiones.inicio_del_periodo(date(max(1, hoy.year - anios), 1, 1), cada)
    primera = actual if minimo is None else min(actual, max(tope, particiones.inicio_del_periodo(minimo, cada)))
    if minimo is not None and minimo < primera:
        _q(cx, f"CREATE TABLE {_id(tabla + '_historico')} PARTITION OF {_id(tabla)} "
               f"FOR VALUES FROM (MINVALUE) TO ('{primera.isoformat()}')")
    desde = primera
    while desde <= actual:
        hasta = particiones.siguiente(desde, cada)
        _q(cx, f"CREATE TABLE {_id(particiones.nombre_de_particion(tabla, desde, cada))} PARTITION OF {_id(tabla)} "
               f"FOR VALUES FROM ('{desde.isoformat()}') TO ('{hasta.isoformat()}')")
        desde = hasta
    # Las de los próximos periodos y la de por defecto (lo de fechas más allá cae ahí y la tarea diaria lo recoloca).
    particiones.asegurar_futuras(cx, hoy=hoy, cada=cada)


def _copiar(cx, tabla: str, clave: str, vieja: str) -> int:
    """Un `INSERT ... SELECT` por partición (rango de fechas): lotes acotados y progreso en el log."""
    from app.db import particiones
    columnas = _columnas(cx, vieja)
    todas = particiones.particiones(cx, tabla)
    hastas = [p["hasta"] for p in todas if p["hasta"]]
    desdes = [p["desde"] for p in todas if p["desde"] or p["hasta"]]
    total = 0
    for p in todas:
        if p["defecto"]:
            cond, params = f"{_id(clave)} >= :h", {"h": max(hastas)}
            if None not in desdes:  # sin `_historico`: lo anterior a la primera también va a la de por defecto
                cond, params = f"({cond} OR {_id(clave)} < :d)", {"h": max(hastas), "d": min(desdes)}
        elif p["desde"] is None:
            cond, params = f"{_id(clave)} < :h", {"h": p["hasta"]}
        else:
            cond, params = f"{_id(clave)} >= :d AND {_id(clave)} < :h", {"d": p["desde"], "h": p["hasta"]}
        t0 = time.monotonic()
        n = _q(cx, f"INSERT INTO {_id(p['nombre'])} ({columnas}) SELECT {columnas} FROM {_id(vieja)} "  # noqa: S608
                   f"WHERE {cond}", **params).rowcount
        total += n or 0
        if n:
            _log.info("386: %s → %s: %d filas en %.1f s", vieja, p["nombre"], n, time.monotonic() - t0)
    return total


def _disparadores_de_referencias(cx, tabla: str, entrantes: list[dict]) -> None:
    """Las claves ajenas que apuntaban a `tabla`, como disparadores con la misma semántica (ver docstring)."""
    if not entrantes:
        return
    comprobar = f"{tabla}_referencia_existe"
    _q(cx, f"""CREATE OR REPLACE FUNCTION {_id(comprobar)}() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
        DECLARE v text := to_jsonb(NEW) ->> TG_ARGV[1];
        BEGIN
            IF v IS NOT NULL THEN
                PERFORM 1 FROM {_id(tabla)} WHERE id = v FOR KEY SHARE;
                IF NOT FOUND THEN
                    RAISE EXCEPTION 'insert or update on table "%" violates foreign key constraint "%"',
                        TG_TABLE_NAME, TG_ARGV[0]
                        USING ERRCODE = 'foreign_key_violation', CONSTRAINT = TG_ARGV[0], TABLE = TG_TABLE_NAME;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$""")
    acciones = []
    for e in entrantes:
        # S608: identificadores del catálogo de PostgreSQL validados con `_id` (no pueden ir como parámetro).
        t, c, _ = _id(e["tabla"]), _id(e["columna"]), _id(e["nombre"])
        if e["al_borrar"] == "n":
            acciones.append(f"UPDATE {t} SET {c} = NULL WHERE {c} = OLD.id;")  # noqa: S608
        elif e["al_borrar"] == "c":
            acciones.append(f"DELETE FROM {t} WHERE {c} = OLD.id;")  # noqa: S608
        else:
            acciones.append(f"IF EXISTS (SELECT 1 FROM {t} WHERE {c} = OLD.id) THEN RAISE EXCEPTION "  # noqa: S608
                            f"'update or delete on table \"{tabla}\" violates foreign key constraint \"{e['nombre']}\"'"
                            f" USING ERRCODE = 'foreign_key_violation'; END IF;")
        disparador = f"{e['tabla']}_fk_{tabla}"[:63]
        _q(cx, f"DROP TRIGGER IF EXISTS {_id(disparador)} ON {t}")
        _q(cx, f"CREATE TRIGGER {_id(disparador)} BEFORE INSERT OR UPDATE OF {c} ON {t} FOR EACH ROW "
               f"EXECUTE FUNCTION {_id(comprobar)}('{e['nombre']}', '{e['columna']}')")
        # La definición original, para la vuelta atrás.
        _q(cx, f"COMMENT ON TRIGGER {_id(disparador)} ON {t} IS :c", c=f"{e['nombre']}|{e['definicion']}")
    al_borrar = f"{tabla}_al_borrar"
    _q(cx, f"""CREATE OR REPLACE FUNCTION {_id(al_borrar)}() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
        BEGIN
            -- Un UPDATE que cambia la fecha mueve la fila de partición (DELETE + INSERT): no es un borrado.
            IF EXISTS (SELECT 1 FROM {_id(tabla)} WHERE id = OLD.id) THEN
                RETURN NULL;
            END IF;
            {' '.join(acciones)}
            RETURN NULL;
        END;
        $$""")  # noqa: S608 - identificadores validados con `_id`
    _q(cx, f"DROP TRIGGER IF EXISTS {_id(tabla + '_referencias_al_borrar')} ON {_id(tabla)}")
    _q(cx, f"CREATE TRIGGER {_id(tabla + '_referencias_al_borrar')} AFTER DELETE ON {_id(tabla)} FOR EACH ROW "
           f"EXECUTE FUNCTION {_id(al_borrar)}()")


def _upgrade_tabla(cx, tabla: str, clave: str, hoy: date) -> None:
    from app.core.config import settings
    from app.db import particiones
    if not _existe(cx, tabla) or _particionada(cx, tabla):
        return
    t0 = time.monotonic()
    vieja = tabla + SUFIJO
    if _existe(cx, vieja):
        raise RuntimeError(f"386: ya existe {vieja} (de una subida anterior conservada); bórrala o renómbrala antes")
    _q(cx, f"LOCK TABLE {_id(tabla)} IN SHARE MODE")  # se lee; no se escribe hasta el final
    _sin_nulos(cx, tabla, clave)
    indices = _indices(cx, tabla)
    for i in indices:
        nombre = i["restriccion"] or i["nombre"]
        columnas = i["definicion"].split(" USING ", 1)[-1]
        if i["unico"] and not i["primario"] and nombre not in UNICO_SUSTITUIDO and clave not in columnas:
            raise RuntimeError(f"386: {tabla}: el índice único {nombre} no incluye {clave}; no se puede particionar")
    salientes = _claves_salientes(cx, tabla)
    entrantes = _claves_entrantes(cx, tabla)
    permisos = _permisos(cx, tabla)
    vistas = _vistas(cx, tabla)
    pk = next((i["restriccion"] for i in indices if i["primario"]), None) or f"{tabla}_pkey"
    antes = _huella(cx, tabla)

    # 2. Apartar: vistas y claves entrantes fuera; índices (y sus restricciones) y tabla con sufijo.
    _quitar_vistas(cx, vistas)
    for e in entrantes:
        _q(cx, f"ALTER TABLE {_id(e['tabla'])} DROP CONSTRAINT {_id(e['nombre'])}")
    for i in indices:
        _q(cx, f"ALTER INDEX {_id(i['nombre'])} RENAME TO {_id(_con_sufijo(i['nombre'], SUFIJO))}")
    _q(cx, f"ALTER TABLE {_id(tabla)} RENAME TO {_id(vieja)}")

    # 3. Madre y particiones.
    _q(cx, f"CREATE TABLE {_id(tabla)} (LIKE {_id(vieja)} INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING STORAGE "
           f"INCLUDING COMMENTS INCLUDING GENERATED INCLUDING IDENTITY INCLUDING STATISTICS) "
           f"PARTITION BY RANGE ({_id(clave)})")
    _q(cx, f"ALTER TABLE {_id(tabla)} ALTER COLUMN {_id(clave)} SET NOT NULL")
    _crear_particiones(cx, tabla, clave, vieja, hoy)

    # 4-5. Copia y comprobación.
    copiadas = _copiar(cx, tabla, clave, vieja)
    despues = _huella(cx, tabla)
    if despues != antes or copiadas != antes[0]:
        raise RuntimeError(f"386: {tabla}: la copia no casa (antes {antes}, después {despues}, copiadas {copiadas}); "
                           "se deshace la migración entera")

    # 6. Clave primaria, índices, claves ajenas, permisos y RLS.
    _q(cx, f"ALTER TABLE {_id(tabla)} ADD CONSTRAINT {_id(pk)} PRIMARY KEY (id, {_id(clave)})")
    for i in indices:
        if i["primario"]:
            continue
        nombre = i["restriccion"] or i["nombre"]
        if nombre in UNICO_SUSTITUIDO:
            if UNICO_SUSTITUIDO[nombre][1]:
                _q(cx, UNICO_SUSTITUIDO[nombre][1])
        else:
            _q(cx, i["definicion"])
    for nombre, definicion in salientes:
        _q(cx, f"ALTER TABLE {_id(tabla)} ADD CONSTRAINT {_id(nombre)} {definicion}")
    for rol, privilegios in permisos:
        _q(cx, f'GRANT {privilegios} ON {_id(tabla)} TO "{rol}"')
    particiones.copiar_rls(cx, vieja, tabla)
    for p in particiones.particiones(cx, tabla):
        particiones.copiar_rls(cx, tabla, p["nombre"])

    # 7. Lo que la particionada no admite, con disparadores.
    if tabla == "audit_logs":
        from app.db import auditoria_inmutable
        auditoria_inmutable.instalar(cx)          # solo añadir en la madre (+ particiones) y TRUNCATE en cada una
        auditoria_inmutable.instalar_cabezas(cx)  # sustituye a ux_audit_logs_cadena
        _instalar_purga(cx)                       # la purga del dueño también borra la cabeza
        rol = auditoria_inmutable._rol_de_aplicacion(cx)
        if rol:
            from app.db.rls import quitar_borrado_de_auditoria
            quitar_borrado_de_auditoria(cx, rol)
    elif tabla == "notifications":
        _q(cx, _DEDUP_SQL)
        _q(cx, "DROP TRIGGER IF EXISTS notifications_clave_unica ON notifications")
        _q(cx, _DEDUP_TRIGGER)
    _disparadores_de_referencias(cx, tabla, entrantes)

    # 8-9. Vistas, la vieja y estadísticas.
    _rehacer_vistas(cx, vistas)
    if getattr(settings, "PARTICIONES_CONSERVAR_TABLA_ANTERIOR", False):
        _log.warning("386: %s se conserva (PARTICIONES_CONSERVAR_TABLA_ANTERIOR); bórrala a mano tras comprobar", vieja)
    else:
        _q(cx, f"DROP TABLE {_id(vieja)}")
    _q(cx, f"ANALYZE {_id(tabla)}")
    _log.info("386: %s particionada: %d filas en %.1f s", tabla, copiadas, time.monotonic() - t0)


def upgrade() -> None:
    convertir(op.get_bind())


def convertir(cx) -> None:
    """Cuerpo de la subida con una conexión cualquiera: también lo usa `scripts/migrar.py` en una base nueva
    (esquema desde los modelos + `stamp head`). Idempotente: lo ya particionado se salta."""
    if cx.dialect.name != "postgresql":
        return
    hoy = datetime.now(timezone.utc).date()
    for tabla, clave, _ in TABLAS:
        _upgrade_tabla(cx, tabla, clave, hoy)


# ── Bajada ───────────────────────────────────────────────────────────────────

def _referencias_por_disparador(cx, tabla: str) -> list[tuple[str, str, str, str]]:
    """(tabla que referencia, disparador, nombre de la clave, definición) desde los comentarios de la subida."""
    salida = []
    for t, disparador, comentario in _q(cx, """
            SELECT tg.tgrelid::regclass::text, tg.tgname, obj_description(tg.oid, 'pg_trigger')
            FROM pg_trigger tg WHERE NOT tg.tgisinternal AND tg.tgname LIKE :p""", p=f"%_fk_{tabla}"):
        if comentario and "|" in comentario:
            nombre, definicion = comentario.split("|", 1)
            salida.append((t.strip('"'), disparador, nombre, definicion))
    return salida


def _downgrade_tabla(cx, tabla: str, clave: str, nulable: bool) -> None:
    from app.db import particiones
    if not _particionada(cx, tabla):
        return
    t0 = time.monotonic()
    part = tabla + SUFIJO_BAJADA
    _q(cx, f"LOCK TABLE {_id(tabla)} IN SHARE MODE")
    indices = _indices(cx, tabla)
    salientes = _claves_salientes(cx, tabla)
    permisos = _permisos(cx, tabla)
    vistas = _vistas(cx, tabla)
    referencias = _referencias_por_disparador(cx, tabla)
    pk = next((i["restriccion"] for i in indices if i["primario"]), None) or f"{tabla}_pkey"
    antes = _huella(cx, tabla)

    _quitar_vistas(cx, vistas)
    for t, disparador, _, _ in referencias:
        _q(cx, f"DROP TRIGGER IF EXISTS {_id(disparador)} ON {_id(t)}")
    if tabla == "audit_logs":
        from app.db import auditoria_inmutable
        auditoria_inmutable.quitar_cabezas(cx)
    for i in indices:
        _q(cx, f"ALTER INDEX {_id(i['nombre'])} RENAME TO {_id(_con_sufijo(i['nombre'], SUFIJO_BAJADA))}")
    _q(cx, f"ALTER TABLE {_id(tabla)} RENAME TO {_id(part)}")

    _q(cx, f"CREATE TABLE {_id(tabla)} (LIKE {_id(part)} INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING STORAGE "
           f"INCLUDING COMMENTS INCLUDING GENERATED INCLUDING IDENTITY INCLUDING STATISTICS)")
    columnas = _columnas(cx, part)
    total = 0
    for p in particiones.particiones(cx, part):
        n = _q(cx, f"INSERT INTO {_id(tabla)} ({columnas}) SELECT {columnas} FROM {_id(p['nombre'])}").rowcount  # noqa: S608
        total += n or 0
    despues = _huella(cx, tabla)
    if despues != antes:
        raise RuntimeError(f"386 (bajada): {tabla}: la copia no casa (antes {antes}, después {despues})")

    _q(cx, f"ALTER TABLE {_id(tabla)} ADD CONSTRAINT {_id(pk)} PRIMARY KEY (id)")
    for i in indices:
        if i["primario"] or i["nombre"] in SOLO_PARTICIONADA:
            continue
        _q(cx, i["definicion"].replace(" ON ONLY ", " ON ", 1))
    for de_la_tabla, _, rehacer in UNICO_SUSTITUIDO.values():
        if de_la_tabla == tabla:
            _q(cx, rehacer)
    for nombre, definicion in salientes:
        _q(cx, f"ALTER TABLE {_id(tabla)} ADD CONSTRAINT {_id(nombre)} {definicion}")
    for rol, privilegios in permisos:
        _q(cx, f'GRANT {privilegios} ON {_id(tabla)} TO "{rol}"')
    particiones.copiar_rls(cx, part, tabla)
    if nulable:
        _q(cx, f"ALTER TABLE {_id(tabla)} ALTER COLUMN {_id(clave)} DROP NOT NULL")

    _q(cx, f"DROP TABLE {_id(part)}")  # con sus particiones y sus disparadores
    if tabla == "audit_logs":
        from app.db import auditoria_inmutable
        auditoria_inmutable.instalar(cx)
        _instalar_purga(cx)  # con la guarda `to_regclass` vale también sin la tabla de cabezas
        rol = auditoria_inmutable._rol_de_aplicacion(cx)
        if rol:  # la tabla nueva recibe los privilegios por defecto (con DELETE): se le vuelven a quitar
            from app.db.rls import quitar_borrado_de_auditoria
            quitar_borrado_de_auditoria(cx, rol)
    elif tabla == "notifications":
        _q(cx, "DROP FUNCTION IF EXISTS notifications_clave_unica()")
    for t, _, nombre, definicion in referencias:
        _q(cx, f"ALTER TABLE {_id(t)} ADD CONSTRAINT {_id(nombre)} {definicion}")
    if referencias:
        _q(cx, f"DROP FUNCTION IF EXISTS {_id(tabla + '_referencia_existe')}()")
        _q(cx, f"DROP FUNCTION IF EXISTS {_id(tabla + '_al_borrar')}()")
    _rehacer_vistas(cx, vistas)
    _q(cx, f"ANALYZE {_id(tabla)}")
    _log.info("386 (bajada): %s normal otra vez: %d filas en %.1f s", tabla, total, time.monotonic() - t0)


def downgrade() -> None:
    cx = op.get_bind()
    if cx.dialect.name != "postgresql":
        return
    for tabla, clave, nulable in reversed(TABLAS):
        _downgrade_tabla(cx, tabla, clave, nulable)
