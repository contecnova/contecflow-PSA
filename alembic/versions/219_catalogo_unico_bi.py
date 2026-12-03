"""Catálogo único de métricas y gobierno del BI en el catálogo (F5 del motor analítico, 29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §14 y docs/propuestas/MOTOR_ANALITICO.md §7 (F5, decisión D4).

1. `analitica_metricas.capacidad_requerida` (String 80, NULL): capacidad extra para listar y
   consultar una métrica con datos salariales o personales (p. ej. `costes.ver`), además de
   `analitica.metricas`. Se rellena en las filas de semilla que ya existían (las nuevas —las 108
   del registro Python y las 133 series de alertas— llegan con ella en la sincronización de la
   semilla del arranque).
2. Sensibilidad de campo de BI (`app_settings['bi.governance.field_sensitivity']`, por empresa):
   cada campo que es una columna de la capa semántica de esa empresa (`dataset_id` = entidad,
   `field_name` = columna) pasa a `analitica_columnas.sensibilidad` (public→publica,
   internal→interna, confidential→personal, restricted→salarial) y sale del JSON. Lo que no es
   del catálogo se queda donde estaba. Desde aquí la sensibilidad la aplica el motor.

Lo que NO hace (documentado en el manual): las reglas de la retirada «entrega condicional»
(`bi.cond_delivery.*`) se quedan en `app_settings` sin uso durante una versión (nunca se
ejecutaban); se borran en la limpieza de la siguiente. No toca el registro de auditoría.

Idempotente (mira columnas y claves; volver a ejecutarla no cambia nada) y compatible con SQLite y
PostgreSQL.

Deshacer: quita la columna. La sensibilidad movida al catálogo se queda en el catálogo (el código
anterior vuelve a leer el JSON, que ya no tiene esos campos: se ven con el nivel por defecto).

Revision ID: 219_catalogo_unico_bi
Revises: 218_retira_ask_data
"""
import json
import logging
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "219_catalogo_unico_bi"
down_revision = "218_retira_ask_data"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.219")

CLAVE_SENSIBILIDAD = "bi.governance.field_sensitivity"
NIVEL_A_CATALOGO = {"public": "publica", "internal": "interna", "confidential": "personal", "restricted": "salarial"}


def _tablas() -> set:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabla)}


def _capacidades_de_semilla() -> dict:
    """clave → capacidad, leído de la semilla sin importar la aplicación (solo PyYAML)."""
    import yaml
    salida = {}
    base = Path(__file__).resolve().parents[2] / "app" / "data" / "analitica"
    for nombre in ("metricas", "metricas_registro", "metricas_series"):
        ruta = base / f"{nombre}.yaml"
        if not ruta.exists():
            continue
        with open(ruta, encoding="utf-8") as f:
            for m in (yaml.safe_load(f) or {}).get("metricas") or []:
                if m.get("capacidad_requerida"):
                    salida[m["clave"]] = m["capacidad_requerida"]
    return salida


def _rellenar_capacidades(bind) -> None:
    for clave, capacidad in _capacidades_de_semilla().items():
        bind.execute(sa.text("UPDATE analitica_metricas SET capacidad_requerida = :c "
                             "WHERE clave = :k AND origen = 'semilla' AND capacidad_requerida IS NULL"),
                     {"c": capacidad, "k": clave})


def _mover_sensibilidad(bind) -> None:
    filas = bind.execute(sa.text("SELECT id, organization_id, value FROM app_settings WHERE key = :k"),
                         {"k": CLAVE_SENSIBILIDAD}).fetchall()
    movidos = 0
    for id_fila, org, valor in filas:
        if not org:
            continue
        try:
            campos = json.loads(valor or "[]")
        except (TypeError, ValueError):
            continue
        if not isinstance(campos, list):
            continue
        quedan = []
        for campo in campos:
            nivel = NIVEL_A_CATALOGO.get((campo or {}).get("sensitivity_level"))
            col = bind.execute(sa.text(
                "SELECT c.id FROM analitica_columnas c JOIN analitica_entidades e ON e.id = c.entidad_id "
                "WHERE e.organization_id = :o AND c.organization_id = :o AND e.clave = :e AND c.columna = :c"),
                {"o": org, "e": (campo or {}).get("dataset_id"), "c": (campo or {}).get("field_name")}).first()
            if nivel is None or col is None:
                quedan.append(campo)
                continue
            bind.execute(sa.text("UPDATE analitica_columnas SET sensibilidad = :s, origen = 'empresa' WHERE id = :i"),
                         {"s": nivel, "i": col[0]})
            movidos += 1
        if len(quedan) != len(campos):
            bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"),
                         {"v": json.dumps(quedan, ensure_ascii=False), "i": id_fila})
    logger.info("219: %s campos de sensibilidad de BI movidos al catálogo", movidos)


def upgrade() -> None:
    bind = op.get_bind()
    hay = _tablas()
    if "analitica_metricas" in hay:
        if "capacidad_requerida" not in _columnas("analitica_metricas"):
            op.add_column("analitica_metricas", sa.Column("capacidad_requerida", sa.String(80), nullable=True))
        _rellenar_capacidades(bind)
    if {"app_settings", "analitica_columnas", "analitica_entidades"} <= hay:
        _mover_sensibilidad(bind)


def downgrade() -> None:
    if "analitica_metricas" in _tablas() and "capacidad_requerida" in _columnas("analitica_metricas"):
        with op.batch_alter_table("analitica_metricas") as batch:
            batch.drop_column("capacidad_requerida")

