"""Bloqueo legal en la capa de persistencia (auditoria 2026-11).

Lo que coincide con un bloqueo legal activo no se borra, venga de donde venga:
lo impide un `before_flush` registrado en `app/models/governance.py`. Vivia en
`app/services/retencion.py`, asi que un modelo importaba un servicio (capa
invertida). Aqui solo depende de modelos y de `app.db`; las politicas de
retencion (`app/services/retencion.py`) lo importan de aqui.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from sqlalchemy import false, func, or_

from app.core.errores import ErrorDeDominio
from sqlalchemy import and_, exists, select


@dataclass(frozen=True)
class Tipo:
    modelo: Callable                  # devuelve la clase (import diferido)
    fecha: Callable                   # (Modelo) -> expresión de la fecha que cuenta
    condicion: Optional[Callable]     # (Modelo) -> filtro extra (p. ej. sólo cerrados)
    campos: tuple[str, ...]           # campos por los que se puede bloquear
    #: Columna de empresa del modelo (todas `organization_id` desde la migracion 200, B-MOD1).
    columna_empresa: str = "organization_id"
    #: D-27 (01-12-2026, migración 257): tipos sobre `documents` propiedad de un módulo. El módulo dueño
    #: (`documents.modulo`; vacío = documento del gestor) y cómo se lee cada campo de bloqueo en el
    #: documento: `("col", columna)`, `("enlace", entidad)` (ficha enlazada) o `("meta", clave)`.
    modulo: Optional[str] = None
    traduccion: Optional[dict] = None

    def empresa(self, M):
        """La columna de empresa del modelo `M`."""
        return getattr(M, self.columna_empresa)


def _ticket():
    # import tardío: ciclo con app.models.service_desk.tickets
    from app.models.service_desk.tickets import Ticket
    return Ticket


def _documento():
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document
    return Document


def _conversacion():
    # import tardío: ciclo con app.models.ai_chat
    from app.models.ai_chat import AIConversation
    return AIConversation


def _uso_ia():
    # import tardío: ciclo con app.models.ai_providers
    from app.models.ai_providers import AIUsageLog
    return AIUsageLog


def _aviso():
    # import tardío: ciclo con app.models.enterprise
    from app.models.enterprise import Notification
    return Notification


# Segunda auditoría 2026-11: registros técnicos con datos personales que
# también tienen que poder retenerse (y bloquearse).
def _entrega_webhook():
    # import tardío: ciclo con app.models.enterprise
    from app.models.enterprise import WebhookDelivery
    return WebhookDelivery


def _recepcion_de_webhook():
    # import tardío: ciclo con app.models.webhooks_entrantes
    from app.models.webhooks_entrantes import WebhookEntranteRecepcion
    return WebhookEntranteRecepcion


def _correo():
    # import tardío: ciclo con app.models.cab
    from app.models.cab import EmailLog
    return EmailLog


def _orden_de_voz():
    # import tardío: ciclo con app.models.ai_chat
    from app.models.ai_chat import AIVoiceCommand
    return AIVoiceCommand


def _chat_del_portal():
    # import tardío: ciclo con app.models.ai_chat
    from app.models.ai_chat import AIClientChatSession
    return AIClientChatSession


def _justificante_de_gasto():
    # D-27 (migración 257): documentos del gestor del módulo `gastos`.
    return _documento()


def _de_modulo(modulo: str, extra=None):
    """D-27: condición de un tipo sobre documentos de un módulo (y la suya propia, si la tiene)."""
    def _condicion(M):
        base = M.modulo == modulo
        return base & extra(M) if extra is not None else base
    return _condicion


def _documento_de_ausencia():
    # import tardío: ciclo con app.models.ausencias
    from app.models.ausencias import DocumentoDeAusencia
    return DocumentoDeAusencia


# Rev. 193: clientes internos (docs/CLIENTES_INTERNOS.md §7).
def _satisfaccion_interna():
    # import tardío: ciclo con app.models.nps
    from app.models.nps import ClientNPS
    return ClientNPS


# 24-11-2026 (salud del cliente): NPS de clientes externos (nombre de quien
# responde y comentario = datos personales) y fotos de salud (sin datos
# personales; histórico que crece con cada recálculo).
def _respuesta_nps():
    # import tardío: ciclo con app.models.nps
    from app.models.nps import ClientNPS
    return ClientNPS


def _foto_de_salud():
    # import tardío: ciclo con app.models.nps
    from app.models.nps import ClientHealthSnapshot
    return ClientHealthSnapshot


def _designacion_interna():
    # import tardío: ciclo con app.models.clientes_internos
    from app.models.clientes_internos import InternalClientRole
    return InternalClientRole


def _cargo_interno():
    # import tardío: ciclo con app.models.clientes_internos
    from app.models.clientes_internos import InternalCharge
    return InternalCharge


def _estancia_en_cliente():
    # import tardío: ciclo con app.models.fde
    from app.models.fde import EstanciaEnCliente
    return EstanciaEnCliente


def _contacto_de_cliente():
    # import tardío: ciclo con app.models.clients
    from app.models.clients import ClientContact
    return ClientContact


def _horas_extra():
    # import tardío: ciclo con app.models.horas_extra
    from app.models.horas_extra import PeticionDeHorasExtra
    return PeticionDeHorasExtra


def _reunion():
    # import tardío: ciclo con app.models.ai_chat
    from app.models.ai_chat import AIMeeting
    return AIMeeting


def _copias_de_bi(M):
    """Los bloques JSON de BI que son copias de datos (PENDIENTE 25: también el uso de Microsoft 365)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bi_datos_personales import COPIAS_CON_PERSONAS
    return or_(*[M.key.like(p + "%") for p in COPIAS_CON_PERSONAS])


def _es_copia_de_bi(obj) -> bool:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.bi_datos_personales import COPIAS_CON_PERSONAS
    return str(getattr(obj, "key", "") or "").startswith(COPIAS_CON_PERSONAS)


def _documento_de_proveedor():
    # D-27 (migración 257): los documentos de proveedor son documentos del gestor del módulo `proveedores`.
    return _documento()


def _acceso_de_proveedor():
    # import tardío: ciclo con app.models.proveedores
    from app.models.proveedores import SupplierAccessGrant
    return SupplierAccessGrant


def _foto_de_configuracion():
    # import tardío: ciclo con app.models.cmdb_software
    from app.models.cmdb_software import SoftwareConfigSnapshot
    return SoftwareConfigSnapshot


def _hallazgo():
    # import tardío: ciclo con app.models.cmdb_software
    from app.models.cmdb_software import VulnerabilityFinding
    return VulnerabilityFinding


def _foto_de_riesgo():
    # import tardío: ciclo con app.models.cmdb_riesgo
    from app.models.cmdb_riesgo import RiskSnapshot
    return RiskSnapshot


def _intento_de_explotacion():
    # import tardío: ciclo con app.models.cmdb_riesgo
    from app.models.cmdb_riesgo import ExploitEvent
    return ExploitEvent


def _aviso_de_riesgo():
    # import tardío: ciclo con app.models.cmdb_riesgo
    from app.models.cmdb_riesgo import RiskAlertLog
    return RiskAlertLog


def _expediente_de_demanda():
    # import tardío: ciclo con app.models.demanda
    from app.models.demanda import DemandRequest
    return DemandRequest


# Auditoria 2026-11-22 (A-MOD3): tablas con datos personales (IP, correo,
# payloads) que no tenian retencion ni purga.

def _envio_de_formulario():
    # import tardío: ciclo con app.models.public_forms
    from app.models.public_forms import PublicFormSubmission
    return PublicFormSubmission


def _sesion_de_usuario():
    # import tardío: ciclo con app.models.sessions
    from app.models.sessions import UserSession
    return UserSession


def _evento_de_seguridad():
    # import tardío: ciclo con app.models.security_observability
    from app.models.security_observability import SecurityEvent
    return SecurityEvent


def _deteccion_de_seguridad():
    # import tardío: ciclo con app.models.security_observability
    from app.models.security_observability import SecurityDetection
    return SecurityDetection


def _anomalia_de_acceso():
    # import tardío: ciclo con app.models.security_observability
    from app.models.security_observability import LoginAnomaly
    return LoginAnomaly




def _accion_de_ia():
    # import tardío: ciclo con app.models.ai_chat
    from app.models.ai_chat import AIActionLog
    return AIActionLog




# 23-11-2026: políticas de cuenta (docs/seguridad/politicas_de_cuenta.md).
def _historial_de_contrasenas():
    # import tardío: ciclo con app.models.seguridad_de_cuentas
    from app.models.seguridad_de_cuentas import PasswordHistory
    return PasswordHistory


def _dispositivo_de_confianza():
    # import tardío: ciclo con app.models.seguridad_de_cuentas
    from app.models.seguridad_de_cuentas import TrustedDevice
    return TrustedDevice


def _solicitud_de_seguridad():
    # import tardío: ciclo con app.models.seguridad_de_cuentas
    from app.models.seguridad_de_cuentas import SecurityChangeRequest
    return SecurityChangeRequest


def _campana_de_recertificacion():
    # import tardío: ciclo con app.models.seguridad_de_cuentas
    from app.models.seguridad_de_cuentas import AccessReviewCampaign
    return AccessReviewCampaign


def _registro_de_jira():
    # import tardío: ciclo con app.models.jira_integration
    from app.models.jira_integration import JiraSyncLog
    return JiraSyncLog


def _sesion_de_voz():
    # import tardío: ciclo con app.models.service_desk.datos_propios
    from app.models.service_desk.datos_propios import VoiceSession
    return VoiceSession


def _hueco_de_conocimiento():
    # import tardío: ciclo con app.models.service_desk.kb_calidad
    from app.models.service_desk.kb_calidad import KBGap
    return KBGap


# Migracion 202: «Mi cuaderno» (docs/CUADERNO.md §GRC).
def _cuaderno():
    # import tardío: ciclo con app.models.cuaderno
    from app.models.cuaderno import Notebook
    return Notebook


def _pagina_de_cuaderno():
    # import tardío: ciclo con app.models.cuaderno
    from app.models.cuaderno import NotebookPage
    return NotebookPage


def _adjunto_de_cuaderno():
    # D-27 (migración 257): documentos del gestor del módulo `cuaderno`.
    return _documento()


# 23-11-2026: definidas ANTES de TIPOS (se usaban antes de existir: NameError al importar y 500 en cualquier borrado).
def _instancia_bpmn():
    # import tardío: ciclo con app.models.bpmn_process
    from app.models.bpmn_process import BPMNInstance
    return BPMNInstance


def _ejecucion_ticket_pr():
    # import tardío: ciclo con app.models.ticket_a_pr
    from app.models.ticket_a_pr import TicketPrRun
    return TicketPrRun


_ESTADOS_FINALES_TPR = ("rejected", "blocked", "failed", "cancelled", "cab_rejected", "merged", "closed")


# Migracion 206 (docs/PIR.md): definida ANTES de TIPOS, como las anteriores.
def _revision_pir():
    # import tardío: ciclo con app.models.pir
    from app.models.pir import PirRevision
    return PirRevision


# Migracion 209 (chat del portal completo, docs/portal/CHAT_DEL_PORTAL.md):
# definidas ANTES de TIPOS, como las anteriores.
def _adjunto_del_chat_del_portal():
    # D-27 (migración 257): documentos del gestor del módulo `chat_portal`.
    return _documento()


def _version_de_mensaje_del_portal():
    # import tardío: ciclo con app.models.portal_conversations
    from app.models.portal_conversations import PortalConversationMessageVersion
    return PortalConversationMessageVersion


def _llamada_del_portal():
    # import tardío: ciclo con app.models.portal_conversations
    from app.models.portal_conversations import PortalConversationCall
    return PortalConversationCall


# Migracion 211 (chat en vivo de Soporte completo, docs/portal/CHAT_DEL_PORTAL.md §10).
def _adjunto_del_chat_en_vivo():
    # D-27 (migración 257): documentos del gestor del módulo `chat_en_vivo`.
    return _documento()


def _version_de_mensaje_del_chat_en_vivo():
    # import tardío: ciclo con app.models.service_desk.mercado
    from app.models.service_desk.mercado import ChannelMessageVersion
    return ChannelMessageVersion


def _llamada_del_chat_en_vivo():
    # import tardío: ciclo con app.models.service_desk.mercado
    from app.models.service_desk.mercado import ChannelCall
    return ChannelCall


# Migracion 214 (grabacion con consentimiento, docs/portal/CHAT_DEL_PORTAL.md §11).
def _consentimiento_de_grabacion():
    # import tardío: ciclo con app.models.grabacion_con_clientes
    from app.models.grabacion_con_clientes import PortalCallRecordingConsent
    return PortalCallRecordingConsent


def _grabacion_de_llamada():
    # import tardío: ciclo con app.models.collaboration
    from app.models.collaboration import CollaborationRecording
    return CollaborationRecording


def _transcripcion_de_llamada():
    # import tardío: ciclo con app.models.collaboration
    from app.models.collaboration import CollaborationTranscript
    return CollaborationTranscript


# Migracion 212 (certificaciones, docs/CERTIFICACIONES.md §GRC): definidas ANTES de TIPOS.
def _cert_modelo(nombre: str):
    def _m():
        # import tardío: ciclo con app.models
        from app.models import certificaciones
        return getattr(certificaciones, nombre)
    return _m


# Migración 215 (motor analítico, docs/MOTOR_ANALITICO.md §7): definidas ANTES de TIPOS.
def _analitica_modelo(nombre: str):
    def _m():
        # import tardío: ciclo con app.models
        from app.models import analitica
        return getattr(analitica, nombre)
    return _m


def _ajuste():
    # import tardío: ciclo con app.models.settings
    from app.models.settings import AppSetting
    return AppSetting


def _comentario_de_panel():
    # import tardío: ciclo con app.models.bi_collaboration
    from app.models.bi_collaboration import DashboardComment
    return DashboardComment


# Migración 225 (auditorías, docs/AUDITORIAS.md §6): ANTES de TIPOS.
def _envio_de_formulario():
    # import tardío: ciclo con app.models.formularios
    from app.models.formularios import FrmEnvio
    return FrmEnvio


def _envio_huerfano(M):
    """El registro de origen del envío ya no existe (F7)."""
    # import tardío: ciclo con app.models.alm
    from app.models.alm import ALMActa
    # import tardío: ciclo con app.models.performance
    from app.models.performance import PerformanceReview
    # import tardío: ciclo con app.models.pir
    from app.models.pir import PirRevision
    # import tardío: ciclo con app.models.public_forms
    from app.models.public_forms import PublicFormSubmission
    # import tardío: ciclo con app.models.service_desk
    from app.models.service_desk import Ticket
    origenes = (("pir_revision", PirRevision), ("evaluacion_desempeno", PerformanceReview), ("acta_alm", ALMActa),
                ("envio_publico", PublicFormSubmission), ("ticket", Ticket))
    return or_(*[and_(M.origen_tipo == tipo, ~exists(select(T.id).where(T.id == M.origen_id)))
                 for tipo, T in origenes])


def _auditorias_modelo(nombre: str):
    def _m():
        # import tardío: ciclo con app.models
        from app.models import auditorias
        return getattr(auditorias, nombre)
    return _m


# Migración 224 (índice de conocimiento, F2 del gestor documental, docs/DOCUMENTOS.md §21): ANTES de TIPOS.
def _conocimiento_modelo(nombre: str):
    def _m():
        # import tardío: ciclo con app.models
        from app.models import conocimiento
        return getattr(conocimiento, nombre)
    return _m


# 30-11-2026 (inventario GRC/BPM, docs/INVENTARIO_GRC_BPM.md §5): dos tipos con
# retención propia que no se podían bloquear. Los mensajes del chat los borraba su retención
# (`collaboration/compliance.run_retention_de_empresa`), que ya miraba los bloqueos de entidad
# `collaboration_messages`, pero `validar_bloqueo` rechazaba esa entidad (no estaba aquí). Los accesos del
# superadmin a una empresa (motivo, IP) se purgaban a los `SUPERADMIN_ACCESS_RETENTION_DAYS` sin mirar
# ningún bloqueo.
def _registro_de_conector():
    # import tardío: ciclo con app.models.conectores_marketplace
    from app.models.conectores_marketplace import RegistroDeConector
    return RegistroDeConector


def _mensaje_de_colaboracion():
    # import tardío: ciclo con app.models.collaboration
    from app.models.collaboration import CollaborationMessage
    return CollaborationMessage


def _acceso_de_superadmin():
    # import tardío: ciclo con app.models.acceso_de_superadmin
    from app.models.acceso_de_superadmin import AccesoDeSuperadmin
    return AccesoDeSuperadmin


# 01-12-2026 (migración 260, docs/seguridad/ip_de_accesos_externos.md): IP de las consultas de los externos
# por enlace, fuera de la cadena de auditoría para poder borrarla al vencer su plazo o al suprimir al auditor.
def _ip_de_acceso_externo():
    # import tardío: ciclo con app.models.ip_de_accesos_externos
    from app.models.ip_de_accesos_externos import IpDeAccesoExterno
    return IpDeAccesoExterno


# PENDIENTE 76 (migración 330, portal de valor): definidas ANTES de TIPOS.
def _voto_del_portal():
    # import tardío: ciclo con app.models.portal_valor
    from app.models.portal_valor import VotoDelPortal
    return VotoDelPortal


def _destinatario_de_informe():
    # import tardío: ciclo con app.models.portal_valor
    from app.models.portal_valor import DestinatarioDeInforme
    return DestinatarioDeInforme


# PENDIENTE 76, bloques 5-7 (migración 340, docs/portal/PORTAL_SERVICIO.md): definidas ANTES de TIPOS.
def _acuse_de_alerta():
    # import tardío: ciclo con app.models.portal_alertas
    from app.models.portal_alertas import AcuseDeAlerta
    return AcuseDeAlerta


def _inscripcion_del_portal():
    # import tardío: ciclo con app.models.training
    from app.models.training import CourseEnrollment
    return CourseEnrollment


def _certificado_del_portal():
    # import tardío: ciclo con app.models.training
    from app.models.training import Certification
    return Certification


def _comentario_de_documento():
    # import tardío: ciclo con app.models.portal_autoservicio
    from app.models.portal_autoservicio import ComentarioDeDocumento
    return ComentarioDeDocumento


#: Cada borrado por antigüedad del código (función que purga), con el tipo de `TIPOS` cuyo bloqueo
#: respeta o, si no guarda nada que deba poder bloquearse, el motivo. El vigilante
#: `tests/test_vigilantes_grc_bpm_2026_11_30.py` busca en `app/` las funciones que purgan
#: (`purgar*`, `purge*`, `*caducad*`, `retencion*`, `run_retention*`...) y falla si alguna no está aquí.
RETENCIONES: dict[str, str] = {
    "app/api/v1/endpoints/collaboration/compliance.py::run_retention": "tipo:collaboration_messages",
    "app/services/collaboration/compliance.py::run_retention": "tipo:collaboration_messages",
    "app/services/collaboration/compliance.py::run_retention_de_empresa": "tipo:collaboration_messages",
    "app/services/collaboration/compliance.py::_purgar_adjuntos": "tipo:collaboration_messages",
    # D-27 (01-12-2026, migración 257): documentos de módulo cuya ficha dueña ya no existe (lo que hacía la
    # clave ajena en cascada); cada documento mira el bloqueo de su tipo (el de su módulo).
    "app/services/documentos/adjuntos.py::purgar_huerfanos": "tipo:*",
    "app/worker.py::documentos_purgar_adjuntos_huerfanos": "tipo:*",
    "app/services/acceso_de_superadmin.py::cerrar_caducados_y_purgar": "tipo:superadmin_accesses",
    # PENDIENTE 79 (migración 372): particiones enteras de `security_events` y `ai_usage_logs`, solo si todas sus
    # filas vencen por la política de su empresa y ningún bloqueo de su tipo las retiene (`app/db/particiones.py`).
    "app/db/particiones.py::purgar_particiones_vencidas": "tipo:*",
    "app/services/ip_de_accesos_externos.py::purgar_vencidas": "tipo:ip_de_accesos_externos",
    "app/services/portal_valor/votos.py::purgar": "tipo:portal_votos",
    "app/services/portal_valor/informes.py::purgar_destinatarios": "tipo:portal_informe_destinatarios",
    "app/services/portal_servicio/alertas.py::purgar_acuses": "tipo:portal_alerta_acuses",
    "app/services/portal_servicio/formacion_informe.py::purgar": "tipo:portal_formacion",
    "app/services/portal_servicio/documentacion.py::purgar_comentarios": "tipo:portal_doc_comentarios",
    "app/services/reuniones/trabajos.py::retencion": "tipo:meetings",
    "app/services/portal_conversation_service/grabacion.py::purgar_caducadas": "tipo:collaboration_recordings",
    "app/services/documentos/papelera.py::purgar": "tipo:documents",
    "app/services/documentos/papelera.py::purgar_vencidos": "tipo:documents",
    "app/services/documentos/trabajos.py::purgar_papelera": "tipo:documents",
    "app/services/documentos/trabajos.py::retencion_efectiva": "tipo:documents",
    "app/services/cuaderno/servicio.py::purgar": "tipo:notebooks",
    "app/api/v1/endpoints/cuaderno.py::purgar": "tipo:notebooks",
    "app/api/v1/endpoints/documentos_gestor.py::purgar": "tipo:documents",
    "app/services/baja_de_empresa_service.py::purgar": "tipo:*",
    "app/services/baja_de_empresa_service.py::purgar_caducadas": "tipo:*",
    "app/services/baja_de_empresa_service.py::purgar_caducadas_job": "tipo:*",
    "app/worker.py::purgar_empresas_caducadas": "tipo:*",
    "app/api/v1/endpoints/governance.py::retention_policies": "tipo:*",
    "app/api/v1/endpoints/governance.py::retention_preview": "tipo:*",
    "app/api/v1/endpoints/governance.py::retention_run": "tipo:*",
    "app/services/cab_service/gdpr.py::purgar_copias_caducadas":
        "copia RGPD cifrada: su caducidad la impone el propio RGPD (minimización); la solicitud se conserva",
    "app/services/caducados_de_seguridad.py::purgar":
        "tokens de BI, enlaces públicos y códigos de un solo uso caducados: credenciales sin valor de evidencia; "
        "su alta, uso y revocación están en el registro de auditoría",
    "app/worker.py::purgar_caducados_de_seguridad": "ver app/services/caducados_de_seguridad.py::purgar",
    "app/services/collaboration/tus.py::purgar_caducadas": "trozos temporales de subidas sin terminar (no son registros)",
    "app/services/collaboration/_push.py::purge_stale_subscriptions":
        "suscripciones push caducadas: credencial técnica del navegador",
    "app/services/traduccion/cache.py::purgar":
        "caché de traducciones: copia derivada; el texto original vive en su tipo, con su retención y bloqueo",
    "app/worker.py::colaboracion_purgar_suscripciones_push":
        "ver app/services/collaboration/_push.py::purge_stale_subscriptions",
    "app/worker.py::documentos_purgar_papelera": "tipo:documents",
    "app/services/conocimiento/medios.py::al_purgar": "tipo:documentos_transcripciones",
    "app/db/auditoria_inmutable.py::abrir_permiso_de_purga":
        "no borra por antigüedad: abre el permiso de borrar `audit_logs` solo para la purga de una baja de empresa",
    "app/db/auditoria_inmutable.py::cerrar_permiso_de_purga": "ver abrir_permiso_de_purga",
    # PENDIENTE 107 (22-12-2026, migración 383): la purga del registro de una baja, por la función del dueño.
    "app/db/auditoria_inmutable.py::purgar_registro_de_empresa": "tipo:*",
    "app/db/auditoria_inmutable.py::_funcion_de_purga_pg":
        "SQL de la función del dueño que usa purgar_registro_de_empresa; exige baja vencida y sin bloqueo legal",
    "app/db/auditoria_inmutable.py::instalar_purga": "instala la función de la purga (esquema); no borra nada",
    "app/worker.py::purgar_cache_de_traducciones": "ver app/services/traduccion/cache.py::purgar",
    "app/services/alm_uso/sincronizacion.py::purgar_registro":
        "registro técnico de las sincronizaciones de uso (recuentos y errores), sin datos de personas",
    "app/services/service_desk/kb_calidad.py::_caducados": "no borra: avisa de artículos sin revisar",
    "app/services/service_desk/ticket_event_processor.py::purgar_procesados":
        "bandeja de salida ya entregada (dato operativo, D-15): lo auditable de cada evento está en la auditoría "
        "común encadenada desde que se registró; el ticket y su historial tienen su propia retención y bloqueo",
    "app/services/settings_service/valores_de_negocio.py::retencion_propuesta_del_chat":
        "no borra: lee el ajuste con los meses propuestos para la retención del chat",
    # 10-12-2026 (PENDIENTE 62): funciones que salieron al partir otras por complejidad (PENDIENTE 61).
    "app/services/reuniones/trabajos.py::_purgar_audio": "tipo:meetings",
    "app/services/reuniones/trabajos.py::_purgar_transcripciones": "tipo:meetings",
    "app/services/bi_gdpr_service.py::_purgar_consentimientos":
        "no purga por antigüedad: es parte del borrado RGPD que pide el interesado (execute_erasure)",
    "app/services/certificaciones/programas.py::_retencion":
        "no borra: mide si hay políticas de retención activas para el control de la certificación",
    "app/services/documentos/carpetas.py::_retencion": "no borra: valida la retención que se pone a una carpeta",
    "app/services/settings_service/valores_de_negocio.py::_retencion_del_chat_en_sus_topes":
        "no borra: valida que los meses de retención del chat queden entre el mínimo y el tope",
}


TIPOS: dict[str, Tipo] = {
    # 30-11-2026 (inventario GRC/BPM): mensajes del chat interno (por mensaje, autor o conversación) y
    # accesos del superadmin a una empresa, cerrados, desde que se cerraron.
    # 09-12-2026 (PENDIENTE 42, migración 279): lo traído por los conectores del marketplace (personas,
    # ausencias, candidatos, clientes, facturas…), desde la última vez que la fuente lo dio.
    "registros_de_conector": Tipo(_registro_de_conector, lambda M: M.visto_en, None,
                                  ("id", "instance_id", "proveedor", "entidad", "correo", "user_id", "client_id")),
    "collaboration_messages": Tipo(_mensaje_de_colaboracion, lambda M: M.sent_at, None,
                                   ("id", "user_id", "conversation_id")),
    # D-27 (01-12-2026, migración 257): adjuntos del chat interno (documentos del gestor del módulo `chat`), desde
    # su alta. Antes solo seguían a sus mensajes (`_purgar_adjuntos`, que sigue); ahora también se pueden
    # retener y bloquear por adjunto, conversación, mensaje o quien lo subió.
    "collaboration_attachments": Tipo(_documento, lambda M: M.created_at, _de_modulo("chat"),
                                      ("id", "conversation_id", "message_id", "uploaded_by_user_id"), modulo="chat",
                                      traduccion={"id": ("col", "id"),
                                                  "conversation_id": ("enlace", "collab_conversation"),
                                                  "message_id": ("enlace", "collab_message"),
                                                  "uploaded_by_user_id": ("col", "created_by")}),
    "superadmin_accesses": Tipo(_acceso_de_superadmin, lambda M: M.closed_at, lambda M: M.closed_at.isnot(None),
                                ("id", "user_id")),
    # 01-12-2026 (migración 260): IP de las consultas de los externos por enlace, desde la consulta; se bloquea
    # por fila, por acceso o por la clave del externo (`auditor:<id>`, `cliente:<cliente>:<persona>`).
    "ip_de_accesos_externos": Tipo(_ip_de_acceso_externo, lambda M: M.created_at, None, ("id", "acceso_id", "externo")),
    # PENDIENTE 76 (migración 330): votos del portal (quién votó qué: dato personal), desde que se votó; y
    # destinatarios del informe ejecutivo dados de baja, desde que se dieron de alta. Por voto, petición,
    # usuario del portal o empresa cliente; por destinatario, empresa cliente o correo.
    "portal_votos": Tipo(_voto_del_portal, lambda M: M.created_at, None,
                         ("id", "feature_request_id", "client_user_id", "client_id")),
    "portal_informe_destinatarios": Tipo(_destinatario_de_informe, lambda M: M.created_at,
                                         lambda M: M.activo.is_(False), ("id", "client_id", "email")),
    # PENDIENTE 76, bloques 5-7 (migración 340): acuses de alertas del portal (quién leyó y aplicó la medida), desde
    # el aviso; avance y certificados de formación de usuarios del portal, solo de cuentas archivadas; comentarios
    # de la documentación compartida, desde que se escribieron. Por fila, alerta, usuario del portal o empresa.
    "portal_alerta_acuses": Tipo(_acuse_de_alerta, lambda M: M.created_at, None,
                                 ("id", "alerta_id", "client_user_id", "client_id")),
    "portal_formacion": Tipo(_inscripcion_del_portal, lambda M: M.created_at, lambda M: M.client_user_id.isnot(None),
                             ("id", "course_id", "client_user_id", "client_id")),
    "portal_formacion_certificados": Tipo(_certificado_del_portal, lambda M: M.created_at,
                                          lambda M: M.client_user_id.isnot(None),
                                          ("id", "course_id", "client_user_id", "client_id")),
    "portal_doc_comentarios": Tipo(_comentario_de_documento, lambda M: M.created_at, None,
                                   ("id", "document_id", "client_user_id", "client_id")),
    # Sólo tickets cerrados, contando desde el cierre.
    "tickets": Tipo(_ticket, lambda M: M.closed_at, lambda M: M.closed_at.isnot(None),
                    ("id", "client_id", "project_id", "requester_user_id", "created_by_user_id")),
    # Sólo documentos archivados o en la papelera, desde que se tiraron o su último cambio.
    # Gestor documental F1 (migración 222, docs/DOCUMENTOS.md §6): el bloqueo cubre la papelera y
    # se puede poner por carpeta o por tipo documental. La purga de la papelera y la disposición
    # al fin de la retención por tipo/carpeta (`app/services/documentos/`) lo consultan antes.
    # D-27 (migración 257): solo los del gestor (`modulo` vacío); los de un módulo van en su tipo.
    "documents": Tipo(_documento, lambda M: func.coalesce(M.eliminado_en, M.updated_at, M.created_at),
                      lambda M: M.modulo.is_(None) & (M.is_archived.is_(True) | M.eliminado_en.isnot(None)),
                      ("id", "client_id", "project_id", "created_by", "carpeta_id", "tipo_id")),
    "ai_conversations": Tipo(_conversacion, lambda M: func.coalesce(M.updated_at, M.created_at), None, ("id", "user_id")),
    "ai_usage_logs": Tipo(_uso_ia, lambda M: M.created_at, None, ("id", "user_id")),
    "notifications": Tipo(_aviso, lambda M: M.created_at, None, ("id", "user_id")),
    # Segunda auditoría 2026-11.
    "webhook_deliveries": Tipo(_entrega_webhook, lambda M: M.created_at, None, ("id", "webhook_id", "event")),
    # D-17 (01-12-2026, migración 251): llamadas recibidas por los webhooks entrantes (todas: registro
    # y proveedores; antes `webhook_trigger_logs`, sin retención). Solo las ya resueltas (no las que
    # esperan reintento), desde que se recibieron.
    "webhooks_entrantes_recepciones": Tipo(_recepcion_de_webhook, lambda M: M.received_at,
                                           lambda M: M.status.notin_(("pendiente", "error")),
                                           ("id", "webhook_id", "proveedor")),
    # Desde el envío; si no llegó a enviarse, desde que se encoló.
    "email_logs": Tipo(_correo, lambda M: func.coalesce(M.sent_at, M.created_at), None,
                       ("id", "to_address", "source", "source_id")),
    # Tarea #25: documentos de ausencias (partes médicos: categoría especial),
    # desde que se subieron. Borrar la fila borra el documento del almacén.
    "absence_documents": Tipo(_documento_de_ausencia, lambda M: M.subido_en, None, ("id", "absence_id", "user_id")),
    # M49 (auditoría 22-11-2026): transcripciones de voz y chats del portal con
    # la IA (datos personales): retención configurable y bloqueo legal, como las
    # conversaciones con la IA y las reuniones (antes sin purga).
    "ai_voice_commands": Tipo(_orden_de_voz, lambda M: M.created_at, None, ("id", "user_id")),
    "ai_client_chats": Tipo(_chat_del_portal, lambda M: M.created_at, None, ("id", "client_user_id")),
    # A33 (auditoría 22-11-2026): justificantes de gastos (registro contable y fiscal);
    # un bloqueo legal impide borrarlos, vengan de la pantalla o de una política.
    # D-27 (migración 257): son documentos del gestor del módulo `gastos` (mismos campos de bloqueo).
    "expense_attachments": Tipo(_justificante_de_gasto, lambda M: M.created_at, _de_modulo("gastos"),
                                ("id", "expense_id", "uploaded_by"), modulo="gastos",
                                traduccion={"id": ("col", "id"), "expense_id": ("enlace", "expense"),
                                            "uploaded_by": ("col", "created_by")}),
    # PENDIENTE 27 (06-12-2026, migración 268): documentos del expediente de demanda (módulo `demanda` del gestor),
    # desde que se subieron; se bloquean por documento, expediente o quien lo subió. El expediente cerrado se
    # retiene entero con `demand_requests` (sus documentos se van con él, con este bloqueo por delante).
    "demand_documents": Tipo(_documento, lambda M: M.created_at, _de_modulo("demanda"),
                             ("id", "request_id", "uploaded_by_user_id"), modulo="demanda",
                             traduccion={"id": ("col", "id"), "request_id": ("enlace", "demand_request"),
                                         "uploaded_by_user_id": ("col", "created_by")}),
    # PENDIENTE 30 (07-12-2026, migración 270): `activity_events` deja de ser tipo de retención (tabla retirada:
    # sin escritores; lo que hubiera, a la auditoría común como bloque marcado). Las políticas y bloqueos ya
    # guardados con esa clave quedan inertes; la etiqueta `retencion_tipo_activity_events` se conserva.
    # 18-11-2026: personas de un cliente (datos personales). Sólo las
    # desactivadas, desde que se desactivaron; las activas son el cliente vivo.
    "client_contacts": Tipo(_contacto_de_cliente, lambda M: func.coalesce(M.deactivated_at, M.created_at),
                            lambda M: M.is_active.is_(False), ("id", "client_id", "email")),
    # 18-11-2026: peticiones de horas extra (registro de jornada y nómina). Sólo
    # las cerradas (decididas o canceladas), desde su último cambio; con su
    # línea de tiempo (se borra en cascada).
    "overtime_requests": Tipo(_horas_extra, lambda M: func.coalesce(M.updated_at, M.created_at),
                              lambda M: M.estado.in_(("aprobada", "rechazada", "cancelada")),
                              ("id", "user_id", "project_id")),
    # 19-11-2026: reuniones del asistente (transcripción, audio, participantes en
    # cascada), desde su alta. Su audio y su transcripción tienen además su propia
    # retención corta (`app/services/reuniones/trabajos.py`), que respeta esto.
    "meetings": Tipo(_reunion, lambda M: M.created_at, None, ("id", "project_id", "client_id", "created_by")),
    # Migracion 189: GRC de terceros. Documentos de proveedor caducados (desde la
    # caducidad) y accesos revocados (desde la revocacion).
    # D-27 (migración 257): documentos del gestor del módulo `proveedores`; la caducidad es `caduca_en`.
    "supplier_documents": Tipo(_documento_de_proveedor, lambda M: M.caduca_en,
                               _de_modulo("proveedores", lambda M: M.caduca_en.isnot(None)),
                               ("id", "subcontractor_id", "doc_type"), modulo="proveedores",
                               traduccion={"id": ("col", "id"), "subcontractor_id": ("enlace", "subcontractor"),
                                           "doc_type": ("meta", "tipo")}),
    # D-27 (migración 257): documentos del portal del cliente (publicación y evidencia de firma), desde su alta.
    # Antes no se podían retener ni bloquear (se iban con el proyecto).
    "client_documents": Tipo(_documento, lambda M: M.created_at, _de_modulo("portal_cliente"),
                             ("id", "project_id", "uploaded_by"), modulo="portal_cliente",
                             traduccion={"id": ("col", "id"), "project_id": ("enlace", "project"),
                                         "uploaded_by": ("col", "created_by")}),
    "supplier_access_grants": Tipo(_acceso_de_proveedor, lambda M: M.revoked_at, lambda M: M.revoked_at.isnot(None),
                                   ("id", "subcontractor_id", "worker_id")),
    # Migracion 190: CMDB de software. Fotos de configuración (desde la foto) y
    # hallazgos cerrados (resueltos o falsos positivos, desde el cierre).
    "sw_config_snapshots": Tipo(_foto_de_configuracion, lambda M: M.created_at, None, ("id", "instance_id")),
    "sw_findings": Tipo(_hallazgo, lambda M: M.closed_at,
                        lambda M: M.status.in_(("resolved", "false_positive")) & M.closed_at.isnot(None),
                        ("id", "product_id", "instance_id", "vulnerability_id")),
    # Rev. 193: clientes internos. Valoraciones de empleados en el portal interno
    # (dato personal, base legal laboral) desde la respuesta; designaciones
    # (usuario clave, finanzas, delegado) desde su alta; cargos internos (registro
    # contable) desde la emisión, solo los emitidos, exportados o anulados.
    "internal_satisfaction": Tipo(_satisfaccion_interna, lambda M: M.created_at,
                                  lambda M: M.respondent_user_id.isnot(None),
                                  ("id", "client_id", "respondent_user_id")),
    "client_nps_responses": Tipo(_respuesta_nps, lambda M: M.created_at,
                                 lambda M: M.respondent_user_id.is_(None), ("id", "client_id")),
    "client_health_snapshots": Tipo(_foto_de_salud, lambda M: M.snapshot_at, None, ("id", "client_id")),
    "internal_client_roles": Tipo(_designacion_interna, lambda M: M.created_at, None, ("id", "client_id", "user_id")),
    "internal_charges": Tipo(_cargo_interno, lambda M: func.coalesce(M.issued_at, M.cancelled_at, M.created_at),
                             lambda M: M.status.in_(("emitido", "exportado", "anulado")),
                             ("id", "client_id", "period")),
    # 13-12-2026 (PENDIENTE 75, migración 313): estancias de un FDE en casa del cliente (persona, fechas
    # y lugar), desde el último día de la estancia; se bloquean por estancia, persona o cliente.
    "estancias_en_cliente": Tipo(_estancia_en_cliente, lambda M: M.hasta, None, ("id", "user_id", "client_id")),
    # Migracion 194: índice de riesgo. Histórico diario (desde el día; además lo
    # poda el trabajo diario según `risk_settings.history_days`), intentos de
    # explotación importados (desde que se vieron) y avisos mandados.
    "sw_risk_snapshots": Tipo(_foto_de_riesgo, lambda M: M.day, None, ("id", "scope_type", "scope_id")),
    "sw_exploit_events": Tipo(_intento_de_explotacion, lambda M: M.observed_at, None,
                              ("id", "ci_id", "vuln_id", "source")),
    "sw_risk_alert_log": Tipo(_aviso_de_riesgo, lambda M: M.sent_at, None, ("id", "kind")),
    # Migración 195: expedientes del flujo de demanda cerrados (rechazados, retirados o
    # ejecutados), desde el cierre; con su log, versiones, documentos y comentarios en cascada.
    "demand_requests": Tipo(_expediente_de_demanda, lambda M: M.closed_at,
                            lambda M: M.status.in_(("rejected", "withdrawn", "done")) & M.closed_at.isnot(None),
                            ("id", "client_id", "project_id", "requester_user_id", "client_user_id")),
    # Auditoria 2026-11-22 (A-MOD3): datos personales que no tenian retencion.
    # Envios de formularios publicos (correo e IP del remitente), desde el envio.
    "public_form_submissions": Tipo(_envio_de_formulario, lambda M: M.submitted_at, None,
                                    ("id", "form_id", "submitter_email")),
    # Sesiones (IP, agente): solo las caducadas o revocadas, desde que acabaron.
    "user_sessions": Tipo(_sesion_de_usuario, lambda M: func.coalesce(M.revoked_at, M.expires_at),
                          lambda M: M.revoked_at.isnot(None) | (M.expires_at < func.now()),
                          ("id", "user_id")),
    # Seguridad (IP): eventos desde que ocurrieron, detecciones solo cerradas,
    # anomalias de acceso desde que ocurrieron. (B-MOD1, migracion 200: ya usan
    # `organization_id`, como el resto.)
    "security_events": Tipo(_evento_de_seguridad, lambda M: M.occurred_at, None,
                            ("id", "user_id", "ip_address")),
    "security_detections": Tipo(_deteccion_de_seguridad, lambda M: M.resolved_at,
                                lambda M: M.resolved_at.isnot(None), ("id", "user_id", "ip_address")),
    "login_anomalies": Tipo(_anomalia_de_acceso, lambda M: M.occurred_at, None,
                            ("id", "user_id", "ip_address")),
    # Accesos a documentos, acciones de la IA y auditoria de colaboracion (IP).
    "ai_action_logs": Tipo(_accion_de_ia, lambda M: M.created_at, None, ("id", "user_id")),
    # D-15 (30-11-2026, migración 243): `document_access_logs` y `collaboration_audit_events` ya no son
    # tipos con retención: sus filas pasaron a la auditoría común encadenada (`audit_logs`), que es
    # evidencia (fuera de la retención; solo se borra en la purga de una baja de empresa).
    # Registro de sincronizacion con Jira (payloads con datos personales).
    "jira_sync_logs": Tipo(_registro_de_jira, lambda M: M.occurred_at, None, ("id", "ticket_id", "jira_issue_key")),
    # 23-11-2026: políticas de cuenta. Historial de contraseñas (hashes) desde el
    # alta; dispositivos de confianza revocados o caducados; solicitudes de
    # segundo administrador decididas; campañas de recertificación cerradas (sus
    # elementos, la evidencia, se van en cascada).
    "password_history": Tipo(_historial_de_contrasenas, lambda M: M.created_at, None, ("id", "user_id")),
    "trusted_devices": Tipo(_dispositivo_de_confianza, lambda M: func.coalesce(M.revoked_at, M.expires_at),
                            lambda M: M.revoked_at.isnot(None) | (M.expires_at < func.now()), ("id", "user_id")),
    "security_change_requests": Tipo(_solicitud_de_seguridad, lambda M: func.coalesce(M.decided_at, M.requested_at),
                                     lambda M: M.status != "pending", ("id", "target_user_id", "requested_by")),
    "access_review_campaigns": Tipo(_campana_de_recertificacion, lambda M: M.closed_at,
                                    lambda M: M.status == "closed", ("id",)),
    # Migracion 200 (A-MOD3): datos personales que vivian en `AppSetting`.
    # Sesiones de voz (numero y transcripcion, cifrados): desde el cierre o, si
    # no se cerraron, desde el alta; se bloquean por ticket o por la huella del
    # numero (`voice_agent_service.huella_del_numero`).
    "sd_voice_sessions": Tipo(_sesion_de_voz, lambda M: func.coalesce(M.closed_at, M.created_at), None,
                              ("id", "ticket_id", "caller_id_hash")),
    # Huecos de la base de conocimiento (preguntas literales de clientes): desde
    # la ultima vez que se pregunto, solo los cerrados.
    "sd_kb_gaps": Tipo(_hueco_de_conocimiento, lambda M: M.last_asked_at,
                       lambda M: M.status.in_(("answered", "dismissed")), ("id", "article_id", "owner_id", "task_id")),
    # (Migracion 207: `ask_data_conversations` se retiro en la F4 del motor analitico; la
    # migracion 218 pasa sus politicas y bloqueos a `analitica_conversaciones`.)
    # Migracion 202: «Mi cuaderno». Notas personales: la retención solo alcanza lo
    # que está en la papelera (desde que se tiró); el bloqueo legal por persona
    # (`owner_id`), cuaderno o página impide borrarlo venga de donde venga
    # (papelera, purga, supresión RGPD) y es lo que habilita el acceso excepcional.
    "notebooks": Tipo(_cuaderno, lambda M: M.deleted_at, lambda M: M.deleted_at.isnot(None),
                      ("id", "owner_id", "transferred_from")),
    "notebook_pages": Tipo(_pagina_de_cuaderno, lambda M: M.deleted_at, lambda M: M.deleted_at.isnot(None),
                           ("id", "owner_id", "notebook_id", "section_id", "created_by")),
    # D-27 (migración 257): documentos del gestor del módulo `cuaderno` (la dueña es el enlace `user`).
    "notebook_attachments": Tipo(_adjunto_de_cuaderno, lambda M: M.created_at,
                                 _de_modulo("cuaderno", lambda M: _enlazado_a("notebook_page", _paginas_en_papelera())),
                                 ("id", "owner_id", "page_id"), modulo="cuaderno",
                                 traduccion={"id": ("col", "id"), "owner_id": ("enlace", "user"),
                                             "page_id": ("enlace", "notebook_page")}),
    # Migracion 203: «Del ticket al PR». Registro de cada ejecucion del agente con el log
    # del contenedor (datos personales ocultos). Cuenta desde que termina; solo las
    # terminadas. Se bloquea por ejecucion, por quien la lanzo, por ticket, tarea o proyecto.
    "ticket_pr_runs": Tipo(_ejecucion_ticket_pr, lambda M: M.finished_at, lambda M: M.status.in_(_ESTADOS_FINALES_TPR),
                           ("id", "launched_by", "ticket_id", "task_id", "project_id")),
    # Migracion 204: instancias de proceso BPM terminadas (con su historial de pasos en
    # cascada), desde que terminan. Se bloquean por instancia, proceso, quien la
    # arranco o clave de negocio (docs/BPM.md §GRC). Las en curso nunca se retienen.
    "bpmn_instances": Tipo(_instancia_bpmn, lambda M: M.ended_at,
                           lambda M: M.status.in_(("completed", "cancelled", "failed")) & M.ended_at.isnot(None),
                           ("id", "process_id", "started_by_user_id", "business_key")),
    # Migracion 206 (docs/PIR.md): revisiones posteriores a la implantacion terminadas
    # (aprobadas, cerradas o descartadas), con sus acciones en cascada, desde que se
    # cerraron o aprobaron. Se bloquean por revision, cambio, proyecto o responsable.
    "pir_reviews": Tipo(_revision_pir,
                        lambda M: func.coalesce(M.cerrado_en, M.aprobado_en, M.updated_at, M.created_at),
                        lambda M: M.estado.in_(("aprobado", "cerrado", "descartado")),
                        ("id", "change_id", "project_id", "responsable_id")),
    # Migracion 209 (docs/portal/CHAT_DEL_PORTAL.md §GRC): chat del portal.
    # Adjuntos (imágenes y ficheros: datos personales), desde la subida; borrar
    # la fila borra el fichero del almacén al confirmar. Rastro de ediciones y
    # borrados (texto anterior), desde el cambio. Llamadas terminadas
    # (metadatos: quién, cuándo, cuánto; sin grabación), desde que acabaron.
    # D-27 (migración 257): documentos del gestor del módulo `chat_portal`.
    "portal_conversation_attachments": Tipo(_adjunto_del_chat_del_portal, lambda M: M.created_at,
                                            _de_modulo("chat_portal"),
                                            ("id", "conversation_id", "uploaded_by_client_id",
                                             "uploaded_by_user_id"), modulo="chat_portal",
                                            traduccion={"id": ("col", "id"),
                                                        "conversation_id": ("enlace", "portal_conversation"),
                                                        "uploaded_by_client_id": ("meta", "subido_por_cliente"),
                                                        "uploaded_by_user_id": ("col", "created_by")}),
    "portal_conversation_message_versions": Tipo(_version_de_mensaje_del_portal, lambda M: M.edited_at, None,
                                                 ("id", "message_id", "edited_by_client_id", "edited_by_user_id")),
    "portal_conversation_calls": Tipo(_llamada_del_portal, lambda M: func.coalesce(M.ended_at, M.created_at),
                                      lambda M: M.status.in_(("ended", "declined", "missed")),
                                      ("id", "conversation_id", "initiated_by_user_id", "answered_by_client_id")),
    # Migracion 211: lo mismo para el chat en vivo de Soporte (`sd_channel_*`).
    # D-27 (migración 257): documentos del gestor del módulo `chat_en_vivo`.
    "sd_channel_attachments": Tipo(_adjunto_del_chat_en_vivo, lambda M: M.created_at, _de_modulo("chat_en_vivo"),
                                   ("id", "conversation_id", "uploaded_by_client_id", "uploaded_by_user_id"),
                                   modulo="chat_en_vivo",
                                   traduccion={"id": ("col", "id"),
                                               "conversation_id": ("enlace", "livechat_conversation"),
                                               "uploaded_by_client_id": ("meta", "subido_por_cliente"),
                                               "uploaded_by_user_id": ("col", "created_by")}),
    "sd_channel_message_versions": Tipo(_version_de_mensaje_del_chat_en_vivo, lambda M: M.edited_at, None,
                                        ("id", "conversation_id", "message_id", "edited_by_client_id",
                                         "edited_by_user_id")),
    "sd_channel_calls": Tipo(_llamada_del_chat_en_vivo, lambda M: func.coalesce(M.ended_at, M.created_at),
                             lambda M: M.status.in_(("ended", "declined", "missed")),
                             ("id", "conversation_id", "initiated_by_user_id", "answered_by_client_id")),
    # Migracion 214 (docs/portal/CHAT_DEL_PORTAL.md §11): grabacion de llamadas con
    # clientes con su consentimiento. Consentimientos (evidencia; desde que se cerro
    # la ronda), grabaciones (desde que acabaron) y transcripciones (desde su alta).
    # Ademas de las politicas generales, `grabacion.purgar_caducadas` aplica los dias
    # del grupo `portal_chat`; las dos respetan el bloqueo.
    "portal_call_recording_consents": Tipo(_consentimiento_de_grabacion,
                                           lambda M: func.coalesce(M.recording_ended_at, M.withdrawn_at,
                                                                   M.decided_at, M.proposed_at),
                                           lambda M: M.status != "pending",
                                           ("id", "call_id", "conversation_id", "client_user_id",
                                            "proposed_by_user_id")),
    "collaboration_recordings": Tipo(_grabacion_de_llamada, lambda M: func.coalesce(M.ended_at, M.created_at),
                                     lambda M: M.ended_at.isnot(None), ("id", "call_id")),
    "collaboration_transcripts": Tipo(_transcripcion_de_llamada, lambda M: M.created_at, None, ("id", "call_id")),
    # PENDIENTE 51 (09-12-2026, migración 286): audio y transcripción de las llamadas del portal grabadas en el
    # servidor (documentos del gestor del módulo `grabacion_portal`), desde su alta. Además de las políticas
    # generales, `grabacion.purgar_caducadas` aplica los días del grupo `portal_chat`; las dos respetan el bloqueo,
    # que se pone por documento, por grabación o por llamada.
    "portal_call_server_recordings": Tipo(_documento, lambda M: M.created_at, _de_modulo("grabacion_portal"),
                                          ("id", "server_recording_id", "call_id"), modulo="grabacion_portal",
                                          traduccion={"id": ("col", "id"),
                                                      "server_recording_id": ("enlace", "portal_call_recording"),
                                                      "call_id": ("meta", "llamada")}),
    # Migracion 212 (certificaciones): evidencias (desde su alta), auditorias cerradas
    # (con hallazgos y CAPA en cascada; desde el cierre), programas cerrados, incidentes
    # NIS2 cerrados o descartados (con sus comunicaciones), auditores externos (dato
    # personal; desde el fin de su periodo o su supresion) y lo que consultaron.
    "cert_evidencias": Tipo(_cert_modelo("CertEvidencia"), lambda M: M.created_at, None,
                            ("id", "programa_id", "control_id", "document_id")),
    "cert_auditorias": Tipo(_cert_modelo("CertAuditoria"), lambda M: func.coalesce(M.cerrada_en, M.created_at),
                            lambda M: M.estado == "cerrada", ("id", "programa_id", "entidad_id", "auditor_id")),
    "cert_programas": Tipo(_cert_modelo("CertPrograma"), lambda M: func.coalesce(M.updated_at, M.created_at),
                           lambda M: M.estado == "cerrado", ("id", "responsable_id")),
    "cert_incidentes": Tipo(_cert_modelo("CertIncidente"), lambda M: func.coalesce(M.cerrado_en, M.created_at),
                            lambda M: M.estado.in_(("cerrado", "descartado")), ("id", "ticket_id", "programa_id")),
    "cert_auditores": Tipo(_cert_modelo("CertAuditor"), lambda M: func.coalesce(M.suprimido_en, M.updated_at,
                                                                                M.created_at),
                           lambda M: M.activo.is_(False), ("id", "entidad_id", "email")),
    # Migracion 215 (motor analitico): conversaciones (desde la ultima pregunta; sus preguntas y
    # recibos en cascada), preguntas sueltas o de Nexus, MCP e informes (con su recibo en cascada;
    # desde que se hicieron) y valoraciones. Se bloquean por persona, conversacion, pregunta o
    # metrica. La capa semantica y las metricas son configuracion: no se retienen.
    "analitica_conversaciones": Tipo(_analitica_modelo("AnaliticaConversacion"),
                                     lambda M: func.coalesce(M.updated_at, M.created_at), None, ("id", "user_id")),
    "analitica_preguntas": Tipo(_analitica_modelo("AnaliticaPregunta"), lambda M: M.created_at, None,
                                ("id", "user_id", "conversacion_id", "metrica_clave")),
    "analitica_valoraciones": Tipo(_analitica_modelo("AnaliticaValoracion"), lambda M: M.created_at, None,
                                   ("id", "user_id", "pregunta_id")),
    # 30-11-2026 (F5b del motor analitico, docs/MOTOR_ANALITICO.md §17.6): las instantaneas de datos ETL
    # que viven en ajustes (`bi.versioning.data.*`, copias inmutables del versionado de datasets) y los
    # datos de conectores que dejaron de sincronizarse (`bi.etl.sync_data.*`), desde su ultima escritura.
    # Pueden llevar datos personales de la fuente. Se bloquean por fila o por clave.
    # PENDIENTE 25 (06-12-2026): también el uso de Microsoft 365 por persona (`bi.o365.data.*`, la última foto de
    # cada informe); la lista es `bi_datos_personales.COPIAS_CON_PERSONAS`.
    "bi_instantaneas_de_datos": Tipo(_ajuste, lambda M: M.updated_at, _copias_de_bi, ("id", "key")),
    # 01-12-2026 (F5b, docs/MOTOR_ANALITICO.md §17.6): comentarios de los paneles de BI, desde que se
    # escribieron. Se bloquean por comentario, autor o panel; bajo bloqueo, el borrado RGPD quita el autor
    # y deja el texto.
    "dashboard_comments": Tipo(_comentario_de_panel, lambda M: M.created_at, None,
                               ("id", "author_id", "dashboard_key")),
    # Migracion 224 (indice de conocimiento): los fragmentos vigentes viven con su documento (se
    # rehacen al reindexar); se retienen los RETIRADOS, que se quedaron por un bloqueo legal al
    # sustituirse, desde que se retiraron. Se bloquean por fragmento, fuente (documento) o version:
    # entonces el reindexado los retira sin borrarlos. Preguntas con cita: desde que se hicieron,
    # por pregunta, persona o canal.
    "conocimiento_fragmentos": Tipo(_conocimiento_modelo("ConocimientoFragmento"), lambda M: M.retirado_en,
                                    lambda M: M.retirado_en.isnot(None), ("id", "fuente_id", "version_id")),
    "conocimiento_preguntas": Tipo(_conocimiento_modelo("ConocimientoPregunta"), lambda M: M.created_at, None,
                                   ("id", "user_id", "client_user_id", "canal")),
    # Gestor documental F5 (migración 228): transcripciones de vídeo y audio (voz de personas: dato
    # personal), desde que se hicieron; por transcripción, documento, versión o quien la pidió.
    "documentos_transcripciones": Tipo(_conocimiento_modelo("DocumentoTranscripcion"), lambda M: M.created_at, None,
                                       ("id", "documento_id", "version_id", "solicitada_por")),
    # Migracion 225 (auditorias): auditorias del modulo cerradas o anuladas (con respuestas,
    # evidencias, hallazgos y acciones en cascada; desde el cierre). Las nacidas en Certificaciones
    # siguen en `cert_auditorias` (mismo registro, sin contarlas dos veces). Evidencias (fotos,
    # firmas, ubicacion: dato personal; desde que se tomaron) y lo que consultan los externos.
    # Se bloquean por auditoria, tipo, ambito, persona o documento.
    "auditorias": Tipo(_auditorias_modelo("AudAuditoria"), lambda M: func.coalesce(M.cerrada_en, M.created_at),
                       lambda M: (M.origen == "auditorias") & M.estado.in_(("cerrada", "anulada")),
                       ("id", "tipo", "ambito_id", "auditor_usuario_id", "auditor_externo_id", "auditado_id",
                        "responsable_id")),
    "auditoria_evidencias": Tipo(_auditorias_modelo("AudEvidencia"), lambda M: M.created_at, None,
                                 ("id", "auditoria_id", "hallazgo_id", "document_id", "subida_por", "tipo")),
    # D-15 (migración 243): `auditoria_accesos_registro` y `cert_accesos_registro` ya no son tipos: las consultas
    # de los externos son entradas marcadas de la auditoría común encadenada (evidencia; fuera de la retención).
    # Migracion 231 (auditorias F3): registro de escalados (a quien se aviso; dato personal), resueltos, desde
    # que se resolvieron. Se bloquean por escalado, regla, objeto escalado o destinatario.
    "auditoria_escalados": Tipo(_auditorias_modelo("AudEscalado"), lambda M: func.coalesce(M.resuelto_en, M.en),
                                lambda M: M.resuelto_en.isnot(None),
                                ("id", "regla_id", "entidad_id", "destinatario_id")),
    # Migracion 234 (auditorias F4): copias de trabajo sin conexion que no se pudieron aplicar (respuestas,
    # evidencias con ubicacion y dispositivo: dato personal), ya resueltas (aplicadas o descartadas), desde que
    # se resolvieron. Sus ficheros viven en Documentos con su retencion. Se bloquean por copia, auditoria o
    # persona que trabajo sin conexion.
    "auditoria_copias_sin_conexion": Tipo(_auditorias_modelo("AudCopiaSinConexion"),
                                          lambda M: func.coalesce(M.resuelta_en, M.recibida_en),
                                          lambda M: M.estado != "pendiente",
                                          ("id", "auditoria_id", "user_id")),
    # Auditorias F7 (migraciones 241/242, docs/AUDITORIAS.md §16): respuestas de los formularios de otros modulos
    # (PIR, evaluaciones, actas de ALM, formularios publicos, campos de tickets) cuyo registro de origen ya no
    # existe (se borro o lo purgo su propia retencion). Mientras el origen existe, la respuesta sigue su suerte
    # (la retencion de su modulo); esta solo recoge lo que quedo suelto. Se bloquean por envio, origen o persona.
    "formularios_envios": Tipo(_envio_de_formulario, lambda M: M.created_at, _envio_huerfano,
                               ("id", "origen_id", "plantilla_id", "respondido_por")),
}



def _paginas_en_papelera():
    P = _pagina_de_cuaderno()
    return select(P.id).where(P.deleted_at.isnot(None))


def _enlazado_a(entidad: str, ids):
    """D-27: el documento está enlazado con alguna de esas fichas (`documentos_enlaces`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document, DocumentoEnlace
    return Document.id.in_(select(DocumentoEnlace.documento_id).where(DocumentoEnlace.entidad == entidad,
                                                                      DocumentoEnlace.entidad_id.in_(ids)))


def tipo_del_objeto(obj) -> Optional[str]:
    """La clave de `TIPOS` de un registro (D-27: en `documents`, la de su módulo)."""
    clase = type(obj)
    modulo = getattr(obj, "modulo", None) if clase.__name__ == "Document" else None
    for clave, tipo in TIPOS.items():
        if tipo.modelo() is clase and (clase.__name__ != "Document" or tipo.modulo == modulo):
            return clave
    return None


class BloqueoLegalActivo(ErrorDeDominio):
    def __init__(self, caso: str):
        super().__init__(409, f"Este registro está bajo bloqueo legal ({caso}) y no se puede borrar")


# ── Bloqueos ──────────────────────────────────────────────────────────────────

def _sin_filtro(db):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.db.session import sin_filtro_de_tenant
    return sin_filtro_de_tenant(db)


def bloqueos_activos(db, org) -> list:
    # import tardío: ciclo con app.models.governance
    from app.models.governance import LegalHold
    with _sin_filtro(db):
        return db.query(LegalHold).filter(LegalHold.organization_id == org, LegalHold.is_active.is_(True)).all()


def _condicion_bloqueada(clave: str, M, bloqueos: list):
    """Expresión SQL: el registro coincide con algún bloqueo activo de su tipo."""
    tipo = TIPOS[clave]
    # COALESCE: con un campo vacío (NULL) la comparación da NULL, y su negación
    # también; sin él, «no bloqueado» excluía todo lo que no tenía ese campo.
    partes = [func.coalesce(_campo_igual(clave, M, b.field, b.value), false()) for b in bloqueos
              if b.entity in ("*", clave) and b.field in tipo.campos]
    return or_(*partes) if partes else false()


def _campo_igual(clave: str, M, campo: str, valor):
    """`M.<campo> == valor`; en documentos, el proyecto y el cliente son enlaces (D13; F5,
    docs/DOCUMENTOS.md §27.6: ya no hay atributo `project_id`/`client_id` en `Document`)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.documentos.enlaces import de_la_ficha
    if clave == "documents" and campo in ("project_id", "client_id"):
        return de_la_ficha("project" if campo == "project_id" else "client", valor)
    traduccion = TIPOS[clave].traduccion or {}
    if campo in traduccion:
        donde, nombre = traduccion[campo]
        if donde == "enlace":
            return _enlazado_a(nombre, [valor])
        if donde == "meta":
            return M.metadatos[nombre].as_string() == valor
        return getattr(M, nombre) == valor
    return getattr(M, campo) == valor


def _valor_de(clave: str, objeto, campo: str):
    """D-27: el valor del campo de bloqueo en el registro (lista si es un enlace: puede haber varios)."""
    traduccion = TIPOS[clave].traduccion or {}
    if campo not in traduccion:
        return [getattr(objeto, campo, None)]
    donde, nombre = traduccion[campo]
    if donde == "enlace":
        return [e.entidad_id for e in (getattr(objeto, "enlaces", None) or []) if e.entidad == nombre]
    if donde == "meta":
        return [(getattr(objeto, "metadatos", None) or {}).get(nombre)]
    return [getattr(objeto, nombre, None)]


def _bloqueo_de(clave: str, objeto, bloqueos: list):
    tipo = TIPOS[clave]
    for b in bloqueos:
        if b.entity in ("*", clave) and b.field in tipo.campos and any(
                str(v) == b.value for v in _valor_de(clave, objeto, b.field)):
            return b
        if clave == "documents" and b.entity in ("*", clave) and b.field in ("project_id", "client_id"):
            # Gestor documental F4 (D13): el proyecto o cliente de un documento son sus enlaces; un
            # bloqueo por cualquiera de ellos lo retiene (no solo el primero).
            entidad = "project" if b.field == "project_id" else "client"
            if any(e.entidad == entidad and e.entidad_id == b.value for e in (getattr(objeto, "enlaces", None) or [])):
                return b
    return None


# ── Bloqueo del borrado manual ────────────────────────────────────────────────

def comprobar_borrados(session) -> None:
    """`before_flush`: ningún registro bloqueado se borra, venga de donde venga (ORM)."""
    if not session.deleted:
        return
    clases = {TIPOS[c].modelo(): c for c in TIPOS}
    por_org: dict = {}
    for obj in list(session.deleted):
        clave = clases.get(type(obj))
        if clave is None:
            continue
        if type(obj).__name__ == "Document":
            # D-27: varios tipos son `documents`; manda el de su módulo (vacío: el del gestor).
            clave = tipo_del_objeto(obj)
            if clave is None:
                continue
        if clave == "bi_instantaneas_de_datos" and not _es_copia_de_bi(obj):
            continue   # PENDIENTE 25: el resto de `app_settings` no es de este tipo
        org = getattr(obj, TIPOS[clave].columna_empresa, None)
        if org not in por_org:
            por_org[org] = bloqueos_activos(session, org)
        b = _bloqueo_de(clave, obj, por_org[org])
        if b is None and clave == "documents":
            b = _bloqueo_por_rama(session, obj, por_org[org])
        if b is not None:
            raise BloqueoLegalActivo(b.case_reference)


def _bloqueo_por_rama(session, doc, bloqueos):
    """Gestor documental F1: un bloqueo por `carpeta_id` retiene también las subcarpetas.

    Lo mismo que `app/services/documentos/papelera.bloqueo_de`, aquí para el borrado venga de
    donde venga (también la política general de retención de `documents`).
    """
    por_carpeta = [b for b in bloqueos if b.entity in ("*", "documents") and b.field == "carpeta_id"]
    carpeta_id = getattr(doc, "carpeta_id", None)
    if not por_carpeta or not carpeta_id:
        return None
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoCarpeta
    with session.no_autoflush:
        carpeta = session.get(DocumentoCarpeta, carpeta_id)
    ruta = getattr(carpeta, "ruta", "") or ""
    return next((b for b in por_carpeta if f"/{b.value}/" in ruta), None)


def documento_retenido(session, doc, bloqueos: list):
    """El bloqueo activo que retiene ese documento (o None). PENDIENTE 52 (09-12-2026): la migración de ficheros entre
    destinos de almacenamiento copia, pero no borra del origen, lo que retiene un bloqueo legal."""
    if doc is None or not bloqueos:
        return None
    clave = tipo_del_objeto(doc)
    if clave is None:
        return None
    b = _bloqueo_de(clave, doc, bloqueos)
    if b is None and clave == "documents":
        b = _bloqueo_por_rama(session, doc, bloqueos)
    return b
