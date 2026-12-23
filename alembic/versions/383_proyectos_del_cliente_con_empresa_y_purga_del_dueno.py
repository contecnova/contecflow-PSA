"""Proyectos del usuario del portal con empresa y RLS; purga del registro de auditoría por el dueño (PENDIENTE 107-108).

PENDIENTE 108. `client_user_projects` (a qué proyectos entra cada usuario del portal) era una de las 3 tablas de
datos sin `organization_id` ni política RLS: su aislamiento dependía de que cada consulta pasara por `client_users` o
`projects`. Ahora:

- `organization_id` (la del usuario del portal), rellenada desde `client_users`;
- las filas que enlazaban a un usuario del portal con un proyecto de OTRA empresa se borran (un acceso entre
  empresas que nunca debió existir; el número sale en el log de la migración);
- NOT NULL, clave ajena a `organizations` (en cascada, como el resto) e índice (en PostgreSQL, `CONCURRENTLY`);
- la política `aislamiento_por_empresa` (la misma que genera `app/db/rls.py`, que además la rehace en cada upgrade).

PENDIENTE 107. El rol de la aplicación podía escribir en `audit_log_purge_permits` y borrar `audit_logs`: abrir un
permiso y borrar el registro de cualquier empresa. Se instala `purgar_auditoria_de_empresa(text)` (`SECURITY DEFINER`,
del dueño del esquema: solo con la baja pedida, la cuarentena vencida y sin bloqueo legal) y, si el rol de la
aplicación (`APP_DB_USER`) existe, se le revoca DELETE/TRUNCATE sobre `audit_logs` y la escritura de los permisos, y se
le deja ejecutar la función. `python -m app.db.rls` (`crear_rol`) hace lo mismo en cada despliegue.

SQLite y PostgreSQL; autónoma (no importa la aplicación); idempotente; con vuelta atrás (las filas borradas por ser
entre empresas no vuelven: eran un acceso indebido).

Revision ID: 383_proyectos_del_cliente_con_empresa_y_purga_del_dueno
Revises: 381_indices_creado_por_del_portal
"""
from __future__ import annotations

import logging
import os
import re

import sqlalchemy as sa
from alembic import op

revision = "383_proyectos_del_cliente_con_empresa_y_purga_del_dueno"
down_revision = "381_indices_creado_por_del_portal"
branch_labels = None
depends_on = None

_log = logging.getLogger("alembic.runtime.migration")

TABLA = "client_user_projects"
INDICE = "ix_client_user_projects_organization_id"
CLAVE = "fk_client_user_projects_organization_id"
POLITICA = "aislamiento_por_empresa"
_TENANT = "NULLIF(current_setting('app.tenant', true), '')"

FUNCION = "purgar_auditoria_de_empresa"
_DENEGADA = "purga de audit_logs denegada: la empresa no tiene la baja vencida o tiene un bloqueo legal activo"
#: Copia congelada de `app/db/auditoria_inmutable._funcion_de_purga_pg` (la migración no importa la aplicación).
_FUNCION_SQL = f"""CREATE OR REPLACE FUNCTION {FUNCION}(p_org text) RETURNS bigint
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE n bigint;
    BEGIN
        IF p_org IS NULL OR p_org = '' OR NOT EXISTS (
                SELECT 1 FROM organizations o
                WHERE o.id = p_org
                  AND o.deletion_purge_after IS NOT NULL AND o.deletion_purge_after <= now())
           OR EXISTS (SELECT 1 FROM legal_holds h WHERE h.organization_id = p_org AND h.is_active) THEN
            RAISE EXCEPTION '{_DENEGADA}' USING ERRCODE = 'insufficient_privilege';
        END IF;
        DELETE FROM audit_log_purge_permits WHERE organization_id = p_org;
        INSERT INTO audit_log_purge_permits (organization_id, reason, created_at, uses, active)
            VALUES (p_org, 'tenant_purge', now(), 0, true);
        DELETE FROM audit_logs WHERE organization_id = p_org;
        GET DIAGNOSTICS n = ROW_COUNT;
        DELETE FROM audit_log_purge_permits WHERE organization_id = p_org;
        RETURN n;
    END;
    $$"""  # noqa: S608 - DDL con constantes del módulo, sin datos de fuera
#: Copia congelada de `app/db/rls.REVOCADO_AL_ROL_DE_APLICACION`.
_REVOCADO = {"audit_logs": "DELETE, TRUNCATE", "audit_log_purge_permits": "INSERT, UPDATE, DELETE, TRUNCATE"}


def _columnas(bind) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(TABLA)}


def _indices(bind) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(TABLA)}


def _rellenar(bind) -> None:
    """La empresa del usuario del portal; fuera los enlaces con un proyecto de otra empresa."""
    op.execute("UPDATE client_user_projects SET organization_id = (SELECT cu.organization_id FROM client_users cu "
               "WHERE cu.id = client_user_projects.client_user_id) WHERE organization_id IS NULL")
    ajenas = bind.execute(sa.text(
        "SELECT count(*) FROM client_user_projects WHERE organization_id IS NULL OR organization_id <> "
        "(SELECT p.organization_id FROM projects p WHERE p.id = client_user_projects.project_id)")).scalar() or 0
    if ajenas:
        _log.warning("383: %d accesos del portal a proyectos de otra empresa (o sin empresa) se borran", ajenas)
        op.execute("DELETE FROM client_user_projects WHERE organization_id IS NULL OR organization_id <> "
                   "(SELECT p.organization_id FROM projects p WHERE p.id = client_user_projects.project_id)")


def _proyectos_con_empresa(bind) -> None:
    if not sa.inspect(bind).has_table(TABLA):
        return
    if "organization_id" not in _columnas(bind):
        op.add_column(TABLA, sa.Column("organization_id", sa.String(36), nullable=True))
    _rellenar(bind)
    if bind.dialect.name == "postgresql":
        op.alter_column(TABLA, "organization_id", existing_type=sa.String(36), nullable=False)
        claves = {f["name"]: f for f in sa.inspect(bind).get_foreign_keys(TABLA)}
        # En una base nueva, las 080/082 (que recorren los modelos ACTUALES) ya crearon la columna y esta clave, pero
        # sin ON DELETE CASCADE: se rehace (22-12-2026, la paridad desde cero lo detectó).
        if CLAVE in claves and (claves[CLAVE].get("options") or {}).get("ondelete", "").upper() != "CASCADE":
            op.drop_constraint(CLAVE, TABLA, type_="foreignkey")
            del claves[CLAVE]
        if CLAVE not in claves:
            op.create_foreign_key(CLAVE, TABLA, "organizations", ["organization_id"], ["id"], ondelete="CASCADE")
        op.execute(f'ALTER TABLE "{TABLA}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'DROP POLICY IF EXISTS {POLITICA} ON "{TABLA}"')
        op.execute(f'CREATE POLICY {POLITICA} ON "{TABLA}" '
                   f"USING ({_TENANT} IS NULL OR organization_id::text = {_TENANT}) "
                   f"WITH CHECK ({_TENANT} IS NULL OR organization_id IS NULL OR organization_id::text = {_TENANT})")
    elif CLAVE not in {f["name"] for f in sa.inspect(bind).get_foreign_keys(TABLA)}:  # idempotente
        with op.batch_alter_table(TABLA) as lote:
            lote.alter_column("organization_id", existing_type=sa.String(36), nullable=False)
            lote.create_foreign_key(CLAVE, "organizations", ["organization_id"], ["id"], ondelete="CASCADE")


def _indice(bind) -> None:
    if not sa.inspect(bind).has_table(TABLA) or INDICE in _indices(bind):
        return
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():  # CONCURRENTLY: sin bloquear las escrituras mientras se crea
            op.create_index(INDICE, TABLA, ["organization_id"], postgresql_concurrently=True)
    else:
        op.create_index(INDICE, TABLA, ["organization_id"])


def _rol_de_aplicacion(bind):
    """El rol de `APP_DB_USER` si está definido, tiene un nombre válido y existe; si no, None."""
    nombre = (os.getenv("APP_DB_USER") or "").strip()
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", nombre):
        return None
    existe = bind.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": nombre}).first()
    return nombre if existe else None


def _purga_del_dueno(bind) -> None:
    if bind.dialect.name != "postgresql":
        return
    op.execute(sa.text(_FUNCION_SQL))
    op.execute(f"REVOKE ALL ON FUNCTION {FUNCION}(text) FROM PUBLIC")
    rol = _rol_de_aplicacion(bind)
    if rol is None:
        return
    for tabla, privilegios in _REVOCADO.items():
        if bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabla}).scalar():
            op.execute(f'REVOKE {privilegios} ON "{tabla}" FROM {rol}')
    op.execute(f"GRANT EXECUTE ON FUNCTION {FUNCION}(text) TO {rol}")


def upgrade() -> None:
    bind = op.get_bind()
    _proyectos_con_empresa(bind)
    _purga_del_dueno(bind)
    _indice(bind)


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        rol = _rol_de_aplicacion(bind)
        if rol is not None:
            for tabla, privilegios in _REVOCADO.items():
                if bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabla}).scalar():
                    op.execute(f'GRANT {privilegios.replace(", TRUNCATE", "")} ON "{tabla}" TO {rol}')
        op.execute(f"DROP FUNCTION IF EXISTS {FUNCION}(text)")
    if not sa.inspect(bind).has_table(TABLA) or "organization_id" not in _columnas(bind):
        return
    if INDICE in _indices(bind):
        op.drop_index(INDICE, table_name=TABLA)
    claves = {f["name"] for f in sa.inspect(bind).get_foreign_keys(TABLA)}
    if bind.dialect.name == "postgresql":
        op.execute(f'DROP POLICY IF EXISTS {POLITICA} ON "{TABLA}"')
        op.execute(f'ALTER TABLE "{TABLA}" DISABLE ROW LEVEL SECURITY')
        if CLAVE in claves:
            op.drop_constraint(CLAVE, TABLA, type_="foreignkey")
        op.drop_column(TABLA, "organization_id")
    else:
        with op.batch_alter_table(TABLA) as lote:
            if CLAVE in claves:
                lote.drop_constraint(CLAVE, type_="foreignkey")
            lote.drop_column("organization_id")
