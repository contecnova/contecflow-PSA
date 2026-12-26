from pydantic_settings import BaseSettings
from pydantic import AliasChoices, Field, ValidationInfo, field_validator, model_validator
from typing import ClassVar, List, Optional
from app.core.entornos_admitidos import ALIAS_DE_ENTORNO
from app.core.actualizaciones_ajustes import VERSION_DE_FABRICA

from app.core.config_groups import (
    AISettingsMixin,
    SLASettingsMixin,
    HealthSettingsMixin,
    SemanticSettingsMixin,
    ServiceDeskSettingsMixin,
    AutomationsSettingsMixin,
    EscalasSettingsMixin,
    EmpresaSettingsMixin,
    INTERRUPTORES_DE_PROCESO,
    ProcesoSettingsMixin,
    PoliticasSettingsMixin,
    ProyectosSettingsMixin,
    ALMUsoSettingsMixin,
    ALMIntegracionSettingsMixin,
    TraduccionSettingsMixin,
    UmbralesSettingsMixin,
    ValoresDeNegocioSettingsMixin,
    SeguridadSalidaSettingsMixin,
    SeguridadDeCuentasSettingsMixin,
    AnaliticaSettingsMixin,
    ConectoresSettingsMixin,
    ActualizacionesSettingsMixin,
    CertificacionSettingsMixin,
    PortalValorSettingsMixin,
    PortalServicioSettingsMixin,
    MantenimientoBaseSettingsMixin,
    LimitesDePeticionesSettingsMixin,
    PlazosDeNegocioSettingsMixin,
)
from app.core.redis_url import con_contrasena


class Settings(
    AISettingsMixin,
    SLASettingsMixin,
    HealthSettingsMixin,
    SemanticSettingsMixin,
    ServiceDeskSettingsMixin,
    AutomationsSettingsMixin,
    ProcesoSettingsMixin,
    EscalasSettingsMixin,
    EmpresaSettingsMixin,
    PoliticasSettingsMixin,
    ProyectosSettingsMixin,
    ALMUsoSettingsMixin,
    ALMIntegracionSettingsMixin,
    TraduccionSettingsMixin,
    UmbralesSettingsMixin,
    ValoresDeNegocioSettingsMixin,
    SeguridadSalidaSettingsMixin,
    SeguridadDeCuentasSettingsMixin,
    AnaliticaSettingsMixin,
    ConectoresSettingsMixin,
    ActualizacionesSettingsMixin,
    CertificacionSettingsMixin,
    PortalValorSettingsMixin,
    PortalServicioSettingsMixin,
    MantenimientoBaseSettingsMixin,
    LimitesDePeticionesSettingsMixin,
    PlazosDeNegocioSettingsMixin,
    BaseSettings,
):
    """
    Application settings.

    Domain-specific knobs (AI providers, SLA hours, health weights, semantic
    thresholds) live in mixin classes under `app.core.config_groups`. Everything
    that needs validators or is genuinely cross-cutting (security, secrets,
    URLs, infra) stays here.
    """

    # ── Project / API / Environment ──────────────────────────────────────────
    PROJECT_NAME: str = Field(default="Contecflow", env="PROJECT_NAME")
    VERSION: str = Field(default=VERSION_DE_FABRICA, env="VERSION")
    API_V1_STR: str = Field(default="/api/v1", env="API_V1_STR")
    # Auditoria 2026-11: por defecto era "development", y sin la variable se
    # apagaban en silencio el bloqueo de login, las cookies Secure, el veto al
    # JWT en la URL del WS y la firma de modelos. Cierra por defecto, como
    # `app/core/entorno.py`: setup.sh/setup.bat escriben development en .env y
    # docker-compose pone production.
    ENVIRONMENT: str = Field(default="production", env="ENVIRONMENT")
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")  # DEBUG|INFO|WARNING|ERROR|CRITICAL

    # ── Auth / Tokens ────────────────────────────────────────────────────────
    SECRET_KEY: str = Field(..., env="SECRET_KEY")
    # Claves anteriores, separadas por comas: solo para DESCIFRAR lo guardado
    # antes de una rotacion (scripts/rotate_keys.sh las rellena y luego
    # re-cifra). Se pueden vaciar cuando scripts/reencrypt_secrets.py dice 0.
    SECRET_KEY_PREVIOUS: str = Field(default="", env="SECRET_KEY_PREVIOUS")
    # Llavero de la cadena de auditoría (PENDIENTE 21, 06-12-2026; app/db/cadena_auditoria.py): claves HMAC de 32
    # bytes en base64, separadas por comas; la primera firma y todas verifican. Independiente de SECRET_KEY: rotar
    # SECRET_KEY ya no deja filas `unknown_key`. El setup la crea si falta e incluye la clave que se usaba hasta
    # ahora (derivada de SECRET_KEY) para que lo ya firmado siga verificando. Vacía: se deriva de SECRET_KEY.
    AUDIT_CHAIN_KEYS: str = Field(default="", env="AUDIT_CHAIN_KEYS")
    # PENDIENTE 140 (22-12-2026): llavero del cifrado de campos (base64 de 32 bytes, separadas por comas; la primera
    # cifra, todas descifran), independiente de SECRET_KEY. Vacío: como antes (derivada de SECRET_KEY, formato v2).
    FIELD_ENCRYPTION_KEYS: str = Field(default="", env="FIELD_ENCRYPTION_KEYS")
    # PENDIENTE 71 (10-12-2026, docs/DECISIONES.md §11): verificación completa programada de la cadena (beat, cada
    # día a esta hora:minuto de DEFAULT_TIMEZONE) que deja el punto de control; el informe de cumplimiento verifica
    # solo el tramo nuevo. Si la última verificación completa tiene más de MAX_AGE horas (beat parado), el informe
    # vuelve a verificar la cadena entera (0 = sin límite).
    AUDIT_CHAIN_CHECKPOINT_HOUR: int = Field(default=3, ge=0, le=23, env="AUDIT_CHAIN_CHECKPOINT_HOUR")
    # PENDIENTE 128 (22-12-2026): cuándo se encadena una fila de auditoría. «al_confirmar»: se inserta sin `seq` y se
    # encadena justo antes del commit, con el candado de la empresa solo ese instante. «al_insertar» (como antes):
    # el candado se toma en el INSERT y dura hasta el commit (serializa las transacciones largas de una empresa).
    AUDITORIA_ENCADENAR: str = Field(default="al_confirmar", pattern="^(al_confirmar|al_insertar)$",
                                     env="AUDITORIA_ENCADENAR")
    AUDIT_CHAIN_CHECKPOINT_MINUTE: int = Field(default=5, ge=0, le=59, env="AUDIT_CHAIN_CHECKPOINT_MINUTE")
    AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS: int = Field(default=48, ge=0, env="AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    # Vida de los tokens del portal de desarrolladores (client_credentials).
    DEVELOPER_TOKEN_TTL_MINUTES: int = Field(default=60, env="DEVELOPER_TOKEN_TTL_MINUTES")
    ACCESS_TOKEN_MAX_MINUTES: int = Field(default=30, env="ACCESS_TOKEN_MAX_MINUTES")
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=30, env="REFRESH_TOKEN_EXPIRE_DAYS")

    # ── Key Management / Rotation ────────────────────────────────────────────
    KEY_ROTATION_ENABLED: bool = Field(default=True, env="KEY_ROTATION_ENABLED")
    JWT_KEY_ROTATION_DAYS: int = Field(default=30, env="JWT_KEY_ROTATION_DAYS")
    JWT_KEY_RETENTION_COUNT: int = Field(default=3, env="JWT_KEY_RETENTION_COUNT")
    INTEGRATION_SECRET_ROTATION_DAYS: int = Field(default=60, env="INTEGRATION_SECRET_ROTATION_DAYS")
    # Hora (en DEFAULT_TIMEZONE, la de los dos planificadores) de la rotación de
    # claves. Revisión 2026-11: se llamaba `KEY_ROTATION_RUN_HOUR_UTC` y nunca
    # fue UTC; el nombre viejo se sigue aceptando en el .env.
    KEY_ROTATION_RUN_HOUR: int = Field(
        default=2, validation_alias=AliasChoices("KEY_ROTATION_RUN_HOUR", "KEY_ROTATION_RUN_HOUR_UTC"))

    # Optional KMS/HSM envelope mode (AWS KMS).
    KMS_PROVIDER: str = Field(default="", env="KMS_PROVIDER")  # "aws" to enable
    AWS_KMS_KEY_ID: str = Field(default="", env="AWS_KMS_KEY_ID")
    AWS_KMS_REGION: str = Field(default="", env="AWS_KMS_REGION")

    # ── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str = Field(..., env="DATABASE_URL")
    # Revisión 2026-11 (RLS): con un rol de aplicación sin privilegios en
    # DATABASE_URL, las migraciones necesitan el dueño del esquema. Vacío: las
    # migraciones usan DATABASE_URL (como antes).
    DATABASE_MIGRATIONS_URL: str = Field(default="", env="DATABASE_MIGRATIONS_URL")
    # Pool de conexiones POR PROCESO (cada worker de uvicorn tiene el suyo): total en
    # PostgreSQL = workers × (POOL_SIZE + MAX_OVERFLOW). Con PgBouncer delante (modo
    # transaction) se puede subir sin agotar `max_connections`. POOL_TIMEOUT corto: mejor
    # un 503 rápido que 30 s de espera encolando peticiones (incidente 02-12-2026).
    DB_POOL_SIZE: int = Field(default=10, env="DB_POOL_SIZE")
    DB_MAX_OVERFLOW: int = Field(default=20, env="DB_MAX_OVERFLOW")
    DB_POOL_TIMEOUT: int = Field(default=10, env="DB_POOL_TIMEOUT")
    # PENDIENTE 55 (rendimiento, 09-12-2026): segundos tras los que el pool recicla una conexión (antes 3600 fijo en
    # el código) y nombre con el que cada proceso se presenta a PostgreSQL (`application_name`): en
    # `pg_stat_activity` se ve quién tiene cada conexión (api, worker, beat). El 06-12 Docker llegó a «too many
    # clients» (100 de 100) sin poder decir de quién eran. docker-compose lo fija por servicio.
    DB_POOL_RECYCLE: int = Field(default=3600, env="DB_POOL_RECYCLE")
    DB_APPLICATION_NAME: str = Field(default="contecflow", env="DB_APPLICATION_NAME")
    # PENDIENTE 100 (22-12-2026): tiempos límite de PostgreSQL por conexión (app/db/tiempos_limite.py). Medido en la
    # auditoría: `SHOW statement_timeout` = 0 e `idle_in_transaction_session_timeout` = 0, así que una consulta
    # desbocada o una transacción olvidada retenían la conexión para siempre. Milisegundos; 0 = la aplicación no fija
    # ninguno (vale el del servidor o el del rol: con PgBouncer, `ALTER ROLE ... SET`). El perfil «tareas» es el del
    # worker de Celery (y de las sesiones `worker_db_session` que corran dentro de la API).
    DB_STATEMENT_TIMEOUT_MS: int = Field(default=30000, ge=0, env="DB_STATEMENT_TIMEOUT_MS")
    DB_IDLE_IN_TRANSACTION_TIMEOUT_MS: int = Field(default=300000, ge=0, env="DB_IDLE_IN_TRANSACTION_TIMEOUT_MS")
    # PENDIENTE 118 (22-12-2026): la API conecta a través de PgBouncer en modo transaction. PgBouncer no admite
    # `options` en el arranque: los tiempos del perfil «api» los fija él al abrir cada conexión al servidor
    # (`connect_query`) y la app no los manda. Lo que necesita sesión propia (`solo_uno`, cerrojo de arranque) va por
    # `DATABASE_DIRECT_URL`, sin PgBouncer.
    DB_A_TRAVES_DE_PGBOUNCER: bool = Field(default=False, env="DB_A_TRAVES_DE_PGBOUNCER")
    DATABASE_DIRECT_URL: str = Field(default="", env="DATABASE_DIRECT_URL")
    DB_TAREAS_STATEMENT_TIMEOUT_MS: int = Field(default=900000, ge=0, env="DB_TAREAS_STATEMENT_TIMEOUT_MS")
    DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS: int = Field(default=3600000, ge=0,
                                                          env="DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS")
    # PENDIENTE 101 (22-12-2026): control de admisión por proceso de la API (app/core/admision.py). Medido: con 60
    # peticiones a la vez y un worker (pool 10+20) el p95 fue de 19 s y salían 500 por pool agotado. Con esto, lo que
    # no cabe espera como mucho ADMISION_ESPERA_MAX_MS y si no, 503 con `Retry-After` (ADMISION_REINTENTAR_TRAS_S).
    # ADMISION_MAX_PETICIONES 0 = DB_POOL_SIZE + DB_MAX_OVERFLOW. API_HILOS: hilos del threadpool de anyio donde
    # corren los endpoints `def` (0 = el mayor entre los 40 de anyio y el límite de admisión).
    ADMISION_ACTIVA: bool = Field(default=True, env="ADMISION_ACTIVA")
    ADMISION_MAX_PETICIONES: int = Field(default=0, ge=0, env="ADMISION_MAX_PETICIONES")
    ADMISION_ESPERA_MAX_MS: int = Field(default=2000, ge=0, env="ADMISION_ESPERA_MAX_MS")
    ADMISION_REINTENTAR_TRAS_S: int = Field(default=2, ge=1, env="ADMISION_REINTENTAR_TRAS_S")
    ADMISION_RUTAS_EXCLUIDAS: str = Field(default="/health,/ready,/metrics,/static/,/favicon.ico",
                                          env="ADMISION_RUTAS_EXCLUIDAS")
    ADMISION_AVISO_CADA_S: int = Field(default=10, ge=0, env="ADMISION_AVISO_CADA_S")
    API_HILOS: int = Field(default=0, ge=0, env="API_HILOS")
    #: Tareas que devuelve como mucho `GET /planning/gantt` (la pantalla avisa si hay más).
    GANTT_MAX_TASKS: int = Field(default=5000, env="GANTT_MAX_TASKS")
    # PENDIENTE 98 (21-12-2026): importar desde Excel (clientes, personas, proyectos, CMDB y, desde el 99, imputaciones
    # y gastos); filas y MB por fichero.
    IMPORTAR_MAX_FILAS: int = Field(default=2000, env="IMPORTAR_MAX_FILAS")
    IMPORTAR_MAX_MB: int = Field(default=5, env="IMPORTAR_MAX_MB")
    # PENDIENTE 99: errores que se guardan como mucho en el historial de cada importación (`import_jobs.errors`).
    IMPORTAR_ERRORES_EN_HISTORIAL: int = Field(default=50, env="IMPORTAR_ERRORES_EN_HISTORIAL")
    # PENDIENTE 55: proyectos por petición en `POST /predictions/overrun-risk` con `project_ids` (antes la lista de
    # proyectos hacía una petición por tarjeta: 40 en una página de 40).
    PREDICTIONS_BATCH_MAX: int = Field(default=100, env="PREDICTIONS_BATCH_MAX")
    # PENDIENTE 78 (13-12-2026): segundos que la caché común (`app.core.cache_compartida`, por empresa) guarda la
    # predicción de riesgo de cada proyecto (0 = sin caché). El cálculo en bloque ya es rápido; esto evita repetirlo
    # cuando varias personas abren la lista de proyectos a la vez.
    PREDICCIONES_CACHE_TTL_S: int = Field(default=120, ge=0, env="PREDICCIONES_CACHE_TTL_S")
    # PENDIENTE 78 y 86: segundos de los KPIs, la salud de proyectos, el margen del BI, el valor ganado, los presupuestos y la
    # rentabilidad de la cartera en la caché común (por empresa y día; 0 = sin caché). Antes 60 s fijos y por proceso.
    PANEL_CACHE_TTL_S: int = Field(default=60, ge=0, env="PANEL_CACHE_TTL_S")
    # PENDIENTE 87: lo que dura si nadie cambia nada de lo que se leyó para calcularlo (0 = solo el TTL de arriba).
    PANEL_CACHE_SIN_CAMBIOS_S: int = Field(default=3600, ge=0, env="PANEL_CACHE_SIN_CAMBIOS_S")
    # PENDIENTE 147 (22-12-2026): resúmenes precalculados de presupuestos, rentabilidad y cumplimiento en la base
    # (`resumenes_precalculados`, app/services/resumenes_precalculados.py). False = la caché del panel de siempre.
    RESUMENES_PRECALCULADOS_ACTIVO: bool = Field(default=True, env="RESUMENES_PRECALCULADOS_ACTIVO")
    # Tipos que se guardan (coma); uno que falta se calcula como antes.
    RESUMENES_PRECALCULADOS_TIPOS: str = Field(
        default="presupuestos.lista,presupuestos.resumen,presupuestos.cuadro,rentabilidad.cartera,cumplimiento.informe",
        env="RESUMENES_PRECALCULADOS_TIPOS")
    # Minutos entre pasadas de la tarea del beat (cola pesada).
    RESUMENES_PRECALCULADOS_CADA_MIN: int = Field(default=10, ge=1, le=59, env="RESUMENES_PRECALCULADOS_CADA_MIN")
    # La tarea rehace lo que tenga más de estos segundos aunque nada de lo vigilado haya cambiado.
    RESUMENES_PRECALCULADOS_REFRESCO_S: int = Field(default=900, ge=60, env="RESUMENES_PRECALCULADOS_REFRESCO_S")
    # La pantalla sirve lo guardado hasta esta edad; más viejo, calcula en vivo. Debe superar REFRESCO_S + CADA_MIN.
    RESUMENES_PRECALCULADOS_MAX_EDAD_S: int = Field(default=1800, ge=60, env="RESUMENES_PRECALCULADOS_MAX_EDAD_S")
    # Días sin que ninguna pantalla lo lea tras los que la tarea borra un resumen (no los de por defecto).
    RESUMENES_PRECALCULADOS_SIN_USO_DIAS: int = Field(default=7, ge=1, env="RESUMENES_PRECALCULADOS_SIN_USO_DIAS")
    # Tablas que se escriben sin parar: no invalidan el resumen (se ven como mucho a MAX_EDAD_S).
    RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS: str = Field(
        default="imputations,resumen_imputaciones_mes,resumen_imputaciones_total,resumen_imputaciones_estado,"
                "tasks,timesheets,audit_logs,audit_chain_checkpoints,notifications,security_events,ai_usage_logs,"
                "resumenes_precalculados",
        env="RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS")
    # La tarea crea los de por defecto (año en curso, cartera sin filtros, informe) de cada empresa activa.
    RESUMENES_PRECALCULADOS_SEMBRAR: bool = Field(default=True, env="RESUMENES_PRECALCULADOS_SEMBRAR")
    # PENDIENTE 79 (13-12-2026, pieza 2): el panel y la lista de proyectos leen los meses cerrados del resumen
    # mensual de imputaciones (app/services/resumen_de_imputaciones.py); False = todo en vivo, como antes.
    RESUMEN_IMPUTACIONES_ACTIVO: bool = Field(default=True, env="RESUMEN_IMPUTACIONES_ACTIVO")
    # PENDIENTE 79 (pieza 4, caliente y frío; app/core/archivo.py): proyectos, tareas y tickets terminados y avisos
    # leídos hace más de estos años salen de las listas por defecto (filtro «Archivado»). 0 = nada se archiva.
    ARCHIVADO_TRAS_ANIOS: int = Field(default=3, ge=0, env="ARCHIVADO_TRAS_ANIOS")
    # Motor analítico: pool APARTE para que un panel pesado nunca deje sin conexiones al
    # login ni a la operativa. ANALITICA_DATABASE_URL apunta a una réplica de lectura
    # (vacío: la base principal, pero con su propio pool limitado).
    ANALITICA_DATABASE_URL: str = Field(default="", env="ANALITICA_DATABASE_URL")
    ANALITICA_POOL_SIZE: int = Field(default=5, env="ANALITICA_POOL_SIZE")
    ANALITICA_MAX_OVERFLOW: int = Field(default=5, env="ANALITICA_MAX_OVERFLOW")
    ANALITICA_POOL_TIMEOUT: int = Field(default=5, env="ANALITICA_POOL_TIMEOUT")
    # PENDIENTE 79 (14-12-2026, pieza 8): réplica de lectura OPCIONAL para el BI, los informes y las exportaciones
    # pesadas (app/db/lectura.py). Vacío: todo a la principal, como antes. Si la réplica no responde o va más
    # atrasada que DATABASE_READ_MAX_LAG_S, esas rutas leen de la principal y queda un aviso en el registro. El motor
    # analítico la usa también si no tiene ANALITICA_DATABASE_URL propia. El pool es POR PROCESO y abre conexiones en
    # la réplica, no en la principal (vigilante: tests/test_presupuesto_de_conexiones.py).
    DATABASE_READ_URL: str = Field(default="", env="DATABASE_READ_URL")
    DATABASE_READ_MAX_LAG_S: float = Field(default=30, ge=0, env="DATABASE_READ_MAX_LAG_S")
    DATABASE_READ_CHECK_S: int = Field(default=5, ge=0, env="DATABASE_READ_CHECK_S")
    DATABASE_READ_CONNECT_TIMEOUT_S: int = Field(default=2, ge=1, env="DATABASE_READ_CONNECT_TIMEOUT_S")
    DATABASE_READ_POOL_SIZE: int = Field(default=3, ge=1, env="DATABASE_READ_POOL_SIZE")
    DATABASE_READ_MAX_OVERFLOW: int = Field(default=2, ge=0, env="DATABASE_READ_MAX_OVERFLOW")
    DATABASE_READ_POOL_TIMEOUT: int = Field(default=3, ge=1, env="DATABASE_READ_POOL_TIMEOUT")
    # Aviso en el registro si una petición pasa de tantas consultas (consultas en bucle); 0 lo apaga (02-12-2026).
    DB_QUERIES_WARN_PER_REQUEST: int = Field(default=100, env="DB_QUERIES_WARN_PER_REQUEST")
    # Segundos que se reutilizan el rol, la casilla GRC y «hay políticas ABAC» de cada empresa (PENDIENTE 14,
    # 06-12-2026; app/core/cache_de_politicas.py). Un cambio se ve en el acto (aviso por Redis); 0 la apaga.
    POLICY_CACHE_TTL_SECONDS: int = Field(default=30, env="POLICY_CACHE_TTL_SECONDS")

    # ── Project pipeline defaults ────────────────────────────────────────────
    DEFAULT_PROJECT_TYPE: str = Field(default="consulting", env="DEFAULT_PROJECT_TYPE")
    DEFAULT_BILLING_TYPE: str = Field(default="time_material", env="DEFAULT_BILLING_TYPE")

    # ── CORS / Allowed origins (ALLOWED_ORIGINS, no CORS_ORIGINS) ───────────
    ALLOWED_ORIGINS: List[str] = Field(default_factory=lambda: [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8080",   # stack Docker (nginx «web», puerto por defecto)
        "http://127.0.0.1:8080",
    ], env="ALLOWED_ORIGINS")

    # ── Bootstrap credentials & operational secrets ──────────────────────────
    SUPERADMIN_EMAIL: str = Field(..., env="SUPERADMIN_EMAIL")
    SUPERADMIN_PASSWORD: str = Field(..., env="SUPERADMIN_PASSWORD")

    CLIENT_PORTAL_SECRET: str = Field(..., env="CLIENT_PORTAL_SECRET")
    SCIM_BEARER_TOKEN: str = Field(default="", env="SCIM_BEARER_TOKEN")
    # Legacy global SCIM token compat: if SCIM_BEARER_TOKEN is set, bind it to a
    # single org via this setting. When unset, the legacy global token is only
    # honoured (for ANY org) in development/testing — never silently in prod.
    SCIM_ALLOWED_ORG_ID: str = Field(default="", env="SCIM_ALLOWED_ORG_ID")
    WEBHOOK_SECRET: str = Field(default="", env="WEBHOOK_SECRET")
    # Secret token for inbound email webhook (Mailgun/SendGrid/Postmark relay)
    # Fallback when the receiving organization has no `webhooks.inbound_email_secret`
    # credential. Relays send it as `X-Contecflow-Email-Secret` (POST /sd/inbound-email)
    # or `X-Inbound-Secret` / body `token` (POST /sd/multichannel/inbound/email).
    INBOUND_EMAIL_SECRET: str = Field(default="", env="INBOUND_EMAIL_SECRET")
    TRUST_PROXY_HEADERS: bool = Field(default=False, env="TRUST_PROXY_HEADERS")
    TRUSTED_PROXY_CIDRS: str = Field(default="127.0.0.1/32,::1/128", env="TRUSTED_PROXY_CIDRS")
    # Como se entra en la empresa (tenant). Lo elige cada despliegue; una maquina
    # usa uno solo: email_selector (por defecto) | subdomain | org_field.
    # Ver app/services/entrada_service.py.
    TENANT_ENTRY_MODE: str = Field(default="email_selector", env="TENANT_ENTRY_MODE")
    # Modo subdomain: <slug>.TENANT_ROOT_DOMAIN (ademas del dominio propio de cada empresa).
    TENANT_ROOT_DOMAIN: str = Field(default="", env="TENANT_ROOT_DOMAIN")
    # Vida del token que solo sirve para elegir empresa tras la contrasena.
    TENANT_SELECTION_TOKEN_MINUTES: int = Field(default=5, env="TENANT_SELECTION_TOKEN_MINUTES")
    # Baja de una empresa: dias de cuarentena antes de borrar sus datos.
    TENANT_DELETION_QUARANTINE_DAYS: int = Field(default=30, env="TENANT_DELETION_QUARANTINE_DAYS")
    # Revisión 2026-11: filas máximas de la exportación firmada del registro de auditoría (las últimas).
    AUDIT_EXPORT_MAX_ROWS: int = Field(default=100000, env="AUDIT_EXPORT_MAX_ROWS")
    # Revisión 2026-11: umbrales del informe de cumplimiento (app/services/informe_de_cumplimiento.py).
    COMPLIANCE_STALE_ACCOUNT_DAYS: int = Field(default=90, env="COMPLIANCE_STALE_ACCOUNT_DAYS")
    COMPLIANCE_GDPR_MAX_DAYS: int = Field(default=30, env="COMPLIANCE_GDPR_MAX_DAYS")
    # Auditoría 22-11-2026 (A64): días que se guarda (cifrada) la copia de datos de
    # una solicitud RGPD de acceso/portabilidad tras completarse; luego se borra.
    COMPLIANCE_GDPR_EXPORT_TTL_DAYS: int = Field(default=30, env="COMPLIANCE_GDPR_EXPORT_TTL_DAYS")
    # 01-12-2026 (migración 260): días que se guarda la IP de cada consulta de un externo por enlace
    # (auditor externo); fuera de la cadena de auditoría (docs/seguridad/ip_de_accesos_externos.md). 30-3650.
    EXTERNAL_ACCESS_IP_RETENTION_DAYS: int = Field(default=365, env="EXTERNAL_ACCESS_IP_RETENTION_DAYS")
    # PENDIENTE 7b (09-12-2026, app/services/rgpd_tratamiento.py): base legal de cada finalidad por empresa. Sin
    # exigirlo (por defecto: contrato o interés legítimo) solo queda fuera quien retira el consentimiento o tiene el
    # tratamiento limitado; exigiéndolo, también quien no lo ha dado.
    RGPD_CONSENT_REQUIRED_ANALYTICS: bool = Field(default=False, env="RGPD_CONSENT_REQUIRED_ANALYTICS")
    RGPD_CONSENT_REQUIRED_AI: bool = Field(default=False, env="RGPD_CONSENT_REQUIRED_AI")
    COMPLIANCE_MFA_MIN_COVERAGE_PCT: float = Field(default=100.0, env="COMPLIANCE_MFA_MIN_COVERAGE_PCT")
    # Auditoría 22-11-2026 (01 B7): NO es una segunda política de contraseñas. La
    # política es `MIN_PASSWORD_LENGTH` (por empresa en Ajustes); esto es el umbral
    # con el que el informe de cumplimiento la juzga (`informe_de_cumplimiento`): con
    # el 8 por defecto el informe marca la política como insuficiente, a propósito.
    COMPLIANCE_MIN_PASSWORD_LENGTH: int = Field(default=12, env="COMPLIANCE_MIN_PASSWORD_LENGTH")
    # Revisión 2026-11: ninguna política de retención puede guardar menos días que esto.
    RETENTION_MIN_DAYS: int = Field(default=30, env="RETENTION_MIN_DAYS")
    # PENDIENTE 79 (migración 372, `app/db/particiones.py`): tablas particionadas por tiempo en PostgreSQL. Tamaño
    # de cada partición (`anual` | `mensual`; medido: cientos de filas al mes, anual), cuántos periodos por delante
    # se dejan creados y cuánto espera como mucho la retención por particiones a coger la tabla (ms).
    PARTICIONES_PERIODO: str = Field(default="anual", env="PARTICIONES_PERIODO")
    PARTICIONES_ANTELACION: int = Field(default=2, env="PARTICIONES_ANTELACION")
    PARTICIONES_ESPERA_BLOQUEO_MS: int = Field(default=5000, env="PARTICIONES_ESPERA_BLOQUEO_MS")
    # PENDIENTE 148 (migración 386: `audit_logs`, `notifications`, `imputations`): años hacia atrás que reciben su propia
    # partición al migrar (lo anterior va entero a `<tabla>_historico`) y si la tabla de antes se conserva como
    # `<tabla>_antes_386` en vez de borrarse tras comprobar la copia (ocupa lo mismo y queda fuera de la retención).
    PARTICIONES_ANIOS_AL_MIGRAR: int = Field(default=25, ge=1, env="PARTICIONES_ANIOS_AL_MIGRAR")
    PARTICIONES_CONSERVAR_TABLA_ANTERIOR: bool = Field(default=False, env="PARTICIONES_CONSERVAR_TABLA_ANTERIOR")
    # Aprobaciones: horas que vale el enlace de aprobar/rechazar del correo.
    APPROVAL_EMAIL_LINK_HOURS: int = Field(default=72, env="APPROVAL_EMAIL_LINK_HOURS")
    # Ficha de una solicitud (15-12-2026): cuántos nombres de «quién puede decidir» se dan por paso (el resto, «y N más»).
    APPROVAL_DETAIL_MAX_NAMES: int = Field(default=6, ge=1, env="APPROVAL_DETAIL_MAX_NAMES")
    # «Entrar como» (soporte de plataforma): activo y duracion maxima de la sesion.
    IMPERSONATION_ENABLED: bool = Field(default=True, env="IMPERSONATION_ENABLED")
    IMPERSONATION_MAX_MINUTES: int = Field(default=30, env="IMPERSONATION_MAX_MINUTES")

    # ── Git integration (GitHub/GitLab webhook secrets) ───────────────────────
    # When non-empty, webhook requests are verified with HMAC-SHA256 (GitHub) or
    # token comparison (GitLab). When empty, all webhook requests are REJECTED.
    # Configure these in staging/production to receive git events securely.
    GITHUB_WEBHOOK_SECRET: str = Field(default="", env="GITHUB_WEBHOOK_SECRET")
    GITLAB_WEBHOOK_SECRET: str = Field(default="", env="GITLAB_WEBHOOK_SECRET")

    # ── Jira inbound webhook ──────────────────────────────────────────────────
    # LEGACY: no longer authenticates anything. The Jira webhook secret is per
    # organization (`POST /api/v1/jira/webhook-secret`, stored encrypted by
    # `jira_service`); see docs/DESPLIEGUE.md. Kept so old .env files load.
    JIRA_WEBHOOK_SECRET: str = Field(default="", env="JIRA_WEBHOOK_SECRET")

    # ── E-Signature providers ─────────────────────────────────────────────────
    DOCUSIGN_INTEGRATION_KEY:  str = Field(default="", env="DOCUSIGN_INTEGRATION_KEY")
    DOCUSIGN_SECRET_KEY:       str = Field(default="", env="DOCUSIGN_SECRET_KEY")
    DOCUSIGN_ACCOUNT_ID:       str = Field(default="", env="DOCUSIGN_ACCOUNT_ID")
    DOCUSIGN_BASE_URL:         str = Field(default="", env="DOCUSIGN_BASE_URL")
    # 19-11-2026 (auditoría de hardcodeados): antes `is_demo` valía true por
    # defecto y la región de la API era na1 fija. Sin valor (None), DocuSign usa
    # su entorno DEMO fuera de producción y el REAL en staging/producción;
    # `app/core/comprobacion_de_produccion.py` no deja arrancar producción con
    # DOCUSIGN_DEMO=true. Las URL de autorización y de API son configurables
    # (cuentas EU/AU/CA: https://eu.docusign.net, etc.).
    DOCUSIGN_DEMO:             Optional[bool] = Field(default=None, env="DOCUSIGN_DEMO")
    DOCUSIGN_AUTH_BASE_DEMO:   str = Field(default="https://account-d.docusign.com", env="DOCUSIGN_AUTH_BASE_DEMO")
    DOCUSIGN_AUTH_BASE_PROD:   str = Field(default="https://account.docusign.com", env="DOCUSIGN_AUTH_BASE_PROD")
    DOCUSIGN_API_BASE_DEMO:    str = Field(default="https://demo.docusign.net", env="DOCUSIGN_API_BASE_DEMO")
    DOCUSIGN_API_BASE_PROD:    str = Field(default="https://na1.docusign.net", env="DOCUSIGN_API_BASE_PROD")
    # DocuSign Connect HMAC key (Connect → "Include HMAC Signature"). Used to
    # verify the `X-DocuSign-Signature-1..N` headers on inbound webhooks.
    # When empty, DocuSign webhook requests are REJECTED (fail-closed).
    DOCUSIGN_CONNECT_HMAC_KEY: str = Field(default="", env="DOCUSIGN_CONNECT_HMAC_KEY")
    ADOBE_SIGN_CLIENT_ID:      str = Field(default="", env="ADOBE_SIGN_CLIENT_ID")
    ADOBE_SIGN_CLIENT_SECRET:  str = Field(default="", env="ADOBE_SIGN_CLIENT_SECRET")
    # 19-11-2026: la región (na1, eu1, jp1…) es la de la cuenta; vacío = na1 solo
    # fuera de producción (`adobe_sign_base_url()`); en producción, con Adobe Sign
    # configurado y sin URL, no arranca (comprobacion_de_produccion).
    ADOBE_SIGN_BASE_URL:       str = Field(default="", env="ADOBE_SIGN_BASE_URL")
    ADOBE_SIGN_DEV_BASE_URL:   str = Field(default="https://api.na1.adobesign.com/api/rest/v6", env="ADOBE_SIGN_DEV_BASE_URL")

    # ── Infrastructure provisioning (Terraform / Ansible runners) ──────────────
    # Running IaC from tenant-stored config is RCE-prone, so it is OFF by default
    # and every filesystem path (workdir / playbook / var_file / inventory) MUST
    # resolve inside PROVISIONING_ROOT_DIR — an operator-controlled directory of
    # vetted modules/playbooks. Tenant config can never point the runner outside
    # this root. When disabled or the root is unset, provisioning is rejected.
    PROVISIONING_ENABLED: bool = Field(default=False, env="PROVISIONING_ENABLED")
    PROVISIONING_ROOT_DIR: str = Field(default="", env="PROVISIONING_ROOT_DIR")

    # ── SSO OAuth endpoints ───────────────────────────────────────────────────
    MICROSOFT_OAUTH_BASE: str = Field(
        default="https://login.microsoftonline.com", env="MICROSOFT_OAUTH_BASE"
    )
    # Microsoft Graph (sin /v1.0). Nubes soberanas: https://graph.microsoft.us,
    # https://microsoftgraph.chinacloudapi.cn. Tambien da el `scope` `<base>/.default`.
    MICROSOFT_GRAPH_BASE: str = Field(
        default="https://graph.microsoft.com", env="MICROSOFT_GRAPH_BASE"
    )
    GOOGLE_OAUTH_BASE: str = Field(
        default="https://accounts.google.com", env="GOOGLE_OAUTH_BASE"
    )
    GOOGLE_TOKEN_URL: str = Field(
        default="https://oauth2.googleapis.com/token", env="GOOGLE_TOKEN_URL"
    )

    # ── WebAuthn / Passkeys (FIDO2) ─────────────────────────────────────────
    WEBAUTHN_RP_ID: str = Field(default="localhost", env="WEBAUTHN_RP_ID")
    # SSO OIDC (auditoria 2026-11): antes 5/10 s escritos en el codigo y sin
    # tolerancia de reloj al validar el id_token.
    SSO_HTTP_TIMEOUT_SECONDS: float = Field(default=10.0, env="SSO_HTTP_TIMEOUT_SECONDS")
    SSO_CLOCK_SKEW_SECONDS: int = Field(default=60, env="SSO_CLOCK_SKEW_SECONDS")
    SSO_RATE_LIMIT: str = Field(default="20/minute", env="SSO_RATE_LIMIT")
    # Entrar solo con una passkey (sin usuario ni contrasena).
    PASSKEY_PASSWORDLESS_ENABLED: bool = Field(default=True, env="PASSKEY_PASSWORDLESS_ENABLED")
    WEBAUTHN_RP_NAME: str = Field(default="Contecflow PSA", env="WEBAUTHN_RP_NAME")
    WEBAUTHN_ORIGIN: str = Field(default="http://localhost:5173", env="WEBAUTHN_ORIGIN")

    # NOTE: AI providers, models and cost alerts live in AISettingsMixin
    # (app/core/config_groups/ai_config.py).

    # ── Contabilidad (opcionales) ─────────────────────────────────────────────
    XERO_API_BASE: str = Field(default="https://api.xero.com/api.xro/2.0", env="XERO_API_BASE")
    XERO_TOKEN_URL: str = Field(default="https://identity.xero.com/connect/token", env="XERO_TOKEN_URL")
    QB_API_BASE: str = Field(default="https://quickbooks.api.intuit.com/v3/company", env="QB_API_BASE")
    # PENDIENTE 47: renovación del access token de QuickBooks (OAuth 2.0 de Intuit, grant refresh_token).
    QB_TOKEN_URL: str = Field(default="https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer", env="QB_TOKEN_URL")

    # ── URLs ──────────────────────────────────────────────────────────────────
    BASE_URL: str = Field(default="http://localhost:8000", env="BASE_URL")
    # 19-11-2026: base de los logos del catálogo de conectores (marketplace). Una
    # instalación aislada puede servirlos desde su propio host (p. ej. /static/connectors).
    CONNECTOR_LOGO_BASE_URL: str = Field(default="https://cdn.contecflow.app/connectors", env="CONNECTOR_LOGO_BASE_URL")

    # ── OpenTelemetry distributed tracing ───────────────────────────────────
    OTEL_ENABLED: bool = Field(default=False, env="OTEL_ENABLED")
    OTEL_SERVICE_NAME: str = Field(default="contecflow-api", env="OTEL_SERVICE_NAME")
    OTEL_EXPORTER_OTLP_ENDPOINT: str = Field(default="", env="OTEL_EXPORTER_OTLP_ENDPOINT")
    OTEL_EXPORTER_OTLP_HEADERS: str = Field(default="", env="OTEL_EXPORTER_OTLP_HEADERS")

    # ── Prometheus metrics ──────────────────────────────────────────────────
    # Exposes /metrics in Prometheus text format when METRICS_ENABLED=1.
    # METRICS_AUTH_TOKEN: if set, /metrics requires `Authorization: Bearer <token>`.
    # METRICS_MULTIPROC_DIR: set to a writable dir when running under multiple
    # uvicorn/gunicorn workers so counters aggregate correctly across workers.
    METRICS_ENABLED: bool = Field(default=False, env="METRICS_ENABLED")
    METRICS_AUTH_TOKEN: Optional[str] = Field(default=None, env="METRICS_AUTH_TOKEN")
    # Barrido final 2026-11: pydantic-settings v2 ignora `env=`; sin el alias
    # solo se leía METRICS_MULTIPROC_DIR, no la PROMETHEUS_MULTIPROC_DIR documentada.
    METRICS_MULTIPROC_DIR: Optional[str] = Field(
        default=None, validation_alias=AliasChoices("PROMETHEUS_MULTIPROC_DIR", "METRICS_MULTIPROC_DIR"))
    # Observabilidad por empresa (22-11-2026, docs/OBSERVABILIDAD.md). La etiqueta
    # `empresa` de las métricas es el slug (o el id) de la organización, nunca un
    # dato personal. Solo las METRICS_TENANT_MAX primeras empresas (por fecha de
    # alta) tienen etiqueta propia; el resto se agrega en `otras`, para que la
    # cardinalidad de Prometheus quede acotada.
    METRICS_TENANT_LABEL: str = Field(default="slug")          # slug | id
    METRICS_TENANT_MAX: int = Field(default=50)
    # Métricas de negocio leídas de la base en cada scrape, con caché (segundos).
    METRICS_BUSINESS_ENABLED: bool = Field(default=True)
    METRICS_BUSINESS_CACHE_SECONDS: int = Field(default=60)
    # Puerto del servidor de métricas del worker/beat de Celery (0 = apagado).
    # Solo para la red interna de compose: no se publica en el host.
    CELERY_METRICS_PORT: int = Field(default=0)
    FRONTEND_URL: str = Field(default="http://localhost:5173", env="FRONTEND_URL")
    BACKEND_URL: str = Field(default="http://localhost:8000", env="BACKEND_URL")

    # ── Storage ───────────────────────────────────────────────────────────────
    PDF_STORAGE_PATH: str = Field(default="./storage/pdfs", env="PDF_STORAGE_PATH")

    # ── AWS S3 for Document Manager ────────────────────────────────────────────
    AWS_S3_BUCKET: str = Field(default="contecflow-documents", env="AWS_S3_BUCKET")
    AWS_REGION: str = Field(default="eu-west-1", env="AWS_REGION")
    AWS_ACCESS_KEY: Optional[str] = Field(default=None, env="AWS_ACCESS_KEY")
    AWS_SECRET_KEY: Optional[str] = Field(default=None, env="AWS_SECRET_KEY")
    # Endpoint S3 alternativo (auditoría 2026-08, hallazgo 12). Sin esto, boto3
    # sólo podía hablar con AWS, así que el backend de objetos no se ejercitaba
    # nunca fuera de producción y los documentos caían siempre al sistema de
    # ficheros local. Con este ajuste el MISMO código sirve contra MinIO en
    # local y contra AWS en producción: vacío = AWS.
    #   local (docker compose): http://s3:9000  (versitygw)
    #   AWS:                    dejar vacío
    #   otro proveedor S3:      su URL de endpoint
    AWS_S3_ENDPOINT_URL: Optional[str] = Field(default=None, env="AWS_S3_ENDPOINT_URL")
    # MinIO y la mayoría de alternativas exigen el direccionamiento por ruta
    # (bucket en el path); AWS usa el virtual-hosted (bucket en el subdominio).
    # Se deduce de si hay endpoint propio, pero se puede forzar.
    AWS_S3_FORCE_PATH_STYLE: Optional[bool] = Field(
        default=None, env="AWS_S3_FORCE_PATH_STYLE"
    )
    S3_URL_EXPIRATION_HOURS: int = Field(default=24, env="S3_URL_EXPIRATION_HOURS")
    # 15-12-2026: con S3 los enlaces de descarga y de vista previa pasan por la API (`/documents/file/…` con token
    # corto), igual que con disco. El enlace firmado de S3 apunta al endpoint interno (`http://s3:9000` en Docker),
    # que el navegador no alcanza: la vista previa salía en blanco y la descarga fallaba. Activarlo solo si el
    # endpoint S3 es alcanzable desde los navegadores (AWS de verdad) y se quiere ahorrar el paso por la API.
    AWS_S3_DESCARGA_DIRECTA: bool = Field(default=False, env="AWS_S3_DESCARGA_DIRECTA",
                                          description="Enlaces de descarga firmados directos a S3 en vez de por la API")
    # PENDIENTE 52 (09-12-2026, docs/ALMACENAMIENTO.md): cifrado en reposo de cada objeto que escribe la plataforma.
    # `AES256` (SSE-S3), `aws:kms` (SSE-KMS con AWS_S3_SSE_KMS_KEY_ID) o vacío (sin cabecera: el cifrado por defecto
    # del bucket; algunos compatibles —versitygw— no aceptan la cabecera).
    AWS_S3_SSE: str = Field(default="", env="AWS_S3_SSE")
    AWS_S3_SSE_KMS_KEY_ID: Optional[str] = Field(default=None, env="AWS_S3_SSE_KMS_KEY_ID")
    # S3 por empresa: cifrado propuesto al configurar un destino propio, ficheros por lote de una migración entre
    # destinos (cada lote confirma su progreso: lo reanudable) y segundos que se recuerda la configuración leída.
    ALMACEN_CIFRADO_POR_DEFECTO: str = Field(default="AES256", env="ALMACEN_CIFRADO_POR_DEFECTO")
    ALMACEN_MIGRACION_LOTE: int = Field(default=50, env="ALMACEN_MIGRACION_LOTE")
    ALMACEN_CACHE_SEGUNDOS: int = Field(default=60, env="ALMACEN_CACHE_SEGUNDOS")
    MAX_FILE_SIZE_MB: int = Field(default=100, env="MAX_FILE_SIZE_MB")
    # PENDIENTE 96 (21-12-2026): logotipo de cada empresa (Ajustes › Marca). Tamaño máximo del fichero (MB; también
    # por empresa en Configuración, grupo `ui_branding`) y segundos que el navegador guarda la imagen servida (la URL
    # cambia con cada subida, así que no hay desfase).
    MARCA_LOGOTIPO_MAX_MB: int = Field(default=1, ge=1, env="MARCA_LOGOTIPO_MAX_MB")
    MARCA_LOGOTIPO_CACHE_S: int = Field(default=86400, ge=0, env="MARCA_LOGOTIPO_CACHE_S")
    # Revisión 2026-11: una reserva de documento (check-out) caduca sola pasado este tiempo.
    DOCUMENT_CHECKOUT_HOURS: int = Field(default=24, env="DOCUMENT_CHECKOUT_HOURS")
    # Gestor documental F1 (30-11-2026, docs/DOCUMENTOS.md): días en la papelera antes de la purga
    # (respeta el bloqueo legal), clasificación de lo que no la dice (D6) y la más alta que puede
    # salir a un proveedor de IA externo (D6: «interno»; la usará también el índice de F2).
    DOCUMENTOS_PAPELERA_DIAS: int = Field(default=30, env="DOCUMENTOS_PAPELERA_DIAS")
    DOCUMENTOS_CLASIFICACION_POR_DEFECTO: str = Field(default="interno", env="DOCUMENTOS_CLASIFICACION_POR_DEFECTO")
    CONOCIMIENTO_MAX_CLASIF_EXTERNA: str = Field(default="interno", env="CONOCIMIENTO_MAX_CLASIF_EXTERNA")
    # Gestor documental F4 (30-11-2026): desde qué clasificación efectiva sale la marca de agua.
    DOCUMENTOS_MARCA_DESDE: str = Field(default="confidencial", env="DOCUMENTOS_MARCA_DESDE")
    # Gestor documental F5 (30-11-2026, docs/DOCUMENTOS.md §27): marca de imágenes y ofimática.
    DOCUMENTOS_MARCA_SIN_CONVERSOR: str = Field(default="entregar", env="DOCUMENTOS_MARCA_SIN_CONVERSOR")
    DOCUMENTOS_CONVERSOR_OFIMATICA: str = Field(default="soffice", env="DOCUMENTOS_CONVERSOR_OFIMATICA")
    # 15-12-2026 (docs/DOCUMENTOS.md §27.9): vista previa en tabla de Excel y CSV en la ficha del documento.
    DOCUMENTOS_VISTA_TABLA_FILAS: int = Field(default=200, ge=1, le=5000, env="DOCUMENTOS_VISTA_TABLA_FILAS")
    DOCUMENTOS_VISTA_TABLA_COLUMNAS: int = Field(default=50, ge=1, le=500, env="DOCUMENTOS_VISTA_TABLA_COLUMNAS")
    # Índice de conocimiento F2 (30-11-2026, docs/DOCUMENTOS.md §15-§24): todos por empresa en
    # Configuración (grupo `conocimiento`). Vectores (D5): `local` (el modelo de frases de siempre) o
    # `ia` (endpoint de vectores del proveedor elegido, con su modelo).
    CONOCIMIENTO_VECTORES_PROVEEDOR: str = Field(default="local", env="CONOCIMIENTO_VECTORES_PROVEEDOR")
    CONOCIMIENTO_VECTORES_PROVEEDOR_ID: str = Field(default="", env="CONOCIMIENTO_VECTORES_PROVEEDOR_ID")
    CONOCIMIENTO_VECTORES_MODELO: str = Field(default="", env="CONOCIMIENTO_VECTORES_MODELO")
    CONOCIMIENTO_PROVEEDORES_LOCALES: str = Field(default="ollama", env="CONOCIMIENTO_PROVEEDORES_LOCALES")
    CONOCIMIENTO_INDEXAR_AL_SUBIR: bool = Field(default=True, env="CONOCIMIENTO_INDEXAR_AL_SUBIR")
    CONOCIMIENTO_FRAGMENTO_CARACTERES: int = Field(default=1200, env="CONOCIMIENTO_FRAGMENTO_CARACTERES")
    CONOCIMIENTO_FRAGMENTO_SOLAPE: int = Field(default=150, env="CONOCIMIENTO_FRAGMENTO_SOLAPE")
    CONOCIMIENTO_FRAGMENTOS_MAX: int = Field(default=3000, env="CONOCIMIENTO_FRAGMENTOS_MAX")
    CONOCIMIENTO_PAGINAS_MAX: int = Field(default=500, env="CONOCIMIENTO_PAGINAS_MAX")
    CONOCIMIENTO_OCR_PAGINAS_MAX: int = Field(default=50, env="CONOCIMIENTO_OCR_PAGINAS_MAX")
    # Idiomas del OCR (tesseract, separados por «+»); se usan los que estén instalados (03-12-2026).
    CONOCIMIENTO_OCR_IDIOMAS: str = Field(default="spa+eng+chi_sim", env="CONOCIMIENTO_OCR_IDIOMAS")
    CONOCIMIENTO_FICHERO_MB_MAX: int = Field(default=50, env="CONOCIMIENTO_FICHERO_MB_MAX")
    CONOCIMIENTO_REINTENTOS_MAX: int = Field(default=5, env="CONOCIMIENTO_REINTENTOS_MAX")
    CONOCIMIENTO_LOTE_REINDEXADO: int = Field(default=200, env="CONOCIMIENTO_LOTE_REINDEXADO")
    CONOCIMIENTO_TOP_K: int = Field(default=8, env="CONOCIMIENTO_TOP_K")
    CONOCIMIENTO_CANDIDATOS_MAX: int = Field(default=2000, env="CONOCIMIENTO_CANDIDATOS_MAX")
    CONOCIMIENTO_RRF_K: int = Field(default=60, env="CONOCIMIENTO_RRF_K")
    CONOCIMIENTO_UMBRAL_SIMILITUD: float = Field(default=0.35, env="CONOCIMIENTO_UMBRAL_SIMILITUD")
    CONOCIMIENTO_EXTRACTO_CARACTERES: int = Field(default=400, env="CONOCIMIENTO_EXTRACTO_CARACTERES")
    CONOCIMIENTO_PREGUNTAS_POR_MINUTO: int = Field(default=10, env="CONOCIMIENTO_PREGUNTAS_POR_MINUTO")
    CONOCIMIENTO_GASTO_DIARIO_USD: float = Field(default=0.0, env="CONOCIMIENTO_GASTO_DIARIO_USD")
    CONOCIMIENTO_TOKENS_MAX: int = Field(default=1200, env="CONOCIMIENTO_TOKENS_MAX")
    CONOCIMIENTO_TEMPERATURA: float = Field(default=0.0, env="CONOCIMIENTO_TEMPERATURA")
    # F5 (30-11-2026, docs/DOCUMENTOS.md §27): portal, medios, docling, texto por idioma y NexusAssist.
    CONOCIMIENTO_PORTAL_ACTIVO: bool = Field(default=True, env="CONOCIMIENTO_PORTAL_ACTIVO")
    CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO: int = Field(default=5, env="CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO")
    CONOCIMIENTO_TRANSCRIBIR: bool = Field(default=True, env="CONOCIMIENTO_TRANSCRIBIR")
    CONOCIMIENTO_MEDIO_MB_MAX: int = Field(default=500, env="CONOCIMIENTO_MEDIO_MB_MAX")
    CONOCIMIENTO_LOTE_TRANSCRIPCION: int = Field(default=3, env="CONOCIMIENTO_LOTE_TRANSCRIPCION")
    CONOCIMIENTO_STT_URL_LOCAL: str = Field(default="", env="CONOCIMIENTO_STT_URL_LOCAL")
    CONOCIMIENTO_DOCLING: bool = Field(default=False, env="CONOCIMIENTO_DOCLING")
    CONOCIMIENTO_TEXTO_POR_IDIOMA: str = Field(
        default="es:spanish,en:english,pt:portuguese,fr:french,de:german,it:italian",
        env="CONOCIMIENTO_TEXTO_POR_IDIOMA")
    CONOCIMIENTO_NEXUSASSIST_CITAS: bool = Field(default=True, env="CONOCIMIENTO_NEXUSASSIST_CITAS")
    # PENDIENTE 50 (09-12-2026, docs/DOCUMENTOS.md §29): visión de imágenes y fotogramas (cualquier proveedor con
    # visión del catálogo; lo confidencial solo con uno local, D6), vectores de imagen (modelo local de frases e
    # imágenes; vacío = el de `_locales_por_defecto` del catálogo), tablas de PDF y datos personales antes de indexar.
    CONOCIMIENTO_VISION: bool = Field(default=True, env="CONOCIMIENTO_VISION")
    CONOCIMIENTO_VISION_PROVEEDOR_ID: str = Field(default="", env="CONOCIMIENTO_VISION_PROVEEDOR_ID")
    CONOCIMIENTO_VISION_MODELO: str = Field(default="", env="CONOCIMIENTO_VISION_MODELO")
    CONOCIMIENTO_VISION_TOKENS_MAX: int = Field(default=300, env="CONOCIMIENTO_VISION_TOKENS_MAX")
    CONOCIMIENTO_VISION_LADO_MAX: int = Field(default=1024, env="CONOCIMIENTO_VISION_LADO_MAX")
    CONOCIMIENTO_IMAGENES_MAX: int = Field(default=20, env="CONOCIMIENTO_IMAGENES_MAX")
    CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS: int = Field(default=30, env="CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS")
    CONOCIMIENTO_IMAGEN_VECTORES: bool = Field(default=True, env="CONOCIMIENTO_IMAGEN_VECTORES")
    CONOCIMIENTO_IMAGEN_MODELO: str = Field(default="", env="CONOCIMIENTO_IMAGEN_MODELO")
    CONOCIMIENTO_IMAGEN_MODELO_TEXTO: str = Field(default="", env="CONOCIMIENTO_IMAGEN_MODELO_TEXTO")
    CONOCIMIENTO_UMBRAL_IMAGEN: float = Field(default=0.2, env="CONOCIMIENTO_UMBRAL_IMAGEN")
    CONOCIMIENTO_TABLAS_PDF: bool = Field(default=True, env="CONOCIMIENTO_TABLAS_PDF")
    CONOCIMIENTO_DATOS_PERSONALES: str = Field(default="detectar", env="CONOCIMIENTO_DATOS_PERSONALES")
    CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION: str = Field(
        default="confidencial", env="CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION")
    CONOCIMIENTO_DATOS_PERSONALES_TIPOS: str = Field(
        default="email,phone_es,phone_intl,dni_nie,nif_nif,credit_card,iban,ssn_us,passport,date_of_birth",
        env="CONOCIMIENTO_DATOS_PERSONALES_TIPOS")
    # Cola Celery propia de documentos (vacío: la general). El worker la consume con `-Q celery,documentos`.
    CELERY_COLA_DOCUMENTOS: str = Field(default="documentos", env="CELERY_COLA_DOCUMENTOS")
    # Tras un fallo al encolar (Redis caído), segundos en que no se vuelve a intentar: las peticiones no esperan.
    CELERY_SEGUNDOS_SIN_COLA: int = Field(default=30, ge=0, env="CELERY_SEGUNDOS_SIN_COLA")
    # PENDIENTE 117 (22-12-2026): ninguna tarea sin tope de tiempo, ninguna perdida si el worker muere y lo pesado
    # en su cola (`CELERY_COLA_PESADAS`, worker propio en docker-compose) para no frenar avisos ni correo.
    CELERY_TAREA_LIMITE_S: int = Field(default=1800, ge=60, env="CELERY_TAREA_LIMITE_S")
    CELERY_TAREA_AVISO_S: int = Field(default=1740, ge=30, env="CELERY_TAREA_AVISO_S")
    CELERY_TAREA_PESADA_LIMITE_S: int = Field(default=7200, ge=60, env="CELERY_TAREA_PESADA_LIMITE_S")
    CELERY_TAREA_PESADA_AVISO_S: int = Field(default=7080, ge=30, env="CELERY_TAREA_PESADA_AVISO_S")
    CELERY_COLA_PESADAS: str = Field(default="pesadas", env="CELERY_COLA_PESADAS")
    CELERY_CONFIRMAR_AL_TERMINAR: bool = Field(default=True, env="CELERY_CONFIRMAR_AL_TERMINAR")
    CELERY_PREFETCH: int = Field(default=1, ge=1, env="CELERY_PREFETCH")
    CELERY_GUARDAR_RESULTADOS: bool = Field(default=False, env="CELERY_GUARDAR_RESULTADOS")
    CELERY_RESULTADOS_CADUCAN_S: int = Field(default=3600, ge=60, env="CELERY_RESULTADOS_CADUCAN_S")

    # ── Notifications ──────────────────────────────────────────────────────
    SLACK_WEBHOOK_URL: Optional[str] = Field(default=None, env="SLACK_WEBHOOK_URL")
    NOTIFICATION_EMAIL_FROM: str = Field(default="alerts@contecflow.local", env="NOTIFICATION_EMAIL_FROM")

    # ── Imputation Lockout ─────────────────────────────────────────────────
    DEFAULT_IMPUTATION_LOCKOUT_DAYS: int = Field(default=14, env="DEFAULT_IMPUTATION_LOCKOUT_DAYS")

    # ── Externos como internos (migracion 178) ───────────────────────────────
    # Aviso al responsable interno y al PM cuando una asignacion de externo
    # consume este % de sus horas contratadas o del importe del pedido.
    EXTERNOS_UMBRAL_CONSUMO_PCT: float = Field(default=80.0, env="EXTERNOS_UMBRAL_CONSUMO_PCT")
    # Dias de antelacion del aviso de caducidad del acceso de un externo.
    EXTERNOS_AVISO_CADUCIDAD_DIAS: int = Field(default=14, env="EXTERNOS_AVISO_CADUCIDAD_DIAS")
    # ── Proveedores y externalizacion (migracion 189) ───────────────────────
    # Diferencia (%) admitida entre la factura del proveedor y la prevision del periodo.
    PROVEEDORES_TOLERANCIA_CONCILIACION_PCT: float = Field(default=2.0, env="PROVEEDORES_TOLERANCIA_CONCILIACION_PCT")
    # Dias de antelacion del aviso de caducidad de documentos y certificaciones.
    PROVEEDORES_AVISO_DOCUMENTO_DIAS: int = Field(default=30, env="PROVEEDORES_AVISO_DOCUMENTO_DIAS")
    # Meses hasta la proxima revision de riesgo (la mitad con riesgo alto o critico).
    PROVEEDORES_REVISION_RIESGO_MESES: int = Field(default=12, env="PROVEEDORES_REVISION_RIESGO_MESES")

    # ── Locale / Internationalisation ─────────────────────────────────────────
    DEFAULT_TIMEZONE: str = Field(default="Europe/Madrid", env="DEFAULT_TIMEZONE")
    # PENDIENTE 64 (10-12-2026, DECISIONES §9): idioma de la instalación, último eslabón de la cadena
    # elegido a mano → navegador → empresa → este. De fábrica, inglés (antes castellano).
    DEFAULT_LANGUAGE: str = Field(default="en", env="DEFAULT_LANGUAGE")
    DEFAULT_CURRENCY: str = Field(default="EUR", env="DEFAULT_CURRENCY")
    # 19-11-2026: país (ISO 3166-1 alfa-2) por defecto de las altas de clientes y
    # proveedores. Antes "ES" fijo en los modelos; ahora es ajuste por empresa
    # (grupo locale) y `por_empresa.rellenar_altas_por_empresa` lo aplica.
    DEFAULT_COUNTRY: str = Field(default="ES", env="DEFAULT_COUNTRY")
    # Revisión 2026-11: las monedas que ofrecen las pantallas y sus símbolos (antes, listas fijas en cada sitio).
    SUPPORTED_CURRENCIES: str = Field(default="EUR,USD,GBP,PLN,CHF,SEK,DKK,NOK,JPY,CAD,AUD,MXN,BRL", env="SUPPORTED_CURRENCIES")
    CURRENCY_SYMBOLS: str = Field(default="EUR:€,USD:$,GBP:£", env="CURRENCY_SYMBOLS")
    # Auditoría 2026-11 (hallazgo 30): los costes de empresa por país (cotización
    # del empleador, horas productivas) salen de `app/core/country_employer_costs.json`;
    # una instalación puede usar el suyo apuntando aquí a otro JSON con la misma forma.
    COUNTRY_EMPLOYER_COSTS_PATH: str = Field(default="", env="COUNTRY_EMPLOYER_COSTS_PATH")

    # ── Business rules ────────────────────────────────────────────────────────
    DEFAULT_TAX_RATE: float = Field(default=21.0, env="DEFAULT_TAX_RATE")
    # 18-11-2026: nombre del impuesto en las facturas (IVA, VAT, GST, TVA...).
    # Vacío = el nombre habitual en el idioma de la factura (IVA, VAT, TVA, MwSt...).
    TAX_NAME: str = Field(default="", env="TAX_NAME")
    # Auditoría 22-11-2026 (A54): datos fiscales del emisor en la factura PDF
    # (razón social, NIF, domicilio, IBAN); por empresa en Config. dinámica → locale.
    INVOICE_ISSUER_NAME: str = Field(default="", env="INVOICE_ISSUER_NAME")
    INVOICE_ISSUER_TAX_ID: str = Field(default="", env="INVOICE_ISSUER_TAX_ID")
    INVOICE_ISSUER_ADDRESS: str = Field(default="", env="INVOICE_ISSUER_ADDRESS")
    INVOICE_ISSUER_IBAN: str = Field(default="", env="INVOICE_ISSUER_IBAN")
    # PENDIENTE 171 (25-12-2026): vencimiento de las facturas de cuota que se crean solas; por empresa, como el IVA.
    INVOICE_PAYMENT_TERMS_DAYS: int = Field(default=30, ge=0, le=365, env="INVOICE_PAYMENT_TERMS_DAYS")
    # 18-11-2026: sector de la empresa para las narrativas de IA del BI
    # (vacío = no se presupone ninguno; antes, «consultoría IT» fijo).
    COMPANY_SECTOR: str = Field(default="", env="COMPANY_SECTOR")
    # La única política de longitud (ver COMPLIANCE_MIN_PASSWORD_LENGTH, que solo la juzga).
    MIN_PASSWORD_LENGTH: int = Field(default=8, env="MIN_PASSWORD_LENGTH")
    # bcrypt cost factor: 12 = default razonable en dev; 14+ recomendado en prod.
    # Cada incremento duplica el coste de hashing.
    BCRYPT_ROUNDS: int = Field(default=12, env="BCRYPT_ROUNDS")
    PASSWORD_REQUIRE_UPPERCASE: bool = Field(default=True, env="PASSWORD_REQUIRE_UPPERCASE")
    PASSWORD_REQUIRE_LOWERCASE: bool = Field(default=True, env="PASSWORD_REQUIRE_LOWERCASE")
    PASSWORD_REQUIRE_DIGIT: bool = Field(default=True, env="PASSWORD_REQUIRE_DIGIT")
    PASSWORD_REQUIRE_SPECIAL: bool = Field(default=True, env="PASSWORD_REQUIRE_SPECIAL")
    LOGIN_MAX_ATTEMPTS: int = Field(default=5, env="LOGIN_MAX_ATTEMPTS")
    LOGIN_ATTEMPT_WINDOW_SECONDS: int = Field(default=900, env="LOGIN_ATTEMPT_WINDOW_SECONDS")
    LOGIN_LOCKOUT_SECONDS: int = Field(default=900, env="LOGIN_LOCKOUT_SECONDS")
    DEFAULT_USER_PASSWORD: str = Field(..., env="DEFAULT_USER_PASSWORD")
    DEFAULT_WORKING_HOURS_PER_DAY: float = Field(default=8.0, env="DEFAULT_WORKING_HOURS_PER_DAY")
    DEFAULT_WEEKLY_CAPACITY_HOURS: float = Field(default=40.0, env="DEFAULT_WEEKLY_CAPACITY_HOURS")
    # Escenarios: roles cuya capacidad cuenta (los que trabajan en proyectos).
    SCENARIO_CAPACITY_ROLES: str = Field(default="pm,team_lead,employee,subcontractor", env="SCENARIO_CAPACITY_ROLES")
    # Puntuacion de riesgo por senales (Riesgo del proyecto). Hasta 2026-11
    # todos estos numeros estaban escritos en `cab_service`.
    RISK_WEIGHT_SCHEDULE: float = Field(default=0.4, env="RISK_WEIGHT_SCHEDULE")
    RISK_WEIGHT_BUDGET: float = Field(default=0.3, env="RISK_WEIGHT_BUDGET")
    RISK_WEIGHT_SCOPE: float = Field(default=0.15, env="RISK_WEIGHT_SCOPE")
    RISK_WEIGHT_RESOURCE: float = Field(default=0.15, env="RISK_WEIGHT_RESOURCE")
    RISK_LEVEL_CRITICAL: float = Field(default=75.0, env="RISK_LEVEL_CRITICAL")
    RISK_LEVEL_HIGH: float = Field(default=50.0, env="RISK_LEVEL_HIGH")
    RISK_LEVEL_MEDIUM: float = Field(default=25.0, env="RISK_LEVEL_MEDIUM")
    RISK_SCHEDULE_FACTOR: float = Field(default=1.5, env="RISK_SCHEDULE_FACTOR")
    RISK_BUDGET_WARN_PCT: float = Field(default=85.0, env="RISK_BUDGET_WARN_PCT")
    RISK_BUDGET_WARN_FACTOR: float = Field(default=3.0, env="RISK_BUDGET_WARN_FACTOR")
    RISK_BUDGET_OVER_FACTOR: float = Field(default=2.0, env="RISK_BUDGET_OVER_FACTOR")
    RISK_POINTS_PER_OPEN_CR: float = Field(default=20.0, env="RISK_POINTS_PER_OPEN_CR")
    RISK_POINTS_PER_HIGH_RISK: float = Field(default=25.0, env="RISK_POINTS_PER_HIGH_RISK")
    RISK_DELAY_FACTOR: float = Field(default=0.8, env="RISK_DELAY_FACTOR")
    RISK_DELAY_MAX_PCT: float = Field(default=95.0, env="RISK_DELAY_MAX_PCT")
    RISK_DELAY_PCT_PER_WEEK: float = Field(default=20.0, env="RISK_DELAY_PCT_PER_WEEK")
    RISK_CACHE_MINUTES: int = Field(default=60, env="RISK_CACHE_MINUTES")
    RISK_HISTORY_POINTS: int = Field(default=12, env="RISK_HISTORY_POINTS")
    # Último recurso para valorar simulaciones de proyecto cuando no hay tarifa
    # de facturación en el proyecto ni tarifas en los usuarios asignados
    # (auditoría 2026-08, P2-20: antes era un literal 80.0 en activity_service).
    DEFAULT_SIMULATION_HOURLY_RATE: float = Field(
        default=80.0, env="DEFAULT_SIMULATION_HOURLY_RATE"
    )
    DEFAULT_VACATION_DAYS_PER_YEAR: int = Field(default=23, env="DEFAULT_VACATION_DAYS_PER_YEAR")
    # Rev. 180 (horario efectivo y ausencias por horas): hora a la que empieza la
    # jornada de la empresa de quien no tiene turno ni jornada asignada (sus horas
    # por día salen de su jornada semanal); periodos hacia atrás que se miran
    # para arrastrar saldo sobrante; días hacia atrás que la pasada diaria
    # recalcula de la bolsa de horas (imputaciones tardías o corregidas).
    DEFAULT_WORKDAY_START: str = Field(default="09:00", env="DEFAULT_WORKDAY_START")
    ABSENCE_BALANCE_CARRY_PERIODS: int = Field(default=2, env="ABSENCE_BALANCE_CARRY_PERIODS")
    HOUR_BANK_RECALC_DAYS: int = Field(default=35, env="HOUR_BANK_RECALC_DAYS")

    # NOTE: SLA defaults & breach prediction live in SLASettingsMixin
    # (app/core/config_groups/sla_config.py).

    # ── Redis (Celery broker + KPI cache) ────────────────────────────────────
    REDIS_URL: Optional[str] = Field(default=None, env="REDIS_URL")
    # PENDIENTE 130 (22-12-2026): Redis aparte para la caché (`allkeys-lru`, puede expulsar). El principal es broker de
    # Celery y va con `noeviction`: la caché lo llenaba y una escritura de la cola fallaba. Vacío: el principal.
    REDIS_CACHE_URL: Optional[str] = Field(default=None, env="REDIS_CACHE_URL")
    # PENDIENTE 135 (22-12-2026): WebSocket de avisos (`app/services/ws_manager.py`). Plazo de cada envío: un cliente
    # que no lee en ese tiempo se desconecta (antes un socket lento retenía el reparto a todos). Y el suscriptor de
    # Redis que cae se reinicia con espera creciente (doble cada vez) entre la inicial y la máxima.
    WS_ENVIO_PLAZO_S: float = Field(default=5.0, gt=0, env="WS_ENVIO_PLAZO_S")
    WS_SUSCRIPTOR_ESPERA_INICIAL_S: float = Field(default=1.0, gt=0, env="WS_SUSCRIPTOR_ESPERA_INICIAL_S")
    WS_SUSCRIPTOR_ESPERA_MAX_S: float = Field(default=60.0, gt=0, env="WS_SUSCRIPTOR_ESPERA_MAX_S")
    # PENDIENTE 78 (13-12-2026): caché común con TTL por empresa (app/core/cache_compartida.py, docs/RENDIMIENTO.md §5).
    CACHE_COMPARTIDA_ACTIVA: bool = Field(default=True, env="CACHE_COMPARTIDA_ACTIVA")
    CACHE_COMPARTIDA_TTL_S: int = Field(default=60, env="CACHE_COMPARTIDA_TTL_S")
    CACHE_COMPARTIDA_MAX_MEMORIA: int = Field(default=5000, env="CACHE_COMPARTIDA_MAX_MEMORIA")
    # PENDIENTE 78: gzip de las respuestas de texto de la API (app/core/compresion.py). 0 = no comprime (en Docker
    # comprime nginx). `RESPUESTA_API_CACHE_CONTROL` va en las respuestas de /api/ sin Cache-Control propio.
    RESPUESTA_GZIP_MIN_BYTES: int = Field(default=1024, env="RESPUESTA_GZIP_MIN_BYTES")
    RESPUESTA_GZIP_NIVEL: int = Field(default=5, ge=1, le=9, env="RESPUESTA_GZIP_NIVEL")
    RESPUESTA_GZIP_TIPOS: str = Field(
        default="application/json,text/,application/javascript,application/xml,application/problem+json",
        env="RESPUESTA_GZIP_TIPOS")
    RESPUESTA_API_CACHE_CONTROL: str = Field(default="no-store", env="RESPUESTA_API_CACHE_CONTROL")
    RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION: bool = Field(
        default=True,
        env="RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION",
    )

    # ── Sentry (error tracking) ───────────────────────────────────────────────
    SENTRY_DSN: Optional[str] = Field(default=None, env="SENTRY_DSN")
    SENTRY_ENVIRONMENT: str = Field(default="development", env="SENTRY_ENVIRONMENT")

    # ── Microsoft 365 / Azure AD (deep integration) ────────────────────────────
    # Required for Graph API access (Calendar sync + Teams notifications)
    AZURE_TENANT_ID:     Optional[str] = Field(default=None, env="AZURE_TENANT_ID")
    AZURE_CLIENT_ID:     Optional[str] = Field(default=None, env="AZURE_CLIENT_ID")
    AZURE_CLIENT_SECRET: Optional[str] = Field(default=None, env="AZURE_CLIENT_SECRET")
    # Comma-separated UPNs of users who grant delegated calendar access.
    # For app-only Graph, only AZURE_TENANT_ID+CLIENT_ID+CLIENT_SECRET are needed.
    M365_CALENDAR_SYNC_ENABLED: bool = Field(default=False, env="M365_CALENDAR_SYNC_ENABLED")
    M365_TEAMS_NOTIFICATIONS_ENABLED: bool = Field(default=False, env="M365_TEAMS_NOTIFICATIONS_ENABLED")
    # Incoming Teams webhook for outbound notifications
    TEAMS_WEBHOOK_URL: Optional[str] = Field(default=None, env="TEAMS_WEBHOOK_URL")
    # BI embed in Teams / SharePoint
    SHAREPOINT_SITE_ID: Optional[str] = Field(default=None, env="SHAREPOINT_SITE_ID")
    # Base URL used to build embed iframe URLs (defaults to FRONTEND_URL)
    FRONTEND_EMBED_BASE_URL: str = Field(default="", env="FRONTEND_EMBED_BASE_URL")

    # ── SMTP (outbound email) ─────────────────────────────────────────────────
    SMTP_HOST: str = Field(default="", env="SMTP_HOST")
    SMTP_USER: str = Field(default="", env="SMTP_USER")
    SMTP_PORT: int = Field(default=587, env="SMTP_PORT")
    SMTP_PASS: str = Field(default="", env="SMTP_PASS")
    SMTP_FROM: str = Field(default="", env="SMTP_FROM")

    # ── Ajustes que el codigo leia con `getattr` y NO estaban declarados ─────
    #
    # Auditoria 2026-08. Un `getattr(settings, "X", defecto)` sobre un ajuste no
    # declarado devuelve SIEMPRE el defecto: la perilla no se puede tocar ni por
    # `.env` ni por variable de entorno, y quien la busque en la configuracion no
    # la encuentra. Se declaran aqui con el mismo valor que tenian por defecto,
    # asi que el comportamiento no cambia — lo que cambia es que ahora SE PUEDEN
    # configurar.
    #
    # Los valores por defecto son exactamente los que estaban en cada `getattr`,
    # comprobado uno a uno, para que declararlos no altere ningun
    # comportamiento existente.

    # Twilio (SMS y multicanal). Sin estos tres el envio de SMS no se podia
    # configurar de ninguna manera: los tres `getattr` devolvian None siempre.
    TWILIO_ACCOUNT_SID: Optional[str] = Field(default=None, env="TWILIO_ACCOUNT_SID")
    TWILIO_AUTH_TOKEN: Optional[str] = Field(default=None, env="TWILIO_AUTH_TOKEN")
    # Hosts internos a los que SI se permite llamar aunque resuelvan a red
    # privada (Jira on-premise, etc.), separados por comas. Ver core/outbound_url.py.
    OUTBOUND_PRIVATE_HOSTS_ALLOWED: str = Field(default="", env="OUTBOUND_PRIVATE_HOSTS_ALLOWED")
    TWILIO_FROM_NUMBER: Optional[str] = Field(default=None, env="TWILIO_FROM_NUMBER")

    # Portal de cliente: caducidad de tokens y de enlaces compartidos. Son
    # valores de seguridad y estaban fijos en 72 h sin forma de bajarlos.
    CLIENT_TOKEN_EXPIRE_HOURS: int = Field(default=72, env="CLIENT_TOKEN_EXPIRE_HOURS")
    PORTAL_SHARE_LINK_EXPIRE_HOURS: int = Field(default=72, env="PORTAL_SHARE_LINK_EXPIRE_HOURS")
    # PENDIENTE 22 (06-12-2026): validez del enlace de invitación del portal (alta y «Reenviar acceso»); de un solo uso.
    PORTAL_INVITE_TTL_HOURS: int = Field(default=72, env="PORTAL_INVITE_TTL_HOURS")
    # Algoritmo de firma de los tokens de la plantilla y del portal. Las claves
    # son simétricas (rotación con `kid`), así que sólo vale la familia HMAC.
    # Revisión 2026-11: antes `core/security.py` fijaba "HS256" a mano y este
    # campo sólo lo leía el portal.
    JWT_ALGORITHM: str = Field(default="HS256", env="JWT_ALGORITHM")
    # Vida del ticket de un solo uso con el que se abre un WebSocket (s).
    WS_TICKET_TTL_SECONDS: int = Field(default=60, env="WS_TICKET_TTL_SECONDS")

    # Portal de desarrollador: coste de derivacion de claves y cuota de apps.
    # El primero es un parametro de seguridad que hay que poder subir con el
    # tiempo sin tocar codigo.
    PBKDF2_ITERATIONS: int = Field(default=260000, env="PBKDF2_ITERATIONS")
    MAX_APPS_PER_USER: int = Field(default=10, env="MAX_APPS_PER_USER")

    # Umbral del cortacircuitos de webhooks: fallos seguidos antes de abrirlo.
    WEBHOOK_CB_THRESHOLD: int = Field(default=5, env="WEBHOOK_CB_THRESHOLD")

    # Tarifa horaria de respaldo para estimar ingresos cuando no hay tarifa de
    # proyecto. Es una cifra de NEGOCIO y estaba en duro a 85,0.
    AI_REVENUE_HOURLY_RATE_FALLBACK: float = Field(
        default=85.0, env="AI_REVENUE_HOURLY_RATE_FALLBACK")

    # Directorio de subidas. Lo lee la firma electronica; sin declarar devolvia
    # None y el llamador caia a su propio defecto.
    UPLOAD_DIR: str = Field(default="uploads", env="UPLOAD_DIR")

    # Colaboracion: topes de frecuencia de las llamadas y del historial.
    # Estaban escritos en duro en el endpoint (8, 20 y 50). Son valores de
    # operacion: quien despliega tiene que poder subirlos para un cliente con
    # muchos usuarios sin tocar codigo. Auditoria 2026-08.
    COLLAB_CALL_START_PER_MIN: int = Field(default=8, env="COLLAB_CALL_START_PER_MIN")
    COLLAB_CALL_JOIN_PER_MIN: int = Field(default=20, env="COLLAB_CALL_JOIN_PER_MIN")
    COLLAB_CALL_HISTORY_LIMIT: int = Field(default=50, env="COLLAB_CALL_HISTORY_LIMIT")
    # Caudal que un sistema externo puede empujar a un canal por webhook.
    # Estaba en duro a 120 en el endpoint. Auditoria 2026-08.
    COLLAB_WEBHOOK_INCOMING_PER_MIN: int = Field(
        default=120, env="COLLAB_WEBHOOK_INCOMING_PER_MIN")
    # D-17 (01-12-2026): reintentos propios de un webhook entrante cuyo proceso falló
    # (`app.services.webhooks_entrantes.recepciones`): cuántos y la espera base, que se
    # dobla en cada intento (60 s, 120 s, 240 s…).
    WEBHOOK_ENTRANTE_REINTENTOS_MAX: int = Field(default=5, env="WEBHOOK_ENTRANTE_REINTENTOS_MAX")
    WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS: int = Field(
        default=60, env="WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS")
    # Eventos que se piden a CADA proveedor de calendario en la vista agregada.
    # Estaba en duro a 20 en el endpoint. Es el tope por proveedor, no el total:
    # con Google y M365 conectados la respuesta puede traer el doble.
    COLLAB_CALENDAR_MAX_EVENTS: int = Field(
        default=20, env="COLLAB_CALENDAR_MAX_EVENTS")
    # Mensajes por minuto que un usuario del portal puede publicar en el chat.
    # Estaba en duro a 25 en el endpoint. Auditoria 2026-08.
    COLLAB_PORTAL_MESSAGE_PER_MIN: int = Field(
        default=25, env="COLLAB_PORTAL_MESSAGE_PER_MIN")
    # Chat del portal operador <-> cliente (24-11-2026, docs/portal/CHAT_DEL_PORTAL.md).
    # Valores por defecto; cada empresa los cambia en caliente en Configuración ›
    # Portal › Chat del portal (grupo de ajustes `portal_chat`).
    PORTAL_CHAT_CALLS_ENABLED: bool = Field(default=True, env="PORTAL_CHAT_CALLS_ENABLED")
    PORTAL_CHAT_VIDEO_ENABLED: bool = Field(default=True, env="PORTAL_CHAT_VIDEO_ENABLED")
    PORTAL_CHAT_ATTACHMENTS_ENABLED: bool = Field(default=True, env="PORTAL_CHAT_ATTACHMENTS_ENABLED")
    # Extensiones permitidas (CSV). Sólo puede acotar el catálogo aprobado de
    # adjuntos (`app/core/uploads.py`): lo que no esté allí no entra nunca.
    PORTAL_CHAT_ALLOWED_EXTENSIONS: str = Field(
        default=".pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.docx,.xlsx,.pptx,.odt,.ods",
        env="PORTAL_CHAT_ALLOWED_EXTENSIONS")
    # Tamaño máximo de un adjunto (MB). Nunca pasa del tope global MAX_FILE_SIZE_MB.
    PORTAL_CHAT_MAX_FILE_MB: int = Field(default=20, env="PORTAL_CHAT_MAX_FILE_MB")
    # Minutos durante los que se puede editar o borrar el propio mensaje (0 = sin límite).
    PORTAL_CHAT_EDIT_WINDOW_MINUTES: int = Field(default=60, env="PORTAL_CHAT_EDIT_WINDOW_MINUTES")
    # Segundos que suena una llamada sin respuesta antes de darla por perdida.
    PORTAL_CHAT_CALL_RING_SECONDS: int = Field(default=60, env="PORTAL_CHAT_CALL_RING_SECONDS")
    # Grabación con consentimiento (24-11-2026, migración 214, docs/portal/CHAT_DEL_PORTAL.md §11).
    # Apagada por defecto: el operador solo puede PROPONER grabar si la empresa la
    # activa, y solo se graba con el consentimiento explícito del cliente.
    PORTAL_CHAT_RECORDING_ENABLED: bool = Field(default=False, env="PORTAL_CHAT_RECORDING_ENABLED")
    PORTAL_CHAT_TRANSCRIPTION_ENABLED: bool = Field(default=False, env="PORTAL_CHAT_TRANSCRIPTION_ENABLED")
    # Días que se guardan las grabaciones y las transcripciones (los consentimientos,
    # como evidencia, lo que dure la mayor de las dos). Respetan el bloqueo legal.
    PORTAL_CHAT_RECORDING_RETENTION_DAYS: int = Field(default=90, env="PORTAL_CHAT_RECORDING_RETENTION_DAYS")
    PORTAL_CHAT_TRANSCRIPT_RETENTION_DAYS: int = Field(default=365, env="PORTAL_CHAT_TRANSCRIPT_RETENTION_DAYS")
    # Texto del aviso que acepta el cliente (vacío: el texto por defecto en su idioma).
    PORTAL_CHAT_RECORDING_NOTICE: str = Field(default="", env="PORTAL_CHAT_RECORDING_NOTICE")
    # PENDIENTE 51 (09-12-2026, migración 286, docs/portal/CHAT_DEL_PORTAL.md §12.1): grabar y transcribir en el
    # servidor con el egress de LiveKit de la empresa (credenciales `livekit_egress`). Apagado por defecto.
    PORTAL_CHAT_RECORDING_SERVER_ENABLED: bool = Field(default=False, env="PORTAL_CHAT_RECORDING_SERVER_ENABLED")
    PORTAL_CHAT_RECORDING_AUDIO_ONLY: bool = Field(default=True, env="PORTAL_CHAT_RECORDING_AUDIO_ONLY")
    # Clasificación de los ficheros en el gestor (D6: por encima del tope de IA externa, solo STT local).
    PORTAL_CHAT_RECORDING_CLASSIFICATION: str = Field(default="confidencial", env="PORTAL_CHAT_RECORDING_CLASSIFICATION")
    PORTAL_CHAT_RECORDING_MAX_MB: int = Field(default=500, env="PORTAL_CHAT_RECORDING_MAX_MB")
    PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS: int = Field(default=3, env="PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS")

    # NOTE: OpenAI fallback key & STT models live in AISettingsMixin.

    # ── STT (Speech-to-Text) provider — Item #51 ─────────────────────────────
    # Provider primario: openai | azure | google | whisper_local
    STT_PROVIDER: str = Field(default="", env="STT_PROVIDER")  # PENDIENTE 8: vacío = el primero disponible
    STT_PROVEEDOR_ID: str = Field(default="", env="STT_PROVEEDOR_ID")  # proveedor del centro de IA para la voz a texto
    STT_MODELO: str = Field(default="", env="STT_MODELO")  # modelo de voz a texto de ese proveedor
    # Fallbacks (CSV ordenado) — se intentan si el primario falla
    STT_FALLBACK_PROVIDERS: str = Field(default="", env="STT_FALLBACK_PROVIDERS")
    # Azure Speech-to-Text
    AZURE_SPEECH_KEY: str = Field(default="", env="AZURE_SPEECH_KEY")
    AZURE_SPEECH_REGION: str = Field(default="westeurope", env="AZURE_SPEECH_REGION")
    # 19-11-2026: vacío por defecto. La transcripción usa el idioma del usuario
    # (`formato_regional.a_bcp47`) y, sin él, el de la empresa/DEFAULT_LANGUAGE;
    # este ajuste solo fija la VARIANTE regional (p. ej. es-MX) si se rellena.
    AZURE_STT_LANGUAGE: str = Field(default="", env="AZURE_STT_LANGUAGE")
    # Google Cloud Speech-to-Text (API key auth — service account no soportado por simplicidad)
    GOOGLE_STT_API_KEY: str = Field(default="", env="GOOGLE_STT_API_KEY")
    GOOGLE_STT_LANGUAGE: str = Field(default="", env="GOOGLE_STT_LANGUAGE")  # vacío = idioma del usuario/empresa (19-11-2026)

    # ── Slack integration ─────────────────────────────────────────────────────
    SLACK_API_BASE: str = Field(default="https://slack.com/api", env="SLACK_API_BASE")
    SLACK_SIGNING_SECRET: str = Field(default="", env="SLACK_SIGNING_SECRET")

    # ── Teams Bot ─────────────────────────────────────────────────────────────
    TEAMS_BOT_APP_ID: str = Field(default="", env="TEAMS_BOT_APP_ID")
    # Metadatos OpenID de Bot Framework, de donde salen las claves publicas con
    # las que se verifica la FIRMA del bearer entrante. Auditoria 2026-09: hasta
    # entonces solo se comprobaba la audiencia, que frena un token de otro bot
    # pero no uno fabricado.
    #
    # Es configurable y no una constante porque las nubes soberanas de Microsoft
    # —government, China— publican sus claves en otro dominio, y con la URL a
    # fuego el bot no se podria desplegar ahi.
    TEAMS_BOT_OPENID_METADATA_URL: str = Field(
        default="https://login.botframework.com/v1/.well-known/openidconfiguration",
        env="TEAMS_BOT_OPENID_METADATA_URL")
    # El emisor que tiene que declarar el token. Mismo motivo para no fijarlo.
    TEAMS_BOT_ISSUER: str = Field(
        default="https://api.botframework.com", env="TEAMS_BOT_ISSUER")
    # Revisión 2026-11: para CONTESTAR en Teams. Bot Framework no lee el cuerpo
    # de la respuesta HTTP de un mensaje: la respuesta se envía aparte, al
    # `serviceUrl` de la conversación, con un token de la aplicación del bot.
    TEAMS_BOT_APP_PASSWORD: str = Field(default="", env="TEAMS_BOT_APP_PASSWORD")
    TEAMS_BOT_TOKEN_URL: str = Field(
        default="https://login.microsoftonline.com/botframework.com/oauth2/v2.0/token", env="TEAMS_BOT_TOKEN_URL")
    TEAMS_BOT_TOKEN_SCOPE: str = Field(default="https://api.botframework.com/.default", env="TEAMS_BOT_TOKEN_SCOPE")
    # Dominios a los que se acepta contestar (el `serviceUrl` lo trae la petición;
    # sin lista, un token válido podría dirigir la respuesta a cualquier sitio).
    TEAMS_BOT_ALLOWED_SERVICE_HOSTS: str = Field(
        default="smba.trafficmanager.net,*.botframework.com,*.botframework.azure.us",
        env="TEAMS_BOT_ALLOWED_SERVICE_HOSTS")
    # Con un mensaje que no es un comando, contestar con la base de conocimiento.
    TEAMS_KB_ANSWERS_ENABLED: bool = Field(default=True, env="TEAMS_KB_ANSWERS_ENABLED")

    # ── Lecciones aprendidas (revisión 2026-11) ───────────────────────────────
    LESSONS_CATEGORIES: str = Field(default='alcance,planificacion,estimacion,tecnica,calidad,comunicacion,cliente,proveedor,equipo,seguridad,operacion,coste', env="LESSONS_CATEGORIES")
    LESSONS_VALIDATOR_ROLES: str = Field(default='admin,pm,team_lead', env="LESSONS_VALIDATOR_ROLES")
    LESSONS_ONLY_VALIDATED: bool = Field(default=True, env="LESSONS_ONLY_VALIDATED")
    LESSONS_AI_DRAFT_ENABLED: bool = Field(default=True, env="LESSONS_AI_DRAFT_ENABLED")
    # Medido el 09-11-2026 con gemini-2.5-flash: con 900 el razonamiento se comía el
    # tope y el JSON llegaba cortado a los 109 caracteres.
    LESSONS_AI_MAX_TOKENS: int = Field(default=4000, env="LESSONS_AI_MAX_TOKENS")
    LESSONS_RECOMMENDATIONS_MAX: int = Field(default=5, env="LESSONS_RECOMMENDATIONS_MAX")
    LESSONS_RECOMMENDATIONS_MIN_SCORE: float = Field(default=0.2, env="LESSONS_RECOMMENDATIONS_MIN_SCORE")
    LESSONS_WEIGHT_CLIENT: float = Field(default=0.30, env="LESSONS_WEIGHT_CLIENT")
    LESSONS_WEIGHT_PROJECT_TYPE: float = Field(default=0.15, env="LESSONS_WEIGHT_PROJECT_TYPE")
    LESSONS_WEIGHT_TAGS: float = Field(default=0.20, env="LESSONS_WEIGHT_TAGS")
    LESSONS_WEIGHT_CATEGORY: float = Field(default=0.15, env="LESSONS_WEIGHT_CATEGORY")
    LESSONS_WEIGHT_TEXT: float = Field(default=0.20, env="LESSONS_WEIGHT_TEXT")
    LESSONS_PENDING_LOOKBACK_DAYS: int = Field(default=180, env="LESSONS_PENDING_LOOKBACK_DAYS")

    # ── Gastos (revisión 2026-11) ──────────────────────────────────────────────
    EXPENSE_MILEAGE_RATE: float = Field(default=0.26, env="EXPENSE_MILEAGE_RATE")
    EXPENSE_ATTACHMENT_MAX_MB: int = Field(default=10, env="EXPENSE_ATTACHMENT_MAX_MB")
    EXPENSE_MANAGER_ROLES: str = Field(default="admin,pm", env="EXPENSE_MANAGER_ROLES")

    # ── Presupuestos (revisión 2026-11) ───────────────────────────────────────
    BUDGET_LINE_TYPES: str = Field(default="personal,licencias,subcontratacion,material,viajes,otros,ia,herramientas", env="BUDGET_LINE_TYPES")
    BUDGET_EXPENSE_TYPE_MAP: str = Field(
        default="travel:viajes,accommodation:viajes,meals:viajes,software:herramientas,hardware:material,"
                "training:otros,subcontract:subcontratacion,other:otros", env="BUDGET_EXPENSE_TYPE_MAP")
    BUDGET_APPROVER_ROLES: str = Field(default="admin", env="BUDGET_APPROVER_ROLES")
    BUDGET_MANAGER_ROLES: str = Field(default="admin,pm,hr", env="BUDGET_MANAGER_ROLES")
    # Revisión 2026-11 (preparar a fondo)
    BUDGET_REVENUE_TYPES: str = Field(default="horas,hitos,cuotas,otros_ingresos", env="BUDGET_REVENUE_TYPES")
    BUDGET_CEILING_POLICY: str = Field(default="avisar", env="BUDGET_CEILING_POLICY")  # avisar | bloquear
    BUDGET_JUSTIFICATION_MIN_AMOUNT: float = Field(default=5000.0, env="BUDGET_JUSTIFICATION_MIN_AMOUNT")
    BUDGET_CAMPAIGN_REMINDER_DAYS: int = Field(default=7, env="BUDGET_CAMPAIGN_REMINDER_DAYS")
    BUDGET_CONTROL_POLICY: str = Field(default="avisar", env="BUDGET_CONTROL_POLICY")
    BUDGET_VARIANCE_EXPLAIN_PCT: float = Field(default=15.0, env="BUDGET_VARIANCE_EXPLAIN_PCT")
    BUDGET_VARIANCE_EXPLAIN_MIN_AMOUNT: float = Field(default=1000.0, env="BUDGET_VARIANCE_EXPLAIN_MIN_AMOUNT")
    BUDGET_ALM_LINE_TYPE: str = Field(default="herramientas", env="BUDGET_ALM_LINE_TYPE")
    # PENDIENTE 77 (docs/PRESUPUESTOS_Y_DIVISAS.md): la IA y las herramientas como coste.
    BUDGET_AI_LINE_TYPE: str = Field(default="ia", env="BUDGET_AI_LINE_TYPE")
    # Uso de IA sin proyecto: «ninguno» (no se reparte) u «horas» (a los proyectos de la persona, según sus horas del mes).
    BUDGET_AI_UNATTRIBUTED_RULE: str = Field(default="horas", env="BUDGET_AI_UNATTRIBUTED_RULE")
    # Método de previsión al cierre por defecto de la partida de IA (plan | ritmo): el ritmo de consumo real.
    BUDGET_AI_FORECAST_METHOD: str = Field(default="ritmo", env="BUDGET_AI_FORECAST_METHOD")
    # Partidas que una plantilla nueva trae siempre (CSV de tipos; vacío: ninguna).
    BUDGET_TEMPLATE_DEFAULT_TYPES: str = Field(default="ia,herramientas", env="BUDGET_TEMPLATE_DEFAULT_TYPES")
    # Clientes internos (rev. 193): cuenta o centro de TI que recibe el haber del
    # asiento de los cargos internos. Sin valor, no se exportan asientos.
    INTERNAL_IT_ERP_ACCOUNT: str = Field(default="", env="INTERNAL_IT_ERP_ACCOUNT")

    # ── Licencias y hardware, fases 1 y 3 (16-11-2026) ─────────────────────────
    ALM_HANDOVER_ACT_ENABLED: bool = Field(default=True, env="ALM_HANDOVER_ACT_ENABLED")
    ALM_HANDOVER_CHECKLIST: str = Field(
        default="charger,case,peripherals,no_visible_damage,data_wiped,accounts_removed",
        env="ALM_HANDOVER_CHECKLIST")
    ALM_ACT_ESIGN_PROVIDER: str = Field(default="manual", env="ALM_ACT_ESIGN_PROVIDER")  # manual | docusign | adobe_sign
    ALM_LOAN_DEFAULT_DAYS: int = Field(default=14, env="ALM_LOAN_DEFAULT_DAYS")
    ALM_LOAN_REMINDER_DAYS: int = Field(default=2, env="ALM_LOAN_REMINDER_DAYS")
    ALM_RENEWAL_LEAD_DAYS: int = Field(default=30, env="ALM_RENEWAL_LEAD_DAYS")
    ALM_LICENSE_NOTICE_DAYS: int = Field(default=30, env="ALM_LICENSE_NOTICE_DAYS")
    ALM_RENEWAL_NOTIFY_ROLES: str = Field(default="admin", env="ALM_RENEWAL_NOTIFY_ROLES")
    ALM_PERPETUAL_AMORTIZATION_MONTHS: int = Field(default=36, env="ALM_PERPETUAL_AMORTIZATION_MONTHS")
    ALM_REBILL_MARKUP_PCT: float = Field(default=0.0, env="ALM_REBILL_MARKUP_PCT")
    ALM_RECONCILIATION_TOLERANCE_PCT: float = Field(default=2.0, env="ALM_RECONCILIATION_TOLERANCE_PCT")
    ALM_RECONCILIATION_EXPENSE_WINDOW_DAYS: int = Field(default=45, env="ALM_RECONCILIATION_EXPENSE_WINDOW_DAYS")
    ALM_EXPENSE_CATEGORIES: str = Field(default="software,hardware", env="ALM_EXPENSE_CATEGORIES")
    ALM_CONCURRENT_PEAK_WINDOW_DAYS: int = Field(default=90, env="ALM_CONCURRENT_PEAK_WINDOW_DAYS")

    # Listados de la API (segunda auditoria 2026-11). Tope de filas que devuelve
    # un listado: es el maximo que acepta `limit` y lo que se aplica cuando el
    # cliente no lo manda. Al llegar a el sin `limit`, la respuesta lo dice
    # (`X-Truncated: true`, `meta.has_more`) y queda en el log.
    LIST_MAX_ROWS: int = Field(default=5000, env="LIST_MAX_ROWS")

    # Conectores ETL de BI (revisión 2026-11).
    BI_ETL_PAGE_SIZE: int = Field(default=100, env="BI_ETL_PAGE_SIZE")
    BI_ETL_HTTP_TIMEOUT_S: float = Field(default=20.0, env="BI_ETL_HTTP_TIMEOUT_S")
    BI_ETL_LOG_MAX_ENTRIES: int = Field(default=100, env="BI_ETL_LOG_MAX_ENTRIES")
    # Filas que el Explorador de datos lee para agrupar y totalizar (revisión 2026-11).
    BI_EXPLORER_MAX_ROWS: int = Field(default=100000, env="BI_EXPLORER_MAX_ROWS")
    # Auditoría 22-11-2026 (informe 02, ronda 2). A14: peticiones al día de un
    # token BI (0 = sin límite). A36: dominios externos a los que se pueden
    # enviar informes programados (CSV; vacío = solo personas de la empresa) y
    # filas por informe entregado (antes 5.000 fijas en el código). A49: tope
    # legal anual de horas extra (80 h, art. 35.2 ET; 0 = sin tope).
    BI_TOKEN_DAILY_REQUEST_LIMIT: int = Field(default=10000, env="BI_TOKEN_DAILY_REQUEST_LIMIT")
    # Auditoría 22-11-2026 (informe 02, ronda 2, fase 2): topes antes fijos en el código.
    BI_BOOKMARK_SHARE_DAYS: int = Field(default=30, env="BI_BOOKMARK_SHARE_DAYS")
    RECURRING_TASKS_MAX_CATCHUP: int = Field(default=10, env="RECURRING_TASKS_MAX_CATCHUP")
    COLLAB_TUS_TTL_HOURS: int = Field(default=24, env="COLLAB_TUS_TTL_HOURS")
    DOC_COLLAB_HISTORY_MAX: int = Field(default=200, env="DOC_COLLAB_HISTORY_MAX")
    # «Mi cuaderno» (migración 202, docs/CUADERNO.md): tamaño máximo del contenido de
    # una página (JSON del editor; el estado Yjs admite el doble), instantáneas de
    # colaboración que se guardan por página y tamaño máximo de una nota de voz.
    CUADERNO_PAGE_MAX_BYTES: int = Field(default=2 * 1024 * 1024, env="CUADERNO_PAGE_MAX_BYTES")
    CUADERNO_COLLAB_HISTORY_MAX: int = Field(default=20, env="CUADERNO_COLLAB_HISTORY_MAX")
    CUADERNO_VOICE_MAX_BYTES: int = Field(default=25 * 1024 * 1024, env="CUADERNO_VOICE_MAX_BYTES")
    # «Del ticket al PR» (migración 203, docs/integraciones/TICKET_A_PR.md). Valores de la
    # plataforma; cada empresa los ajusta en Configuración › Del ticket al PR (apagado por defecto).
    # Imagen del motor (OpenCode) y su versión FIJADA (vacía o «latest»: no se ejecuta nada).
    TICKET_PR_ENGINE_IMAGE: str = Field(default="ghcr.io/anomalyco/opencode", env="TICKET_PR_ENGINE_IMAGE")
    TICKET_PR_ENGINE_VERSION: str = Field(default="", env="TICKET_PR_ENGINE_VERSION")
    # Hosts que el motor necesita al arrancar (además del modelo), separados por comas. 14-12-2026: ninguno con
    # OpenCode 1.2.10 (verificado sin red: los proveedores vienen en la imagen); antes models.dev y registry.npmjs.org.
    TICKET_PR_ENGINE_EGRESS_HOSTS: str = Field(default="",
                                               env="TICKET_PR_ENGINE_EGRESS_HOSTS")
    # 15-12-2026 (aislamiento): la clave del modelo entra en el contenedor del agente, cuya imagen y hosts de salida
    # elige la empresa. Por eso solo se usa un proveedor de IA DE LA EMPRESA; el global o el del `.env` (compartidos
    # por todas) solo si la plataforma lo permite aquí (instalaciones de un solo cliente).
    TICKET_PR_ALLOW_SHARED_AI_PROVIDER: bool = Field(default=False, env="TICKET_PR_ALLOW_SHARED_AI_PROVIDER")
    # Proxy de salida con lista blanca (squid) y ayudante para rellenar/vaciar el volumen (sh + tar).
    TICKET_PR_EGRESS_PROXY_IMAGE: str = Field(default="ubuntu/squid:6.6-24.04_beta", env="TICKET_PR_EGRESS_PROXY_IMAGE")
    TICKET_PR_HELPER_IMAGE: str = Field(default="busybox:1.36.1", env="TICKET_PR_HELPER_IMAGE")
    TICKET_PR_DOCKER_BIN: str = Field(default="docker", env="TICKET_PR_DOCKER_BIN")
    # Límites del contenedor y de la empresa (por día, UTC).
    TICKET_PR_CPUS: float = Field(default=2.0, env="TICKET_PR_CPUS")
    TICKET_PR_MEMORY_MB: int = Field(default=4096, env="TICKET_PR_MEMORY_MB")
    TICKET_PR_PIDS_LIMIT: int = Field(default=512, env="TICKET_PR_PIDS_LIMIT")
    TICKET_PR_PLAN_TIMEOUT_MIN: int = Field(default=15, env="TICKET_PR_PLAN_TIMEOUT_MIN")
    TICKET_PR_BUILD_TIMEOUT_MIN: int = Field(default=45, env="TICKET_PR_BUILD_TIMEOUT_MIN")
    TICKET_PR_MAX_RUNS_PER_DAY: int = Field(default=20, env="TICKET_PR_MAX_RUNS_PER_DAY")
    TICKET_PR_MAX_COST_PER_DAY_USD: float = Field(default=20.0, env="TICKET_PR_MAX_COST_PER_DAY_USD")
    TICKET_PR_MAX_CONCURRENT: int = Field(default=2, env="TICKET_PR_MAX_CONCURRENT")
    TICKET_PR_MAX_REPO_MB: int = Field(default=200, env="TICKET_PR_MAX_REPO_MB")
    TICKET_PR_MAX_CHANGED_FILES: int = Field(default=50, env="TICKET_PR_MAX_CHANGED_FILES")
    TICKET_PR_MAX_DIFF_KB: int = Field(default=512, env="TICKET_PR_MAX_DIFF_KB")
    # PENDIENTE 45 (09-12-2026): repositorios grandes. Cómo se baja el código (`archive`: archivo del proveedor;
    # `partial_clone`: git sin contenidos + solo las rutas pedidas) y el tiempo máximo del clonado.
    TICKET_PR_DOWNLOAD_MODE: str = Field(default="archive", env="TICKET_PR_DOWNLOAD_MODE")
    TICKET_PR_CLONE_TIMEOUT_S: int = Field(default=300, env="TICKET_PR_CLONE_TIMEOUT_S")
    # PENDIENTE 46 (09-12-2026): anfitrión Docker DEDICADO para los agentes (docs/DESPLIEGUE.md §J). Vacío: el
    # Docker local (solo desarrollo). `tcp://anfitrion:2376` con TLS mutuo: el worker no recibe el socket.
    TICKET_PR_DOCKER_HOST: str = Field(default="", env="TICKET_PR_DOCKER_HOST")
    TICKET_PR_DOCKER_TLS_VERIFY: bool = Field(default=True, env="TICKET_PR_DOCKER_TLS_VERIFY")
    TICKET_PR_DOCKER_CERT_PATH: str = Field(default="", env="TICKET_PR_DOCKER_CERT_PATH")
    # true: sin anfitrión dedicado (o con el socket local) no se ejecuta ningún agente (producción).
    TICKET_PR_DOCKER_HOST_REQUIRED: bool = Field(default=False, env="TICKET_PR_DOCKER_HOST_REQUIRED")
    # Red del anfitrión por la que sale el proxy de la lista blanca (la única con salida).
    TICKET_PR_EGRESS_NETWORK: str = Field(default="bridge", env="TICKET_PR_EGRESS_NETWORK")
    # Usuario sin privilegios con el que arranca el proxy de la lista blanca (el de su imagen).
    TICKET_PR_EGRESS_PROXY_USER: str = Field(default="proxy", env="TICKET_PR_EGRESS_PROXY_USER")
    # Contenedores, redes y volúmenes del agente más viejos que esto se borran en la sincronización
    # periódica (worker caído a mitad). Nunca por debajo del tiempo máximo de BUILD admitido.
    TICKET_PR_ORPHAN_MAX_AGE_MIN: int = Field(default=300, env="TICKET_PR_ORPHAN_MAX_AGE_MIN")
    # PENDIENTE 44 (09-12-2026): detrás de un proxy corporativo (con o sin inspección TLS). El proxy de la
    # lista blanca reenvía a este (`http://proxy.empresa:8080`); vacío: sale directo.
    TICKET_PR_UPSTREAM_PROXY: str = Field(default="", env="TICKET_PR_UPSTREAM_PROXY")
    # Paquete PEM COMPLETO (raíces públicas + la CA del proxy) en el worker que el agente usa como almacén
    # de confianza (SSL_CERT_FILE, NODE_EXTRA_CA_CERTS…). Vacío: el de la imagen del motor.
    TICKET_PR_EXTRA_CA_FILE: str = Field(default="", env="TICKET_PR_EXTRA_CA_FILE")
    AI_CONTRACT_MAX_PAGES: int = Field(default=200, env="AI_CONTRACT_MAX_PAGES")
    QB_MINOR_VERSION: int = Field(default=65, env="QB_MINOR_VERSION")
    BI_DELIVERY_ALLOWED_DOMAINS: str = Field(default="", env="BI_DELIVERY_ALLOWED_DOMAINS")
    BI_DELIVERY_MAX_ROWS: int = Field(default=5000, env="BI_DELIVERY_MAX_ROWS")
    OVERTIME_LEGAL_ANNUAL_CAP_HOURS: float = Field(default=80.0, env="OVERTIME_LEGAL_ANNUAL_CAP_HOURS")
    # Filas máximas de una exportación CSV del constructor de informes (revisión 2026-11).
    REPORT_EXPORT_MAX_ROWS: int = Field(default=100000, env="REPORT_EXPORT_MAX_ROWS")
    # Separador de los CSV descargados (PENDIENTE 55 [A3]): `auto` (`;` y coma decimal donde la coma
    # es decimal; `,` y punto en en/zh) o fijo `,`/`;`/`tab` (`exportar.formato_csv`).
    CSV_SEPARADOR: str = Field(default="auto", env="CSV_SEPARADOR")

    # Periodo libre en informes (16-11-2026, `app/core/periodo.py`). Ajustes en
    # caliente del grupo `informes`: rango máximo que se puede pedir, puntos
    # máximos de una serie por granularidad y objetivo de puntos de `auto`.
    PERIODO_MAX_DIAS: int = Field(default=1830, env="PERIODO_MAX_DIAS")
    PERIODO_MAX_PUNTOS_HORA: int = Field(default=744, env="PERIODO_MAX_PUNTOS_HORA")
    PERIODO_MAX_PUNTOS_DIA: int = Field(default=1100, env="PERIODO_MAX_PUNTOS_DIA")
    PERIODO_MAX_PUNTOS_SEMANA: int = Field(default=530, env="PERIODO_MAX_PUNTOS_SEMANA")
    PERIODO_MAX_PUNTOS_MES: int = Field(default=240, env="PERIODO_MAX_PUNTOS_MES")
    PERIODO_AUTO_MAX_PUNTOS: int = Field(default=120, env="PERIODO_AUTO_MAX_PUNTOS")

    # Quién puede incrustar la página de indicadores de BI (revisión 2026-11).
    BI_EMBED_FRAME_ANCESTORS: str = Field(
        default="'self' https://teams.microsoft.com https://*.teams.microsoft.com https://*.cloud.microsoft https://*.sharepoint.com",
        env="BI_EMBED_FRAME_ANCESTORS")

    # NOTE: AI cost alerting lives in AISettingsMixin.

    # ── Stripe payment gateway (v23.8) ────────────────────────────────────────
    STRIPE_SECRET_KEY:        Optional[str] = Field(default=None, env="STRIPE_SECRET_KEY")
    STRIPE_PUBLISHABLE_KEY:   Optional[str] = Field(default=None, env="STRIPE_PUBLISHABLE_KEY")
    STRIPE_WEBHOOK_SECRET:    Optional[str] = Field(default=None, env="STRIPE_WEBHOOK_SECRET")

    # ── Exchange rates (v23.8) ────────────────────────────────────────────────
    OPEN_EXCHANGE_RATES_APP_ID: Optional[str] = Field(default=None, env="OPEN_EXCHANGE_RATES_APP_ID")
    EXCHANGE_RATES_AUTO_UPDATE: bool = Field(default=False, env="EXCHANGE_RATES_AUTO_UPDATE")
    # PENDIENTE 77: días sin tipos nuevos a partir de los cuales se avisa (Configuración → Divisas, presupuestos).
    EXCHANGE_RATES_STALE_DAYS: int = Field(default=5, env="EXCHANGE_RATES_STALE_DAYS")
    # Primer día que se carga del histórico del BCE (AAAA-MM-DD; vacío: desde 1999).
    EXCHANGE_RATES_HISTORY_FROM: str = Field(default="", env="EXCHANGE_RATES_HISTORY_FROM")

    # ── Rate limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_DEFAULT: str = Field(default="200/minute", env="RATE_LIMIT_DEFAULT")
    # PENDIENTE 72: rutas ya resueltas (método + ruta concreta) que recuerda cada proceso para el límite de
    # peticiones y las métricas, que recorrían todas las rutas en cada petición. Acotado: las rutas con ids
    # son una entrada por recurso; al llenarse se olvidan las menos usadas.
    RUTAS_RESUELTAS_EN_CACHE: int = Field(default=4096, env="RUTAS_RESUELTAS_EN_CACHE")

    # ── Celery task timeouts ──────────────────────────────────────────────────
    CELERY_AGENT_TASK_TIME_LIMIT: int = Field(default=300, env="CELERY_AGENT_TASK_TIME_LIMIT")
    CELERY_AGENT_TASK_SOFT_TIME_LIMIT: int = Field(default=280, env="CELERY_AGENT_TASK_SOFT_TIME_LIMIT")

    # ── Outbound HTTP timeouts ───────────────────────────────────────────────
    # Default timeout (seg) para llamadas HTTP a APIs externas (Slack, Jira,
    # webhooks, eSign, etc.). Antes hardcoded a 10.0 en >15 archivos.
    OUTBOUND_HTTP_TIMEOUT_SECONDS: float = Field(default=10.0, env="OUTBOUND_HTTP_TIMEOUT_SECONDS")
    # Timeout más largo para llamadas a proveedores de IA (modelos LLM,
    # transcripción) donde la latencia es naturalmente mayor.
    # 60: lo que ya esperaban las llamadas a proveedores; las rutas antiguas a Anthropic usaban 30.
    OUTBOUND_AI_TIMEOUT_SECONDS: float = Field(default=60.0, env="OUTBOUND_AI_TIMEOUT_SECONDS")

    # NOTE: customer & project health weights/thresholds live in HealthSettingsMixin
    # (app/core/config_groups/health_config.py).
    # NOTE: semantic classifier thresholds live in SemanticSettingsMixin
    # (app/core/config_groups/semantic_config.py).

    class Config:
        env_file = ".env"
        extra = "ignore"

    @field_validator(*INTERRUPTORES_DE_PROCESO, mode="before")
    @classmethod
    def _interruptor_vacio_vale_su_defecto(cls, v, info: ValidationInfo):
        """`X=` en el entorno vale el defecto, como con el antiguo `os.getenv(...) == "1"`."""
        if isinstance(v, str) and not v.strip():
            return cls.model_fields[info.field_name].default
        return v

    @model_validator(mode="after")
    def _redis_con_contrasena(self):
        """Auditoría 22-11-2026 (01 M5): con `REDIS_PASSWORD`, la URL de Redis que no
        lleve credenciales la recibe (broker y backend de Celery, rate limit, WS)."""
        if self.REDIS_PASSWORD and self.REDIS_URL:
            object.__setattr__(self, "REDIS_URL", con_contrasena(self.REDIS_URL, self.REDIS_PASSWORD))
        if self.REDIS_PASSWORD and self.REDIS_CACHE_URL:
            object.__setattr__(self, "REDIS_CACHE_URL", con_contrasena(self.REDIS_CACHE_URL, self.REDIS_PASSWORD))
        return self

    @field_validator("JWT_ALGORITHM")
    @classmethod
    def _algoritmo_hmac(cls, v: str) -> str:
        if v not in {"HS256", "HS384", "HS512"}:
            raise ValueError("JWT_ALGORITHM: las claves son simétricas; usa HS256, HS384 o HS512")
        return v

    @field_validator("SECRET_KEY")
    @classmethod
    def secret_key_must_be_strong(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        insecure = {"contecflow-secret-key-change-in-production-min32chars!!", "REPLACE_ME", "change-me"}
        if v in insecure or v.startswith("REPLACE_ME") or v.upper().startswith("CHANGE_ME"):
            raise ValueError("SECRET_KEY must be changed from the default value before running")
        # Heurística simple de entropía: rechazar valores con baja variedad
        # de caracteres (típico de secrets generados a mano como "aaaa...").
        # Un secret hex/base64 generado con `secrets.token_hex` debería tener
        # al menos 10 caracteres únicos en sus primeros 32 bytes.
        unique_chars = len(set(v[:64]))
        if unique_chars < 10:
            raise ValueError(
                f"SECRET_KEY entropy is too low (only {unique_chars} unique chars). "
                "Generate with: python -c 'import secrets; print(secrets.token_hex(32))'"
            )
        # Rechazar patrones obvios: secuencias repetidas o todos iguales.
        if len(set(v)) == 1:
            raise ValueError("SECRET_KEY cannot be a single repeated character")
        return v

    # 23-11-2026: setup.sh, setup.bat, `app/core/entorno.py` y los scripts
    # aceptan `dev`, `local`, `demo` y `testing`, pero aquí solo valían los
    # cuatro canónicos y la API no arrancaba con un .env que los scripts daban
    # por bueno. Se normalizan los alias al valor canónico ANTES de validar
    # (el resto de validadores leen `info.data["ENVIRONMENT"]` ya normalizado).
    # `demo` es una instalación local con datos de ejemplo: development.
    # Lo desconocido se sigue rechazando: nada se cuela como "no producción".
    # 01-12-2026: la tabla vive en app/core/entornos_admitidos.py (fuente única con setup.bat y setup.sh).
    ENVIRONMENT_ALIASES: ClassVar[dict[str, str]] = ALIAS_DE_ENTORNO

    @field_validator("ENVIRONMENT", mode="before")
    @classmethod
    def environment_must_be_valid(cls, v: object) -> str:
        bruto = str(v if v is not None else "").strip().strip('"').strip("'").lower()
        canonico = cls.ENVIRONMENT_ALIASES.get(bruto)
        if canonico is None:
            raise ValueError(
                "ENVIRONMENT must be one of development, test, staging, production "
                f"(alias: {', '.join(sorted(k for k in cls.ENVIRONMENT_ALIASES if k != cls.ENVIRONMENT_ALIASES[k]))}), "
                f"got '{v}'"
            )
        return canonico

    @field_validator("DEFAULT_USER_PASSWORD")
    @classmethod
    def default_user_password_must_not_be_placeholder(cls, v: str, info: ValidationInfo) -> str:
        if v.upper().startswith("CHANGE_ME"):
            raise ValueError(
                "DEFAULT_USER_PASSWORD still has a placeholder value. "
                "Set a real password in .env or run ./setup.sh before seeding."
            )
        environment = info.data.get("ENVIRONMENT", "development")
        # Fuera de entornos locales (development/test/local) exigir que no sea el
        # default conocido. Cubre production, staging, prod, uat, qa, preprod, etc.
        if environment not in cls._LOCAL_ENVS and v == "contecflow2024!":
            raise ValueError(
                "DEFAULT_USER_PASSWORD must be changed from the default value in "
                f"{environment}. Set a strong password in your .env file."
            )
        return v

    @field_validator("WEBHOOK_SECRET", "INBOUND_EMAIL_SECRET")
    @classmethod
    def operational_secrets_must_be_configured(cls, v: str, info: ValidationInfo) -> str:
        environment = info.data.get("ENVIRONMENT", "development")
        if environment in {"staging", "production"} and not (v or "").strip():
            raise ValueError(f"{info.field_name} must be configured in {environment}")
        if (v or "").strip() and len(v.strip()) < 24:
            raise ValueError(f"{info.field_name} must be at least 24 characters long")
        return v

    # Audit #C3: extend strict secret validation to portal & superadmin credentials.
    # Mirrors SECRET_KEY rules (placeholder rejection, entropy, length) so a weak
    # superadmin password or a default client-portal secret can never reach prod.
    # NOTE: must be ClassVar — a bare leading-underscore assignment is treated by
    # Pydantic v2 as a ModelPrivateAttr, so `cls._PLACEHOLDER_PREFIXES` inside the
    # validators below would be the descriptor (not iterable) and Settings() would
    # crash on boot. ClassVar marks them as plain class constants.
    _PLACEHOLDER_PREFIXES: ClassVar[tuple[str, ...]] = ("CHANGE_ME", "REPLACE_ME", "TODO", "PLACEHOLDER")
    # Entornos considerados locales/de confianza donde se toleran credenciales de dev.
    # Cualquier OTRO valor (production, staging, prod, prd, uat, qa, preprod…) se trata
    # como "real" y aplica el endurecimiento de credenciales — así un despliegue
    # etiquetado "prod"/"uat" NO se salta la validación por no llamarse exactamente
    # "production"/"staging".
    _LOCAL_ENVS: ClassVar[set[str]] = {"development", "dev", "test", "testing", "local", ""}
    _KNOWN_WEAK_PASSWORDS: ClassVar[set[str]] = {
        "contecflow2024!",
        "password",
        "admin",
        "admin123",
        "changeme",
        "123456",
    }

    @field_validator("CLIENT_PORTAL_SECRET")
    @classmethod
    def client_portal_secret_must_be_strong(cls, v: str, info: ValidationInfo) -> str:
        environment = info.data.get("ENVIRONMENT", "development")
        upper = (v or "").upper()
        if any(upper.startswith(p) for p in cls._PLACEHOLDER_PREFIXES):
            raise ValueError(
                "CLIENT_PORTAL_SECRET still has a placeholder value. "
                "Generate with: python -c 'import secrets; print(secrets.token_hex(32))'"
            )
        if environment in {"staging", "production"}:
            if len(v) < 32:
                raise ValueError("CLIENT_PORTAL_SECRET must be at least 32 characters in staging/production")
            if len(set(v[:64])) < 10:
                raise ValueError("CLIENT_PORTAL_SECRET entropy too low (regenerate with secrets.token_hex)")
        return v

    @field_validator("SUPERADMIN_PASSWORD")
    @classmethod
    def superadmin_password_must_be_strong(cls, v: str, info: ValidationInfo) -> str:
        environment = info.data.get("ENVIRONMENT", "development")
        upper = (v or "").upper()
        if any(upper.startswith(p) for p in cls._PLACEHOLDER_PREFIXES):
            raise ValueError(
                "SUPERADMIN_PASSWORD still has a placeholder value. Set a real password in .env."
            )
        if environment not in cls._LOCAL_ENVS:
            if v.lower() in cls._KNOWN_WEAK_PASSWORDS:
                raise ValueError(
                    f"SUPERADMIN_PASSWORD is a known weak/default value; refuse to boot in {environment}."
                )
            if len(v) < 16:
                raise ValueError(f"SUPERADMIN_PASSWORD must be at least 16 characters in {environment}")
            if len(set(v)) < 8:
                raise ValueError("SUPERADMIN_PASSWORD entropy too low (needs ≥8 distinct chars)")
        return v

    # ── URL/Origin validators (rechazar localhost/wildcard en producción) ────
    @staticmethod
    def _looks_like_localhost(url: str) -> bool:
        u = (url or "").lower()
        return (
            "localhost" in u
            or "127.0.0.1" in u
            or "0.0.0.0" in u  # noqa: S104
            or u.startswith("http://[::1]")
        )

    @field_validator("ALLOWED_ORIGINS")
    @classmethod
    def allowed_origins_must_be_explicit_in_prod(cls, v: List[str], info: ValidationInfo) -> List[str]:
        environment = info.data.get("ENVIRONMENT", "development")
        if environment in {"staging", "production"}:
            if not v:
                raise ValueError("ALLOWED_ORIGINS must be configured in staging/production")
            if "*" in v:
                raise ValueError(
                    "ALLOWED_ORIGINS cannot contain '*' with allow_credentials=True — "
                    "list explicit origins instead"
                )
            bad = [o for o in v if cls._looks_like_localhost(o)]
            if bad:
                raise ValueError(
                    f"ALLOWED_ORIGINS contains localhost values in {environment}: {bad}. "
                    "Configure real origins via ALLOWED_ORIGINS env var."
                )
        return v

    @field_validator("FRONTEND_URL", "BACKEND_URL", "BASE_URL", "WEBAUTHN_ORIGIN")
    @classmethod
    def url_must_not_be_localhost_in_prod(cls, v: str, info: ValidationInfo) -> str:
        environment = info.data.get("ENVIRONMENT", "development")
        if environment in {"staging", "production"} and cls._looks_like_localhost(v):
            raise ValueError(
                f"{info.field_name} must not point to localhost in {environment} "
                f"(got {v!r}). Set a real public URL in your .env."
            )
        return v

    @field_validator("WEBAUTHN_RP_ID")
    @classmethod
    def webauthn_rp_id_must_not_be_localhost_in_prod(cls, v: str, info: ValidationInfo) -> str:
        environment = info.data.get("ENVIRONMENT", "development")
        if environment in {"staging", "production"} and v.lower() in {"localhost", "127.0.0.1"}:
            raise ValueError(
                f"WEBAUTHN_RP_ID must be a real domain in {environment} (got {v!r})."
            )
        return v


settings = Settings()
