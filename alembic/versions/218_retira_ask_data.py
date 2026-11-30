"""Retira Ask-the-Data: borra `ask_data_*` tras confirmar que sus datos están en el motor (F4, 29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §13 y docs/propuestas/MOTOR_ANALITICO.md §3 (decisión S).

La migración 215 copió (mismo id, idempotente) `ask_data_examples` → `analitica_ejemplos`,
`ask_data_conversations` → `analitica_conversaciones` y `ask_data_turns` →
`analitica_preguntas`. Esta, en orden:

1. Vuelve a ejecutar esa copia (solo lo que falte: filas creadas entre la 215 y el
   despliegue de la F4) y COMPRUEBA que toda fila con empresa tiene su gemela. Si falta
   alguna, PARA (excepción) sin borrar nada. Las filas sin empresa (huérfanas anteriores a
   la empresa obligatoria) no se copian nunca: se cuentan en el log y se borran con la tabla.
2. Pasa los bloqueos legales (`legal_holds.entity`) y las políticas de retención
   (`retention_policies.entity`) de `ask_data_conversations` a `analitica_conversaciones`
   (mismos campos `id`/`user_id`; si la empresa ya tenía política del motor, se queda la
   del motor y se borra la vieja).
3. Ruta de IA «Por función» (`app_settings['ai_routing']`): `ask_the_data` → `analitica`
   si la empresa no tenía ya ruta para el motor.
4. Borra los ajustes guardados `ASK_DATA_*` y lo guardado por los constructores visuales
   retirados (`bi.query_builder.saved*`, `bi.intelligence.query_builder.templates*`).
5. Borra `ask_data_turns`, `ask_data_conversations` y `ask_data_examples`.

No toca el registro de auditoría encadenado. Idempotente (mira cada tabla) y compatible con
SQLite y PostgreSQL (la RLS de las tablas borradas se va con ellas).

Deshacer: recrea las tres tablas VACÍAS (estructura de las migraciones 139 y 207). Los datos
siguen en `analitica_*`; no se copian de vuelta, ni se revierten bloqueos, políticas, ruta de
IA ni ajustes (el código anterior a la F4 vuelve a funcionar, sin historial).

Revision ID: 218_retira_ask_data
Revises: 217_cierres_multitenant
"""
import importlib.util
import json
import logging
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "218_retira_ask_data"
down_revision = "217_cierres_multitenant"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.218")

_TZ = sa.DateTime(timezone=True)
EJEMPLOS, CONVERSACIONES, TURNOS = "ask_data_examples", "ask_data_conversations", "ask_data_turns"
#: (tabla vieja, tabla del motor, condición extra de lo que la 215 copia)
_GEMELAS = (
    (EJEMPLOS, "analitica_ejemplos", ""),
    (CONVERSACIONES, "analitica_conversaciones", ""),
    (TURNOS, "analitica_preguntas", f" AND EXISTS (SELECT 1 FROM {CONVERSACIONES} c WHERE c.id = v.conversation_id"
                                    " AND c.organization_id IS NOT NULL)"),
)


def _tablas() -> set:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _copia_de_la_215(bind) -> None:
    """La copia idempotente de la migración 215 (`_migrar_datos`), cargada de su fichero."""
    ruta = Path(__file__).with_name("215_motor_analitico.py")
    spec = importlib.util.spec_from_file_location("migracion_215_motor_analitico", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo._migrar_datos(bind)


def _confirmar_copia(bind, hay: set) -> None:
    faltan = {}
    for vieja, nueva, extra in _GEMELAS:
        if vieja not in hay:
            continue
        if nueva not in hay:
            raise RuntimeError(f"218: falta {nueva} (¿se aplicó la 215?); no se borra {vieja}")
        n = bind.execute(sa.text(
            f"SELECT COUNT(*) FROM {vieja} v WHERE v.organization_id IS NOT NULL{extra} "  # noqa: S608
            f"AND NOT EXISTS (SELECT 1 FROM {nueva} a WHERE a.id = v.id)")).scalar() or 0
        huerfanas = bind.execute(sa.text(
            f"SELECT COUNT(*) FROM {vieja} WHERE organization_id IS NULL")).scalar() or 0  # noqa: S608
        if huerfanas:
            logger.warning("218: %s tiene %s filas sin empresa (no se migran; se borran con la tabla)", vieja,
                           huerfanas)
        if n:
            faltan[vieja] = n
    if faltan:
        raise RuntimeError(f"218: filas sin copiar al motor {faltan}; no se borra nada (revisa la 215)")


def _mover_grc(bind, hay: set) -> None:
    if "legal_holds" in hay:
        bind.execute(sa.text("UPDATE legal_holds SET entity = 'analitica_conversaciones' "
                             "WHERE entity = 'ask_data_conversations'"))
    if "retention_policies" in hay:
        bind.execute(sa.text(
            "DELETE FROM retention_policies WHERE entity = 'ask_data_conversations' AND EXISTS ("
            "SELECT 1 FROM retention_policies r WHERE r.organization_id = retention_policies.organization_id "
            "AND r.entity = 'analitica_conversaciones')"))
        bind.execute(sa.text("UPDATE retention_policies SET entity = 'analitica_conversaciones' "
                             "WHERE entity = 'ask_data_conversations'"))


def _ajustes(bind, hay: set) -> None:
    if "app_settings" not in hay:
        return
    for fila in bind.execute(sa.text("SELECT id, value FROM app_settings WHERE key = 'ai_routing'")).fetchall():
        try:
            rutas = json.loads(fila[1] or "{}")
        except (TypeError, ValueError):
            continue
        if not isinstance(rutas, dict) or "ask_the_data" not in rutas:
            continue
        vieja = rutas.pop("ask_the_data")
        rutas.setdefault("analitica", vieja)
        bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"),
                     {"v": json.dumps(rutas, ensure_ascii=False), "i": fila[0]})
    for patron in ("ASK\\_DATA\\_%", "bi.query\\_builder.saved%", "bi.intelligence.query\\_builder.templates%"):
        r = bind.execute(sa.text("DELETE FROM app_settings WHERE key LIKE :p ESCAPE '\\'"), {"p": patron})
        logger.info("218: app_settings %s: %s filas borradas", patron, r.rowcount)


def upgrade() -> None:
    bind = op.get_bind()
    hay = _tablas()
    if hay & {EJEMPLOS, CONVERSACIONES, TURNOS} and "analitica_preguntas" in hay:
        _copia_de_la_215(bind)
    _confirmar_copia(bind, hay)
    _mover_grc(bind, hay)
    _ajustes(bind, hay)
    for tabla in (TURNOS, CONVERSACIONES, EJEMPLOS):   # hijas primero
        if tabla in hay:
            op.drop_table(tabla)
            logger.info("218: %s borrada", tabla)


def downgrade() -> None:
    hay = _tablas()
    org = lambda: sa.Column("organization_id", sa.String(36),  # noqa: E731
                            sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True)
    if EJEMPLOS not in hay:
        op.create_table(
            EJEMPLOS,
            sa.Column("id", sa.String(36), primary_key=True), org(),
            sa.Column("question", sa.Text(), nullable=False),
            sa.Column("question_norm", sa.String(500), nullable=False),
            sa.Column("sql", sa.Text(), nullable=False),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("times_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_used_at", _TZ, nullable=True),
        )
        op.create_index("uq_ask_data_examples_org_q", EJEMPLOS, ["organization_id", "question_norm"], unique=True)
    if CONVERSACIONES not in hay:
        op.create_table(
            CONVERSACIONES,
            sa.Column("id", sa.String(36), primary_key=True), org(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(200), nullable=False, server_default=""),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=True),
            sa.Column("updated_at", _TZ, server_default=sa.func.now(), nullable=True),
        )
        op.create_index(f"ix_{CONVERSACIONES}_org_user", CONVERSACIONES, ["organization_id", "user_id", "updated_at"])
    if TURNOS not in hay:
        op.create_table(
            TURNOS,
            sa.Column("id", sa.String(36), primary_key=True), org(),
            sa.Column("conversation_id", sa.String(36), sa.ForeignKey(f"{CONVERSACIONES}.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("question", sa.Text(), nullable=False),
            sa.Column("sql", sa.Text(), nullable=True),
            sa.Column("row_count", sa.Integer(), nullable=True),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=True),
        )
        op.create_index(f"ix_{TURNOS}_conversation_id", TURNOS, ["conversation_id"])
