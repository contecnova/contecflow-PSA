"""Credenciales de prueba de las UAT cifradas en la base (PENDIENTE 17, 06-12-2026).

`uat_sessions.test_credentials` (usuario y contraseña del entorno de pruebas que el equipo da al cliente) se guardaba
en claro en un `VARCHAR(255)`. Ahora la columna es `TEXT` (el texto cifrado ocupa más) y el modelo la cifra con
`app.core.encryption` (`app.db.texto_cifrado.TextoCifrado`). Aquí se cifran las que había en claro.

Idempotente: lo ya cifrado (`v2:` / `kmsv1:`) no se toca. Downgrade: descifra y vuelve a `VARCHAR(255)`.

Revision ID: 266_credenciales_de_uat_cifradas
Revises: 265_pg_stat_statements
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "266_credenciales_de_uat_cifradas"
down_revision = "265_pg_stat_statements"
branch_labels = None
depends_on = None

_PREFIJOS = ("v2:", "kmsv1:")


def _hay_tabla(con) -> bool:
    return "uat_sessions" in sa.inspect(con).get_table_names()


def upgrade() -> None:
    con = op.get_bind()
    if not _hay_tabla(con):
        return
    with op.batch_alter_table("uat_sessions") as t:
        t.alter_column("test_credentials", type_=sa.Text(), existing_type=sa.String(255), existing_nullable=True)
    from app.core.encryption import encrypt_value
    filas = con.execute(sa.text("SELECT id, test_credentials FROM uat_sessions "
                                "WHERE test_credentials IS NOT NULL AND test_credentials <> ''")).fetchall()
    for fila in filas:
        if fila.test_credentials.startswith(_PREFIJOS):
            continue
        con.execute(sa.text("UPDATE uat_sessions SET test_credentials = :c WHERE id = :id"),
                    {"c": encrypt_value(fila.test_credentials), "id": fila.id})


def downgrade() -> None:
    con = op.get_bind()
    if not _hay_tabla(con):
        return
    from app.core.encryption import decrypt_value
    filas = con.execute(sa.text("SELECT id, test_credentials FROM uat_sessions "
                                "WHERE test_credentials IS NOT NULL AND test_credentials <> ''")).fetchall()
    for fila in filas:
        if fila.test_credentials.startswith(_PREFIJOS):
            con.execute(sa.text("UPDATE uat_sessions SET test_credentials = :c WHERE id = :id"),
                        {"c": (decrypt_value(fila.test_credentials) or "")[:255], "id": fila.id})
    with op.batch_alter_table("uat_sessions") as t:
        t.alter_column("test_credentials", type_=sa.String(255), existing_type=sa.Text(), existing_nullable=True)
