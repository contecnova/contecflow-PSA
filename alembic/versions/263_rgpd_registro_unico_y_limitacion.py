"""RGPD: un solo registro de solicitudes y limitación del tratamiento (04-12-2026).

PENDIENTE 7. Las solicitudes de `/bi/gdpr/dsr` cuyo interesado solo existía en los consentimientos de BI
seguían en un registro PARALELO (bloque JSON en `app_settings`, clave `bi.gdpr.dsr`), y la limitación del
tratamiento (art. 18) se rechazaba con 422 porque no tenía circuito. Ahora:

- `gdpr_requests.subject_ref`: el interesado que solo existe en BI (no es persona de la aplicación);
- `gdpr_requests.request_type` admite `restriction` (en PostgreSQL, valor nuevo del tipo enumerado);
- tabla `rgpd_limitaciones`: la limitación vigente de cada interesado (desde, motivo, levantada y por quién);
- las solicitudes del bloque `bi.gdpr.dsr` pasan a `gdpr_requests` (misma empresa, tipo, estado, fechas y
  notas) y el bloque se borra. Las de interesados ya suprimidos conservan su seudónimo en `subject_ref`.

No destructiva para los datos: las solicitudes se copian antes de borrar el bloque. Deshacer real: devuelve
las filas con `subject_ref` al bloque `bi.gdpr.dsr`, borra la tabla y la columna (el valor del tipo
enumerado de PostgreSQL no se puede quitar y se queda sin uso).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios ni los modelos de la aplicación).
Idempotente.

Revision ID: 263_rgpd_registro_unico_y_limitacion
Revises: 262_sod_retirada_y_quien_resuelve
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime

import sqlalchemy as sa
from alembic import op

revision = "263_rgpd_registro_unico_y_limitacion"
down_revision = "262_sod_retirada_y_quien_resuelve"
branch_labels = None
depends_on = None

CLAVE_BLOQUE = "bi.gdpr.dsr"
TIPOS = ("erasure", "portability", "access", "rectification", "restriction")
ESTADOS = ("pending", "processing", "completed", "rejected")


def _tablas(bind):
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla):
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _tipo_enum_pg(bind):
    fila = bind.execute(sa.text(
        "SELECT udt_name FROM information_schema.columns WHERE table_name = 'gdpr_requests' "
        "AND column_name = 'request_type'")).first()
    return fila[0] if fila and fila[0] not in ("varchar", "text") else None


def _fecha(valor):
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        return None


def _pasar_bloque_a_la_tabla(bind) -> None:
    if "app_settings" not in _tablas(bind):
        return
    filas = bind.execute(sa.text("SELECT id, organization_id, value FROM app_settings WHERE key = :k"),
                         {"k": CLAVE_BLOQUE}).fetchall()
    usuarios = {r[0] for r in bind.execute(sa.text("SELECT id FROM users")).fetchall()}
    for ajuste_id, org, valor in filas:
        try:
            solicitudes = json.loads(valor) if isinstance(valor, str) else (valor or {})
        except ValueError:
            solicitudes = {}
        if not org:   # sin empresa no cabe en gdpr_requests (organization_id NOT NULL): se deja como está
            continue
        for s in (solicitudes or {}).values():
            if not isinstance(s, dict):
                continue
            ya = bind.execute(sa.text("SELECT 1 FROM gdpr_requests WHERE id = :i"), {"i": s.get("id")}).first()
            if ya:
                continue
            sujeto = str(s.get("subject_id") or "")
            creada = _fecha(s.get("created_at"))
            plazo = _fecha(s.get("deadline"))
            notas = "\n".join(x for x in (s.get("notes"), s.get("resolution_notes")) if x) or None
            bind.execute(sa.text(
                "INSERT INTO gdpr_requests (id, organization_id, request_type, subject_user_id, subject_email, "
                "subject_ref, requestor_id, status, notes, deadline, completed_at, created_at) VALUES "
                "(:id, :org, :tipo, :su, :se, :sr, :req, :est, :notas, :plazo, :fin, :alta)"), {
                "id": s.get("id") or str(uuid.uuid4()), "org": org,
                "tipo": s.get("request_type") if s.get("request_type") in TIPOS else "access",
                "su": sujeto if sujeto in usuarios else None,
                "se": sujeto if "@" in sujeto and sujeto not in usuarios else None,
                "sr": sujeto if sujeto and sujeto not in usuarios and "@" not in sujeto else None,
                "req": s.get("requester_user_id") if s.get("requester_user_id") in usuarios else None,
                "est": s.get("status") if s.get("status") in ESTADOS else "pending",
                "notas": notas, "plazo": plazo.date() if isinstance(plazo, datetime) else None,
                "fin": _fecha(s.get("resolved_at")), "alta": creada or datetime.utcnow(),
            })
        bind.execute(sa.text("DELETE FROM app_settings WHERE id = :i"), {"i": ajuste_id})


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "gdpr_requests" not in tablas:
        return
    if bind.dialect.name == "postgresql":
        tipo = _tipo_enum_pg(bind)
        if tipo:
            with op.get_context().autocommit_block():
                op.execute(f"ALTER TYPE \"{tipo}\" ADD VALUE IF NOT EXISTS 'restriction'")
    if "subject_ref" not in _columnas(bind, "gdpr_requests"):
        with op.batch_alter_table("gdpr_requests") as batch:
            batch.add_column(sa.Column("subject_ref", sa.String(200), nullable=True))
    if "rgpd_limitaciones" not in tablas:
        op.create_table(
            "rgpd_limitaciones",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("request_id", sa.String(36), sa.ForeignKey("gdpr_requests.id", ondelete="SET NULL"),
                      nullable=True, index=True),
            sa.Column("subject_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"),
                      nullable=True, index=True),
            sa.Column("subject_email", sa.String(255), nullable=True, index=True),
            sa.Column("subject_ref", sa.String(200), nullable=True, index=True),
            sa.Column("motivo", sa.Text(), nullable=True),
            sa.Column("desde", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("levantada_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("levantada_por", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("motivo_levantamiento", sa.Text(), nullable=True),
        )
    _pasar_bloque_a_la_tabla(bind)


def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "gdpr_requests" in tablas and "subject_ref" in _columnas(bind, "gdpr_requests"):
        filas = bind.execute(sa.text(
            "SELECT id, organization_id, subject_ref, request_type, status, requestor_id, notes, created_at, "
            "deadline, completed_at FROM gdpr_requests WHERE subject_ref IS NOT NULL")).fetchall()
        por_empresa: dict = {}
        for f in filas:
            por_empresa.setdefault(f[1], {})[f[0]] = {
                "id": f[0], "subject_id": f[2], "request_type": f[3], "status": f[4], "requester_user_id": f[5],
                "notes": f[6], "created_at": str(f[7]) if f[7] else None,
                "deadline": f[8].isoformat() if isinstance(f[8], (date, datetime)) else f[8],
                "resolved_at": str(f[9]) if f[9] else None, "resolution_notes": None, "export_data": None}
        for org, bloque in por_empresa.items():
            bind.execute(sa.text("INSERT INTO app_settings (id, key, organization_id, value) VALUES (:i, :k, :o, :v)"),
                         {"i": str(uuid.uuid4()), "k": CLAVE_BLOQUE, "o": org, "v": json.dumps(bloque)})
        bind.execute(sa.text("DELETE FROM gdpr_requests WHERE subject_ref IS NOT NULL"))
        if "rgpd_limitaciones" in tablas:
            op.drop_table("rgpd_limitaciones")
        with op.batch_alter_table("gdpr_requests") as batch:
            batch.drop_column("subject_ref")
    elif "rgpd_limitaciones" in tablas:
        op.drop_table("rgpd_limitaciones")
