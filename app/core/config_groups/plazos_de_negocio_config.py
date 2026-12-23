"""Plazos y ventanas de negocio que estaban escritos como `timedelta(...)` en el código (22-12-2026, PENDIENTE 122).

Cada ajuste conserva el valor que tenía el código, así que el comportamiento por defecto no cambia. Los plazos que son
aritmética de calendario (mañana, una semana, fin de mes) se quedan en el código a propósito. Vigilante:
`tests/test_sin_hardcode.py::test_sin_timedelta_de_negocio_literal`.

NOTE: This is a *mixin* — see `app.core.config_groups` package docstring.
"""
from pydantic import Field


class PlazosDeNegocioSettingsMixin:
    ABAC_ATRIBUTO_AVISO_DIAS: int = Field(default=7, ge=1, env="ABAC_ATRIBUTO_AVISO_DIAS", description="Atributos de usuario (ABAC) que caducan en este plazo se cuentan como «por caducar».")
    ALM_VENCIMIENTO_CORTO_DIAS: int = Field(default=60, ge=1, env="ALM_VENCIMIENTO_CORTO_DIAS", description="Panel de licencias y contratos: ventana corta de vencimientos próximos (días).")
    ALM_VENCIMIENTO_LARGO_DIAS: int = Field(default=90, ge=1, env="ALM_VENCIMIENTO_LARGO_DIAS", description="Panel de licencias y contratos: ventana larga de vencimientos próximos (días).")
    ALM_USO_HISTORIAL_DIAS: int = Field(default=730, ge=1, env="ALM_USO_HISTORIAL_DIAS", description="Uso de licencias: cuánto historial hacia atrás se mira para saber desde cuándo hay uso (días).")
    ALM_CONCILIACION_TOLERANCIA_DIAS: int = Field(default=15, ge=1, env="ALM_CONCILIACION_TOLERANCIA_DIAS", description="Conciliación de contratos: días de holgura entre el periodo del contrato y el de su factura.")
    DOCUMENTOS_URL_FIRMADA_HORAS: int = Field(default=24, ge=1, env="DOCUMENTOS_URL_FIRMADA_HORAS", description="Horas que se recuerda la URL firmada de una versión de documento antes de pedir otra.")
    DOCUMENTOS_DISPOSICION_PENDIENTE_DIAS: int = Field(default=30, ge=1, env="DOCUMENTOS_DISPOSICION_PENDIENTE_DIAS", description="Un documento con la disposición final pendiente más de estos días hace que el control de cumplimiento pida atención.")
    KEY_ROTATION_AVISO_CADA_HORAS: int = Field(default=24, ge=1, env="KEY_ROTATION_AVISO_CADA_HORAS", description="Horas mínimas entre dos avisos de rotación de secretos de integración.")
    AI_CHAT_CONTRATOS_VENCEN_DIAS: int = Field(default=120, ge=1, env="AI_CHAT_CONTRATOS_VENCEN_DIAS", description="Asistente: contratos que acaban dentro de estos días se consideran próximos a vencer.")
    AI_CHAT_HITOS_PROXIMOS_DIAS: int = Field(default=60, ge=1, env="AI_CHAT_HITOS_PROXIMOS_DIAS", description="Asistente: hitos con fecha dentro de estos días se consideran próximos.")
    AI_ORACULO_FIN_PROXIMO_DIAS: int = Field(default=14, ge=1, env="AI_ORACULO_FIN_PROXIMO_DIAS", description="Oráculo: un proyecto con poco avance y fin previsto dentro de estos días suma riesgo.")
    CERT_EVIDENCIA_SISTEMA_VALIDEZ_DIAS: int = Field(default=31, ge=1, env="CERT_EVIDENCIA_SISTEMA_VALIDEZ_DIAS", description="Certificaciones: días de validez de una evidencia generada por el sistema con resultado correcto.")
    CERT_INCIDENTE_AVISO_PREVIO_HORAS: int = Field(default=6, ge=1, env="CERT_INCIDENTE_AVISO_PREVIO_HORAS", description="Certificaciones: horas antes del plazo de un incidente significativo a las que se avisa.")
    PORTAL_FORMACION_PLAZO_RENOVACION_DIAS: int = Field(default=30, ge=1, env="PORTAL_FORMACION_PLAZO_RENOVACION_DIAS", description="Portal: plazo (días) que se da para repetir una formación obligatoria cuando caduca su certificación.")
    PORTAL_SLA_VENTANA_DIAS: int = Field(default=90, ge=1, env="PORTAL_SLA_VENTANA_DIAS", description="Portal: días hacia atrás con los que se calcula el cumplimiento de SLA mostrado en la ficha del cliente.")
    REUNIONES_RENOVAR_SUSCRIPCION_MIN: int = Field(default=20, ge=1, env="REUNIONES_RENOVAR_SUSCRIPCION_MIN", description="Reuniones: minutos antes de caducar a los que se renueva la suscripción de Graph (Teams).")
    REUNIONES_AVISO_PREVIO_HORAS: int = Field(default=1, ge=1, env="REUNIONES_AVISO_PREVIO_HORAS", description="Reuniones: se buscan los eventos de calendario que empiezan dentro de estas horas para enviar el bot.")
    REUNIONES_VINCULACION_MARGEN_HORAS: int = Field(default=2, ge=1, env="REUNIONES_VINCULACION_MARGEN_HORAS", description="Reuniones: margen de horas para enlazar una grabación con un evento por su título.")
    SEC_MFA_FALLOS_VENTANA_MIN: int = Field(default=15, ge=1, env="SEC_MFA_FALLOS_VENTANA_MIN", description="Detección de seguridad: ventana (minutos) para contar fallos repetidos de MFA.")
    SEC_ABAC_DENEGACIONES_VENTANA_MIN: int = Field(default=30, ge=1, env="SEC_ABAC_DENEGACIONES_VENTANA_MIN", description="Detección de seguridad: ventana (minutos) para contar denegaciones ABAC repetidas.")
    SEC_ABUSO_API_VENTANA_MIN: int = Field(default=5, ge=1, env="SEC_ABUSO_API_VENTANA_MIN", description="Detección de seguridad: ventana (minutos) para contar rechazos por límite de peticiones.")
    SEC_DETECCION_AGRUPAR_HORAS: int = Field(default=24, ge=1, env="SEC_DETECCION_AGRUPAR_HORAS", description="Detección de seguridad: horas durante las que una detección abierta con el mismo título absorbe los eventos nuevos.")
    SEC_PAIS_HABITUAL_DIAS: int = Field(default=30, ge=1, env="SEC_PAIS_HABITUAL_DIAS", description="Detección de seguridad: días de inicios de sesión que definen los países habituales de una persona.")
    SEGURIDAD_ALERTAS_VENTANA_MIN: int = Field(default=15, ge=1, env="SEGURIDAD_ALERTAS_VENTANA_MIN", description="Seguridad de cuentas: ventana (minutos) de eventos que se revisan al evaluar una alerta de cuenta.")
    SD_AUTO_RESOLUCION_ANTIGUEDAD_MIN: int = Field(default=15, ge=1, env="SD_AUTO_RESOLUCION_ANTIGUEDAD_MIN", description="Autorresolución con IA: antigüedad mínima (minutos) de un ticket para analizarlo.")
    SD_PREDICTIVO_VENTANA_HORAS: int = Field(default=1, ge=1, env="SD_PREDICTIVO_VENTANA_HORAS", description="Analítica predictiva del service desk: horas de margen del corte con el que se revisan tickets abiertos.")
    TICKET_PR_RUN_ATASCADA_MIN: int = Field(default=300, ge=1, env="TICKET_PR_RUN_ATASCADA_MIN", description="Ticket a PR: minutos sin actividad tras los que una ejecución en planificación o construcción se da por atascada.")
    MFA_DESAFIO_MINUTOS: int = Field(default=5, ge=1, env="MFA_DESAFIO_MINUTOS", description="Minutos de validez del desafío MFA tras la contraseña.")
    NOTIFICATIONS_DIGEST_HORAS: int = Field(default=24, ge=1, env="NOTIFICATIONS_DIGEST_HORAS", description="Resumen de avisos: horas hacia atrás de las notificaciones no leídas que entran.")
    AUDITORIAS_PLAN_HORIZONTE_DIAS: int = Field(default=400, ge=1, env="AUDITORIAS_PLAN_HORIZONTE_DIAS", description="Planificación de auditorías: días hacia delante hasta los que se calculan las ocurrencias de una regla de recurrencia.")
    INTEGRACIONES_REFRESCO_MARGEN_S: int = Field(default=120, ge=1, env="INTEGRACIONES_REFRESCO_MARGEN_S", description="Integraciones de colaboración: segundos antes de caducar el token a los que ya se refresca.")
    SD_GOBIERNO_VENTANA_DIAS: int = Field(default=30, ge=1, env="SD_GOBIERNO_VENTANA_DIAS", description="Gobierno del service desk: ventana corta (días) de las comprobaciones de cumplimiento.")
    SD_GOBIERNO_VENTANA_LARGA_DIAS: int = Field(default=90, ge=1, env="SD_GOBIERNO_VENTANA_LARGA_DIAS", description="Gobierno del service desk: ventana larga (días) de las comprobaciones de cumplimiento.")
    SD_CAMBIOS_HISTORIAL_DIAS: int = Field(default=28, ge=1, env="SD_CAMBIOS_HISTORIAL_DIAS", description="Impacto de cambios: días de historial de incidencias que se usan para el riesgo y la matriz día-hora.")
    CMDB_RIESGO_VENTANA_DIAS: int = Field(default=30, ge=1, env="CMDB_RIESGO_VENTANA_DIAS", description="Riesgo de software: días hacia atrás de los intentos de explotación que cuentan.")
    CMDB_RIESGO_TENDENCIA_DIAS: int = Field(default=7, ge=1, env="CMDB_RIESGO_TENDENCIA_DIAS", description="Riesgo de software: días atrás de la foto con la que se compara la tendencia.")
    DEMANDA_VENTANA_DIAS: int = Field(default=90, ge=1, env="DEMANDA_VENTANA_DIAS", description="Demanda: días hacia atrás de los cierres y saltos de proceso que se analizan.")
