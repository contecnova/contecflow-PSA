"""Auditorías de todo tipo (`aud_*`, migración 225, 30-11-2026).

Docs: docs/AUDITORIAS.md (manual técnico: modelo de datos y migración) y
docs/propuestas/AUDITORIAS.md (§4.2 y decisiones D1–D14 del 30-11-2026).

Todas las tablas llevan `organization_id` NOT NULL (RLS por `env.py`) y sus únicos
empiezan por la empresa. Nada fijo en el código salvo las familias de tipo
(`FAMILIAS`): los tipos, los niveles LPA, las reglas de escalado y las plantillas
son datos por empresa (semilla en `app/data/auditorias/`).

**Unificación con Certificaciones (D2).** `cert_auditorias`, `cert_hallazgos`,
`cert_acciones`, `cert_accesos` y `cert_accesos_registro` pasaron a
`aud_auditorias`, `aud_hallazgos`, `aud_acciones`, `aud_accesos` y
`aud_accesos_registro` con los MISMOS ids y códigos (migración 225). La columna
`origen` distingue lo que nació en Certificaciones (`certificacion`) de lo del
módulo (`auditorias`) y es el discriminador de herencia de tabla única: las
clases `CertAuditoria`, `CertHallazgo`, `CertAccion`, `CertAcceso` y
`CertAccesoRegistro` de `app/models/certificaciones.py` son subclases de estas
que solo ven sus filas, con los nombres de atributo de siempre (sinónimos
`programa_id` → `programa_cert_id`, `auditor_id` → `auditor_externo_id`), así
que el servicio y las 14 rutas de Certificaciones responden igual.

Grupos:

- **Catálogo por empresa**: `aud_tipos` (familia, escala, semáforo,
  clasificaciones, independencia, firma, ubicación —D8: apagada por defecto—, BPM,
  retención), `aud_niveles_lpa`, `aud_reglas_escalado`, `aud_configuracion`.
- **Qué se audita**: `aud_ambitos` (árbol sede › planta › área › línea › puesto,
  enlazable a proveedor, cliente, proyecto, CMDB, ALM o programa de certificación).
- **Planificación**: `aud_programas` (programa anual ISO 19011), `aud_planes` (RRULE).
- **Ejecución**: `aud_auditorias`, `aud_respuestas` (filas, no JSON), `aud_evidencias`
  (foto, vídeo, adjunto, firma, ubicación: en Documentos).
- **Seguimiento**: `aud_hallazgos`, `aud_acciones` (contención, correctiva,
  preventiva, mejora; método de causa), `aud_escalados`.
- **Externos**: `aud_accesos` (lectura o ejecución, D6); sus consultas, en la auditoría común encadenada (D-15,
  migración 243: `aud_accesos_registro` retirada). F5 (migración 236): el auditor
  externo ejecuta por enlace (código por correo opcional, intentos limitados) y proveedores y clientes responden
  autoevaluaciones desde sus portales (`aud_auditorias.ejecutor_externo`).
- **Sin conexión** (F4, migración 234): `aud_copias_sin_conexion` (lo hecho en el móvil que no se pudo aplicar).
"""
import uuid

from sqlalchemy import (
    JSON, Boolean, Column, Date, DateTime, Float, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Text,
)
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.fichas import Ficha

#: Familias de tipo de auditoría (lo único fijo; los tipos son filas por empresa).
FAMILIAS = (
    "sistema", "proceso", "producto", "cinco_s", "sst", "medio_ambiente", "calidad", "seguridad_informacion",
    "proveedor", "cliente", "lpa", "gemba", "inspeccion", "autoevaluacion", "certificacion", "regulatoria", "otra",
)
#: Niveles del árbol de ámbitos y entidades a las que un ámbito puede apuntar (D4).
NIVELES_DE_AMBITO = ("sede", "planta", "area", "linea", "puesto", "proceso", "departamento", "otro")
OBJETOS_DE_AMBITO = ("proveedor", "cliente", "proyecto", "cmdb", "alm", "programa_cert")
#: Estados de la auditoría del módulo. Las de Certificaciones conservan los suyos
#: (`planificada, en_curso, informe, cerrada`); `informe` equivale a `en_revision`.
ESTADOS = ("planificada", "asignada", "en_curso", "enviada", "en_revision", "informe", "cerrada", "anulada",
           "vencida")
CLASIFICACIONES = ("nc_mayor", "nc_menor", "observacion", "oportunidad", "buena_practica", "corregido_en_sitio")
ESTADOS_HALLAZGO = ("abierto", "en_correccion", "corregido", "cerrado")
DESTINOS_HALLAZGO = ("accion", "riesgo", "mejora")
CLASES_ACCION = ("contencion", "correctiva", "preventiva", "mejora")
METODOS_CAUSA = ("simple", "cinco_porques", "ishikawa", "ocho_d", "a3")
ESTADOS_ACCION = ("abierta", "en_curso", "hecha", "verificada", "no_eficaz")
TIPOS_EVIDENCIA = ("foto", "video", "adjunto", "firma", "ubicacion")
MODOS_ACCESO = ("lectura", "ejecucion")
#: F5 (migración 236): quién ejecuta una auditoría desde fuera (`aud_auditorias.ejecutor_externo`): un auditor externo
#: por enlace (`cert_auditores`), un proveedor desde su portal (`subcontractors`) o un cliente desde el suyo (`clients`).
EJECUTORES_EXTERNOS = ("auditor", "proveedor", "cliente")
ESTRATEGIAS = ("fija", "rotacion", "aleatoria", "por_carga")
#: F3 (migración 231): cómo saca el planificador las preguntas de un banco para cada auditoría.
SELECCIONES_DE_BANCO = ("aleatoria", "rotativa")
#: F3: eventos de escalado (`aud_reglas_escalado.evento`) y destinos.
EVENTOS_DE_ESCALADO = ("auditoria_vencida", "accion_vencida", "nc_mayor", "nota_roja")
DESTINOS_DE_ESCALADO = ("responsable", "auditado", "nivel_superior", "rol", "usuario")
#: Valores del discriminador `origen`.
ORIGEN_MODULO = "auditorias"
ORIGEN_CERTIFICACION = "certificacion"


def _id() -> str:
    return str(uuid.uuid4())


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _usuario():
    return Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)


def _origen():
    return Column(String(20), nullable=False, default=ORIGEN_MODULO, server_default=ORIGEN_MODULO, index=True)


# ── Catálogo por empresa ─────────────────────────────────────────────────────

class AudTipo(Base):
    """Tipo de auditoría de la empresa (sembrado desde `app/data/auditorias/tipos.yaml` y editable)."""
    __tablename__ = "aud_tipos"
    __table_args__ = (Index("uq_aud_tipos_org_clave", "organization_id", "clave", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    clave = Column(String(60), nullable=False)
    familia = Column(String(30), nullable=False, index=True)
    nombres = Column(JSON, nullable=False)
    descripciones = Column(JSON, nullable=True)
    escala_max = Column(Float, nullable=False, default=100.0)
    umbral_verde = Column(Float, nullable=False, default=85.0)
    umbral_ambar = Column(Float, nullable=False, default=70.0)
    clasificaciones = Column(JSON, nullable=True)              # subconjunto de CLASIFICACIONES
    exige_independencia = Column(Boolean, nullable=False, default=True)   # D14
    exige_firma_auditado = Column(Boolean, nullable=False, default=False)
    exige_ubicacion = Column(Boolean, nullable=False, default=False)      # D8: apagada por defecto
    proceso_bpm = Column(String(60), nullable=True)
    tipo_retencion = Column(String(60), nullable=True)
    plantilla_clave = Column(String(80), nullable=True)        # plantilla por defecto (frm_plantillas.clave)
    color = Column(String(20), nullable=True)
    icono = Column(String(40), nullable=True)
    orden = Column(Integer, nullable=False, default=0)
    activo = Column(Boolean, nullable=False, default=True)
    sembrado = Column(Boolean, nullable=False, default=False)
    editado = Column(Boolean, nullable=False, default=False)
    huella_semilla = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AudNivelLpa(Base):
    __tablename__ = "aud_niveles_lpa"
    __table_args__ = (Index("uq_aud_niveles_lpa_org_nivel", "organization_id", "nivel", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    nivel = Column(Integer, nullable=False)
    nombres = Column(JSON, nullable=False)
    rol = Column(String(40), nullable=True)                    # rol base de quien audita en este nivel
    equipo = Column(String(100), nullable=True)
    frecuencia = Column(String(300), nullable=True)            # RRULE por defecto
    escala_a_nivel = Column(Integer, nullable=True)
    activo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AudConfiguracion(Base):
    """Una fila por empresa; sin fila valen los valores por defecto (`auditorias/datos.config`)."""
    __tablename__ = "aud_configuracion"
    __table_args__ = (Index("uq_aud_configuracion_org", "organization_id", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    proyecto_acciones_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    dias_verificacion_eficacia = Column(Integer, nullable=False, default=30)
    ubicacion_permitida = Column(Boolean, nullable=False, default=False)     # D8
    fotos_max = Column(Integer, nullable=False, default=10)
    foto_max_kb = Column(Integer, nullable=False, default=2048)
    firma_exigida = Column(Boolean, nullable=False, default=False)
    independencia_por_defecto = Column(Boolean, nullable=False, default=True)
    disenador_no_publica = Column(Boolean, nullable=False, default=False)    # SoD opcional de plantillas
    ia_activada = Column(Boolean, nullable=False, default=False)             # D11
    borrar_local_al_salir = Column(Boolean, nullable=False, default=True)    # PWA (D7)
    # F3 (migración 231): interruptores por empresa del planificador y del escalado (tarea periódica).
    planificador_activo = Column(Boolean, nullable=False, default=True, server_default="1")
    escalado_activo = Column(Boolean, nullable=False, default=True, server_default="1")
    # F4 (migración 234): trabajo sin conexión en la PWA (D7). Días que dura la copia local cifrada del
    # dispositivo (después se borra) y cuántos días por delante se ofrecen las auditorías para descargar.
    dias_copia_local = Column(Integer, nullable=False, default=7, server_default="7")
    dias_descarga = Column(Integer, nullable=False, default=7, server_default="7")
    # F5 (migración 236): enlace del auditor externo. Código de un solo uso por correo antes de entrar (MFA de la
    # empresa), plazo máximo del enlace e intentos fallidos antes de bloquearlo un rato.
    externos_codigo = Column(Boolean, nullable=False, default=False, server_default="0")
    externos_max_dias = Column(Integer, nullable=False, default=30, server_default="30")
    externos_intentos_max = Column(Integer, nullable=False, default=5, server_default="5")
    # En campo (migración 274, PENDIENTE 37): tope del vídeo comprimido en el dispositivo (el servidor lo hace cumplir
    # como el de las fotos) y auditoría in situ automática cuando una autoevaluación llega en rojo, a N días.
    video_max_kb = Column(Integer, nullable=False, default=51200, server_default="51200")
    in_situ_si_rojo = Column(Boolean, nullable=False, default=False, server_default="0")
    in_situ_dias = Column(Integer, nullable=False, default=30, server_default="30")
    updated_por = _usuario()
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AudReglaEscalado(Base):
    __tablename__ = "aud_reglas_escalado"
    __table_args__ = (Index("uq_aud_reglas_escalado_org_clave", "organization_id", "clave", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    clave = Column(String(60), nullable=False)
    nombres = Column(JSON, nullable=False)
    evento = Column(String(40), nullable=False)                # EVENTOS_DE_ESCALADO (F3)
    condicion = Column(JSON, nullable=True)
    tras_horas = Column(Integer, nullable=False, default=0)
    destino = Column(String(20), nullable=False, default="nivel_superior")  # DESTINOS_DE_ESCALADO (F3)
    destino_valor = Column(String(100), nullable=True)
    proceso_bpm = Column(String(60), nullable=True)
    activo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ── Qué se audita y planificación ────────────────────────────────────────────

class AudAmbito(Base):
    """Nodo del árbol de lo auditado; puede apuntar a una entidad existente (D4)."""
    __tablename__ = "aud_ambitos"
    __table_args__ = (
        Index("uq_aud_ambitos_org_codigo", "organization_id", "codigo", unique=True),
        Index("uq_aud_ambitos_org_qr", "organization_id", "codigo_qr", unique=True),
        Index("ix_aud_ambitos_objeto", "organization_id", "objeto_tipo", "objeto_id"),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    padre_id = Column(String(36), ForeignKey("aud_ambitos.id", ondelete="CASCADE"), nullable=True, index=True)
    codigo = Column(String(60), nullable=True)
    nombre = Column(String(200), nullable=False)
    nivel = Column(String(20), nullable=False, default="area")
    ruta = Column(String(2000), nullable=False)                # /id/id/…/ (materializada)
    profundidad = Column(Integer, nullable=False, default=0)
    responsable_id = _usuario()
    objeto_tipo = Column(String(30), nullable=True)            # OBJETOS_DE_AMBITO
    objeto_id = Column(String(36), nullable=True)
    codigo_qr = Column(String(64), nullable=True)
    activo = Column(Boolean, nullable=False, default=True)
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AudPrograma(Base):
    """Programa anual de auditorías (ISO 19011). Opcional."""
    __tablename__ = "aud_programas"
    __ficha__ = Ficha("programa_de_auditoria", "auditorias.gestionar")  # PENDIENTE 40: ficha enlazable a documentos
    __table_args__ = (Index("uq_aud_programas_org_codigo", "organization_id", "codigo", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    codigo = Column(String(30), nullable=False)                # PRA-0001
    nombre = Column(String(300), nullable=False)
    anio = Column(Integer, nullable=True)
    objetivos = Column(Text, nullable=True)
    riesgos = Column(Text, nullable=True)
    alcance = Column(Text, nullable=True)
    responsable_id = _usuario()
    estado = Column(String(15), nullable=False, default="borrador")  # borrador | aprobado | en_curso | cerrado
    aprobado_por = _usuario()
    aprobado_en = Column(DateTime(timezone=True), nullable=True)
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AudPlan(Base):
    """Regla de planificación (RRULE) que el planificador de F3 expande en auditorías."""
    __tablename__ = "aud_planes"
    __ficha__ = Ficha("plan_de_auditoria", "auditorias.gestionar")  # PENDIENTE 40: ficha enlazable a documentos
    __table_args__ = (
        Index("uq_aud_planes_org_codigo", "organization_id", "codigo", unique=True),
        # NO ACTION explícito (igual que la 225, sin cambio de esquema): un tipo en uso no se borra, y al
        # borrar la empresa la cascada de `organization_id` se lleva tipos y aud_planes en la misma sentencia.
        ForeignKeyConstraint(["organization_id", "tipo"], ["aud_tipos.organization_id", "aud_tipos.clave"],
                             name="fk_aud_planes_tipo", ondelete="NO ACTION"),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    codigo = Column(String(30), nullable=False)                # PLA-0001
    nombre = Column(String(300), nullable=False)
    tipo = Column(String(60), nullable=False)                  # aud_tipos.clave
    plantilla_id = Column(String(36), ForeignKey("frm_plantillas.id", ondelete="SET NULL"), nullable=True)
    programa_id = Column(String(36), ForeignKey("aud_programas.id", ondelete="SET NULL"), nullable=True, index=True)
    ambito_ids = Column(JSON, nullable=True)
    rrule = Column(String(500), nullable=True)
    ventana_dias = Column(Integer, nullable=False, default=7)
    nivel_lpa = Column(Integer, nullable=True)
    auditores = Column(JSON, nullable=True)                    # [user_id]
    estrategia = Column(String(15), nullable=False, default="fija")
    aviso_dias = Column(Integer, nullable=False, default=2)
    antelacion_dias = Column(Integer, nullable=False, default=14)
    generado_hasta = Column(Date, nullable=True)
    # F3 (migración 231): preguntas de un banco por auditoría (LPA) y puntero de la rotación de auditores.
    banco_clave = Column(String(80), nullable=True)            # frm_bancos.clave
    banco_preguntas = Column(Integer, nullable=True)           # n preguntas del banco por auditoría
    banco_seleccion = Column(String(15), nullable=True)        # SELECCIONES_DE_BANCO
    rotacion_indice = Column(Integer, nullable=False, default=0, server_default="0")
    ultima_generacion = Column(DateTime(timezone=True), nullable=True)
    activo = Column(Boolean, nullable=False, default=True)
    created_by = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ── Ejecución ────────────────────────────────────────────────────────────────

class AudAuditoria(Base):
    __tablename__ = "aud_auditorias"
    __ficha__ = Ficha("auditoria", "auditorias.gestionar", ruta="/auditorias/{id}")  # PENDIENTE 40: ficha enlazable a documentos
    __table_args__ = (
        Index("uq_aud_auditorias_org_codigo", "organization_id", "codigo", unique=True),
        Index("ix_aud_auditorias_org_fecha", "organization_id", "fecha_prevista"),
        # F3: una sola auditoría por ocurrencia de un plan (plan, fecha, ámbito), aunque planifiquen dos procesos.
        Index("uq_aud_auditorias_org_clave_plan", "organization_id", "clave_plan", unique=True),
        # F5: lo asignado a un proveedor o cliente (portal) o a un auditor externo.
        Index("ix_aud_auditorias_org_externo", "organization_id", "ejecutor_externo", "externo_objeto_id"),
        # NO ACTION explícito (igual que la 225, sin cambio de esquema): un tipo en uso no se borra, y al
        # borrar la empresa la cascada de `organization_id` se lleva tipos y aud_auditorias en la misma sentencia.
        ForeignKeyConstraint(["organization_id", "tipo"], ["aud_tipos.organization_id", "aud_tipos.clave"],
                             name="fk_aud_auditorias_tipo", ondelete="NO ACTION"),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    origen = _origen()
    codigo = Column(String(30), nullable=False)                # AUD-0001 (único por empresa, ambos orígenes)
    tipo = Column(String(60), nullable=False)                  # aud_tipos.clave
    titulo = Column(String(300), nullable=True)
    version_id = Column(String(36), ForeignKey("frm_versiones.id", ondelete="SET NULL"), nullable=True, index=True)
    plan_id = Column(String(36), ForeignKey("aud_planes.id", ondelete="SET NULL"), nullable=True, index=True)
    programa_aud_id = Column(String(36), ForeignKey("aud_programas.id", ondelete="SET NULL"), nullable=True,
                             index=True)
    programa_cert_id = Column(String(36), ForeignKey("cert_programas.id", ondelete="CASCADE"), nullable=True,
                              index=True)
    marco_id = Column(String(36), ForeignKey("cert_marcos.id", ondelete="SET NULL"), nullable=True)
    ambito_id = Column(String(36), ForeignKey("aud_ambitos.id", ondelete="SET NULL"), nullable=True, index=True)
    nivel_lpa = Column(Integer, nullable=True)
    estado = Column(String(15), nullable=False, default="planificada", index=True)
    fecha_prevista = Column(Date, nullable=True)
    ventana_hasta = Column(Date, nullable=True)
    fecha_inicio = Column(Date, nullable=True)
    fecha_fin = Column(Date, nullable=True)
    iniciada_en = Column(DateTime(timezone=True), nullable=True)
    enviada_en = Column(DateTime(timezone=True), nullable=True)
    entidad_id = Column(String(36), ForeignKey("cert_entidades.id", ondelete="SET NULL"), nullable=True)
    auditor_externo_id = Column(String(36), ForeignKey("cert_auditores.id", ondelete="SET NULL"), nullable=True)
    auditor_usuario_id = _usuario()
    equipo = Column(JSON, nullable=True)                       # [user_id]
    responsable_id = _usuario()                                # quien lleva la auditoría
    auditado_id = _usuario()                                   # responsable del ámbito auditado
    plan = Column(Text, nullable=True)
    agenda = Column(Text, nullable=True)                       # JSON [{fecha, hora, tema, asistentes}]
    muestras = Column(Text, nullable=True)                     # JSON [{descripcion, control, entregada}]
    resultado = Column(Text, nullable=True)
    conclusion = Column(String(20), nullable=True)             # favorable | con_condiciones | desfavorable
    nota = Column(Float, nullable=True)
    semaforo = Column(String(10), nullable=True)               # verde | ambar | rojo
    firma_auditor_document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    firma_auditado_document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    ubicacion_inicio = Column(JSON, nullable=True)             # solo si el tipo la exige (D8)
    ubicacion_fin = Column(JSON, nullable=True)
    dispositivo = Column(String(120), nullable=True)
    sin_conexion = Column(Boolean, nullable=False, default=False)
    idioma = Column(String(5), nullable=True)
    bloqueada_por = _usuario()                                 # quien la ejecuta (un auditor por auditoría)
    # F3 (migración 231): copia de las preguntas sacadas del banco (LPA), ocurrencia del plan y aviso previo.
    preguntas_banco = Column(JSON, nullable=True)
    clave_plan = Column(String(120), nullable=True)            # <plan_id>:<fecha>:<ambito_id|->
    aviso_previo_en = Column(DateTime(timezone=True), nullable=True)
    # F5 (migración 236): la ejecuta alguien de fuera (EJECUTORES_EXTERNOS). `externo_objeto_id` es el auditor, el
    # proveedor o el cliente (sin FK: tres tablas; lo valida el servicio por empresa) y `bloqueada_por_externo`,
    # quién la tiene (`auditor:<id>`, `proveedor:<user_id>`, `cliente:<client_user_id>`).
    ejecutor_externo = Column(String(15), nullable=True)
    externo_objeto_id = Column(String(36), nullable=True)
    bloqueada_por_externo = Column(String(120), nullable=True)
    # En campo (migración 274, PENDIENTE 37): la auditoría in situ nace de una autoevaluación (proveedor o cliente);
    # cuándo se leyó con la cámara el QR del ámbito y si era el de esta auditoría.
    origen_auditoria_id = Column(String(36), ForeignKey("aud_auditorias.id", ondelete="SET NULL"), nullable=True,
                                 index=True)
    ambito_qr_en = Column(DateTime(timezone=True), nullable=True)
    ambito_qr_coincide = Column(Boolean, nullable=True)
    creado_por = _usuario()
    cerrada_en = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __mapper_args__ = {"polymorphic_on": origen, "polymorphic_identity": ORIGEN_MODULO}


class AudRespuesta(Base):
    __tablename__ = "aud_respuestas"
    __table_args__ = (
        Index("uq_aud_respuestas_org_aud_preg_muestra", "organization_id", "auditoria_id", "pregunta_clave", "muestra",
              unique=True),
        Index("uq_aud_respuestas_org_idempotencia", "organization_id", "clave_idempotencia", unique=True),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    auditoria_id = Column(String(36), ForeignKey("aud_auditorias.id", ondelete="CASCADE"), nullable=False, index=True)
    pregunta_id = Column(String(36), ForeignKey("frm_preguntas.id", ondelete="SET NULL"), nullable=True, index=True)
    pregunta_clave = Column(String(80), nullable=False)
    muestra = Column(Integer, nullable=False, default=0)
    valor = Column(JSON, nullable=True)
    na = Column(Boolean, nullable=False, default=False)
    puntos = Column(Float, nullable=True)
    puntos_max = Column(Float, nullable=True)
    falla = Column(Boolean, nullable=False, default=False)
    comentario = Column(Text, nullable=True)
    respondida_por = _usuario()
    respondida_en = Column(DateTime(timezone=True), nullable=True)   # hora del dispositivo
    recibida_en = Column(DateTime(timezone=True), server_default=func.now())
    clave_idempotencia = Column(String(80), nullable=True)
    cambiada_tras_envio = Column(Boolean, nullable=False, default=False)
    motivo_cambio = Column(Text, nullable=True)
    respondida_por_externo = Column(String(120), nullable=True)   # F5: `auditor:…`, `proveedor:…`, `cliente:…`


class AudEvidencia(Base):
    """Foto, vídeo, adjunto, firma o ubicación (dato personal: retención y RGPD propios)."""
    __tablename__ = "aud_evidencias"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    auditoria_id = Column(String(36), ForeignKey("aud_auditorias.id", ondelete="CASCADE"), nullable=False, index=True)
    respuesta_id = Column(String(36), ForeignKey("aud_respuestas.id", ondelete="CASCADE"), nullable=True, index=True)
    hallazgo_id = Column(String(36), ForeignKey("aud_hallazgos.id", ondelete="SET NULL"), nullable=True, index=True)
    tipo = Column(String(15), nullable=False)                  # TIPOS_EVIDENCIA
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    huella = Column(String(64), nullable=True)
    anotada = Column(Boolean, nullable=False, default=False)
    ubicacion = Column(JSON, nullable=True)
    tomada_en = Column(DateTime(timezone=True), nullable=True)
    subida_por = _usuario()
    subida_por_externo = Column(String(120), nullable=True)       # F5: la misma clave que la respuesta
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


# ── Hallazgos, acciones y escalados ──────────────────────────────────────────

class AudHallazgo(Base):
    __tablename__ = "aud_hallazgos"
    __ficha__ = Ficha("hallazgo", "auditorias.gestionar")  # PENDIENTE 40: ficha enlazable a documentos
    __table_args__ = (Index("uq_aud_hallazgos_org_codigo", "organization_id", "codigo", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    origen = _origen()
    auditoria_id = Column(String(36), ForeignKey("aud_auditorias.id", ondelete="CASCADE"), nullable=False, index=True)
    programa_cert_id = Column(String(36), ForeignKey("cert_programas.id", ondelete="CASCADE"), nullable=True,
                              index=True)
    respuesta_id = Column(String(36), ForeignKey("aud_respuestas.id", ondelete="SET NULL"), nullable=True)
    codigo = Column(String(30), nullable=False)                # HAL-0001
    tipo = Column(String(30), nullable=False)                  # clasificación (CLASIFICACIONES)
    critica = Column(Boolean, nullable=False, default=False)
    control_id = Column(String(36), ForeignKey("cert_controles.id", ondelete="SET NULL"), nullable=True)
    titulo = Column(String(300), nullable=False)
    descripcion = Column(Text, nullable=True)
    estado = Column(String(15), nullable=False, default="abierto", index=True)
    fecha_limite = Column(Date, nullable=True)
    destino = Column(String(15), nullable=True)                # accion | riesgo | mejora (D12)
    riesgo_id = Column(String(36), ForeignKey("risks.id", ondelete="SET NULL"), nullable=True)
    leccion_id = Column(String(36), ForeignKey("lecciones.id", ondelete="SET NULL"), nullable=True)
    corregido_por = _usuario()
    corregido_en = Column(DateTime(timezone=True), nullable=True)
    cerrado_por = _usuario()
    cerrado_en = Column(DateTime(timezone=True), nullable=True)
    creado_por = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __mapper_args__ = {"polymorphic_on": origen, "polymorphic_identity": ORIGEN_MODULO}


class AudAccion(Base):
    """Acción (contención, correctiva, preventiva, mejora) con su método de causa; nace como tarea."""
    __tablename__ = "aud_acciones"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    origen = _origen()
    hallazgo_id = Column(String(36), ForeignKey("aud_hallazgos.id", ondelete="CASCADE"), nullable=False, index=True)
    clase = Column(String(15), nullable=False, default="correctiva", server_default="correctiva")
    metodo = Column(String(15), nullable=False, default="simple", server_default="simple")
    analisis = Column(JSON, nullable=True)                     # contenido estructurado según el método
    analisis_causa = Column(Text, nullable=True)
    plan = Column(Text, nullable=False)
    responsable_id = _usuario()
    fecha_limite = Column(Date, nullable=True)
    estado = Column(String(15), nullable=False, default="abierta")
    task_id = Column(String(36), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    hecho_por = _usuario()
    hecho_en = Column(DateTime(timezone=True), nullable=True)
    verificacion = Column(Text, nullable=True)
    verificar_el = Column(Date, nullable=True)                 # verificación de eficacia diferida
    verificado_por = _usuario()
    verificado_en = Column(DateTime(timezone=True), nullable=True)
    aviso_vencida_en = Column(DateTime(timezone=True), nullable=True)
    creado_por = _usuario()
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __mapper_args__ = {"polymorphic_on": origen, "polymorphic_identity": ORIGEN_MODULO}


class AudEscalado(Base):
    """Registro de cada escalado hecho (la regla, el objeto, a quién y si se resolvió)."""
    __tablename__ = "aud_escalados"
    __table_args__ = (
        Index("ix_aud_escalados_objeto", "organization_id", "entidad", "entidad_id"),
        # F3: cada regla escala cada objeto una sola vez (aunque corran dos planificadores).
        Index("uq_aud_escalados_org_regla_objeto", "organization_id", "regla_id", "entidad", "entidad_id",
              unique=True),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    regla_id = Column(String(36), ForeignKey("aud_reglas_escalado.id", ondelete="SET NULL"), nullable=True,
                      index=True)
    evento = Column(String(40), nullable=False)
    entidad = Column(String(20), nullable=False)               # auditoria | hallazgo | accion
    entidad_id = Column(String(36), nullable=False)
    nivel = Column(Integer, nullable=False, default=1)
    destinatario_id = _usuario()
    bpm_instancia_id = Column(String(36), nullable=True)
    detalle = Column(JSON, nullable=True)                      # F3: código, fecha límite, nota… (sin datos personales)
    en = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    resuelto_en = Column(DateTime(timezone=True), nullable=True)


# ── Accesos externos ─────────────────────────────────────────────────────────

class AudAcceso(Base):
    """Acceso temporal por enlace (solo se guarda la huella del token): lectura o ejecución (D6)."""
    __tablename__ = "aud_accesos"
    __table_args__ = (Index("uq_aud_accesos_org_token", "organization_id", "token_hash", unique=True),)

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    origen = _origen()
    auditor_id = Column(String(36), ForeignKey("cert_auditores.id", ondelete="CASCADE"), nullable=True, index=True)
    programa_cert_id = Column(String(36), ForeignKey("cert_programas.id", ondelete="CASCADE"), nullable=True,
                              index=True)
    auditoria_id = Column(String(36), ForeignKey("aud_auditorias.id", ondelete="CASCADE"), nullable=True, index=True)
    plan_id = Column(String(36), ForeignKey("aud_planes.id", ondelete="CASCADE"), nullable=True, index=True)
    modo = Column(String(10), nullable=False, default="lectura", server_default="lectura")
    token_hash = Column(String(64), nullable=False, index=True)
    desde = Column(DateTime(timezone=True), nullable=False)
    hasta = Column(DateTime(timezone=True), nullable=False)
    revocado_en = Column(DateTime(timezone=True), nullable=True)
    revocado_por = _usuario()
    creado_por = _usuario()
    ultimo_uso_en = Column(DateTime(timezone=True), nullable=True)
    usos = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    # F5 (migración 236): código de un solo uso por correo (solo su huella), limitación de intentos, sesión que da
    # el código (huella) e idioma del destinatario. Ver `app/services/auditorias/externos.py`.
    exige_codigo = Column(Boolean, nullable=False, default=False, server_default="0")
    codigo_hash = Column(String(64), nullable=True)
    codigo_hasta = Column(DateTime(timezone=True), nullable=True)
    intentos_fallidos = Column(Integer, nullable=False, default=0, server_default="0")
    bloqueado_hasta = Column(DateTime(timezone=True), nullable=True)
    sesion_hash = Column(String(64), nullable=True, index=True)
    sesion_hasta = Column(DateTime(timezone=True), nullable=True)
    idioma = Column(String(5), nullable=True)

    __mapper_args__ = {"polymorphic_on": origen, "polymorphic_identity": ORIGEN_MODULO}


# `AudAccesoRegistro` (`aud_accesos_registro`) se retiró el 30-11-2026 (D-15, migración 243): cada consulta
# de un externo es una entrada de la auditoría común encadenada marcada como registro de acceso
# (`app/services/audit.py::registros_de_acceso`). `TABLAS` sigue nombrándola: es el orden congelado de la 225.



# ── Trabajo sin conexión (F4, migración 234) ─────────────────────────────────

#: Por qué se guardó una copia sin conexión en el servidor en vez de aplicarse.
MOTIVOS_DE_COPIA = ("aud_bloqueada", "aud_estado_no_permite", "aud_no_eres_el_auditor", "no_encontrado", "error",
                    "caducada", "a_mano")
ESTADOS_DE_COPIA = ("pendiente", "aplicada", "descartada")


class AudCopiaSinConexion(Base):
    """Lo hecho sin conexión que NO se pudo aplicar al sincronizar (otro auditor tiene el bloqueo, la auditoría
    cambió de estado o ya no se puede escribir): se guarda aquí tal cual (respuestas y evidencias, estas en
    Documentos) para resolverlo a mano. No se pierde nada (docs/AUDITORIAS.md §13)."""
    __tablename__ = "aud_copias_sin_conexion"
    __table_args__ = (
        Index("uq_aud_copias_sin_conexion_org_clave", "organization_id", "clave", unique=True),
        Index("ix_aud_copias_sin_conexion_org_estado", "organization_id", "estado"),
    )

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = _org()
    auditoria_id = Column(String(36), ForeignKey("aud_auditorias.id", ondelete="CASCADE"), nullable=False, index=True)
    clave = Column(String(80), nullable=False)                 # idempotencia del depósito (la pone el dispositivo)
    user_id = _usuario()                                       # quien trabajó sin conexión
    externo = Column(String(120), nullable=True)               # o la persona de fuera (migración 274; clave seudónima)
    dispositivo = Column(String(200), nullable=True)
    motivo = Column(String(40), nullable=False)                # MOTIVOS_DE_COPIA
    estado_auditoria = Column(String(15), nullable=True)       # estado de la auditoría al recibir la copia
    bloqueada_por = Column(String(36), nullable=True)          # quién tenía el bloqueo entonces (sin FK: registro)
    respuestas = Column(JSON, nullable=True)                   # [{pregunta, valor, na, comentario, respondida_en}]
    evidencias = Column(JSON, nullable=True)                   # [{local_id, tipo, pregunta, document_id, huella, …}]
    capturado_desde = Column(DateTime(timezone=True), nullable=True)
    capturado_hasta = Column(DateTime(timezone=True), nullable=True)
    estado = Column(String(15), nullable=False, default="pendiente", server_default="pendiente")
    resuelta_por = _usuario()
    resuelta_en = Column(DateTime(timezone=True), nullable=True)
    resolucion = Column(Text, nullable=True)
    recibida_en = Column(DateTime(timezone=True), server_default=func.now(), index=True)


#: Tablas que añaden fases posteriores a la 225 (cada una con su migración).
TABLAS_F4 = ("aud_copias_sin_conexion",)

#: Orden de creación (padres antes); el borrado va al revés. Lo usa la migración 225.
TABLAS = (
    "aud_tipos", "aud_niveles_lpa", "aud_configuracion", "aud_reglas_escalado", "aud_ambitos", "aud_programas",
    "aud_planes", "aud_auditorias", "aud_respuestas", "aud_hallazgos", "aud_evidencias", "aud_acciones",
    "aud_escalados", "aud_accesos", "aud_accesos_registro",
)
#: Tablas que llevan el discriminador `origen` (las que heredan las de Certificaciones).
CON_ORIGEN = ("aud_auditorias", "aud_hallazgos", "aud_acciones", "aud_accesos")
#: Tablas de `TABLAS` retiradas después (cada una con su migración).
RETIRADAS = ("aud_accesos_registro",)    # D-15, migración 243
