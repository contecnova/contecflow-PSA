"""Retira el conector con el producto externo de analítica (F0 del motor analítico, 29-11-2026).

Borra los DATOS que dejó el conector retirado (decisión D5 de docs/propuestas/MOTOR_ANALITICO.md):

1. Credenciales guardadas (`integration_credentials`, provider 'contecintelligence'): son
   secretos de un servicio que contecflow ya no llama.
2. Registro de llamadas (`conector_llamadas`, producto 'contecintelligence').
3. Ajustes de ejecución guardados (`app_settings`) con prefijo `CONTECINTELLIGENCE_`.

NO toca el registro de auditoría encadenado (`audit_logs`): sus entradas pasadas que nombran
al conector se conservan tal cual, porque reescribirlas rompería la cadena de huellas
(`app/db/cadena_auditoria.py`). Esta migración es, junto con el plan, el único sitio donde
el nombre del producto retirado sigue escrito.

Idempotente (mira cada tabla antes) y compatible con SQLite y Postgres. Sin deshacer: los
datos borrados no se pueden reconstruir.

Revision ID: 216_retira_conector_ext
Revises: 215_motor_analitico
"""
import logging

import sqlalchemy as sa
from alembic import op

revision = "216_retira_conector_ext"
down_revision = "215_motor_analitico"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.216")

_PRODUCTO = "contecintelligence"


def upgrade() -> None:
    bind = op.get_bind()
    tablas = set(sa.inspect(bind).get_table_names())
    if "integration_credentials" in tablas:
        r = bind.execute(sa.text("DELETE FROM integration_credentials WHERE provider = :p"), {"p": _PRODUCTO})
        logger.info("credenciales borradas: %s", r.rowcount)
    if "conector_llamadas" in tablas:
        r = bind.execute(sa.text("DELETE FROM conector_llamadas WHERE producto = :p"), {"p": _PRODUCTO})
        logger.info("llamadas borradas: %s", r.rowcount)
    if "app_settings" in tablas:
        r = bind.execute(sa.text("DELETE FROM app_settings WHERE key LIKE :k"), {"k": _PRODUCTO.upper() + "_%"})
        logger.info("ajustes borrados: %s", r.rowcount)


def downgrade() -> None:
    # Los datos borrados (secretos y registro de llamadas) no se reconstruyen.
    pass
