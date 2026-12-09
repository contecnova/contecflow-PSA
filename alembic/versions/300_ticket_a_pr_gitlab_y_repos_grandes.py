"""«Del ticket al PR» con GitLab y repositorios grandes (PENDIENTE 45, 09-12-2026).

Docs: docs/integraciones/TICKET_A_PR.md §6 y §13. Tres columnas, todas opcionales:

- `ticket_pr_repos.download_mode`: cómo se baja el código de ESE repositorio (`archive` o
  `partial_clone`); vacío, lo que diga la empresa (`ticket_pr.config` → `download_mode`).
- `ticket_pr_repos.sparse_paths`: JSON con las carpetas o ficheros que se bajan en el clonado parcial
  (sparse); vacío, todo el árbol.
- `ticket_pr_runs.ci_state`: el último estado de la CI del commit del PR/MR (sin el propio
  `contecflow/cab`): `success`, `failed`, `canceled`, `running`, `pending` o `none`.

Sin datos personales nuevos (rutas del repositorio y un estado). No destructiva: solo añade columnas que admiten
nulo. Deshacer real: las quita (se pierde solo esa configuración y el último estado de la CI, que se vuelve a leer
del proveedor). SQLite (batch) y PostgreSQL; autónoma (no importa la aplicación) e idempotente.

Revision ID: 300_ticket_a_pr_gitlab_y_repos_grandes
Revises: 288_elevacion_clasificacion_y_claves
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "300_ticket_a_pr_gitlab_y_repos_grandes"
down_revision = "288_elevacion_clasificacion_y_claves"
branch_labels = None
depends_on = None

COLUMNAS = (
    ("ticket_pr_repos", "download_mode", sa.String(20)),
    ("ticket_pr_repos", "sparse_paths", sa.Text()),
    ("ticket_pr_runs", "ci_state", sa.String(20)),
)


def _columnas(bind, tabla: str) -> set[str]:
    insp = sa.inspect(bind)
    if tabla not in insp.get_table_names():
        return set()
    return {c["name"] for c in insp.get_columns(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    for tabla, columna, tipo in COLUMNAS:
        existentes = _columnas(bind, tabla)
        if existentes and columna not in existentes:
            with op.batch_alter_table(tabla) as batch:
                batch.add_column(sa.Column(columna, tipo, nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    for tabla, columna, _ in reversed(COLUMNAS):
        if columna in _columnas(bind, tabla):
            with op.batch_alter_table(tabla) as batch:
                batch.drop_column(columna)
