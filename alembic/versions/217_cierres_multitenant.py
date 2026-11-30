"""Cierres del aislamiento entre empresas (29-11-2026).

Docs: docs/seguridad/multitenant.md §5 y §6.

Cinco tablas nuevas (modelo `app/models/cierres_multitenant.py`), todas con
`organization_id` NOT NULL (la RLS la aplica `env.py` tras el `upgrade`) y con
los únicos encabezados por la empresa:

- `vinculos_de_bot`: persona de contecflow ↔ identidad de Teams (tenant + aadObjectId).
- `codigos_de_verificacion`: códigos de un solo uso (solo la huella).
- `identificadores_verificados`: prueba de propiedad de un identificador reclamable.
- `enlaces_de_estado_de_proyecto`: enlaces públicos de estado (`portal_share`), revocables uno a uno.
- `bi_embed_tokens`: tokens de BI embebido con su revocación (antes, JSON recortado a 200).

Datos: copia a `bi_embed_tokens` los tokens AÚN VIGENTES que guardaba el JSON
`app_settings["bi.embed.tokens.<org>"]` (con su marca de revoca) para que los
emitidos antes del despliegue sigan valiendo —o sigan revocados— hasta caducar
(máximo una semana); el JSON se deja como estaba (lo borra la limpieza de
`scripts/asignar_filas_globales.py` si se quiere; ningún código lo lee ya).

Los enlaces de estado de proyecto emitidos antes NO tienen fila y dejan de
valer (plazo máximo 72 h): revocar exige saber cuáles hay.

Compatible con SQLite y Postgres. Idempotente: mira antes cada tabla e índice.
Deshacer: borra las cinco tablas.

Revision ID: 217_cierres_multitenant
Revises: 216_retira_conector_ext
"""
import json
import logging
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "217_cierres_multitenant"
down_revision = "216_retira_conector_ext"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.217")

_TZ = sa.DateTime(timezone=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario(nombre: str, *, nulo: bool = True, ondelete: str = "SET NULL"):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete=ondelete), nullable=nulo)


#: tabla -> (columnas, únicos, columnas con índice `ix_<tabla>_<col>`)
TABLAS = {
    "vinculos_de_bot": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            _usuario("user_id", nulo=False, ondelete="CASCADE"),
            sa.Column("canal", sa.String(20), nullable=False, server_default="teams"),
            sa.Column("tenant_id", sa.String(64), nullable=False),
            sa.Column("external_id", sa.String(64), nullable=False),
            sa.Column("display_name", sa.String(200), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("last_seen_at", _TZ, nullable=True),
        ],
        [("uq_vinculo_de_bot_identidad", ("organization_id", "canal", "tenant_id", "external_id")),
         ("uq_vinculo_de_bot_usuario", ("organization_id", "canal", "user_id"))],
        ("organization_id", "user_id", "external_id"),
    ),
    "codigos_de_verificacion": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            _usuario("user_id", nulo=False, ondelete="CASCADE"),
            sa.Column("proposito", sa.String(30), nullable=False),
            sa.Column("clave", sa.String(80), nullable=True),
            sa.Column("valor", sa.String(255), nullable=True),
            sa.Column("huella", sa.String(64), nullable=False),
            sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("expires_at", _TZ, nullable=False),
            sa.Column("consumed_at", _TZ, nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
        ],
        [],
        ("organization_id", "user_id", "huella", "expires_at"),
    ),
    "identificadores_verificados": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("clave", sa.String(80), nullable=False),
            sa.Column("valor", sa.String(255), nullable=False),
            sa.Column("metodo", sa.String(20), nullable=False),
            _usuario("verificado_por"),
            sa.Column("verificado_at", _TZ, server_default=sa.func.now(), nullable=False),
        ],
        [("uq_identificador_verificado", ("organization_id", "clave", "valor"))],
        ("organization_id", "clave", "valor", "verificado_por"),
    ),
    "enlaces_de_estado_de_proyecto": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            _usuario("created_by"),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("expires_at", _TZ, nullable=False),
            sa.Column("revoked_at", _TZ, nullable=True),
            _usuario("revoked_by"),
        ],
        [],
        ("organization_id", "project_id", "created_by", "expires_at", "revoked_by"),
    ),
    "bi_embed_tokens": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("dashboard_id", sa.String(120), nullable=False),
            sa.Column("subject", sa.String(64), nullable=True),
            sa.Column("issued_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("expires_at", _TZ, nullable=False),
            sa.Column("revoked_at", _TZ, nullable=True),
            _usuario("revoked_by"),
        ],
        [],
        ("organization_id", "expires_at", "revoked_by"),
    ),
}


def _insp():
    return sa.inspect(op.get_bind())


def _indices(tabla: str) -> set:
    return {i["name"] for i in _insp().get_indexes(tabla)}


def _copiar_tokens_de_bi() -> int:
    """Los tokens vigentes del JSON `bi.embed.tokens.<org>` pasan a la tabla (idempotente)."""
    bind = op.get_bind()
    insp = _insp()
    if "app_settings" not in insp.get_table_names():
        return 0
    ahora = int(datetime.now(timezone.utc).timestamp())
    orgs = {o for (o,) in bind.execute(sa.text("SELECT id FROM organizations")).fetchall()}
    ya = {i for (i,) in bind.execute(sa.text("SELECT id FROM bi_embed_tokens")).fetchall()}
    filas = bind.execute(sa.text(
        "SELECT key, value, organization_id FROM app_settings WHERE key LIKE 'bi.embed.tokens.%'")).fetchall()
    copiados = 0
    for clave, valor, org_fila in filas:
        org = org_fila or clave[len("bi.embed.tokens."):]
        if org not in orgs:
            continue
        try:
            tokens = (json.loads(valor or "{}") or {}).get("tokens") or []
        except (TypeError, ValueError):
            logger.warning("217: %s no es JSON; no se copia", clave)
            continue
        for t in tokens:
            jti, exp = str(t.get("jti") or ""), int(t.get("exp") or 0)
            if not jti or exp <= ahora or jti in ya:
                continue
            bind.execute(sa.text(
                "INSERT INTO bi_embed_tokens (id, organization_id, dashboard_id, subject, issued_at, expires_at, "
                "revoked_at) VALUES (:id, :org, :dash, NULL, :ahora, :exp, :rev)"), {
                "id": jti[:36], "org": org, "dash": str(t.get("dash") or "default")[:120],
                "ahora": datetime.now(timezone.utc), "exp": datetime.fromtimestamp(exp, tz=timezone.utc),
                "rev": datetime.now(timezone.utc) if t.get("revoked") else None})
            ya.add(jti)
            copiados += 1
    return copiados


def upgrade() -> None:
    existentes = set(_insp().get_table_names())
    for tabla, (columnas, unicos, indices) in TABLAS.items():
        if tabla not in existentes:
            op.create_table(tabla, *columnas(), *[sa.UniqueConstraint(*cols, name=n) for n, cols in unicos])
        hechos = _indices(tabla)
        for col in indices:
            nombre = f"ix_{tabla}_{col}"
            if nombre not in hechos:
                op.create_index(nombre, tabla, [col])
    copiados = _copiar_tokens_de_bi()
    logger.info("217: cierres multitenant listos (%s tokens de BI embebido copiados)", copiados)


def downgrade() -> None:
    existentes = set(_insp().get_table_names())
    for tabla, (_, _, indices) in reversed(list(TABLAS.items())):
        if tabla not in existentes:
            continue
        hechos = _indices(tabla)
        for col in indices:
            nombre = f"ix_{tabla}_{col}"
            if nombre in hechos:
                op.drop_index(nombre, table_name=tabla)
        op.drop_table(tabla)
