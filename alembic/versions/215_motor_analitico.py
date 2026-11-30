"""Motor analítico: capa semántica, métricas, preguntas, recibos y vistas `ana_v_*` (29-11-2026).

Docs: docs/MOTOR_ANALITICO.md (manual técnico) y docs/propuestas/MOTOR_ANALITICO.md (plan, F1).

1. Diez tablas `analitica_*` (modelo `app/models/analitica.py`), todas con
   `organization_id` NOT NULL (la RLS la aplica `env.py` tras el `upgrade`) y con los
   únicos por empresa (`organization_id` delante).
2. Vistas semánticas de solo lectura `ana_v_<entidad>` generadas desde la semilla
   `app/data/analitica/entidades.yaml` (`catalogo/vistas.py`): en Postgres con
   `security_barrier` y filtro por la empresa de la transacción (`app.tenant`), en
   SQLite simples (el filtro lo pone la política del SQL). En Postgres, además, el rol
   sin login `contecflow_analitica` con SELECT solo sobre ellas (si el usuario de la
   migración no puede crear roles se sigue sin él: lo avisa Admin).
3. Migración de datos, idempotente (mismos ids; solo lo que falta):
   - `ask_data_examples` → `analitica_ejemplos` (INACTIVOS y con `origen='ask_data'`: su
     SQL era del almacén OLAP viejo y hay que revisarlo antes de usarlo);
   - `ask_data_conversations` → `analitica_conversaciones` (canal `pantalla`);
   - `ask_data_turns` → `analitica_preguntas` (modo `sql`, estado `ok` o `error`).
   Las tablas viejas se borran en F4, con su propia migración.

Compatible con SQLite y Postgres. Idempotente: mira antes cada tabla e índice. Deshacer
real: borra las vistas, el rol (Postgres) y las tablas (con sus filas; las de origen de
la migración de datos no se tocan).

Revision ID: 215_motor_analitico
Revises: 214_grabacion_con_consentimiento
"""
import logging

import sqlalchemy as sa
from alembic import op

revision = "215_motor_analitico"
down_revision = "214_grabacion_con_consentimiento"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.215")

_TZ = sa.DateTime(timezone=True)


def _insp():
    return sa.inspect(op.get_bind())


def _tablas() -> set:
    return set(_insp().get_table_names())


def _indices(tabla: str) -> set:
    if tabla not in _tablas():
        return set()
    return {i["name"] for i in _insp().get_indexes(tabla)}


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario(nombre: str):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


def _creado():
    return sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False)


def _actualizado():
    return sa.Column("updated_at", _TZ, server_default=sa.func.now(), nullable=True)


def _definiciones() -> list[tuple[str, list, tuple]]:
    """(tabla, columnas y restricciones, columnas con índice). En orden de creación."""
    return [
        ("analitica_entidades", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("clave", sa.String(60), nullable=False),
            sa.Column("vista", sa.String(80), nullable=False),
            sa.Column("etiqueta_i18n", sa.Text(), nullable=True),
            sa.Column("descripcion_i18n", sa.Text(), nullable=True),
            sa.Column("columna_fecha", sa.String(80), nullable=True),
            sa.Column("columna_proyecto", sa.String(80), nullable=True),
            sa.Column("columna_usuario", sa.String(80), nullable=True),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("origen", sa.String(20), nullable=False, server_default="semilla"),
            sa.Column("version_semilla", sa.Integer(), nullable=True),
            sa.Column("almacen_estado", sa.String(20), nullable=True),
            sa.Column("almacen_cargado_en", _TZ, nullable=True),
            sa.Column("almacen_completa_en", _TZ, nullable=True),
            sa.Column("almacen_marca", sa.String(40), nullable=True),
            sa.Column("almacen_filas", sa.Integer(), nullable=True),
            sa.Column("almacen_error", sa.Text(), nullable=True),
            _creado(), _actualizado(),
            sa.UniqueConstraint("organization_id", "clave", name="uq_analitica_entidad_clave"),
        ], ("organization_id", "clave")),
        ("analitica_columnas", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("entidad_id", sa.String(36), sa.ForeignKey("analitica_entidades.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("columna", sa.String(80), nullable=False),
            sa.Column("tipo", sa.String(20), nullable=False, server_default="texto"),
            sa.Column("etiqueta_i18n", sa.Text(), nullable=True),
            sa.Column("descripcion_i18n", sa.Text(), nullable=True),
            sa.Column("value_map", sa.Text(), nullable=True),
            sa.Column("unidad", sa.String(30), nullable=True),
            sa.Column("sinonimos", sa.Text(), nullable=True),
            sa.Column("sensibilidad", sa.String(20), nullable=False, server_default="interna"),
            sa.Column("capacidad_requerida", sa.String(80), nullable=True),
            sa.Column("visible", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("valores_perfilados", sa.Text(), nullable=True),
            sa.Column("perfilado_en", _TZ, nullable=True),
            sa.Column("origen", sa.String(20), nullable=False, server_default="semilla"),
            _creado(), _actualizado(),
            sa.UniqueConstraint("organization_id", "entidad_id", "columna", name="uq_analitica_columna"),
        ], ("organization_id", "entidad_id")),
        ("analitica_relaciones", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("entidad_origen_id", sa.String(36),
                      sa.ForeignKey("analitica_entidades.id", ondelete="CASCADE"), nullable=False),
            sa.Column("columna_origen", sa.String(80), nullable=False),
            sa.Column("entidad_destino_id", sa.String(36),
                      sa.ForeignKey("analitica_entidades.id", ondelete="CASCADE"), nullable=False),
            sa.Column("columna_destino", sa.String(80), nullable=False),
            sa.Column("cardinalidad", sa.String(10), nullable=False, server_default="n:1"),
            sa.Column("admite_nulos", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("origen", sa.String(20), nullable=False, server_default="fk"),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()),
            _creado(),
            sa.UniqueConstraint("organization_id", "entidad_origen_id", "columna_origen", "entidad_destino_id",
                                name="uq_analitica_relacion"),
        ], ("organization_id", "entidad_origen_id", "entidad_destino_id")),
        ("analitica_glosario", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("termino", sa.String(200), nullable=False),
            sa.Column("definicion_i18n", sa.Text(), nullable=True),
            sa.Column("alias", sa.Text(), nullable=True),
            sa.Column("entidad_id", sa.String(36), sa.ForeignKey("analitica_entidades.id", ondelete="SET NULL"),
                      nullable=True),
            sa.Column("metrica_clave", sa.String(80), nullable=True),
            sa.Column("origen", sa.String(20), nullable=False, server_default="semilla"),
            _creado(), _actualizado(),
            sa.UniqueConstraint("organization_id", "termino", name="uq_analitica_glosario_termino"),
        ], ("organization_id", "entidad_id")),
        ("analitica_metricas", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("clave", sa.String(80), nullable=False),
            sa.Column("etiqueta_i18n", sa.Text(), nullable=True),
            sa.Column("descripcion_i18n", sa.Text(), nullable=True),
            sa.Column("categoria", sa.String(60), nullable=True),
            sa.Column("tipo", sa.String(20), nullable=False, server_default="declarativa"),
            sa.Column("expresion", sa.Text(), nullable=True),
            sa.Column("entidad_base", sa.String(60), nullable=True),
            sa.Column("dimensiones", sa.Text(), nullable=True),
            sa.Column("filtros_defecto", sa.Text(), nullable=True),
            sa.Column("grano", sa.String(20), nullable=True),
            sa.Column("grafico_defecto", sa.String(30), nullable=True),
            sa.Column("handler", sa.String(80), nullable=True),
            sa.Column("estado", sa.String(20), nullable=False, server_default="borrador"),
            sa.Column("version", sa.String(32), nullable=True),
            sa.Column("validada_en", _TZ, nullable=True),
            sa.Column("validada_version", sa.String(32), nullable=True),
            _usuario("certificada_por"),
            sa.Column("certificada_en", _TZ, nullable=True),
            _usuario("retirada_por"),
            sa.Column("retirada_en", _TZ, nullable=True),
            _usuario("propietario_id"),
            _usuario("creada_por"),
            sa.Column("origen", sa.String(20), nullable=False, server_default="semilla"),
            sa.Column("version_semilla", sa.Integer(), nullable=True),
            _creado(), _actualizado(),
            sa.UniqueConstraint("organization_id", "clave", name="uq_analitica_metrica_clave"),
        ], ("organization_id", "clave", "categoria", "estado", "certificada_por", "retirada_por", "propietario_id",
            "creada_por")),
        ("analitica_conversaciones", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            _usuario("user_id"),
            sa.Column("titulo", sa.String(200), nullable=False, server_default=""),
            sa.Column("canal", sa.String(20), nullable=False, server_default="pantalla"),
            sa.Column("idioma", sa.String(10), nullable=True),
            _creado(), _actualizado(),
        ], ("organization_id", "user_id", "updated_at")),
        ("analitica_preguntas", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("conversacion_id", sa.String(36),
                      sa.ForeignKey("analitica_conversaciones.id", ondelete="CASCADE"), nullable=True),
            _usuario("user_id"),
            sa.Column("canal", sa.String(20), nullable=False, server_default="api"),
            sa.Column("pregunta", sa.Text(), nullable=False),
            sa.Column("modo", sa.String(20), nullable=False, server_default="metric"),
            sa.Column("plan", sa.Text(), nullable=True),
            sa.Column("sql", sa.Text(), nullable=True),
            sa.Column("metrica_clave", sa.String(80), nullable=True),
            sa.Column("metrica_version", sa.String(32), nullable=True),
            sa.Column("motor", sa.String(20), nullable=True),
            sa.Column("motivo_motor", sa.String(80), nullable=True),
            sa.Column("frescura", _TZ, nullable=True),
            sa.Column("alcance", sa.Text(), nullable=True),
            sa.Column("filas", sa.Integer(), nullable=True),
            sa.Column("estado", sa.String(20), nullable=False, server_default="ok"),
            sa.Column("motivo_rechazo", sa.Text(), nullable=True),
            # F2: texto de la respuesta (o de la aclaración, o el código del error) del turno de
            # conversación; NULL en las filas de rechazo y en las auxiliares (comparación).
            sa.Column("respuesta", sa.Text(), nullable=True),
            sa.Column("verificacion", sa.Text(), nullable=True),
            sa.Column("confianza", sa.Float(), nullable=True),
            sa.Column("grafico", sa.Text(), nullable=True),
            sa.Column("tokens", sa.Integer(), nullable=True),
            sa.Column("coste", sa.Float(), nullable=True),
            sa.Column("ms", sa.Integer(), nullable=True),
            sa.Column("recibo_id", sa.String(36), nullable=True),
            sa.Column("idioma", sa.String(10), nullable=True),
            _creado(),
        ], ("organization_id", "conversacion_id", "user_id", "metrica_clave", "estado", "recibo_id", "created_at")),
        ("analitica_recibos", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("pregunta_id", sa.String(36), sa.ForeignKey("analitica_preguntas.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("payload", sa.Text(), nullable=False),
            sa.Column("firma", sa.Text(), nullable=True),
            sa.Column("kid", sa.String(32), nullable=True),
            sa.Column("formato", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("huella_datos", sa.String(64), nullable=True),
            _creado(),
            sa.UniqueConstraint("organization_id", "pregunta_id", name="uq_analitica_recibo_pregunta"),
        ], ("organization_id", "pregunta_id")),
        ("analitica_ejemplos", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("pregunta", sa.Text(), nullable=False),
            sa.Column("pregunta_norm", sa.String(500), nullable=False),
            sa.Column("plan", sa.Text(), nullable=True),
            sa.Column("sql", sa.Text(), nullable=True),
            sa.Column("tipo", sa.String(20), nullable=False, server_default="validada"),
            _usuario("validada_por"),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("origen", sa.String(20), nullable=False, server_default="motor"),
            sa.Column("usos", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("ultimo_uso_en", _TZ, nullable=True),
            _creado(),
        ], ("organization_id", "pregunta_norm", "validada_por")),
        ("analitica_valoraciones", [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("pregunta_id", sa.String(36), sa.ForeignKey("analitica_preguntas.id", ondelete="CASCADE"),
                      nullable=False),
            _usuario("user_id"),
            sa.Column("valor", sa.Integer(), nullable=False),
            sa.Column("comentario", sa.Text(), nullable=True),
            _creado(),
            sa.UniqueConstraint("organization_id", "pregunta_id", "user_id", name="uq_analitica_valoracion"),
        ], ("organization_id", "pregunta_id", "user_id")),
    ]


def _migrar_datos(conexion) -> None:
    """ask_data_* → analitica_*, idempotente (mismo id; solo lo que falta)."""
    hay = _tablas()
    if "ask_data_examples" in hay:
        conexion.execute(sa.text(
            "INSERT INTO analitica_ejemplos (id, organization_id, pregunta, pregunta_norm, sql, tipo, validada_por, "
            "activa, origen, usos, ultimo_uso_en, created_at) "
            "SELECT e.id, e.organization_id, e.question, e.question_norm, e.sql, 'validada', e.created_by, "
            ":falso, 'ask_data', COALESCE(e.times_used, 0), e.last_used_at, COALESCE(e.created_at, CURRENT_TIMESTAMP) "
            "FROM ask_data_examples e WHERE e.organization_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM analitica_ejemplos a WHERE a.id = e.id)"), {"falso": False})
    if "ask_data_conversations" in hay:
        conexion.execute(sa.text(
            "INSERT INTO analitica_conversaciones (id, organization_id, user_id, titulo, canal, created_at, updated_at) "
            "SELECT c.id, c.organization_id, c.user_id, COALESCE(c.title, ''), 'pantalla', "
            "COALESCE(c.created_at, CURRENT_TIMESTAMP), c.updated_at "
            "FROM ask_data_conversations c WHERE c.organization_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM analitica_conversaciones a WHERE a.id = c.id)"))
    if "ask_data_turns" in hay:
        conexion.execute(sa.text(
            "INSERT INTO analitica_preguntas (id, organization_id, conversacion_id, user_id, canal, pregunta, modo, "
            "sql, filas, estado, motivo_rechazo, created_at) "
            "SELECT t.id, t.organization_id, t.conversation_id, c.user_id, 'pantalla', t.question, 'sql', t.sql, "
            "t.row_count, CASE WHEN t.error IS NULL THEN 'ok' ELSE 'error' END, t.error, "
            "COALESCE(t.created_at, CURRENT_TIMESTAMP) "
            "FROM ask_data_turns t JOIN analitica_conversaciones c ON c.id = t.conversation_id "
            "WHERE t.organization_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM analitica_preguntas a WHERE a.id = t.id)"))


def upgrade() -> None:
    for tabla, columnas, indexadas in _definiciones():
        if tabla not in _tablas():
            op.create_table(tabla, *columnas)
        hechos = _indices(tabla)
        for col in indexadas:
            nombre = f"ix_{tabla}_{col}"
            if nombre not in hechos:
                op.create_index(nombre, tabla, [col])
    conexion = op.get_bind()
    from app.services.analitica.catalogo import vistas
    n = vistas.aplicar(conexion)
    _migrar_datos(conexion)
    logger.info("215: motor analítico listo (10 tablas, %s vistas semánticas)", n)


def downgrade() -> None:
    conexion = op.get_bind()
    from app.services.analitica.catalogo import vistas
    for sentencia in vistas.drop_de_vistas():
        conexion.execute(sa.text(sentencia))
    if conexion.dialect.name == "postgresql":
        punto = conexion.begin_nested()
        try:
            conexion.execute(sa.text(
                f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{vistas.ROL_ANALITICA}') THEN "
                f"EXECUTE 'DROP OWNED BY {vistas.ROL_ANALITICA}'; EXECUTE 'DROP ROLE {vistas.ROL_ANALITICA}'; "
                f"END IF; END $$"))
            punto.commit()
        except Exception:  # noqa: BLE001  sin permiso para borrar el rol: se queda, sin vistas a las que leer
            punto.rollback()
    for tabla, _columnas, indexadas in reversed(_definiciones()):
        if tabla not in _tablas():
            continue
        hechos = _indices(tabla)
        for col in indexadas:
            nombre = f"ix_{tabla}_{col}"
            if nombre in hechos:
                op.drop_index(nombre, table_name=tabla)
        op.drop_table(tabla)
