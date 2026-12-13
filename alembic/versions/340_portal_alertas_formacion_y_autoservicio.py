"""Portal del cliente, bloques 5-7: alertas, formación y autoservicio (PENDIENTE 76, 13-12-2026).

Docs: docs/portal/PORTAL_SERVICIO.md y docs/portal/FORMACION_DEL_PORTAL.md (diseño en
docs/propuestas/PORTAL_DE_VALOR.md §5-§7).

Tablas nuevas (todas con `organization_id`; RLS la aplica `alembic/env.py`; índices `ix_<tabla>_<col>`):

- `portal_alertas` (`ALR-`) y `portal_alerta_acuses`: centro de alertas con circuito de aprobación y acuses por
  usuario del portal (leída, medida aplicada, reenvíos).
- `portal_formacion_reglas` y `portal_formacion_asignaciones`: asignación de formación en 4 niveles y reglas
  automáticas.
- `portal_papeles`, `portal_peticiones` (`PET-`), `portal_reservas`, `portal_doc_comentarios`,
  `portal_integraciones`, `portal_api_claves`, `portal_primer_acceso` y `portal_push`: bloque 5.

Columnas nuevas en tablas existentes:

- `training_courses`: destinatario (`interno`/`portal`), código, tipo de contenido, idioma, nivel, etiquetas,
  versión, caducidad, estado de publicación, contenido en el almacén (clave, nombre, tipo, huella), cuestionario,
  ruta, certificado y validez, quién lo creó y aprobó. Los cursos de siempre quedan `interno` y `publicado`.
- `training_enrollments`: `user_id` admite nulo; titular del portal (`client_user_id`, `client_id`), asignación,
  obligatoria, plazo, avance, posición del visor, intentos, completado, recordatorio y última actividad.
- `user_certifications`: `user_id` admite nulo; titular del portal, curso y PDF en el almacén.

Deshacer: borra las tablas nuevas; borra las inscripciones y certificados de usuarios del portal antes de volver a
exigir `user_id`, y quita las columnas (se pierden alertas, acuses, asignaciones, peticiones, reservas, comentarios,
integraciones y claves). Compatible con SQLite y PostgreSQL; autónoma (no importa modelos). Idempotente.

Revision ID: 340_portal_alertas_formacion_y_autoservicio
Revises: 350_cobros_y_pagos
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "340_portal_alertas_formacion_y_autoservicio"
down_revision = "350_cobros_y_pagos"
branch_labels = None
depends_on = None


def _id():
    return sa.Column("id", sa.String(36), primary_key=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _fk(nombre: str, tabla: str, borrar: str = "SET NULL", nula: bool = True):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey(f"{tabla}.id", ondelete=borrar), nullable=nula)


def _cliente():
    return _fk("client_id", "clients", "CASCADE", nula=False)


def _creada():
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _actualizada():
    return sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True)


def _dt(nombre: str):
    return sa.Column(nombre, sa.DateTime(timezone=True), nullable=True)


def _tablas() -> dict:
    return {
        "portal_alertas": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False),
            sa.Column("tipo", sa.String(20), nullable=False, server_default="novedad"),
            sa.Column("gravedad", sa.String(10), nullable=False, server_default="info"),
            sa.Column("idioma", sa.String(5), nullable=False, server_default="es"),
            sa.Column("titulo", sa.String(300), nullable=False),
            sa.Column("cuerpo", sa.Text(), nullable=True),
            sa.Column("pasos", sa.Text(), nullable=True),
            sa.Column("enlaces", sa.JSON(), nullable=True),
            sa.Column("traducciones", sa.JSON(), nullable=True),
            sa.Column("fuente", sa.String(12), nullable=False, server_default="propio"),
            sa.Column("fuente_ref", sa.String(80), nullable=True),
            sa.Column("fuente_url", sa.String(500), nullable=True),
            _dt("vigente_desde"), _dt("vigente_hasta"),
            sa.Column("pide_medida", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("estado", sa.String(12), nullable=False, server_default="borrador"),
            sa.Column("destino", sa.JSON(), nullable=True),
            sa.Column("propuesta", sa.JSON(), nullable=True),
            _fk("curso_id", "training_courses"),
            sa.Column("approval_request_id", sa.String(36), nullable=True),
            sa.Column("automatica", sa.Boolean(), nullable=False, server_default=sa.false()),
            _fk("creado_por", "users"), _fk("enviado_por", "users"), _dt("enviado_at"),
            _fk("aprobado_por", "users"), _dt("aprobado_at"), sa.Column("nota_aprobacion", sa.Text(), nullable=True),
            _fk("publicado_por", "users"), _dt("publicado_at"), _fk("retirado_por", "users"), _dt("retirado_at"),
            sa.Column("motivo_retirada", sa.String(500), nullable=True),
            _creada(), _actualizada(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_portal_alertas_codigo"),
        ),
        "portal_alerta_acuses": (
            _id(), _org(), _fk("alerta_id", "portal_alertas", "CASCADE", nula=False), _cliente(),
            _fk("client_user_id", "client_users", "CASCADE", nula=False),
            _dt("avisado_at"), _dt("leida_at"), _dt("aplicada_at"),
            sa.Column("nota", sa.String(500), nullable=True),
            sa.Column("reenvios", sa.Integer(), nullable=False, server_default="0"),
            _dt("reenviada_at"), _creada(),
            sa.UniqueConstraint("alerta_id", "client_user_id", name="uq_portal_alerta_acuses"),
        ),
        "portal_formacion_reglas": (
            _id(), _org(), sa.Column("evento", sa.String(15), nullable=False),
            _fk("course_id", "training_courses", "CASCADE", nula=False),
            sa.Column("tipo_alerta", sa.String(20), nullable=True),
            sa.Column("obligatoria", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("plazo_dias", sa.Integer(), nullable=True),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()),
            _fk("creado_por", "users"), _creada(),
        ),
        "portal_formacion_asignaciones": (
            _id(), _org(), _fk("course_id", "training_courses", "CASCADE", nula=False),
            sa.Column("nivel", sa.String(10), nullable=False),
            _fk("client_id", "clients", "CASCADE"),
            sa.Column("papel", sa.String(40), nullable=True),
            _fk("client_user_id", "client_users", "CASCADE"),
            sa.Column("obligatoria", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("plazo_dias", sa.Integer(), nullable=True),
            sa.Column("plazo", sa.Date(), nullable=True),
            sa.Column("origen", sa.String(12), nullable=False, server_default="manual"),
            _fk("regla_id", "portal_formacion_reglas"), _fk("alerta_id", "portal_alertas"),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()),
            _fk("creado_por", "users"), _creada(), _actualizada(),
        ),
        "portal_papeles": (
            _id(), _org(), _cliente(), _fk("client_user_id", "client_users", "CASCADE", nula=False),
            sa.Column("papel", sa.String(40), nullable=False), _creada(),
            sa.UniqueConstraint("client_user_id", "papel", name="uq_portal_papeles"),
        ),
        "portal_peticiones": (
            _id(), _org(), sa.Column("codigo", sa.String(30), nullable=False), _cliente(),
            sa.Column("tipo", sa.String(20), nullable=False),
            sa.Column("titulo", sa.String(300), nullable=False),
            sa.Column("datos", sa.JSON(), nullable=True),
            sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
            _fk("solicitado_por", "client_users"), _fk("aprobado_por_cliente", "client_users"),
            _dt("aprobado_cliente_at"), sa.Column("nota_cliente", sa.String(500), nullable=True),
            _fk("servicio_id", "sd_service_items"),
            sa.Column("horas", sa.Numeric(10, 2), nullable=True),
            sa.Column("importe", sa.Numeric(18, 2), nullable=True),
            sa.Column("moneda", sa.String(3), nullable=True),
            sa.Column("plazo_dias", sa.Integer(), nullable=True),
            _fk("resuelto_por", "users"), _dt("resuelto_at"),
            sa.Column("nota_equipo", sa.String(1000), nullable=True),
            _creada(), _actualizada(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_portal_peticiones_codigo"),
        ),
        "portal_reservas": (
            _id(), _org(), _cliente(), _fk("client_user_id", "client_users"), _fk("con_user_id", "users"),
            sa.Column("motivo", sa.String(300), nullable=False),
            sa.Column("inicio", sa.DateTime(timezone=True), nullable=False),
            sa.Column("fin", sa.DateTime(timezone=True), nullable=False),
            sa.Column("estado", sa.String(12), nullable=False, server_default="solicitada"),
            _fk("reunion_id", "ai_meetings"), sa.Column("nota", sa.String(500), nullable=True),
            _creada(), _actualizada(),
        ),
        "portal_doc_comentarios": (
            _id(), _org(), _fk("document_id", "documents", "CASCADE", nula=False), _cliente(),
            _fk("client_user_id", "client_users", "CASCADE"), _fk("user_id", "users"),
            sa.Column("texto", sa.Text(), nullable=False), _creada(),
        ),
        "portal_integraciones": (
            _id(), _org(), _cliente(), sa.Column("tipo", sa.String(10), nullable=False),
            sa.Column("nombre", sa.String(120), nullable=False),
            sa.Column("url", sa.Text(), nullable=False), sa.Column("secreto", sa.Text(), nullable=True),
            sa.Column("eventos", sa.JSON(), nullable=True),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()),
            _fk("creado_por", "client_users"), _dt("ultimo_envio_at"),
            sa.Column("ultimo_estado", sa.String(20), nullable=True), _creada(),
        ),
        "portal_api_claves": (
            _id(), _org(), _cliente(), sa.Column("nombre", sa.String(120), nullable=False),
            sa.Column("prefijo", sa.String(16), nullable=False),
            sa.Column("huella", sa.String(64), nullable=False, unique=True),
            _fk("creado_por", "client_users"), _dt("revocada_at"), _dt("ultimo_uso_at"), _creada(),
        ),
        "portal_primer_acceso": (
            _id(), _org(), sa.Column("client_user_id", sa.String(36),
                                     sa.ForeignKey("client_users.id", ondelete="CASCADE"), nullable=False,
                                     unique=True),
            sa.Column("pasos", sa.JSON(), nullable=True), _dt("terminado_at"), _creada(),
        ),
        "portal_push": (
            _id(), _org(), _fk("client_user_id", "client_users", "CASCADE", nula=False),
            sa.Column("endpoint", sa.Text(), nullable=False),
            sa.Column("p256dh", sa.String(255), nullable=False), sa.Column("auth", sa.String(255), nullable=False),
            sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.true()), _creada(),
        ),
    }


_INDICES = {
    "portal_alertas": ("organization_id", "tipo", "gravedad", "estado", "fuente_ref", "approval_request_id"),
    "portal_alerta_acuses": ("organization_id", "alerta_id", "client_id", "client_user_id"),
    "portal_formacion_reglas": ("organization_id", "evento", "course_id", "activa"),
    "portal_formacion_asignaciones": ("organization_id", "course_id", "nivel", "client_id", "client_user_id",
                                      "activa"),
    "portal_papeles": ("organization_id", "client_id", "client_user_id", "papel"),
    "portal_peticiones": ("organization_id", "client_id", "tipo", "estado", "solicitado_por",
                          "aprobado_por_cliente"),
    "portal_reservas": ("organization_id", "client_id", "client_user_id", "con_user_id", "inicio", "estado"),
    "portal_doc_comentarios": ("organization_id", "document_id", "client_id", "client_user_id"),
    "portal_integraciones": ("organization_id", "client_id"),
    "portal_api_claves": ("organization_id", "client_id", "prefijo"),
    "portal_primer_acceso": ("organization_id",),
    "portal_push": ("organization_id", "client_user_id"),
}

#: (tabla, columna, tipo, valor por defecto del servidor, tabla ajena, borrar, índice)
_COLUMNAS = (
    ("training_courses", "codigo", sa.String(30), None, None, None, False),
    ("training_courses", "destinatario", sa.String(10), "interno", None, None, True),
    ("training_courses", "tipo_contenido", sa.String(20), "curso", None, None, False),
    ("training_courses", "idioma", sa.String(5), None, None, None, False),
    ("training_courses", "nivel", sa.String(20), None, None, None, False),
    ("training_courses", "etiquetas", sa.JSON(), None, None, None, False),
    ("training_courses", "version", sa.Integer(), "1", None, None, False),
    ("training_courses", "caduca_el", sa.Date(), None, None, None, False),
    ("training_courses", "estado_publicacion", sa.String(12), "publicado", None, None, True),
    ("training_courses", "contenido_clave", sa.String(500), None, None, None, False),
    ("training_courses", "contenido_nombre", sa.String(255), None, None, None, False),
    ("training_courses", "contenido_mime", sa.String(120), None, None, None, False),
    ("training_courses", "contenido_sha256", sa.String(64), None, None, None, False),
    ("training_courses", "cuestionario", sa.JSON(), None, None, None, False),
    ("training_courses", "ruta", sa.JSON(), None, None, None, False),
    ("training_courses", "con_certificado", sa.Boolean(), sa.false(), None, None, False),
    ("training_courses", "validez_meses", sa.Integer(), None, None, None, False),
    ("training_courses", "creado_por", sa.String(36), None, "users", "SET NULL", False),
    ("training_courses", "aprobado_por", sa.String(36), None, "users", "SET NULL", False),
    ("training_courses", "aprobado_at", sa.DateTime(timezone=True), None, None, None, False),
    ("training_courses", "publicado_at", sa.DateTime(timezone=True), None, None, None, False),
    ("training_courses", "updated_at", sa.DateTime(timezone=True), None, None, None, False),
    ("training_enrollments", "client_user_id", sa.String(36), None, "client_users", "CASCADE", True),
    ("training_enrollments", "client_id", sa.String(36), None, "clients", "CASCADE", True),
    ("training_enrollments", "asignacion_id", sa.String(36), None, "portal_formacion_asignaciones", "SET NULL", True),
    ("training_enrollments", "obligatoria", sa.Boolean(), sa.false(), None, None, False),
    ("training_enrollments", "plazo", sa.Date(), None, None, None, False),
    ("training_enrollments", "avance_pct", sa.Integer(), "0", None, None, False),
    ("training_enrollments", "posicion", sa.JSON(), None, None, None, False),
    ("training_enrollments", "intentos", sa.Integer(), "0", None, None, False),
    ("training_enrollments", "completado_at", sa.DateTime(timezone=True), None, None, None, False),
    ("training_enrollments", "recordado_at", sa.DateTime(timezone=True), None, None, None, False),
    ("training_enrollments", "ultima_actividad_at", sa.DateTime(timezone=True), None, None, None, False),
    ("user_certifications", "client_user_id", sa.String(36), None, "client_users", "CASCADE", True),
    ("user_certifications", "client_id", sa.String(36), None, "clients", "CASCADE", True),
    ("user_certifications", "course_id", sa.String(36), None, "training_courses", "SET NULL", True),
    ("user_certifications", "pdf_clave", sa.String(500), None, None, None, False),
    ("user_certifications", "pdf_sha256", sa.String(64), None, None, None, False),
)

#: (tabla, nombre, columnas) de las restricciones de unicidad nuevas en tablas existentes.
_UNICAS = (
    ("training_courses", "uq_training_courses_codigo", ["organization_id", "codigo"]),
    ("training_enrollments", "uq_training_enrollments_portal", ["course_id", "client_user_id"]),
)

#: Tablas existentes cuyo `user_id` pasa a admitir nulo (el titular puede ser un usuario del portal).
_TITULAR_DEL_PORTAL = ("training_enrollments", "user_certifications")


def _columnas(bind, tabla: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _unicas(bind, tabla: str) -> set:
    return {u.get("name") for u in sa.inspect(bind).get_unique_constraints(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, columnas in _tablas().items():
        if tabla in existentes:
            continue
        op.create_table(tabla, *columnas)
        for col in _INDICES[tabla]:
            op.create_index(f"ix_{tabla}_{col}", tabla, [col])
    for tabla, col, tipo, defecto, ajena, borrar, indice in _COLUMNAS:
        if tabla not in existentes or col in _columnas(bind, tabla):
            continue
        with op.batch_alter_table(tabla) as b:
            b.add_column(sa.Column(col, tipo, nullable=True if defecto is None else False, server_default=defecto))
            if ajena:
                b.create_foreign_key(f"fk_{tabla}_{col}", ajena, [col], ["id"], ondelete=borrar)
            if indice:
                b.create_index(f"ix_{tabla}_{col}", [col])
    for tabla, nombre, cols in _UNICAS:
        if tabla in existentes and nombre not in _unicas(bind, tabla):
            with op.batch_alter_table(tabla) as b:
                b.create_unique_constraint(nombre, cols)
    for tabla in _TITULAR_DEL_PORTAL:
        if tabla in existentes:
            with op.batch_alter_table(tabla) as b:
                b.alter_column("user_id", existing_type=sa.String(36), nullable=True)


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla in _TITULAR_DEL_PORTAL:
        if tabla in existentes:
            op.execute(sa.text(f"DELETE FROM {tabla} WHERE user_id IS NULL"))
            with op.batch_alter_table(tabla) as b:
                b.alter_column("user_id", existing_type=sa.String(36), nullable=False)
    for tabla, nombre, _cols in reversed(_UNICAS):
        if tabla in existentes and nombre in _unicas(bind, tabla):
            with op.batch_alter_table(tabla) as b:
                b.drop_constraint(nombre, type_="unique")
    for tabla, col, _tipo, _defecto, ajena, _borrar, indice in reversed(_COLUMNAS):
        if tabla not in existentes or col not in _columnas(bind, tabla):
            continue
        indices = {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}
        ajenas = {f.get("name") for f in sa.inspect(bind).get_foreign_keys(tabla)}
        with op.batch_alter_table(tabla) as b:
            if indice and f"ix_{tabla}_{col}" in indices:
                b.drop_index(f"ix_{tabla}_{col}")
            if ajena and f"fk_{tabla}_{col}" in ajenas:
                b.drop_constraint(f"fk_{tabla}_{col}", type_="foreignkey")
            b.drop_column(col)
    for tabla in reversed(list(_tablas())):
        if tabla in existentes:
            op.drop_table(tabla)
