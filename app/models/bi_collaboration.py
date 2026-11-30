from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class DashboardComment(Base):
    __tablename__ = "dashboard_comments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    dashboard_key = Column(String(120), nullable=False, index=True)
    widget_id = Column(String(120), nullable=False, index=True)
    message = Column(Text, nullable=False)
    author_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    author_name = Column(String(255), nullable=True)
    resolved = Column(Boolean, nullable=False, server_default="false")
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolved_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    author = relationship("User", foreign_keys=[author_id])


class DashboardVersion(Base):
    __tablename__ = "dashboard_versions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    dashboard_key = Column(String(120), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    config = Column(Text, nullable=False)
    change_log = Column(String(500), nullable=True)
    created_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_name = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "dashboard_key", "version", name="uq_dashboard_version_org_key_ver"),
    )

    created_by = relationship("User", foreign_keys=[created_by_id])


class DashboardShare(Base):
    __tablename__ = "dashboard_shares"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    dashboard_key = Column(String(120), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user_name = Column(String(255), nullable=True)
    permission = Column(String(20), nullable=False, index=True)
    shared_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    shared_by_name = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "dashboard_key", "user_id", name="uq_dashboard_share_org_key_user"),
    )

    shared_by = relationship("User", foreign_keys=[shared_by_id])
    user = relationship("User", foreign_keys=[user_id])


# D-28 (DUPLICADOS.md, 30-11-2026, migración 232): `DashboardNotification` (`dashboard_notifications`)
# se retiró. Los avisos de un panel a una persona van a la bandeja común (`notifications`,
# `resource = "bi_dashboard.<evento>"`, `resource_id` = clave del panel):
# `bi_collaboration_service._comun._emit_dashboard_notification`.
