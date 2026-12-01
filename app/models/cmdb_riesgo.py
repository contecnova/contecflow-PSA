"""Índice de riesgo y gestión de vulnerabilidades (22-11-2026, rev. 194).

Diseño: `docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md`, §11. Lógica:
`app/services/cmdb_software/riesgo/`.

- `sw_risk_snapshots`: histórico diario del índice por ámbito.
- `sw_compensating_controls`: controles compensatorios sobre hallazgos.
- `sw_exploit_events`: intentos de explotación importados (SIEM/EDR/IPS).
- (`sw_saved_views` se fundió en `saved_filters` el 30-11-2026: D-20, migración 229.)
- Avisos ya mandados (sin repetir): `RiskAlertLog`, filas `canal = "aviso_riesgo_sw"` de la bandeja
  común `notifications` desde el 01-12-2026 (D-28 resto, migración 252; antes `sw_risk_alert_log`).

Columnas nuevas en tablas de la rev. 190 (en `app/models/cmdb_software.py`):
`sw_config.risk_settings`, `sw_findings.detected_by`, `exploit_attempts`,
`last_exploit_at`, `risk_points` y `sw_instances.exposure_source`.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import synonym
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.avisos import Aviso


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _usuario():
    return Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)


class RiskSnapshot(Base):
    """Foto diaria del índice de un ámbito (recalcular el mismo día sustituye)."""
    __tablename__ = "sw_risk_snapshots"
    __table_args__ = (UniqueConstraint("organization_id", "scope_type", "scope_id", "day",
                                       name="uq_sw_risk_snapshots_scope_day"),)

    id = _id()
    organization_id = _org()
    #: org | client | service | machine | application
    scope_type = Column(String(12), nullable=False, index=True)
    scope_id = Column(String(36), nullable=False, default="", server_default="", index=True)   # "" en org
    day = Column(Date, nullable=False, index=True)
    score = Column(Float, nullable=False, default=0)
    accepted_score = Column(Float, nullable=False, default=0)
    factors = Column(Text, nullable=True)     # JSON {factor: {score, points}}
    counts = Column(Text, nullable=True)      # JSON
    computed_at = Column(DateTime(timezone=True), server_default=func.now())


class CompensatingControl(Base):
    """Control que mitiga un hallazgo sin cerrarlo (baja su riesgo y su prioridad)."""
    __tablename__ = "sw_compensating_controls"

    id = _id()
    organization_id = _org()
    finding_id = Column(String(36), ForeignKey("sw_findings.id", ondelete="CASCADE"), nullable=False, index=True)
    #: waf | ips | virtual_patch | isolation | edr | segmentation | other
    control_type = Column(String(20), nullable=False)
    description = Column(Text, nullable=False)
    evidence = Column(Text, nullable=True)
    reduction = Column(Float, nullable=False, default=0.5)
    expires_at = Column(Date, nullable=False, index=True)
    status = Column(String(10), nullable=False, default="active", index=True)   # active | expired | revoked
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    revoked_by = _usuario()
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revoke_reason = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ExploitEvent(Base):
    """Intento de explotación visto por un SIEM, EDR o IPS."""
    __tablename__ = "sw_exploit_events"
    __table_args__ = (UniqueConstraint("organization_id", "source", "external_id", name="uq_sw_exploit_events_ext"),)

    id = _id()
    organization_id = _org()
    source = Column(String(30), nullable=False, default="file")
    external_id = Column(String(200), nullable=False)
    vuln_id = Column(String(80), nullable=True, index=True)
    ci_id = Column(String(36), ForeignKey("sd_configuration_items.id", ondelete="SET NULL"), nullable=True, index=True)
    host = Column(String(255), nullable=True)
    ip = Column(String(45), nullable=True)
    observed_at = Column(DateTime(timezone=True), nullable=False, index=True)
    action = Column(String(10), nullable=False, default="detected")   # blocked | detected | allowed
    count = Column(Integer, nullable=False, default=1)
    finding_id = Column(String(36), ForeignKey("sw_findings.id", ondelete="SET NULL"), nullable=True, index=True)
    details = Column(Text, nullable=True)
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# `SavedVulnView` (`sw_saved_views`) ya no existe: D-20, migración 229. Las vistas de la lista
# de vulnerabilidades son `SavedFilter` (`saved_filters`) con `entity_type = "cmdb_software"`.


class RiskAlertLog(Aviso):
    """Aviso de riesgo ya mandado: no se repite el mismo (`kind` + `key`).

    D-28 resto (01-12-2026, migración 252): fila `canal = "aviso_riesgo_sw"` de la bandeja común
    `notifications` (`app/models/avisos.py`). Antes, tabla propia `sw_risk_alert_log` (mismos ids).
    La restricción única de siempre (empresa, tipo, clave) es `uq_notifications_clave_unica` sobre
    `clave_unica` = `<kind>:<alert_key>`.
    """
    __mapper_args__ = {"polymorphic_identity": "aviso_riesgo_sw"}

    kind = synonym("subtipo")
    alert_key = synonym("clave_dedup")
    recipients = synonym("contador")
    summary = synonym("body")
    sent_at = synonym("enviado_en")

    def __init__(self, **kw):
        kw.setdefault("recipients", 0)
        kw.setdefault("sent_at", datetime.now(timezone.utc))
        kw.setdefault("enviada", True)
        if kw.get("kind") and kw.get("alert_key"):
            kw.setdefault("clave_unica", f"{kw['kind']}:{kw['alert_key']}"[:255])
        super().__init__(**kw)
