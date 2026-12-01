"""Motor analítico: capa semántica, métricas certificadas, preguntas y recibos (29-11-2026, migración 215).

Docs: docs/MOTOR_ANALITICO.md (manual técnico) y docs/propuestas/MOTOR_ANALITICO.md (plan).

Diez tablas, todas con `organization_id` NOT NULL (la RLS la aplica `env.py` tras el
`upgrade`) y con los únicos por empresa (`organization_id` delante):

- Capa semántica (configuración por empresa, sembrada desde `app/data/analitica/*.yaml`,
  editable; no se retiene): `analitica_entidades`, `analitica_columnas`,
  `analitica_relaciones`, `analitica_glosario` y `analitica_metricas`.
- Uso (datos personales: retención, bloqueo legal y RGPD): `analitica_conversaciones`,
  `analitica_preguntas`, `analitica_recibos`, `analitica_ejemplos` y
  `analitica_valoraciones`.

Los textos para personas van en JSON por idioma (`{"es": ..., "en": ..., "zh": ...}`) en
columnas `*_i18n`; las listas y mapas también en texto JSON (igual en SQLite y Postgres).

`analitica_entidades` guarda además el estado de la carga del almacén DuckDB POR EMPRESA
(`almacen_*`): es lo que lee el enrutador (D1) y el panel de frescura sin abrir el fichero.
"""
from __future__ import annotations

import uuid

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func,
)

from app.db.base import Base
from app.models.money import Rate

#: Sensibilidad de una columna: quién la ve (docs/MOTOR_ANALITICO.md §5).
SENSIBILIDADES = ("publica", "interna", "personal", "salarial")
#: Tipos de columna de la capa semántica (y del almacén).
TIPOS_DE_COLUMNA = ("texto", "numero", "entero", "fecha", "fecha_hora", "booleano")
#: De dónde sale una fila de la capa semántica: la semilla de producto o la empresa.
ORIGENES = ("semilla", "empresa")
#: Tipos de métrica.
TIPOS_DE_METRICA = ("declarativa", "calculada")
#: Estados de una métrica.
ESTADOS_DE_METRICA = ("borrador", "certificada", "retirada")
#: Canales por los que llega una pregunta.
CANALES = ("pantalla", "nexus", "mcp", "informe", "api")
#: Estados de una pregunta.
ESTADOS_DE_PREGUNTA = ("ok", "vacio", "aclarar", "error", "rechazada")
#: Motores de ejecución (D1).
MOTORES = ("postgres", "duckdb", "sqlite")
#: Tipos de ejemplo del banco.
TIPOS_DE_EJEMPLO = ("validada", "correccion", "certificada")

_TZ = DateTime(timezone=True)


def _id() -> str:
    return str(uuid.uuid4())


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


class AnaliticaEntidad(Base):
    __tablename__ = "analitica_entidades"
    __table_args__ = (UniqueConstraint("organization_id", "clave", name="uq_analitica_entidad_clave"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    clave = Column(String(60), nullable=False, index=True)
    vista = Column(String(80), nullable=False)
    etiqueta_i18n = Column(Text, nullable=True)
    descripcion_i18n = Column(Text, nullable=True)
    columna_fecha = Column(String(80), nullable=True)
    columna_proyecto = Column(String(80), nullable=True)
    columna_usuario = Column(String(80), nullable=True)
    activa = Column(Boolean, nullable=False, default=True)
    origen = Column(String(20), nullable=False, default="semilla")
    version_semilla = Column(Integer, nullable=True)
    # Estado de la carga del almacén DuckDB de la empresa para esta entidad (D1).
    almacen_estado = Column(String(20), nullable=True)          # ok | error | cargando
    almacen_cargado_en = Column(_TZ, nullable=True)             # última carga (incremental o completa)
    almacen_completa_en = Column(_TZ, nullable=True)            # última carga completa
    almacen_marca = Column(String(40), nullable=True)           # marca incremental (fecha ISO)
    almacen_filas = Column(Integer, nullable=True)
    almacen_error = Column(Text, nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)
    updated_at = Column(_TZ, server_default=func.now(), onupdate=func.now(), nullable=True)


class AnaliticaColumna(Base):
    __tablename__ = "analitica_columnas"
    __table_args__ = (UniqueConstraint("organization_id", "entidad_id", "columna", name="uq_analitica_columna"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    entidad_id = Column(String(36), ForeignKey("analitica_entidades.id", ondelete="CASCADE"), nullable=False,
                        index=True)
    columna = Column(String(80), nullable=False)
    tipo = Column(String(20), nullable=False, default="texto")
    etiqueta_i18n = Column(Text, nullable=True)
    descripcion_i18n = Column(Text, nullable=True)
    value_map = Column(Text, nullable=True)
    unidad = Column(String(30), nullable=True)
    sinonimos = Column(Text, nullable=True)
    sensibilidad = Column(String(20), nullable=False, default="interna")
    capacidad_requerida = Column(String(80), nullable=True)
    visible = Column(Boolean, nullable=False, default=True)
    valores_perfilados = Column(Text, nullable=True)
    perfilado_en = Column(_TZ, nullable=True)
    origen = Column(String(20), nullable=False, default="semilla")
    created_at = Column(_TZ, server_default=func.now(), nullable=False)
    updated_at = Column(_TZ, server_default=func.now(), onupdate=func.now(), nullable=True)


class AnaliticaRelacion(Base):
    __tablename__ = "analitica_relaciones"
    __table_args__ = (UniqueConstraint("organization_id", "entidad_origen_id", "columna_origen", "entidad_destino_id",
                                       name="uq_analitica_relacion"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    entidad_origen_id = Column(String(36), ForeignKey("analitica_entidades.id", ondelete="CASCADE"), nullable=False,
                               index=True)
    columna_origen = Column(String(80), nullable=False)
    entidad_destino_id = Column(String(36), ForeignKey("analitica_entidades.id", ondelete="CASCADE"), nullable=False,
                                index=True)
    columna_destino = Column(String(80), nullable=False)
    cardinalidad = Column(String(10), nullable=False, default="n:1")
    admite_nulos = Column(Boolean, nullable=False, default=True)
    origen = Column(String(20), nullable=False, default="fk")   # fk | medida | manual
    activa = Column(Boolean, nullable=False, default=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)


class AnaliticaGlosario(Base):
    __tablename__ = "analitica_glosario"
    __table_args__ = (UniqueConstraint("organization_id", "termino", name="uq_analitica_glosario_termino"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    termino = Column(String(200), nullable=False)
    definicion_i18n = Column(Text, nullable=True)
    alias = Column(Text, nullable=True)
    entidad_id = Column(String(36), ForeignKey("analitica_entidades.id", ondelete="SET NULL"), nullable=True,
                        index=True)
    metrica_clave = Column(String(80), nullable=True)
    origen = Column(String(20), nullable=False, default="semilla")
    created_at = Column(_TZ, server_default=func.now(), nullable=False)
    updated_at = Column(_TZ, server_default=func.now(), onupdate=func.now(), nullable=True)


class AnaliticaMetrica(Base):
    __tablename__ = "analitica_metricas"
    __table_args__ = (UniqueConstraint("organization_id", "clave", name="uq_analitica_metrica_clave"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    clave = Column(String(80), nullable=False, index=True)
    etiqueta_i18n = Column(Text, nullable=True)
    descripcion_i18n = Column(Text, nullable=True)
    categoria = Column(String(60), nullable=True, index=True)
    tipo = Column(String(20), nullable=False, default="declarativa")
    expresion = Column(Text, nullable=True)
    entidad_base = Column(String(60), nullable=True)
    dimensiones = Column(Text, nullable=True)
    filtros_defecto = Column(Text, nullable=True)
    grano = Column(String(20), nullable=True)
    grafico_defecto = Column(String(30), nullable=True)
    handler = Column(String(80), nullable=True)
    #: F5 (migración 219): capacidad extra para consultarla (datos salariales o personales), además de
    #: `analitica.metricas`. Viene de la semilla; sin ella no se lista ni se consulta.
    capacidad_requerida = Column(String(80), nullable=True)
    estado = Column(String(20), nullable=False, default="borrador", index=True)
    version = Column(String(32), nullable=True)
    validada_en = Column(_TZ, nullable=True)
    validada_version = Column(String(32), nullable=True)
    certificada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    certificada_en = Column(_TZ, nullable=True)
    retirada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    retirada_en = Column(_TZ, nullable=True)
    propietario_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    creada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    origen = Column(String(20), nullable=False, default="semilla")
    version_semilla = Column(Integer, nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)
    updated_at = Column(_TZ, server_default=func.now(), onupdate=func.now(), nullable=True)


class AnaliticaConversacion(Base):
    __tablename__ = "analitica_conversaciones"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    #: NULL tras la supresión RGPD de la persona (se anonimiza, no se borra si hay bloqueo).
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    titulo = Column(String(200), nullable=False, default="")
    canal = Column(String(20), nullable=False, default="pantalla")
    idioma = Column(String(10), nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)
    updated_at = Column(_TZ, server_default=func.now(), nullable=True, index=True)


class AnaliticaPregunta(Base):
    """Una pregunta o consulta al motor y su resultado: la fila de auditoría (§GRC)."""
    __tablename__ = "analitica_preguntas"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    conversacion_id = Column(String(36), ForeignKey("analitica_conversaciones.id", ondelete="CASCADE"),
                             nullable=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    canal = Column(String(20), nullable=False, default="api")
    pregunta = Column(Text, nullable=False)
    modo = Column(String(20), nullable=False, default="metric")     # metric | sql | calculada | explain
    plan = Column(Text, nullable=True)
    sql = Column(Text, nullable=True)
    metrica_clave = Column(String(80), nullable=True, index=True)
    metrica_version = Column(String(32), nullable=True)
    motor = Column(String(20), nullable=True)
    motivo_motor = Column(String(80), nullable=True)
    frescura = Column(_TZ, nullable=True)
    alcance = Column(Text, nullable=True)
    filas = Column(Integer, nullable=True)
    estado = Column(String(20), nullable=False, default="ok", index=True)
    motivo_rechazo = Column(Text, nullable=True)
    #: F2: texto de la respuesta del turno (o de la aclaración, o el código del error). Solo la
    #: fila FINAL de cada pregunta en lenguaje natural lo lleva: es la que cuenta para el límite
    #: por minuto y la que pinta el historial. NULL en rechazos y filas auxiliares.
    respuesta = Column(Text, nullable=True)
    verificacion = Column(Text, nullable=True)
    confianza = Column(Float, nullable=True)
    grafico = Column(Text, nullable=True)
    tokens = Column(Integer, nullable=True)
    # 01-12-2026 (migración 259): dólares de IA de la pregunta, en `Rate` como `ai_usage_logs.cost_usd`.
    coste = Column(Rate, nullable=True)
    ms = Column(Integer, nullable=True)
    recibo_id = Column(String(36), nullable=True, index=True)
    idioma = Column(String(10), nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False, index=True)


class AnaliticaRecibo(Base):
    """Recibo firmado (Ed25519) de una respuesta. Lleva la HUELLA de los datos, nunca filas."""
    __tablename__ = "analitica_recibos"
    __table_args__ = (UniqueConstraint("organization_id", "pregunta_id", name="uq_analitica_recibo_pregunta"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    pregunta_id = Column(String(36), ForeignKey("analitica_preguntas.id", ondelete="CASCADE"), nullable=False,
                         index=True)
    payload = Column(Text, nullable=False)
    firma = Column(Text, nullable=True)
    kid = Column(String(32), nullable=True)
    formato = Column(Integer, nullable=False, default=1)
    huella_datos = Column(String(64), nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)


class AnaliticaEjemplo(Base):
    __tablename__ = "analitica_ejemplos"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    pregunta = Column(Text, nullable=False)
    pregunta_norm = Column(String(500), nullable=False, index=True)
    plan = Column(Text, nullable=True)
    sql = Column(Text, nullable=True)
    tipo = Column(String(20), nullable=False, default="validada")
    validada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    activa = Column(Boolean, nullable=False, default=True)
    #: `motor` (nacido aquí) o `ask_data` (migrado del banco anterior: su SQL era del OLAP
    #: viejo y entra INACTIVO hasta que alguien lo revise).
    origen = Column(String(20), nullable=False, default="motor")
    usos = Column(Integer, nullable=False, default=0)
    ultimo_uso_en = Column(_TZ, nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)


class AnaliticaValoracion(Base):
    __tablename__ = "analitica_valoraciones"
    __table_args__ = (UniqueConstraint("organization_id", "pregunta_id", "user_id", name="uq_analitica_valoracion"),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    pregunta_id = Column(String(36), ForeignKey("analitica_preguntas.id", ondelete="CASCADE"), nullable=False,
                         index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    valor = Column(Integer, nullable=False)
    comentario = Column(Text, nullable=True)
    created_at = Column(_TZ, server_default=func.now(), nullable=False)
