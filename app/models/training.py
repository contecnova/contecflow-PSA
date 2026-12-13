"""Módulo de formación y certificaciones.

PENDIENTE 76, bloque 7 (migración 340, docs/portal/FORMACION_DEL_PORTAL.md): el mismo catálogo sirve también a los
clientes del portal. `Course.destinatario` dice a quién va (`interno` o `portal`); un curso del portal lleva tipo de
contenido, idioma, nivel, etiquetas, versión, caducidad, circuito de publicación con aprobación (borrador → aprobado →
publicado) y su contenido en el almacén (`s3_service`, solo la clave). La inscripción y el certificado admiten como
titular a un usuario del portal (`client_user_id`) en vez de una persona de la plantilla (`user_id`): uno de los dos.
"""
import uuid
import enum
from sqlalchemy import JSON, Column, Integer, String, Text, Float, Boolean, ForeignKey, Date, UniqueConstraint
from sqlalchemy import DateTime, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base
from app.models.fichas import Ficha
from app.models.money import Money

DESTINATARIOS_DE_CURSO = ("interno", "portal")
TIPOS_DE_CONTENIDO = ("curso", "documento", "presentacion", "video", "enlace", "cuestionario", "ruta")
ESTADOS_DE_PUBLICACION = ("borrador", "aprobado", "publicado", "retirado")
NIVELES_DE_CURSO = ("basico", "intermedio", "avanzado")


class CourseStatus(str, enum.Enum):
    planned    = "planned"
    in_progress = "in_progress"
    completed  = "completed"
    cancelled  = "cancelled"


class Course(Base):
    """Curso o formación del catálogo."""
    __tablename__ = "training_courses"
    __ficha__ = Ficha("curso", "formacion.gestionar", ruta="/formacion-portal?curso={id}", codigo="codigo",
                      nombre="title")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_training_courses_codigo"),)
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    title       = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    provider    = Column(String(200), nullable=True)
    category    = Column(String(100), nullable=True)   # técnico, soft, idioma…
    duration_h  = Column(Float, nullable=True)
    url         = Column(String(500), nullable=True)
    cost        = Column(Money, nullable=True)
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    # ── Portal (PENDIENTE 76, bloque 7) ──
    codigo = Column(String(30), nullable=True)                    # CUR-0001 (los del portal; los internos, opcional)
    destinatario = Column(String(10), nullable=False, default="interno", server_default="interno", index=True)
    tipo_contenido = Column(String(20), nullable=False, default="curso", server_default="curso")
    idioma = Column(String(5), nullable=True)
    nivel = Column(String(20), nullable=True)
    etiquetas = Column(JSON, nullable=True)
    version = Column(Integer, nullable=False, default=1, server_default="1")
    caduca_el = Column(Date, nullable=True)
    estado_publicacion = Column(String(12), nullable=False, default="publicado", server_default="publicado",
                                index=True)
    contenido_clave = Column(String(500), nullable=True)          # clave en el almacén (s3_service)
    contenido_nombre = Column(String(255), nullable=True)
    contenido_mime = Column(String(120), nullable=True)
    contenido_sha256 = Column(String(64), nullable=True)
    cuestionario = Column(JSON, nullable=True)                    # {"preguntas": [{texto, opciones, correcta}]}
    ruta = Column(JSON, nullable=True)                            # códigos de los cursos de la ruta, en orden
    con_certificado = Column(Boolean, nullable=False, default=False, server_default="0")
    validez_meses = Column(Integer, nullable=True)
    creado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    aprobado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    aprobado_at = Column(DateTime(timezone=True), nullable=True)
    publicado_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=True, onupdate=func.now())
    enrollments = relationship("CourseEnrollment", back_populates="course",
                               cascade="all, delete-orphan")


class CourseEnrollment(Base):
    """Inscripción de un usuario a un curso."""
    __tablename__ = "training_enrollments"
    __table_args__ = (UniqueConstraint("course_id", "client_user_id", name="uq_training_enrollments_portal"),)
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    course_id   = Column(String(36), ForeignKey("training_courses.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    user_id     = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=True, index=True)       # PENDIENTE 76: o un usuario del portal
    status      = Column(Enum(CourseStatus), default=CourseStatus.planned)
    start_date  = Column(Date, nullable=True)
    end_date    = Column(Date, nullable=True)
    score       = Column(Float, nullable=True)
    notes       = Column(Text, nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    # ── Portal (PENDIENTE 76, bloque 7): avance de un usuario del portal (dato personal) ──
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=True, index=True)
    client_id = Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=True, index=True)
    asignacion_id = Column(String(36), ForeignKey("portal_formacion_asignaciones.id", ondelete="SET NULL"),
                           nullable=True, index=True)
    obligatoria = Column(Boolean, nullable=False, default=False, server_default="0")
    plazo = Column(Date, nullable=True)
    avance_pct = Column(Integer, nullable=False, default=0, server_default="0")
    posicion = Column(JSON, nullable=True)                        # dónde se quedó en el visor (página, segundo)
    intentos = Column(Integer, nullable=False, default=0, server_default="0")
    completado_at = Column(DateTime(timezone=True), nullable=True)
    recordado_at = Column(DateTime(timezone=True), nullable=True)
    ultima_actividad_at = Column(DateTime(timezone=True), nullable=True)
    course      = relationship("Course", back_populates="enrollments")
    user        = relationship("User", foreign_keys=[user_id])


class Certification(Base):
    """Certificación obtenida por un usuario."""
    __tablename__ = "user_certifications"
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    user_id     = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=True, index=True)       # PENDIENTE 76: o un usuario del portal
    name        = Column(String(300), nullable=False)
    issuer      = Column(String(200), nullable=True)
    cert_id     = Column(String(200), nullable=True)   # número/ID del certificado
    obtained_at = Column(Date, nullable=True)
    expires_at  = Column(Date, nullable=True)
    url         = Column(String(500), nullable=True)
    notes       = Column(Text, nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    # ── Portal (PENDIENTE 76, bloque 7): certificado emitido a un usuario del portal ──
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=True, index=True)
    client_id = Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=True, index=True)
    course_id = Column(String(36), ForeignKey("training_courses.id", ondelete="SET NULL"), nullable=True, index=True)
    pdf_clave = Column(String(500), nullable=True)                # clave del PDF en el almacén (s3_service)
    pdf_sha256 = Column(String(64), nullable=True)
    user        = relationship("User", foreign_keys=[user_id])
