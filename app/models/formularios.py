"""Motor de formularios COMÚN (`frm_*`, migración 225, 30-11-2026; decisión D3).

Docs: docs/AUDITORIAS.md (manual técnico: modelo de datos y migración) y
docs/propuestas/AUDITORIAS.md §4.2. Es el motor del que salen las auditorías y al
que, en la fase F7, pasan los otros cinco formularios del sistema (públicos,
criterios PIR, checklist de actas ALM, riesgo de proveedor y preguntas de
desempeño). Por eso no lleva nada propio de auditorías salvo el `uso`.

Todas las tablas llevan `organization_id` NOT NULL (RLS por `env.py`) y sus únicos
empiezan por la empresa. Los textos van por idioma en JSON (`{"es": …, "en": …,
"zh": …}`); nada fijo en el código salvo los tipos de pregunta (`TIPOS_DE_PREGUNTA`).

- `frm_plantillas`: cabecera (clave, nombres, uso, estado, versión vigente).
- `frm_versiones`: versión; al publicarse es INMUTABLE (huella SHA-256 del contenido).
  Una ejecución apunta siempre a la versión con la que se hizo.
- `frm_secciones`: secciones de una versión (orden, títulos, peso, `visible_si`).
- `frm_preguntas`: preguntas de una versión (o de un banco): tipo, textos, imagen del
  estándar, obligatoria, crítica, peso, opciones con puntos, N/A, evidencia exigida,
  lógica `visible_si` / `obligatoria_si`, tolerancias, control común, niveles LPA.
- `frm_bancos`: bancos de preguntas (LPA y selección aleatoria).
- `frm_envios` (F7, migración 241): las respuestas de los formularios de los OTROS módulos (PIR,
  evaluaciones de desempeño, actas de ALM, formularios públicos y campos dinámicos del Service
  Desk), una fila por registro del módulo (`origen_tipo` + `origen_id`) con la versión con la que se
  respondió y el resultado de `evaluar`. Las auditorías siguen con `aud_respuestas` (por pregunta,
  con evidencias e idempotencia).
"""
import uuid

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.sql import func

from app.db.base import Base

#: Tipos de pregunta que el motor sabe validar y puntuar (F1: `formularios/evaluar.py`).
TIPOS_DE_PREGUNTA = (
    "ok_nok_na", "si_no_na", "escala", "opcion_unica", "opcion_multiple", "numero", "texto_corto", "texto_largo",
    "fecha", "foto", "adjunto", "firma", "ubicacion", "codigo", "usuario", "muestreo", "instruccion",
)
#: Evidencia que puede exigir una pregunta.
EVIDENCIAS = ("ninguna", "foto", "adjunto", "firma", "comentario")
#: Usos de una plantilla. F7 (30-11-2026): `pir`, `desempeno`, `acta`, `publico` y `service_desk` son
#: los formularios de otros módulos; sus plantillas las mantiene su módulo (no salen en la biblioteca
#: de Auditorías, `USOS_DE_MODULO`).
USOS = ("auditoria", "pir", "acta", "riesgo_proveedor", "encuesta", "publico", "desempeno", "service_desk")
USOS_DE_MODULO = ("pir", "desempeno", "acta", "publico", "service_desk")
#: Qué es cada envío (`frm_envios.origen_tipo`): el registro del módulo al que pertenecen las respuestas.
ORIGENES_DE_ENVIO = ("pir_revision", "evaluacion_desempeno", "acta_alm", "envio_publico", "ticket")
ESTADOS_PLANTILLA = ("borrador", "publicada", "retirada")
ESTADOS_VERSION = ("borrador", "publicada", "retirada")


def _id() -> str:
    return str(uuid.uuid4())


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _usuario():
    return Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)


class FrmPlantilla(Base):
    __tablename__ = "frm_plantillas"
    __table_args__ = (Index("uq_frm_plantillas_org_clave", "organization_id", "clave", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    clave = Column(String(80), nullable=False)
    nombres = Column(JSON, nullable=False)                     # {es, en, zh}
    descripciones = Column(JSON, nullable=True)
    uso = Column(String(30), nullable=False, default="auditoria", index=True)
    familia = Column(String(30), nullable=True)                # familia de auditoría sugerida (aud_tipos.familia)
    estado = Column(String(15), nullable=False, default="borrador", index=True)
    version_vigente = Column(Integer, nullable=True)           # número de la versión publicada vigente
    sembrada = Column(Boolean, nullable=False, default=False)  # viene de app/data/auditorias/plantillas
    editada = Column(Boolean, nullable=False, default=False)   # la empresa la tocó: la siembra no la pisa
    huella_semilla = Column(String(64), nullable=True)
    autor_id = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class FrmVersion(Base):
    __tablename__ = "frm_versiones"
    __table_args__ = (Index("uq_frm_versiones_org_plantilla_numero", "organization_id", "plantilla_id", "numero",
                            unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    plantilla_id = Column(String(36), ForeignKey("frm_plantillas.id", ondelete="CASCADE"), nullable=False,
                          index=True)
    numero = Column(Integer, nullable=False)
    estado = Column(String(15), nullable=False, default="borrador")
    idiomas = Column(JSON, nullable=True)                      # ["es", "en", "zh"]
    huella = Column(String(64), nullable=True)                 # SHA-256 del contenido al publicar
    notas_cambio = Column(Text, nullable=True)
    publicada_por = _usuario()
    publicada_en = Column(DateTime(timezone=True), nullable=True)
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class FrmBanco(Base):
    __tablename__ = "frm_bancos"
    __table_args__ = (Index("uq_frm_bancos_org_clave", "organization_id", "clave", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    clave = Column(String(80), nullable=False)
    nombres = Column(JSON, nullable=False)
    descripciones = Column(JSON, nullable=True)
    activo = Column(Boolean, nullable=False, default=True)
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class FrmSeccion(Base):
    __tablename__ = "frm_secciones"
    __table_args__ = (Index("uq_frm_secciones_org_version_clave", "organization_id", "version_id", "clave",
                            unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    version_id = Column(String(36), ForeignKey("frm_versiones.id", ondelete="CASCADE"), nullable=False, index=True)
    clave = Column(String(80), nullable=False)
    orden = Column(Integer, nullable=False, default=0)
    titulos = Column(JSON, nullable=False)
    descripciones = Column(JSON, nullable=True)
    peso = Column(Float, nullable=False, default=1.0)
    visible_si = Column(JSON, nullable=True)                   # mismo dialecto que `visible_when` del Service Desk


class FrmPregunta(Base):
    """Pregunta de una versión (`version_id` + `seccion_id`) o de un banco (`banco_id`)."""
    __tablename__ = "frm_preguntas"
    __table_args__ = (
        Index("uq_frm_preguntas_org_version_clave", "organization_id", "version_id", "clave", unique=True),
        Index("uq_frm_preguntas_org_banco_clave", "organization_id", "banco_id", "clave", unique=True),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    version_id = Column(String(36), ForeignKey("frm_versiones.id", ondelete="CASCADE"), nullable=True, index=True)
    seccion_id = Column(String(36), ForeignKey("frm_secciones.id", ondelete="CASCADE"), nullable=True, index=True)
    banco_id = Column(String(36), ForeignKey("frm_bancos.id", ondelete="CASCADE"), nullable=True, index=True)
    clave = Column(String(80), nullable=False)                 # estable entre versiones
    orden = Column(Integer, nullable=False, default=0)
    tipo = Column(String(20), nullable=False)                  # TIPOS_DE_PREGUNTA
    textos = Column(JSON, nullable=False)
    ayudas = Column(JSON, nullable=True)
    imagen_document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    opciones = Column(JSON, nullable=True)                     # [{clave, textos, puntos, falla}]
    escala = Column(JSON, nullable=True)                       # {min, max, paso}
    unidad = Column(String(20), nullable=True)
    tolerancia_min = Column(Float, nullable=True)
    tolerancia_max = Column(Float, nullable=True)
    obligatoria = Column(Boolean, nullable=False, default=True)
    critica = Column(Boolean, nullable=False, default=False)   # si falla, semáforo rojo
    peso = Column(Float, nullable=False, default=1.0)
    puntos_max = Column(Float, nullable=True)
    permite_na = Column(Boolean, nullable=False, default=True)
    evidencia = Column(String(15), nullable=False, default="ninguna")
    evidencia_solo_si_falla = Column(Boolean, nullable=False, default=True)
    visible_si = Column(JSON, nullable=True)
    obligatoria_si = Column(JSON, nullable=True)
    clasificacion_hallazgo = Column(String(30), nullable=True)  # la que se propone si falla
    control_clave_comun = Column(String(80), nullable=True)     # cert_controles.clave_comun
    niveles_lpa = Column(JSON, nullable=True)                   # [1, 2, …]
    etiquetas_riesgo = Column(JSON, nullable=True)
    muestras = Column(Integer, nullable=True)                   # tipo `muestreo`: n repeticiones
    #: F7: lo propio del módulo de origen que el motor guarda y NO interpreta (p. ej. la fuente de un
    #: campo de contexto del Service Desk o la clase exacta de una pregunta de desempeño), para que la
    #: migración no pierda nada y el módulo lo siga mostrando igual.
    extra = Column(JSON, nullable=True)


class FrmEnvio(Base):
    """Respuestas de un formulario de otro módulo (F7): una fila por registro de origen."""
    __tablename__ = "frm_envios"
    __table_args__ = (
        Index("uq_frm_envios_org_origen", "organization_id", "origen_tipo", "origen_id", unique=True),
    )

    id = Column(String(36), primary_key=True, default=_id)       # = id del registro de origen si se puede
    organization_id = _org()
    plantilla_id = Column(String(36), ForeignKey("frm_plantillas.id", ondelete="SET NULL"), nullable=True,
                          index=True)
    version_id = Column(String(36), ForeignKey("frm_versiones.id", ondelete="SET NULL"), nullable=True, index=True)
    uso = Column(String(30), nullable=False, index=True)
    origen_tipo = Column(String(30), nullable=False)             # ORIGENES_DE_ENVIO
    origen_id = Column(String(36), nullable=False)
    respuestas = Column(JSON, nullable=False, default=dict)      # {clave: {valor, na, comentario}}
    resultado = Column(JSON, nullable=True)                      # salida de `evaluar` (resumen)
    estado = Column(String(15), nullable=False, default="abierto")  # abierto | enviado
    respondido_por = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


#: Orden de creación (padres antes); el borrado va al revés. Lo usa la migración 225.
TABLAS = ("frm_plantillas", "frm_versiones", "frm_bancos", "frm_secciones", "frm_preguntas")
#: F7 (migración 241).
TABLAS_F7 = ("frm_envios",)
