"""Registro de auditoría inmutable en la base (migración 199, 23-11-2026).

Hallazgo B.1 del informe 05 de la auditoría del 22-11-2026: la cadena HMAC +
Ed25519 (`cadena_auditoria.py`) DETECTA una fila cambiada o borrada, pero nada lo
IMPEDÍA: cualquiera con la cadena de conexión podía hacer UPDATE o DELETE sobre
`audit_logs`. Estos triggers lo niegan en Postgres (`plpgsql`) y en SQLite
(`RAISE(ABORT)`), con tres excepciones medidas:

1. `user_id` puede pasar a NULL: la clave ajena es `ON DELETE SET NULL` (borrar
   un usuario no puede fallar por su rastro) y `user_id` no entra en la huella.
2. Las filas sin `seq` se pueden encadenar (`encadenar_existentes`, migración
   137): solo una vez, porque una fila con `seq` ya no se toca.
3. La purga de una empresa tras su cuarentena (`baja_de_empresa_service.purgar`)
   borra su registro con un permiso de `audit_log_purge_permits` abierto en la
   misma transacción. PENDIENTE 107 (22-12-2026, migración 383): en PostgreSQL
   lo abre y lo cierra la función del dueño `purgar_auditoria_de_empresa`
   (`SECURITY DEFINER`, solo con la baja vencida y sin bloqueo legal), y el rol
   de la aplicación ya no puede escribir permisos ni borrar `audit_logs`.

Los triggers se instalan con la migración (`instalar(conexion)`), no con
`create_all`: la suite de pruebas vacía las tablas entre pruebas y la prueba de
la inmutabilidad los instala en su propia base.
"""
from __future__ import annotations
import logging

from sqlalchemy import text
import re

#: Columnas que no pueden cambiar en una fila ya encadenada (todas menos `user_id`).
COLUMNAS_PROTEGIDAS = (
    "id", "organization_id", "user_name", "ip_address", "user_agent", "action", "resource",
    "resource_id", "resource_name", "old_values", "new_values", "metadata", "created_at",
    "seq", "prev_hash", "entry_hash", "chain_key_id",
)

_ERROR = "audit_logs es de solo anadir: UPDATE y DELETE no estan permitidos (docs/seguridad/politicas_de_cuenta.md)"


def _sqlite(conexion) -> list[str]:
    cambia = " OR ".join(f'NEW."{c}" IS NOT OLD."{c}"' for c in COLUMNAS_PROTEGIDAS)
    return [
        "DROP TRIGGER IF EXISTS audit_logs_no_update",
        "DROP TRIGGER IF EXISTS audit_logs_no_delete",
        f"""CREATE TRIGGER audit_logs_no_update BEFORE UPDATE ON audit_logs
            FOR EACH ROW WHEN OLD.seq IS NOT NULL AND ({cambia})
            BEGIN SELECT RAISE(ABORT, '{_ERROR}'); END""",
        f"""CREATE TRIGGER audit_logs_no_delete BEFORE DELETE ON audit_logs
            FOR EACH ROW WHEN NOT EXISTS (
                SELECT 1 FROM audit_log_purge_permits p
                WHERE p.active = 1 AND p.organization_id = COALESCE(OLD.organization_id, ''))
            BEGIN SELECT RAISE(ABORT, '{_ERROR}'); END""",
    ]


def _postgres(conexion) -> list[str]:
    cambia = " OR ".join(f'NEW."{c}" IS DISTINCT FROM OLD."{c}"' for c in COLUMNAS_PROTEGIDAS)
    return [
        f"""CREATE OR REPLACE FUNCTION audit_logs_inmutable() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'TRUNCATE' THEN
                RAISE EXCEPTION '{_ERROR}' USING ERRCODE = 'insufficient_privilege';
            END IF;
            IF TG_OP = 'DELETE' THEN
                IF EXISTS (SELECT 1 FROM audit_log_purge_permits p
                           WHERE p.active AND p.organization_id = COALESCE(OLD.organization_id, '')) THEN
                    RETURN OLD;
                END IF;
                RAISE EXCEPTION '{_ERROR}' USING ERRCODE = 'insufficient_privilege';
            END IF;
            IF OLD.seq IS NOT NULL AND ({cambia}) THEN
                RAISE EXCEPTION '{_ERROR}' USING ERRCODE = 'insufficient_privilege';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql""",
        "DROP TRIGGER IF EXISTS audit_logs_no_update ON audit_logs",
        "DROP TRIGGER IF EXISTS audit_logs_no_delete ON audit_logs",
        "CREATE TRIGGER audit_logs_no_update BEFORE UPDATE ON audit_logs FOR EACH ROW EXECUTE FUNCTION audit_logs_inmutable()",
        "CREATE TRIGGER audit_logs_no_delete BEFORE DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION audit_logs_inmutable()",
        # TRUNCATE no dispara triggers de fila: se niega con uno de sentencia.
        "DROP TRIGGER IF EXISTS audit_logs_no_truncate ON audit_logs",
        "CREATE TRIGGER audit_logs_no_truncate BEFORE TRUNCATE ON audit_logs FOR EACH STATEMENT EXECUTE FUNCTION audit_logs_inmutable()",
    ]


def instalar(conexion) -> None:
    """Instala (o reinstala) los triggers en la base de `conexion`.

    PENDIENTE 148 (migración 386): si `audit_logs` está particionada, también el de `TRUNCATE` en cada partición; y
    si existe `audit_log_chain_heads`, su disparador y la tabla rehecha desde las filas (`instalar_cabezas`)."""
    sentencias = _postgres(conexion) if conexion.dialect.name == "postgresql" else _sqlite(conexion)
    for sql in sentencias:
        conexion.execute(text(sql))
    if conexion.dialect.name == "postgresql":
        for particion in _particiones_de_auditoria(conexion):
            proteger_particion(conexion, particion)
        if conexion.execute(text(f"SELECT to_regclass('{TABLA_DE_CABEZAS}')")).scalar():
            instalar_cabezas(conexion)


def desinstalar(conexion) -> None:
    if conexion.dialect.name == "postgresql":
        for particion in _particiones_de_auditoria(conexion):
            conexion.execute(text(f'DROP TRIGGER IF EXISTS audit_logs_no_truncate ON "{particion}"'))
        for sql in ("DROP TRIGGER IF EXISTS audit_logs_no_truncate ON audit_logs",
                    "DROP TRIGGER IF EXISTS audit_logs_no_update ON audit_logs",
                    "DROP TRIGGER IF EXISTS audit_logs_no_delete ON audit_logs",
                    *_SIN_CABEZAS,
                    "DROP FUNCTION IF EXISTS audit_logs_inmutable()"):
            conexion.execute(text(sql))
    else:
        conexion.execute(text("DROP TRIGGER IF EXISTS audit_logs_no_update"))
        conexion.execute(text("DROP TRIGGER IF EXISTS audit_logs_no_delete"))


def instalados(conexion) -> bool:
    """¿Están los triggers? (para el informe de cumplimiento)."""
    try:
        if conexion.dialect.name == "postgresql":
            # Solo los de la madre: en una tabla particionada (PENDIENTE 148) cada partición tiene sus copias.
            n = conexion.execute(text(
                "SELECT count(*) FROM pg_trigger WHERE tgname IN ('audit_logs_no_update','audit_logs_no_delete') "
                "AND tgrelid = to_regclass('audit_logs') AND NOT tgisinternal")).scalar()
        else:
            n = conexion.execute(text(
                "SELECT count(*) FROM sqlite_master WHERE type = 'trigger' "
                "AND name IN ('audit_logs_no_update','audit_logs_no_delete')")).scalar()
        return int(n or 0) == 2
    except Exception:
        logging.getLogger(__name__).warning("instalados: excepcion ignorada", exc_info=True)
        return False


# ── Purga legítima sin privilegios de borrado para la aplicación (PENDIENTE 107, migración 383) ─────────────────
#
# Medido leyendo el código el 22-12-2026: `rls.crear_rol` daba al rol de la aplicación `INSERT, UPDATE, DELETE` sobre
# TODAS las tablas, también `audit_log_purge_permits` y `audit_logs`. El disparador solo mira si hay un permiso
# activo de la empresa de la fila, así que cualquier código (o una inyección) con la conexión de la aplicación podía
# `INSERT INTO audit_log_purge_permits` y después `DELETE FROM audit_logs` de esa empresa, sin baja ni cuarentena.
#
# Ahora el rol de la aplicación NO puede escribir los permisos ni borrar (ni vaciar) `audit_logs` (`rls.crear_rol`
# lo revoca), y la purga legítima pasa por esta función del dueño del esquema (`SECURITY DEFINER`), que solo borra
# el registro de una empresa con la cuarentena vencida (`deletion_purge_after`, el criterio de
# `purgar_caducadas`) y sin bloqueo legal activo. El permiso que
# abre vive y muere dentro de la propia función: nunca se confirma ni lo ve otra transacción.

#: La función de la purga (PostgreSQL). La instala la migración 383; el rol de la aplicación solo puede ejecutarla.
FUNCION_DE_PURGA = "purgar_auditoria_de_empresa"

_PURGA_DENEGADA = "purga de audit_logs denegada: la empresa no tiene la baja vencida o tiene un bloqueo legal activo"


def _funcion_de_purga_pg() -> str:
    return f"""CREATE OR REPLACE FUNCTION {FUNCION_DE_PURGA}(p_org text) RETURNS bigint
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
        DECLARE n bigint;
        BEGIN
            IF p_org IS NULL OR p_org = '' OR NOT EXISTS (
                    SELECT 1 FROM organizations o
                    WHERE o.id = p_org
                      AND o.deletion_purge_after IS NOT NULL AND o.deletion_purge_after <= now())
               OR EXISTS (SELECT 1 FROM legal_holds h WHERE h.organization_id = p_org AND h.is_active) THEN
                RAISE EXCEPTION '{_PURGA_DENEGADA}' USING ERRCODE = 'insufficient_privilege';
            END IF;
            DELETE FROM audit_log_purge_permits WHERE organization_id = p_org;
            INSERT INTO audit_log_purge_permits (organization_id, reason, created_at, uses, active)
                VALUES (p_org, 'tenant_purge', now(), 0, true);
            DELETE FROM audit_logs WHERE organization_id = p_org;
            GET DIAGNOSTICS n = ROW_COUNT;
            DELETE FROM audit_log_purge_permits WHERE organization_id = p_org;
            -- PENDIENTE 148: sin filas no hay cabeza (si no, la cadena de la empresa seguiría tras la purgada).
            IF to_regclass('{TABLA_DE_CABEZAS}') IS NOT NULL THEN
                EXECUTE 'DELETE FROM {TABLA_DE_CABEZAS} WHERE org_key = $1' USING p_org;
            END IF;
            RETURN n;
        END;
        $$"""


def instalar_purga(conexion) -> None:
    """Crea (o rehace) la función de la purga y deja que solo la ejecute quien la reciba (`rls.crear_rol`)."""
    if conexion.dialect.name != "postgresql":
        return
    conexion.execute(text(_funcion_de_purga_pg()))
    conexion.execute(text(f"REVOKE ALL ON FUNCTION {FUNCION_DE_PURGA}(text) FROM PUBLIC"))


def purgar_registro_de_empresa(db, org_id: str) -> int:
    """Borra el registro de auditoría de `org_id` dentro de la purga de su baja (`baja_de_empresa_service.purgar`).

    En PostgreSQL, por la función del dueño (la aplicación no tiene DELETE sobre `audit_logs`). En SQLite (pruebas y
    desarrollo, sin roles) con el permiso de la misma transacción, como antes. Devuelve cuántas filas borró."""
    if db.get_bind().dialect.name == "postgresql":
        return int(db.execute(text(f"SELECT {FUNCION_DE_PURGA}(:o)"), {"o": org_id}).scalar() or 0)
    abrir_permiso_de_purga(db, org_id)
    n = db.execute(text("DELETE FROM audit_logs WHERE organization_id = :o"), {"o": org_id}).rowcount
    cerrar_permiso_de_purga(db, org_id)
    return int(n or 0)


def abrir_permiso_de_purga(db, org_id: str, motivo: str = "tenant_purge") -> None:
    """Permite borrar el registro de `org_id` en ESTA transacción (purga de empresa).

    PENDIENTE 107: solo en SQLite (`purgar_registro_de_empresa`); en PostgreSQL el rol de la aplicación ya no puede
    escribir en `audit_log_purge_permits` y la purga va por `FUNCION_DE_PURGA`."""
    db.execute(text("DELETE FROM audit_log_purge_permits WHERE organization_id = :o"), {"o": org_id})
    db.execute(text("INSERT INTO audit_log_purge_permits (organization_id, reason, created_at, uses, active) "
                    "VALUES (:o, :r, CURRENT_TIMESTAMP, 0, :a)"), {"o": org_id, "r": motivo[:200], "a": True})


def cerrar_permiso_de_purga(db, org_id: str) -> None:
    db.execute(text("DELETE FROM audit_log_purge_permits WHERE organization_id = :o"), {"o": org_id})


# ── Particiones y cabezas de la cadena (PENDIENTE 148, migración 386) ─────────────────────────────────────────────
#
# Con `audit_logs` particionada por `created_at`:
#
# - Los disparadores de fila de la madre se copian solos a cada partición, pero el de sentencia que niega `TRUNCATE`
#   no: se pone en cada una (`proteger_particion`, también desde `app/db/particiones.py` al crear las futuras). Y al
#   rol de la aplicación se le quita DELETE y TRUNCATE en cada partición (los privilegios por defecto se los darían
#   y podría borrar una partición directamente; el disparador lo pararía igual, esto es la segunda capa).
# - PostgreSQL no admite el índice único `ux_audit_logs_cadena` (`COALESCE(organization_id, ''), seq`) en una tabla
#   particionada (no lleva la fecha). Lo sustituye `audit_log_chain_heads`: una fila por cadena con su cabeza
#   (`seq`, `entry_hash`), que mantiene un disparador `BEFORE` en la misma transacción y con el mismo candado por
#   empresa que la aplicación (`cadena_auditoria._cabeza`); el disparador NIEGA un `seq` que no sea mayor que la
#   cabeza (un `seq` repetido es imposible, igual que con el índice único). Además la aplicación lee la cabeza de ahí
#   (una fila por clave primaria) en vez de recorrer el índice `(organization_id, seq)` de cada partición: lo que en
#   la medida del 14-12-2026 subía la planificación de cada escritura de 0,05-0,10 ms a 1,2-1,5 ms con 23 particiones.
#   La tabla no tiene datos personales (empresa, número y huella) y el rol de la aplicación solo puede leerla.

TABLA_DE_CABEZAS = "audit_log_chain_heads"

_CABEZA_REPETIDA = "audit_logs: el seq no es mayor que la cabeza de su cadena (seq repetido o fuera de orden)"

_SIN_CABEZAS = (
    "DROP TRIGGER IF EXISTS audit_logs_cabeza_al_insertar ON audit_logs",
    "DROP TRIGGER IF EXISTS audit_logs_cabeza_al_encadenar ON audit_logs",
    "DROP FUNCTION IF EXISTS audit_logs_cabeza()",
)


def _particiones_de_auditoria(conexion) -> list[str]:
    """Las particiones de `audit_logs` (ninguna si no está particionada o no es PostgreSQL)."""
    if conexion.dialect.name != "postgresql":
        return []
    return [n for (n,) in conexion.execute(text(
        "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
        "WHERE i.inhparent = to_regclass('audit_logs') ORDER BY 1"))]


def _rol_de_aplicacion(conexion):
    from app.core.config import settings
    nombre = (getattr(settings, "APP_DB_USER", "") or "").strip()
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", nombre):
        return None
    existe = conexion.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": nombre}).first()
    return nombre if existe else None


def proteger_particion(conexion, particion: str, rol=None) -> None:
    """`TRUNCATE` negado en la partición y, al rol de la aplicación, sin DELETE ni TRUNCATE sobre ella. Idempotente."""
    if conexion.dialect.name != "postgresql":
        return
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", particion or ""):
        raise ValueError(f"partición no válida: {particion!r}")
    conexion.execute(text(f'DROP TRIGGER IF EXISTS audit_logs_no_truncate ON "{particion}"'))
    conexion.execute(text(f'CREATE TRIGGER audit_logs_no_truncate BEFORE TRUNCATE ON "{particion}" '
                          "FOR EACH STATEMENT EXECUTE FUNCTION audit_logs_inmutable()"))
    rol = rol or _rol_de_aplicacion(conexion)
    if rol:
        conexion.execute(text(f'REVOKE DELETE, TRUNCATE ON "{particion}" FROM {rol}'))


def _funcion_de_cabezas_pg() -> str:
    return f"""CREATE OR REPLACE FUNCTION audit_logs_cabeza() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
        DECLARE k text := COALESCE(NEW.organization_id, ''); actual bigint;
        BEGIN
            -- El mismo candado que `cadena_auditoria._cabeza` (dura hasta el final de la transacción).
            PERFORM pg_advisory_xact_lock(hashtext('audit:' || k));
            SELECT seq INTO actual FROM {TABLA_DE_CABEZAS} WHERE org_key = k FOR UPDATE;
            IF actual IS NOT NULL AND NEW.seq <= actual THEN
                RAISE EXCEPTION '{_CABEZA_REPETIDA}' USING ERRCODE = 'unique_violation';
            END IF;
            INSERT INTO {TABLA_DE_CABEZAS} (org_key, seq, entry_hash, updated_at)
                VALUES (k, NEW.seq, NEW.entry_hash, now())
                ON CONFLICT (org_key) DO UPDATE
                SET seq = EXCLUDED.seq, entry_hash = EXCLUDED.entry_hash, updated_at = EXCLUDED.updated_at;
            RETURN NEW;
        END;
        $$"""


def instalar_cabezas(conexion) -> None:
    """Crea `audit_log_chain_heads` si falta, (re)instala su disparador y la rehace desde las filas. Idempotente.

    Se rehace con la tabla bloqueada (`EXCLUSIVE`: nadie escribe una cabeza mientras): tras un vaciado de
    `audit_logs` (solo `scripts/reset_to_admin_only.py`, fuera de producción) las cabezas viejas no valen."""
    if conexion.dialect.name != "postgresql":
        return
    conexion.execute(text(
        f"CREATE TABLE IF NOT EXISTS {TABLA_DE_CABEZAS} (org_key varchar(36) PRIMARY KEY, seq bigint NOT NULL, "
        "entry_hash varchar(64), updated_at timestamptz NOT NULL DEFAULT now())"))
    conexion.execute(text(f"COMMENT ON TABLE {TABLA_DE_CABEZAS} IS 'Cabeza de cada cadena de audit_logs "
                          "(PENDIENTE 148): la mantiene el disparador audit_logs_cabeza; no editar a mano'"))
    conexion.execute(text(_funcion_de_cabezas_pg()))
    conexion.execute(text("REVOKE ALL ON FUNCTION audit_logs_cabeza() FROM PUBLIC"))
    for sql in _SIN_CABEZAS[:2]:
        conexion.execute(text(sql))
    conexion.execute(text("CREATE TRIGGER audit_logs_cabeza_al_insertar BEFORE INSERT ON audit_logs FOR EACH ROW "
                          "WHEN (NEW.seq IS NOT NULL) EXECUTE FUNCTION audit_logs_cabeza()"))
    conexion.execute(text("CREATE TRIGGER audit_logs_cabeza_al_encadenar BEFORE UPDATE OF seq ON audit_logs "
                          "FOR EACH ROW WHEN (OLD.seq IS NULL AND NEW.seq IS NOT NULL) "
                          "EXECUTE FUNCTION audit_logs_cabeza()"))
    conexion.execute(text(f"LOCK TABLE {TABLA_DE_CABEZAS} IN EXCLUSIVE MODE"))
    conexion.execute(text(f"DELETE FROM {TABLA_DE_CABEZAS}"))
    conexion.execute(text(
        f"INSERT INTO {TABLA_DE_CABEZAS} (org_key, seq, entry_hash) "
        "SELECT DISTINCT ON (COALESCE(organization_id, '')) COALESCE(organization_id, ''), seq, entry_hash "
        "FROM audit_logs WHERE seq IS NOT NULL ORDER BY COALESCE(organization_id, ''), seq DESC"))
    rol = _rol_de_aplicacion(conexion)
    if rol:
        conexion.execute(text(f"REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON {TABLA_DE_CABEZAS} FROM {rol}"))
        conexion.execute(text(f"GRANT SELECT ON {TABLA_DE_CABEZAS} TO {rol}"))


def quitar_cabezas(conexion) -> None:
    """Lo contrario de `instalar_cabezas` (vuelta atrás de la migración 386)."""
    if conexion.dialect.name != "postgresql":
        return
    for sql in _SIN_CABEZAS:
        conexion.execute(text(sql))
    conexion.execute(text(f"DROP TABLE IF EXISTS {TABLA_DE_CABEZAS}"))
