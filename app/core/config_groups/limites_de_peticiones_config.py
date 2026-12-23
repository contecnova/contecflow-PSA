"""Límites de peticiones por TIPO de operación (22-12-2026, PENDIENTE 141).

Antes cada ruta llevaba su `@limiter.limit("20/minute")` escrito a mano (153 rutas, diez valores
distintos). Ahora cada decorador lee el ajuste de su tipo de operación; los valores por defecto son
los que había en cada ruta, así que el comportamiento no cambia. Sintaxis de slowapi
(`N/minute`, `N/second`, `N/hour`). Vigilante: `tests/test_sin_hardcode.py`.

NOTE: This is a *mixin* — see `app.core.config_groups` package docstring.
"""
from pydantic import Field


class LimitesDePeticionesSettingsMixin:
    # Acceso y cuentas
    RATE_LIMIT_LOGIN: str = Field(
        default="5/minute", env="RATE_LIMIT_LOGIN",
        description="Login, recuperar/cambiar contraseña y alta/baja de MFA (staff y portal).")
    RATE_LIMIT_VERIFICACION: str = Field(
        default="10/minute", env="RATE_LIMIT_VERIFICACION",
        description="Verificar códigos y restablecer contraseña: MFA, WebAuthn (alta), cambio de organización.")
    RATE_LIMIT_PASSKEY: str = Field(
        default="15/minute", env="RATE_LIMIT_PASSKEY",
        description="Autenticación con passkey / WebAuthn.")
    RATE_LIMIT_ENVIO_CODIGO: str = Field(
        default="3/minute", env="RATE_LIMIT_ENVIO_CODIGO",
        description="Envío de un código por correo (acceso del auditor externo).")
    # RGPD
    RATE_LIMIT_RGPD_SOLICITUD: str = Field(
        default="5/minute", env="RATE_LIMIT_RGPD_SOLICITUD",
        description="Pedir un derecho RGPD, ejecutar un borrado o procesar una solicitud.")
    RATE_LIMIT_RGPD_GESTION: str = Field(
        default="10/minute", env="RATE_LIMIT_RGPD_GESTION",
        description="Gestión RGPD: copia de datos, portabilidad, crear/rechazar solicitudes, levantar restricciones.")
    # Operaciones generales
    RATE_LIMIT_LECTURA: str = Field(
        default="60/minute", env="RATE_LIMIT_LECTURA",
        description="Consultas de lectura de detalle y configuración.")
    RATE_LIMIT_CONSULTA: str = Field(
        default="30/minute", env="RATE_LIMIT_CONSULTA",
        description="Búsquedas, listados pesados, grafos e informes.")
    RATE_LIMIT_ESCRITURA: str = Field(
        default="30/minute", env="RATE_LIMIT_ESCRITURA",
        description="Escrituras habituales (actualizar, enlazar, cerrar, registrar).")
    RATE_LIMIT_ESCRITURA_FRECUENTE: str = Field(
        default="60/minute", env="RATE_LIMIT_ESCRITURA_FRECUENTE",
        description="Escrituras que la pantalla repite a menudo (convertir notas, abrir sesiones de voz).")
    RATE_LIMIT_ESCRITURA_SENSIBLE: str = Field(
        default="20/minute", env="RATE_LIMIT_ESCRITURA_SENSIBLE",
        description="Altas, aprobaciones, votos, borrados y configuración que cambian el estado de la empresa.")
    RATE_LIMIT_PROCESO_PESADO: str = Field(
        default="10/minute", env="RATE_LIMIT_PROCESO_PESADO",
        description="Sincronizaciones, pruebas de conector y recálculos masivos.")
    RATE_LIMIT_FORMULARIO_PUBLICO: str = Field(
        default="10/minute", env="RATE_LIMIT_FORMULARIO_PUBLICO",
        description="Envío de formularios públicos (sin sesión).")
    RATE_LIMIT_SUBIDA: str = Field(
        default="60/minute", env="RATE_LIMIT_SUBIDA",
        description="Subida de adjuntos, evidencias, dibujos y ficheros.")
    RATE_LIMIT_EXPORTACION: str = Field(
        default="30/minute", env="RATE_LIMIT_EXPORTACION",
        description="Exportación de páginas y datos.")
    RATE_LIMIT_INTERACTIVO: str = Field(
        default="120/minute", env="RATE_LIMIT_INTERACTIVO",
        description="Peticiones de uso interactivo continuo (responder un cuestionario, turnos de voz, buscar referencias).")
    RATE_LIMIT_GUARDADO_AUTOMATICO: str = Field(
        default="240/minute", env="RATE_LIMIT_GUARDADO_AUTOMATICO",
        description="Guardado automático del cuaderno, resolución de chips y trozos de audio.")
    # IA
    RATE_LIMIT_IA_PREGUNTA: str = Field(
        default="20/minute", env="RATE_LIMIT_IA_PREGUNTA",
        description="Preguntas y resúmenes con IA, transcripción y previsiones por lotes.")
    RATE_LIMIT_IA_ANALISIS: str = Field(
        default="30/minute", env="RATE_LIMIT_IA_ANALISIS",
        description="Análisis con IA o estadística: anomalías, previsión, recomendación de asignación, preguntas sobre reuniones.")
    # Entradas de sistemas externos
    RATE_LIMIT_WEBHOOK_ENTRANTE: str = Field(
        default="600/minute", env="RATE_LIMIT_WEBHOOK_ENTRANTE",
        description="Avisos entrantes de terceros: Recall, Zoom, Teams, LiveKit.")
    RATE_LIMIT_WEBHOOK_VOZ: str = Field(
        default="120/minute", env="RATE_LIMIT_WEBHOOK_VOZ",
        description="Webhooks de voz de Twilio (IVR).")
