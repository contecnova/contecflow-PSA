"""Retira el conector con el gestor documental externo (F0 del gestor documental, 30-11-2026).

Borra los DATOS que dejó el conector retirado (decisión D2 de docs/propuestas/GESTOR_DOCUMENTAL.md §7):

1. Credenciales guardadas (`integration_credentials`, provider 'contecmind'): son secretos de un
   servicio que contecflow ya no llama.
2. Ajustes de ejecución guardados (`app_settings`): `CONECTOR_TIMEOUT_SECONDS`,
   `CONECTOR_TOKEN_TTL_SECONDS`, `CONECTOR_LOG_RETENTION_DAYS`, `CONECTOR_STATUS_WINDOW_HOURS`,
   `CONTECMIND_WRITER_ROLES`, `CONTECMIND_SUGGEST_LIMIT`, `CONTECMIND_UPLOAD_MAX_MB` y
   `CONTECMIND_ROOT_FOLDER`.
3. Registro de llamadas: se borra la tabla `conector_llamadas` entera (la retención de ese registro,
   tipo `connector_calls`, ya no existe: se borran también su política de retención y los bloqueos
   legales de ese tipo, que no protegerían nada).

`enlaces_documentales` y `carpetas_documentales` se QUEDAN (sin filas reales: nunca se dio de alta
una aplicación) hasta que la migración F1 (`222_gestor_documental`) o la F4 los sustituya.

NO toca el registro de auditoría encadenado (`audit_logs`): sus entradas pasadas que nombran al
conector se conservan tal cual, porque reescribirlas rompería la cadena de huellas
(`app/db/cadena_auditoria.py`). Esta migración es, junto con el documento de propuesta, el único
sitio donde el nombre del producto retirado sigue escrito.

Idempotente (mira cada tabla antes) y compatible con SQLite y Postgres. Sin deshacer: los datos
borrados no se pueden reconstruir.

Revision ID: 223_retira_gestor_externo
Revises: 222_gestor_documental
"""
import logging

import sqlalchemy as sa
from alembic import op

revision = "223_retira_gestor_externo"
down_revision = "222_gestor_documental"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.223")

_PRODUCTO = "contecmind"
_AJUSTES = (
    "CONECTOR_TIMEOUT_SECONDS", "CONECTOR_TOKEN_TTL_SECONDS", "CONECTOR_LOG_RETENTION_DAYS",
    "CONECTOR_STATUS_WINDOW_HOURS", "CONTECMIND_WRITER_ROLES", "CONTECMIND_SUGGEST_LIMIT",
    "CONTECMIND_UPLOAD_MAX_MB", "CONTECMIND_ROOT_FOLDER",
)


def upgrade() -> None:
    bind = op.get_bind()
    tablas = set(sa.inspect(bind).get_table_names())
    if "integration_credentials" in tablas:
        r = bind.execute(sa.text("DELETE FROM integration_credentials WHERE provider = :p"), {"p": _PRODUCTO})
        logger.info("credenciales borradas: %s", r.rowcount)
    if "app_settings" in tablas:
        for clave in _AJUSTES:
            r = bind.execute(sa.text("DELETE FROM app_settings WHERE key = :k"), {"k": clave})
            logger.info("ajuste %s borrado: %s", clave, r.rowcount)
    if "retention_policies" in tablas:
        bind.execute(sa.text("DELETE FROM retention_policies WHERE entity = 'connector_calls'"))
    if "legal_holds" in tablas:
        bind.execute(sa.text("DELETE FROM legal_holds WHERE entity = 'connector_calls'"))
    if "conector_llamadas" in tablas:
        op.drop_table("conector_llamadas")
        logger.info("tabla conector_llamadas borrada")


def downgrade() -> None:
    # Los datos borrados (secretos y registro de llamadas) no se reconstruyen.
    pass
