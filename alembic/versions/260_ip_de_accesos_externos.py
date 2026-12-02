"""IP de las consultas de los externos por enlace, fuera de la cadena de auditoría (01-12-2026, cierre).

Desde la 243 (D-15) cada consulta de un auditor externo por enlace es una entrada de `audit_logs`, y la IP
iba en esa entrada. La IP entra en la huella encadenada y `audit_logs` es de solo añadir: ni la supresión
RGPD del auditor ni una retención podían quitarla (antes de la 243 sí: `aud_accesos_registro` y
`cert_accesos_registro` tenían su retención y la supresión vaciaba la IP).

Esta revisión crea `ip_de_accesos_externos` (empresa, origen, acceso, clave del externo, IP, fecha). Desde
ahora la IP en claro vive ahí y la entrada de la cadena guarda solo su referencia (`ip_ref`) y una huella
con clave (`ip_huella`): la cadena se verifica igual y la IP se puede borrar al vencer su plazo
(`EXTERNAL_ACCESS_IP_RETENTION_DAYS`, 365 por defecto), al suprimir al auditor y en la baja de la empresa,
siempre salvo bloqueo legal (tipo `ip_de_accesos_externos`). Las entradas anteriores no se tocan (reescribir
la cadena rompería la evidencia): conservan su IP con la base legal de la auditoría (art. 6.1.c/f y 17.3.b/e;
docs/seguridad/ip_de_accesos_externos.md).

`organization_id` NOT NULL con clave ajena en cascada (la RLS la aplica `env.py` tras el `upgrade`).

No destructiva: solo crea una tabla. Deshacer real: borra la tabla (y con ella las IP guardadas desde la
260; las entradas de la cadena conservan su referencia y su huella, sin la IP). Compatible con SQLite y
PostgreSQL; autónoma (no importa los servicios ni los modelos de la aplicación). Idempotente.

Revision ID: 260_ip_de_accesos_externos
Revises: 259_coste_de_preguntas_en_numeric
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "260_ip_de_accesos_externos"
down_revision = "259_coste_de_preguntas_en_numeric"
branch_labels = None
depends_on = None

TABLA = "ip_de_accesos_externos"


def upgrade() -> None:
    bind = op.get_bind()
    if TABLA in sa.inspect(bind).get_table_names():
        return
    op.create_table(
        TABLA,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("origen", sa.String(20), nullable=False),
        sa.Column("acceso_id", sa.String(36), nullable=True),
        sa.Column("externo", sa.String(120), nullable=True),
        sa.Column("ip", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(f"ix_{TABLA}_organization_id", TABLA, ["organization_id"])
    op.create_index(f"ix_{TABLA}_acceso_id", TABLA, ["acceso_id"])
    op.create_index(f"ix_{TABLA}_externo", TABLA, ["externo"])
    op.create_index(f"ix_{TABLA}_created_at", TABLA, ["created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    if TABLA in sa.inspect(bind).get_table_names():
        op.drop_table(TABLA)
