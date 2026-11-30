"""Auditorías de todo tipo y motor de formularios común, F0 (30-11-2026, docs/AUDITORIAS.md).

Propuesta y decisiones del usuario: docs/propuestas/AUDITORIAS.md (§4.2, §5 F0 y §7: D1 módulo
propio, D2 unificar Certificaciones, D3 motor de formularios común, D7 PWA, D8 GPS por tipo).

Tablas nuevas (20), todas con `organization_id` NOT NULL y sus únicos con la empresa delante (la
RLS la aplica `env.py` tras el `upgrade`). Las mismas que `app/models/formularios.py` y
`app/models/auditorias.py`:

- motor de formularios: `frm_plantillas`, `frm_versiones`, `frm_bancos`, `frm_secciones`,
  `frm_preguntas`;
- auditorías: `aud_tipos`, `aud_niveles_lpa`, `aud_configuracion`, `aud_reglas_escalado`,
  `aud_ambitos`, `aud_programas`, `aud_planes`, `aud_auditorias`, `aud_respuestas`,
  `aud_hallazgos`, `aud_evidencias`, `aud_acciones`, `aud_escalados`, `aud_accesos`,
  `aud_accesos_registro`.

Datos (D2), idempotente y sin perder nada:

1. Por cada empresa con auditorías de Certificaciones, los 7 tipos que el código tenía fijos
   (`interna, certificacion_f1, certificacion_f2, seguimiento, renovacion, cliente,
   regulatoria`) más cualquier otro valor que aparezca, como filas de `aud_tipos` de familia
   `certificacion` (la siembra de la aplicación completa el resto y pone al día sus textos).
2. `cert_accesos`, `cert_accesos_registro`, `cert_auditorias`, `cert_hallazgos` y
   `cert_acciones` se copian a `aud_*` con los MISMOS ids y códigos (`origen =
   'certificacion'`; `programa_id` → `programa_cert_id`, `auditor_id` de la auditoría →
   `auditor_externo_id`; las acciones como `correctiva` con método `simple`; los accesos en
   modo `lectura`). Lo que ya está copiado (mismo id) no se vuelve a copiar.
3. **Comprobación** fila a fila (mismos ids y mismos valores en cada columna de origen). Si
   algo no cuadra, la migración PARA con el detalle y no borra nada.
4. Solo entonces: `cert_paquetes.acceso_id` pasa a apuntar a `aud_accesos` (lo único de fuera
   que referenciaba esas tablas) y se borran las 5 tablas de origen. Avisos, auditoría
   encadenada, tareas e instancias BPM guardan los ids, que no cambian.

Deshacer real: recrea las 5 tablas de Certificaciones, copia de vuelta las filas de origen
`certificacion` (mismos ids), comprueba, devuelve la clave ajena de `cert_paquetes` y borra las
20 tablas. Si el módulo ya tiene datos de trabajo propios (auditorías, hallazgos, acciones,
accesos, respuestas o evidencias de origen `auditorias`, o plantillas no sembradas) se niega,
salvo con `AUDITORIAS_DESHACER_DESCARTANDO=1` (esos datos no caben en las tablas antiguas).

Compatible con SQLite y Postgres. Idempotente: mira antes cada tabla, índice y fila.

Revision ID: 225_auditorias
Revises: 224_indice_de_conocimiento
"""
import json
import logging
import os
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "225_auditorias"
down_revision = "224_indice_de_conocimiento"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.225")

_TZ = sa.DateTime(timezone=True)
ORIGEN = "certificacion"


# ── Ayudas de columnas (congeladas: no importan los modelos) ──────────────────

def _id():
    return sa.Column("id", sa.String(36), primary_key=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _fk(nombre, destino, ondelete="SET NULL", nullable=True):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey(f"{destino}.id", ondelete=ondelete), nullable=nullable)


def _u(nombre):
    return _fk(nombre, "users")


def _s(nombre, n, nullable=True, defecto=None):
    return sa.Column(nombre, sa.String(n), nullable=nullable, server_default=defecto)


def _t(nombre, nullable=True):
    return sa.Column(nombre, sa.Text(), nullable=nullable)


def _j(nombre, nullable=True):
    return sa.Column(nombre, sa.JSON(), nullable=nullable)


def _b(nombre, defecto):
    return sa.Column(nombre, sa.Boolean(), nullable=False, server_default=sa.true() if defecto else sa.false())


def _i(nombre, defecto=None, nullable=True):
    return sa.Column(nombre, sa.Integer(), nullable=nullable,
                     server_default=str(defecto) if defecto is not None else None)


def _n(nombre, defecto=None, nullable=True):
    return sa.Column(nombre, sa.Float(), nullable=nullable,
                     server_default=str(defecto) if defecto is not None else None)


def _d(nombre):
    return sa.Column(nombre, sa.Date(), nullable=True)


def _f(nombre, nullable=True, ahora=False):
    return sa.Column(nombre, _TZ, nullable=nullable, server_default=sa.func.now() if ahora else None)


def _alta():
    return [_f("created_at", ahora=True), _f("updated_at")]


def _origen():
    return _s("origen", 20, False, "auditorias")


def _fk_tipo(tabla):
    return sa.ForeignKeyConstraint(["organization_id", "tipo"], ["aud_tipos.organization_id", "aud_tipos.clave"],
                                   name=f"fk_{tabla}_tipo")


#: Las 20 tablas nuevas, en orden de creación (padres antes). Igual que `TABLAS` de los modelos.
TABLAS = (
    "frm_plantillas", "frm_versiones", "frm_bancos", "frm_secciones", "frm_preguntas",
    "aud_tipos", "aud_niveles_lpa", "aud_configuracion", "aud_reglas_escalado", "aud_ambitos", "aud_programas",
    "aud_planes", "aud_auditorias", "aud_respuestas", "aud_hallazgos", "aud_evidencias", "aud_acciones",
    "aud_escalados", "aud_accesos", "aud_accesos_registro",
)


def _definicion() -> dict:
    """{tabla: (columnas y restricciones, índices simples, únicos {nombre: cols}, compuestos {nombre: cols})}."""
    return {
        "frm_plantillas": (
            [_id(), _org(), _s("clave", 80, False), _j("nombres", False), _j("descripciones"),
             _s("uso", 30, False, "auditoria"), _s("familia", 30), _s("estado", 15, False, "borrador"),
             _i("version_vigente"), _b("sembrada", False), _b("editada", False), _s("huella_semilla", 64),
             _u("autor_id"), *_alta()],
            ["organization_id", "uso", "estado", "autor_id"],
            {"uq_frm_plantillas_org_clave": ["organization_id", "clave"]}, {}),
        "frm_versiones": (
            [_id(), _org(), _fk("plantilla_id", "frm_plantillas", "CASCADE", False), _i("numero", nullable=False),
             _s("estado", 15, False, "borrador"), _j("idiomas"), _s("huella", 64), _t("notas_cambio"),
             _u("publicada_por"), _f("publicada_en"), _u("created_by"), _f("created_at", ahora=True)],
            ["organization_id", "plantilla_id", "publicada_por", "created_by"],
            {"uq_frm_versiones_org_plantilla_numero": ["organization_id", "plantilla_id", "numero"]}, {}),
        "frm_bancos": (
            [_id(), _org(), _s("clave", 80, False), _j("nombres", False), _j("descripciones"), _b("activo", True),
             _u("created_by"), *_alta()],
            ["organization_id", "created_by"],
            {"uq_frm_bancos_org_clave": ["organization_id", "clave"]}, {}),
        "frm_secciones": (
            [_id(), _org(), _fk("version_id", "frm_versiones", "CASCADE", False), _s("clave", 80, False),
             _i("orden", 0, False), _j("titulos", False), _j("descripciones"), _n("peso", 1.0, False),
             _j("visible_si")],
            ["organization_id", "version_id"],
            {"uq_frm_secciones_org_version_clave": ["organization_id", "version_id", "clave"]}, {}),
        "frm_preguntas": (
            [_id(), _org(), _fk("version_id", "frm_versiones", "CASCADE"), _fk("seccion_id", "frm_secciones", "CASCADE"),
             _fk("banco_id", "frm_bancos", "CASCADE"), _s("clave", 80, False), _i("orden", 0, False),
             _s("tipo", 20, False), _j("textos", False), _j("ayudas"), _fk("imagen_document_id", "documents"),
             _j("opciones"), _j("escala"), _s("unidad", 20), _n("tolerancia_min"), _n("tolerancia_max"),
             _b("obligatoria", True), _b("critica", False), _n("peso", 1.0, False), _n("puntos_max"),
             _b("permite_na", True), _s("evidencia", 15, False, "ninguna"), _b("evidencia_solo_si_falla", True),
             _j("visible_si"), _j("obligatoria_si"), _s("clasificacion_hallazgo", 30), _s("control_clave_comun", 80),
             _j("niveles_lpa"), _j("etiquetas_riesgo"), _i("muestras")],
            ["organization_id", "version_id", "seccion_id", "banco_id"],
            {"uq_frm_preguntas_org_version_clave": ["organization_id", "version_id", "clave"],
             "uq_frm_preguntas_org_banco_clave": ["organization_id", "banco_id", "clave"]}, {}),
        "aud_tipos": (
            [_id(), _org(), _s("clave", 60, False), _s("familia", 30, False), _j("nombres", False), _j("descripciones"),
             _n("escala_max", 100.0, False), _n("umbral_verde", 85.0, False), _n("umbral_ambar", 70.0, False),
             _j("clasificaciones"), _b("exige_independencia", True), _b("exige_firma_auditado", False),
             _b("exige_ubicacion", False), _s("proceso_bpm", 60), _s("tipo_retencion", 60), _s("plantilla_clave", 80),
             _s("color", 20), _s("icono", 40), _i("orden", 0, False), _b("activo", True), _b("sembrado", False),
             _b("editado", False), _s("huella_semilla", 64), *_alta()],
            ["organization_id", "familia"],
            {"uq_aud_tipos_org_clave": ["organization_id", "clave"]}, {}),
        "aud_niveles_lpa": (
            [_id(), _org(), _i("nivel", nullable=False), _j("nombres", False), _s("rol", 40), _s("equipo", 100),
             _s("frecuencia", 300), _i("escala_a_nivel"), _b("activo", True), *_alta()],
            ["organization_id"],
            {"uq_aud_niveles_lpa_org_nivel": ["organization_id", "nivel"]}, {}),
        "aud_configuracion": (
            [_id(), _org(), _fk("proyecto_acciones_id", "projects"), _i("dias_verificacion_eficacia", 30, False),
             _b("ubicacion_permitida", False), _i("fotos_max", 10, False), _i("foto_max_kb", 2048, False),
             _b("firma_exigida", False), _b("independencia_por_defecto", True), _b("disenador_no_publica", False),
             _b("ia_activada", False), _b("borrar_local_al_salir", True), _u("updated_por"), _f("updated_at")],
            ["organization_id", "updated_por"],
            {"uq_aud_configuracion_org": ["organization_id"]}, {}),
        "aud_reglas_escalado": (
            [_id(), _org(), _s("clave", 60, False), _j("nombres", False), _s("evento", 40, False), _j("condicion"),
             _i("tras_horas", 0, False), _s("destino", 20, False, "nivel_superior"), _s("destino_valor", 100),
             _s("proceso_bpm", 60), _b("activo", True), *_alta()],
            ["organization_id"],
            {"uq_aud_reglas_escalado_org_clave": ["organization_id", "clave"]}, {}),
        "aud_ambitos": (
            [_id(), _org(), _fk("padre_id", "aud_ambitos", "CASCADE"), _s("codigo", 60), _s("nombre", 200, False),
             _s("nivel", 20, False, "area"), _s("ruta", 2000, False), _i("profundidad", 0, False),
             _u("responsable_id"), _s("objeto_tipo", 30), _s("objeto_id", 36), _s("codigo_qr", 64), _b("activo", True),
             _u("created_by"), *_alta()],
            ["organization_id", "padre_id", "responsable_id", "created_by"],
            {"uq_aud_ambitos_org_codigo": ["organization_id", "codigo"],
             "uq_aud_ambitos_org_qr": ["organization_id", "codigo_qr"]},
            {"ix_aud_ambitos_objeto": ["organization_id", "objeto_tipo", "objeto_id"]}),
        "aud_programas": (
            [_id(), _org(), _s("codigo", 30, False), _s("nombre", 300, False), _i("anio"), _t("objetivos"),
             _t("riesgos"), _t("alcance"), _u("responsable_id"), _s("estado", 15, False, "borrador"),
             _u("aprobado_por"), _f("aprobado_en"), _u("created_by"), *_alta()],
            ["organization_id", "responsable_id", "aprobado_por", "created_by"],
            {"uq_aud_programas_org_codigo": ["organization_id", "codigo"]}, {}),
        "aud_planes": (
            [_id(), _org(), _s("codigo", 30, False), _s("nombre", 300, False), _s("tipo", 60, False),
             _fk("plantilla_id", "frm_plantillas"), _fk("programa_id", "aud_programas"), _j("ambito_ids"),
             _s("rrule", 500), _i("ventana_dias", 7, False), _i("nivel_lpa"), _j("auditores"),
             _s("estrategia", 15, False, "fija"), _i("aviso_dias", 2, False), _i("antelacion_dias", 14, False),
             _d("generado_hasta"), _b("activo", True), _u("created_by"), *_alta(), _fk_tipo("aud_planes")],
            ["organization_id", "programa_id", "created_by"],
            {"uq_aud_planes_org_codigo": ["organization_id", "codigo"]}, {}),
        "aud_auditorias": (
            [_id(), _org(), _origen(), _s("codigo", 30, False), _s("tipo", 60, False), _s("titulo", 300),
             _fk("version_id", "frm_versiones"), _fk("plan_id", "aud_planes"), _fk("programa_aud_id", "aud_programas"),
             _fk("programa_cert_id", "cert_programas", "CASCADE"), _fk("marco_id", "cert_marcos"),
             _fk("ambito_id", "aud_ambitos"), _i("nivel_lpa"), _s("estado", 15, False, "planificada"),
             _d("fecha_prevista"), _d("ventana_hasta"), _d("fecha_inicio"), _d("fecha_fin"), _f("iniciada_en"),
             _f("enviada_en"), _fk("entidad_id", "cert_entidades"), _fk("auditor_externo_id", "cert_auditores"),
             _u("auditor_usuario_id"), _j("equipo"), _u("responsable_id"), _u("auditado_id"), _t("plan"),
             _t("agenda"), _t("muestras"), _t("resultado"), _s("conclusion", 20), _n("nota"), _s("semaforo", 10),
             _fk("firma_auditor_document_id", "documents"), _fk("firma_auditado_document_id", "documents"),
             _j("ubicacion_inicio"), _j("ubicacion_fin"), _s("dispositivo", 120), _b("sin_conexion", False),
             _s("idioma", 5), _u("bloqueada_por"), _u("creado_por"), _f("cerrada_en"), *_alta(),
             _fk_tipo("aud_auditorias")],
            ["organization_id", "origen", "version_id", "plan_id", "programa_aud_id", "programa_cert_id", "ambito_id",
             "estado", "auditor_usuario_id", "responsable_id", "auditado_id", "bloqueada_por", "creado_por"],
            {"uq_aud_auditorias_org_codigo": ["organization_id", "codigo"]},
            {"ix_aud_auditorias_org_fecha": ["organization_id", "fecha_prevista"]}),
        "aud_respuestas": (
            [_id(), _org(), _fk("auditoria_id", "aud_auditorias", "CASCADE", False), _fk("pregunta_id", "frm_preguntas"),
             _s("pregunta_clave", 80, False), _i("muestra", 0, False), _j("valor"), _b("na", False), _n("puntos"),
             _n("puntos_max"), _b("falla", False), _t("comentario"), _u("respondida_por"), _f("respondida_en"),
             _f("recibida_en", ahora=True), _s("clave_idempotencia", 80), _b("cambiada_tras_envio", False),
             _t("motivo_cambio")],
            ["organization_id", "auditoria_id", "pregunta_id", "respondida_por"],
            {"uq_aud_respuestas_org_aud_preg_muestra": ["organization_id", "auditoria_id", "pregunta_clave", "muestra"],
             "uq_aud_respuestas_org_idempotencia": ["organization_id", "clave_idempotencia"]}, {}),
        "aud_hallazgos": (
            [_id(), _org(), _origen(), _fk("auditoria_id", "aud_auditorias", "CASCADE", False),
             _fk("programa_cert_id", "cert_programas", "CASCADE"), _fk("respuesta_id", "aud_respuestas"),
             _s("codigo", 30, False), _s("tipo", 30, False), _b("critica", False), _fk("control_id", "cert_controles"),
             _s("titulo", 300, False), _t("descripcion"), _s("estado", 15, False, "abierto"), _d("fecha_limite"),
             _s("destino", 15), _fk("riesgo_id", "risks"), _fk("leccion_id", "lecciones"), _u("corregido_por"),
             _f("corregido_en"), _u("cerrado_por"), _f("cerrado_en"), _u("creado_por"), *_alta()],
            ["organization_id", "origen", "auditoria_id", "programa_cert_id", "estado", "corregido_por", "cerrado_por",
             "creado_por"],
            {"uq_aud_hallazgos_org_codigo": ["organization_id", "codigo"]}, {}),
        "aud_evidencias": (
            [_id(), _org(), _fk("auditoria_id", "aud_auditorias", "CASCADE", False),
             _fk("respuesta_id", "aud_respuestas", "CASCADE"), _fk("hallazgo_id", "aud_hallazgos"),
             _s("tipo", 15, False), _fk("document_id", "documents"), _s("huella", 64), _b("anotada", False),
             _j("ubicacion"), _f("tomada_en"), _u("subida_por"), _f("created_at", ahora=True)],
            ["organization_id", "auditoria_id", "respuesta_id", "hallazgo_id", "document_id", "subida_por",
             "created_at"],
            {}, {}),
        "aud_acciones": (
            [_id(), _org(), _origen(), _fk("hallazgo_id", "aud_hallazgos", "CASCADE", False),
             _s("clase", 15, False, "correctiva"), _s("metodo", 15, False, "simple"), _j("analisis"),
             _t("analisis_causa"), _t("plan", False), _u("responsable_id"), _d("fecha_limite"),
             _s("estado", 15, False, "abierta"), _fk("task_id", "tasks"), _fk("project_id", "projects"),
             _u("hecho_por"), _f("hecho_en"), _t("verificacion"), _d("verificar_el"), _u("verificado_por"),
             _f("verificado_en"), _f("aviso_vencida_en"), _u("creado_por"), *_alta()],
            ["organization_id", "origen", "hallazgo_id", "responsable_id", "task_id", "hecho_por", "verificado_por",
             "creado_por"],
            {}, {}),
        "aud_escalados": (
            [_id(), _org(), _fk("regla_id", "aud_reglas_escalado"), _s("evento", 40, False), _s("entidad", 20, False),
             _s("entidad_id", 36, False), _i("nivel", 1, False), _u("destinatario_id"), _s("bpm_instancia_id", 36),
             _f("en", ahora=True), _f("resuelto_en")],
            ["organization_id", "regla_id", "destinatario_id", "en"],
            {}, {"ix_aud_escalados_objeto": ["organization_id", "entidad", "entidad_id"]}),
        "aud_accesos": (
            [_id(), _org(), _origen(), _fk("auditor_id", "cert_auditores", "CASCADE"),
             _fk("programa_cert_id", "cert_programas", "CASCADE"), _fk("auditoria_id", "aud_auditorias", "CASCADE"),
             _fk("plan_id", "aud_planes", "CASCADE"), _s("modo", 10, False, "lectura"), _s("token_hash", 64, False),
             _f("desde", False), _f("hasta", False), _f("revocado_en"), _u("revocado_por"), _u("creado_por"),
             _f("ultimo_uso_en"), _i("usos", 0, False), _f("created_at", ahora=True)],
            ["organization_id", "origen", "auditor_id", "programa_cert_id", "auditoria_id", "plan_id", "token_hash",
             "revocado_por", "creado_por"],
            {"uq_aud_accesos_org_token": ["organization_id", "token_hash"]}, {}),
        "aud_accesos_registro": (
            [_id(), _org(), _origen(), _fk("acceso_id", "aud_accesos", "CASCADE", False), _s("recurso", 60, False),
             _s("detalle", 300), _s("ip", 64), _f("en", ahora=True)],
            ["organization_id", "origen", "acceso_id", "en"],
            {}, {}),
    }


# ── Las 5 tablas de Certificaciones (definición de la 212, congelada: para deshacer) ──

LEGADAS = ("cert_accesos", "cert_accesos_registro", "cert_auditorias", "cert_hallazgos", "cert_acciones")


def _definicion_legada() -> dict:
    return {
        "cert_accesos": (
            [_id(), _org(), _fk("auditor_id", "cert_auditores", "CASCADE", False),
             _fk("programa_id", "cert_programas", "CASCADE", False), _s("token_hash", 64, False),
             _f("desde", False), _f("hasta", False), _f("revocado_en"), _u("revocado_por"), _u("creado_por"),
             _f("ultimo_uso_en"), _i("usos", 0, False), _f("created_at", ahora=True)],
            ["organization_id", "auditor_id", "programa_id", "token_hash", "revocado_por", "creado_por"],
            {"uq_cert_accesos_org_token": ["organization_id", "token_hash"]}, {}),
        "cert_accesos_registro": (
            [_id(), _org(), _fk("acceso_id", "cert_accesos", "CASCADE", False), _s("recurso", 60, False),
             _s("detalle", 300), _s("ip", 64), _f("en", ahora=True)],
            ["organization_id", "acceso_id", "en"], {}, {}),
        "cert_auditorias": (
            [_id(), _org(), _fk("programa_id", "cert_programas", "CASCADE", False), _s("codigo", 30, False),
             _s("tipo", 25, False), _fk("marco_id", "cert_marcos"), _s("estado", 15, False, "planificada"),
             _d("fecha_inicio"), _d("fecha_fin"), _fk("entidad_id", "cert_entidades"),
             _fk("auditor_id", "cert_auditores"), _u("responsable_id"), _t("plan"), _t("agenda"), _t("muestras"),
             _t("resultado"), _s("conclusion", 20), _u("creado_por"), _f("cerrada_en"), *_alta()],
            ["organization_id", "programa_id", "estado", "responsable_id", "creado_por"],
            {"uq_cert_auditorias_org_codigo": ["organization_id", "codigo"]}, {}),
        "cert_hallazgos": (
            [_id(), _org(), _fk("auditoria_id", "cert_auditorias", "CASCADE", False),
             _fk("programa_id", "cert_programas", "CASCADE", False), _s("codigo", 30, False), _s("tipo", 15, False),
             _fk("control_id", "cert_controles"), _s("titulo", 300, False), _t("descripcion"),
             _s("estado", 15, False, "abierto"), _d("fecha_limite"), _u("corregido_por"), _f("corregido_en"),
             _u("cerrado_por"), _f("cerrado_en"), _u("creado_por"), *_alta()],
            ["organization_id", "auditoria_id", "programa_id", "estado", "corregido_por", "cerrado_por", "creado_por"],
            {"uq_cert_hallazgos_org_codigo": ["organization_id", "codigo"]}, {}),
        "cert_acciones": (
            [_id(), _org(), _fk("hallazgo_id", "cert_hallazgos", "CASCADE", False), _t("analisis_causa"),
             _t("plan", False), _u("responsable_id"), _d("fecha_limite"), _s("estado", 15, False, "abierta"),
             _fk("task_id", "tasks"), _fk("project_id", "projects"), _u("hecho_por"), _f("hecho_en"),
             _t("verificacion"), _u("verificado_por"), _f("verificado_en"), _f("aviso_vencida_en"),
             _u("creado_por"), *_alta()],
            ["organization_id", "hallazgo_id", "responsable_id", "task_id", "hecho_por", "verificado_por",
             "creado_por"],
            {}, {}),
    }


#: Origen → destino: (tabla nueva, columnas renombradas, valores fijos en la nueva).
MAPA = {
    "cert_accesos": ("aud_accesos", {"programa_id": "programa_cert_id"}, {"origen": ORIGEN, "modo": "lectura"}),
    "cert_accesos_registro": ("aud_accesos_registro", {}, {"origen": ORIGEN}),
    "cert_auditorias": ("aud_auditorias", {"programa_id": "programa_cert_id", "auditor_id": "auditor_externo_id"},
                        {"origen": ORIGEN, "sin_conexion": False}),
    "cert_hallazgos": ("aud_hallazgos", {"programa_id": "programa_cert_id"}, {"origen": ORIGEN, "critica": False}),
    "cert_acciones": ("aud_acciones", {}, {"origen": ORIGEN, "clase": "correctiva", "metodo": "simple"}),
}

#: Los 7 tipos que Certificaciones tenía fijos (`TIPOS` de certificaciones/auditorias.py), con sus
#: nombres congelados aquí; la siembra de la aplicación (`app/data/auditorias/tipos.yaml`) los pone
#: al día porque nadie los ha editado.
TIPOS_CERT = {
    "interna": {"es": "Auditoría interna (certificación)", "en": "Internal audit (certification)", "zh": "内部审核（认证）"},
    "certificacion_f1": {"es": "Certificación fase 1", "en": "Certification stage 1", "zh": "认证第一阶段"},
    "certificacion_f2": {"es": "Certificación fase 2", "en": "Certification stage 2", "zh": "认证第二阶段"},
    "seguimiento": {"es": "Auditoría de seguimiento", "en": "Surveillance audit", "zh": "监督审核"},
    "renovacion": {"es": "Auditoría de renovación", "en": "Recertification audit", "zh": "再认证审核"},
    "cliente": {"es": "Auditoría de cliente (certificación)", "en": "Customer audit (certification)",
                "zh": "客户审核（认证）"},
    "regulatoria": {"es": "Auditoría regulatoria (certificación)", "en": "Regulatory audit (certification)",
                    "zh": "监管审核（认证）"},
}


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: se para sin borrar nada."""


# ── Ayudas de esquema ─────────────────────────────────────────────────────────

def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> list:
    return [c["name"] for c in sa.inspect(bind).get_columns(tabla)]


def _indices(bind, tabla) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


def _crear(definicion: dict, orden) -> None:
    bind = op.get_bind()
    for tabla in orden:
        columnas, simples, unicos, compuestos = definicion[tabla]
        if tabla not in _tablas(bind):
            op.create_table(tabla, *columnas)
        hay = _indices(bind, tabla)
        for col in simples:
            nombre = f"ix_{tabla}_{col}"
            if nombre not in hay:
                op.create_index(nombre, tabla, [col])
        for nombre, cols in unicos.items():
            if nombre not in hay:
                op.create_index(nombre, tabla, cols, unique=True)
        for nombre, cols in compuestos.items():
            if nombre not in hay:
                op.create_index(nombre, tabla, cols)


def _repuntar_paquetes(destino: str) -> None:
    """`cert_paquetes.acceso_id` → `<destino>.id` (ON DELETE SET NULL). Nada si ya apunta allí."""
    bind = op.get_bind()
    if "cert_paquetes" not in _tablas(bind):
        return
    fks = [f for f in sa.inspect(bind).get_foreign_keys("cert_paquetes") if f["constrained_columns"] == ["acceso_id"]]
    if fks and fks[0]["referred_table"] == destino:
        return
    if bind.dialect.name == "sqlite":
        convencion = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}
        with op.batch_alter_table("cert_paquetes", recreate="always", naming_convention=convencion) as b:
            if fks:
                nombre = fks[0].get("name") or f"fk_cert_paquetes_acceso_id_{fks[0]['referred_table']}"
                b.drop_constraint(nombre, type_="foreignkey")
            b.create_foreign_key(f"fk_cert_paquetes_acceso_id_{destino}", destino, ["acceso_id"], ["id"],
                                 ondelete="SET NULL")
    else:
        for f in fks:
            op.drop_constraint(f["name"], "cert_paquetes", type_="foreignkey")
        op.create_foreign_key(f"fk_cert_paquetes_acceso_id_{destino}", "cert_paquetes", destino, ["acceso_id"],
                              ["id"], ondelete="SET NULL")


# ── Datos: de Certificaciones a Auditorías (y vuelta) ─────────────────────────

def _ahora():
    return datetime.now(timezone.utc)


def _sembrar_tipos_cert(bind) -> int:
    """Los tipos de familia `certificacion` que necesitan las auditorías que se van a copiar."""
    if "cert_auditorias" not in _tablas(bind):
        return 0
    pares = {(o, t) for o, t in bind.execute(sa.text("SELECT DISTINCT organization_id, tipo FROM cert_auditorias"))}
    for org in {o for o, _ in pares}:
        pares |= {(org, t) for t in TIPOS_CERT}
    nuevos = 0
    for orden, (org, clave) in enumerate(sorted(pares)):
        if bind.execute(sa.text("SELECT 1 FROM aud_tipos WHERE organization_id = :o AND clave = :c"),
                        {"o": org, "c": clave}).first() is not None:
            continue
        nombres = TIPOS_CERT.get(clave) or {"es": clave, "en": clave, "zh": clave}
        bind.execute(sa.text(
            "INSERT INTO aud_tipos (id, organization_id, clave, familia, nombres, escala_max, umbral_verde, "
            "umbral_ambar, clasificaciones, exige_independencia, exige_firma_auditado, exige_ubicacion, proceso_bpm, "
            "orden, activo, sembrado, editado, created_at) VALUES (:id, :o, :c, 'certificacion', :n, 100, 85, 70, :cl, "
            ":ind, :fir, :ubi, 'audit_execution', :ord, :act, :sem, :edi, :t)"),
            {"id": str(uuid.uuid4()), "o": org, "c": clave, "n": json.dumps(nombres, ensure_ascii=False),
             "cl": json.dumps(["nc_mayor", "nc_menor", "observacion", "oportunidad"]), "ind": True, "fir": False,
             "ubi": False, "ord": orden, "act": True, "sem": True, "edi": False, "t": _ahora()})
        nuevos += 1
    return nuevos


def _copiar(bind, origen: str, destino: str, renombres: dict, fijos: dict, *, filtro: str = "") -> int:
    """Copia las filas de `origen` que aún no estén en `destino` (mismo id). Devuelve cuántas."""
    cols_origen = _columnas(bind, origen)
    cols_destino = set(_columnas(bind, destino))
    hechos = {i for (i,) in bind.execute(sa.text(f"SELECT id FROM {destino}"))}  # noqa: S608
    filas = list(bind.execute(sa.text(f"SELECT * FROM {origen} {filtro}")).mappings())  # noqa: S608
    copiadas = 0
    for fila in filas:
        if fila["id"] in hechos:
            continue
        valores = {renombres.get(c, c): fila[c] for c in cols_origen if renombres.get(c, c) in cols_destino}
        valores.update({k: v for k, v in fijos.items() if k in cols_destino})
        nombres = ", ".join(valores)
        marcas = ", ".join(f":{k}" for k in valores)
        bind.execute(sa.text(f"INSERT INTO {destino} ({nombres}) VALUES ({marcas})"), valores)  # noqa: S608
        copiadas += 1
    return copiadas


def _normal(v):
    return None if v is None else str(v)


def comprobar(bind, *, inverso: bool = False) -> dict:
    """Cada fila de origen está en el destino con el mismo id y los mismos valores. Si no, `MigracionNoCuadra`.

    `inverso=False`: de `cert_*` a `aud_*` (subida). `inverso=True`: de `aud_*` (origen
    `certificacion`) a `cert_*` (bajada). Devuelve {tabla: filas comprobadas}.
    """
    informe, fallos = {}, []
    for legada, (nueva, renombres, _) in MAPA.items():
        a, b = (nueva, legada) if inverso else (legada, nueva)
        if a not in _tablas(bind) or b not in _tablas(bind):
            continue
        cols = _columnas(bind, legada)
        pares = [(c, renombres.get(c, c)) for c in cols]
        sel_leg = ", ".join(c for c, _ in pares)
        sel_new = ", ".join(n for _, n in pares)
        leg = {r[0]: tuple(_normal(x) for x in r) for r in bind.execute(
            sa.text(f"SELECT {sel_leg} FROM {legada}"))}  # noqa: S608
        new = {r[0]: tuple(_normal(x) for x in r) for r in bind.execute(
            sa.text(f"SELECT {sel_new} FROM {nueva} WHERE origen = :o"), {"o": ORIGEN})}  # noqa: S608
        fuente, copia = (new, leg) if inverso else (leg, new)
        faltan = sorted(set(fuente) - set(copia))
        distintas = sorted(i for i in set(fuente) & set(copia) if fuente[i] != copia[i])
        sobran = sorted(set(copia) - set(fuente))
        if faltan or distintas or sobran:
            fallos.append(f"{a} → {b}: faltan {len(faltan)} {faltan[:5]}, distintas {len(distintas)} "
                          f"{distintas[:5]}, sobran {len(sobran)} {sobran[:5]}")
        informe[a] = len(fuente)
    if fallos:
        raise MigracionNoCuadra("225: la copia no cuadra; no se ha borrado nada. " + " | ".join(fallos))
    return informe


def migrar_certificaciones(bind, *, borrar: bool = True, repuntar=None) -> dict:
    """De `cert_*` a `aud_*` con los mismos ids; comprueba y, si `borrar`, retira las tablas de origen.

    Idempotente: lo ya copiado no se repite; sin tablas de origen no hace nada. `repuntar` es
    la función que mueve la clave ajena de `cert_paquetes` (en la migración, `_repuntar_paquetes`).
    """
    presentes = [t for t in LEGADAS if t in _tablas(bind)]
    if not presentes:
        return {"sin_origen": True}
    informe = {"tipos": _sembrar_tipos_cert(bind), "copiadas": {}}
    for legada in ("cert_accesos", "cert_accesos_registro", "cert_auditorias", "cert_hallazgos", "cert_acciones"):
        if legada in presentes:
            nueva, renombres, fijos = MAPA[legada]
            informe["copiadas"][legada] = _copiar(bind, legada, nueva, renombres, fijos)
    informe["comprobadas"] = comprobar(bind)
    if borrar:
        if repuntar is not None:
            repuntar("aud_accesos")
        for legada in reversed(LEGADAS):
            if legada in _tablas(bind):
                sa.Table(legada, sa.MetaData()).drop(bind)
        informe["borradas"] = list(reversed(presentes))
    return informe


def datos_propios_del_modulo(bind) -> dict:
    """Datos de trabajo que no caben en las tablas antiguas (los perdería un `downgrade`)."""
    cuenta = {}
    for tabla in ("aud_auditorias", "aud_hallazgos", "aud_acciones", "aud_accesos", "aud_accesos_registro"):
        if tabla in _tablas(bind):
            cuenta[tabla] = bind.execute(sa.text(
                f"SELECT COUNT(*) FROM {tabla} WHERE origen <> :o"), {"o": ORIGEN}).scalar() or 0  # noqa: S608
    for tabla in ("aud_respuestas", "aud_evidencias"):
        if tabla in _tablas(bind):
            cuenta[tabla] = bind.execute(sa.text(f"SELECT COUNT(*) FROM {tabla}")).scalar() or 0  # noqa: S608
    if "frm_plantillas" in _tablas(bind):
        cuenta["frm_plantillas"] = bind.execute(sa.text(
            "SELECT COUNT(*) FROM frm_plantillas WHERE sembrada = :f"), {"f": False}).scalar() or 0
    return {k: v for k, v in cuenta.items() if v}


def devolver_a_certificaciones(bind) -> dict:
    """Bajada de datos: las filas de origen `certificacion` vuelven a `cert_*` (que ya existen)."""
    informe = {}
    inverso = {"cert_accesos": {"programa_cert_id": "programa_id"},
               "cert_accesos_registro": {},
               "cert_auditorias": {"programa_cert_id": "programa_id", "auditor_externo_id": "auditor_id"},
               "cert_hallazgos": {"programa_cert_id": "programa_id"},
               "cert_acciones": {}}
    for legada in ("cert_accesos", "cert_accesos_registro", "cert_auditorias", "cert_hallazgos", "cert_acciones"):
        nueva = MAPA[legada][0]
        if nueva not in _tablas(bind):
            continue
        informe[legada] = _copiar(bind, nueva, legada, inverso[legada], {}, filtro=f"WHERE origen = '{ORIGEN}'")
    informe["comprobadas"] = comprobar(bind, inverso=True)
    return informe


# ── upgrade / downgrade ───────────────────────────────────────────────────────

def upgrade() -> None:
    _crear(_definicion(), TABLAS)
    bind = op.get_bind()
    # Copia y comprobación (para sin borrar si no cuadra); el borrado, aquí abajo y solo después.
    informe = migrar_certificaciones(bind, borrar=False)
    if not informe.get("sin_origen"):
        _repuntar_paquetes("aud_accesos")
        for legada in reversed(LEGADAS):
            if legada in _tablas(bind):
                op.drop_table(legada)   # destructiva: ver alembic/NAMING_CONVENTION.md
    logger.info("225: auditorías listas: %s", informe)


def downgrade() -> None:
    bind = op.get_bind()
    propios = datos_propios_del_modulo(bind)
    if propios and os.environ.get("AUDITORIAS_DESHACER_DESCARTANDO") != "1":
        raise RuntimeError(
            "225: el módulo Auditorías tiene datos propios que no caben en las tablas de Certificaciones "
            f"({propios}). No se deshace. Para descartarlos a sabiendas: AUDITORIAS_DESHACER_DESCARTANDO=1")
    _crear(_definicion_legada(), LEGADAS)
    informe = devolver_a_certificaciones(bind)
    _repuntar_paquetes("cert_accesos")
    for tabla in reversed(TABLAS):
        if tabla in _tablas(bind):
            op.drop_table(tabla)
    logger.info("225: deshecho; Certificaciones vuelve a sus tablas: %s", informe)
