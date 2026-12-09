"""Índice de conocimiento común (F2 del gestor documental, migración 224, docs/DOCUMENTOS.md §15-§24).

Tres tablas, todas con `organization_id` NOT NULL (RLS por `app/db/rls.py`):

- `conocimiento_fragmentos`: los trozos de texto de cada fuente (hoy `documento`; KB, wiki,
  lecciones y cuaderno con el permiso de su dueño entran en F4) con su origen exacto para la cita
  (fuente, versión, página, párrafo, hoja; segundos en F5) y su vector. **Dos columnas viven
  fuera del modelo a propósito** (como `sd_kb_articles.embedding_vec`): `tsv` (tsvector
  generado, solo PostgreSQL) y `embedding_vec` (pgvector, solo si la extensión existe). Así
  una base sin ellas (SQLite, Postgres sin pgvector) sigue funcionando con el mismo ORM.
- `conocimiento_indexados`: el estado del indexado por fuente (pendiente, indexado, sin texto,
  fallido), con intentos y error, para el reintento y la salud del índice.
- `conocimiento_preguntas`: cada búsqueda con IA y cada pregunta con sus citas (canal pantalla,
  nexus, mcp, service_desk; portal en F5). La pregunta se guarda ya redactada por la
  gobernanza de IA; la auditoría encadenada solo lleva su huella.
"""
from __future__ import annotations

import uuid

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class ConocimientoFragmento(Base):
    __tablename__ = "conocimiento_fragmentos"
    __table_args__ = (
        Index("ix_conocimiento_fragmentos_fuente", "organization_id", "fuente", "fuente_id"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    fuente = Column(String(20), nullable=False)                 # documento | kb | wiki | leccion | cuaderno
    fuente_id = Column(String(36), nullable=False)
    version_id = Column(String(36), nullable=True, index=True)  # documento: document_versions.id
    version_num = Column(Integer, nullable=True)
    orden = Column(Integer, nullable=False, default=0)
    titulo = Column(String(255), nullable=True)                 # título de la fuente al indexar (para la cita)
    texto = Column(Text, nullable=False)
    pagina = Column(Integer, nullable=True)                     # PDF y diapositivas (1..n)
    parrafo = Column(Integer, nullable=True)                    # párrafo (Word, texto) o fila (hoja)
    hoja = Column(String(120), nullable=True)                   # hoja de cálculo
    segundo_ini = Column(Float, nullable=True)                  # F5: medios transcritos
    segundo_fin = Column(Float, nullable=True)
    clasificacion = Column(String(20), nullable=True)           # copia informativa; la efectiva se calcula al usar
    idioma = Column(String(10), nullable=True)
    huella = Column(String(64), nullable=True)                  # SHA-256 del texto del fragmento
    embedding = Column(Text, nullable=True)                     # JSON; también para rellenar pgvector al activarlo
    modelo_vector = Column(String(200), nullable=True)          # «local:<modelo>» o «ia:<proveedor>:<modelo>»
    retirado_en = Column(DateTime(timezone=True), nullable=True)  # sustituido pero bajo bloqueo legal
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ConocimientoIndexado(Base):
    __tablename__ = "conocimiento_indexados"
    __table_args__ = (
        UniqueConstraint("organization_id", "fuente", "fuente_id", name="uq_conocimiento_indexados_fuente"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    fuente = Column(String(20), nullable=False)
    fuente_id = Column(String(36), nullable=False)
    version_id = Column(String(36), nullable=True)
    estado = Column(String(20), nullable=False, default="pendiente", index=True)  # pendiente|indexado|sin_texto|fallido
    intentos = Column(Integer, nullable=False, default=0)
    error = Column(String(500), nullable=True)
    fragmentos = Column(Integer, nullable=False, default=0)
    extractor = Column(String(40), nullable=True)
    huella = Column(String(64), nullable=True)                  # huella del texto completo indexado
    modelo_vector = Column(String(200), nullable=True)
    indexado_en = Column(DateTime(timezone=True), nullable=True)
    # PENDIENTE 50 (migración 282): imágenes analizadas, descritas y con vector, proveedor de visión, filas de tablas
    # y datos personales detectados por tipo (solo conteos, nunca valores).
    analisis = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ConocimientoPregunta(Base):
    __tablename__ = "conocimiento_preguntas"

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # F5 (migración 228): pregunta de un usuario del portal de clientes (canal `portal`; `user_id` vacío).
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="SET NULL"), nullable=True, index=True)
    canal = Column(String(20), nullable=False, default="pantalla")   # pantalla | nexus | mcp | service_desk | portal
    pregunta = Column(Text, nullable=True)                            # redactada por la gobernanza de IA
    pregunta_huella = Column(String(64), nullable=True)
    idioma = Column(String(10), nullable=True)
    respuesta = Column(Text, nullable=True)
    citas = Column(JSON, nullable=True)                               # [{n, fuente, fuente_id, version_id, pagina, ...}]
    modo = Column(String(20), nullable=True)                          # generada | local | extractos | abstencion
    abstencion = Column(Boolean, nullable=False, default=False)
    busqueda = Column(String(20), nullable=True)                      # hibrida | texto (degradada)
    proveedor = Column(String(100), nullable=True)
    clasificacion_max = Column(String(20), nullable=True)
    ms = Column(Integer, nullable=True)
    valoracion = Column(Integer, nullable=True)                       # -1 / 1 (F4: POST …/valorar)
    valoracion_comentario = Column(Text, nullable=True)               # F4, migración 226
    valorada_en = Column(DateTime(timezone=True), nullable=True)      # F4, migración 226
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class DocumentoTranscripcion(Base):
    """Transcripción propia (STT) de una versión de vídeo o audio del gestor (F5, migración 228, D11).

    Estado visible: `pendiente` (en cola), `en_curso`, `hecha`, `sin_proveedor` (no hay STT local y el
    documento pasa del tope de la IA externa, o no hay ningún STT: queda pendiente con estado visible),
    `fallida` (tras `CONOCIMIENTO_REINTENTOS_MAX`). `segmentos` = `[{ini, fin, texto}]` en segundos.
    Contiene voz de personas: **dato personal** (RGPD en `conocimiento/medios.py`); sigue a su documento
    (retención y bloqueo legal del tipo `documentos_transcripciones`)."""
    __tablename__ = "documentos_transcripciones"
    __table_args__ = (
        UniqueConstraint("organization_id", "version_id", name="uq_documentos_transcripciones_org_version"),
        Index("ix_documentos_transcripciones_org_estado", "organization_id", "estado"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    documento_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    version_id = Column(String(36), ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False)
    estado = Column(String(20), nullable=False, default="pendiente")
    proveedor = Column(String(100), nullable=True)
    local = Column(Boolean, nullable=False, default=False)
    idioma = Column(String(10), nullable=True)
    duracion_s = Column(Float, nullable=True)
    segmentos = Column(JSON, nullable=True)
    aproximada = Column(Boolean, nullable=False, default=False)   # tiempos repartidos (el STT no dio segundos)
    intentos = Column(Integer, nullable=False, default=0)
    error = Column(String(500), nullable=True)
    solicitada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
