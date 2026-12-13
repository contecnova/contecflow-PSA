"""Portal del cliente, bloques 5-7 y almacenamiento local (PENDIENTE 76; docs/portal/PORTAL_SERVICIO.md,
docs/portal/FORMACION_DEL_PORTAL.md y docs/ALMACENAMIENTO.md §local).

Los `PORTAL_*` son valores por defecto que se leen en vivo por empresa (grupo `portal_servicio` del catálogo de
ajustes, Configuración dinámica). Los `ALMACEN_LOCAL_*` son de la plataforma (el disco es uno para todas las
empresas): solo `.env`.
"""
from pydantic import Field


class PortalServicioSettingsMixin:
    # ── Alertas (bloque 6) ──
    PORTAL_ALERTAS_ACUSES_RETENCION_DIAS: int = Field(
        default=730, env="PORTAL_ALERTAS_ACUSES_RETENCION_DIAS",
        description="Portal alerts — days the read/applied acknowledgements of an alert are kept after it expires or is withdrawn (personal data; legal hold prevails; 0: keep)")
    PORTAL_ALERTAS_REENVIO_DIAS: int = Field(
        default=3, env="PORTAL_ALERTAS_REENVIO_DIAS",
        description="Portal alerts — days after publication when a critical alert is re-sent once to whoever has not read it (0: only by hand)")
    PORTAL_ALERTAS_FUENTES: str = Field(
        default="", env="PORTAL_ALERTAS_FUENTES",
        description="Portal alerts — automatic sources that create DRAFTS, comma separated: nvd, cert (empty: off)")
    PORTAL_ALERTAS_FUENTE_NVD_URL: str = Field(
        default="https://services.nvd.nist.gov/rest/json/cves/2.0", env="PORTAL_ALERTAS_FUENTE_NVD_URL",
        description="Portal alerts — NVD CVE API 2.0 endpoint")
    PORTAL_ALERTAS_FUENTE_CERT_URL: str = Field(
        default="", env="PORTAL_ALERTAS_FUENTE_CERT_URL",
        description="Portal alerts — RSS feed of the CERT whose notices become drafts (empty: off)")
    PORTAL_ALERTAS_CVSS_MINIMO: float = Field(
        default=7.0, env="PORTAL_ALERTAS_CVSS_MINIMO",
        description="Portal alerts — minimum CVSS score of an NVD vulnerability to become a draft")
    PORTAL_ALERTAS_FUENTES_HORAS: int = Field(
        default=6, env="PORTAL_ALERTAS_FUENTES_HORAS",
        description="Portal alerts — hours between two reads of the automatic sources")
    # ── Formación (bloque 7) ──
    PORTAL_FORMACION_APROBADO_PCT: int = Field(
        default=70, env="PORTAL_FORMACION_APROBADO_PCT",
        description="Portal training — minimum % of right answers to pass a quiz")
    PORTAL_FORMACION_CERTIFICADO_MESES: int = Field(
        default=24, env="PORTAL_FORMACION_CERTIFICADO_MESES",
        description="Portal training — months a certificate is valid when the course does not say (0: no expiry)")
    PORTAL_FORMACION_RECORDATORIO_DIAS: int = Field(
        default=7, env="PORTAL_FORMACION_RECORDATORIO_DIAS",
        description="Portal training — days before the deadline of a mandatory course when the reminder is sent (and every so many days once overdue)")
    PORTAL_FORMACION_RETENCION_DIAS: int = Field(
        default=1825, env="PORTAL_FORMACION_RETENCION_DIAS",
        description="Portal training — days the progress, quiz marks and certificates of an archived portal user are kept (personal data; legal hold prevails; 0: keep)")
    PORTAL_PAPELES: str = Field(
        default="administrador,usuario_clave,responsable_formacion", env="PORTAL_PAPELES",
        description="Portal roles of the customer's users (comma separated); administrador and responsable_formacion have their own powers")
    # ── Autoservicio, agenda, comparativa y demostración (bloque 5) ──
    PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION: float = Field(
        default=0.0, env="PORTAL_AUTOSERVICIO_IMPORTE_SIN_APROBACION",
        description="Self-service — orders of hours, packs or services up to this amount need no approval by the customer's administrator (0: always)")
    PORTAL_RESERVAS_MINUTOS: int = Field(
        default=30, env="PORTAL_RESERVAS_MINUTOS", description="Agenda — length of a slot booked from the portal (minutes)")
    PORTAL_RESERVAS_HORA_INICIO: int = Field(
        default=9, env="PORTAL_RESERVAS_HORA_INICIO", description="Agenda — first hour offered (company time zone)")
    PORTAL_RESERVAS_HORA_FIN: int = Field(
        default=17, env="PORTAL_RESERVAS_HORA_FIN", description="Agenda — hour at which the last slot ends")
    PORTAL_RESERVAS_DIAS: int = Field(
        default=14, env="PORTAL_RESERVAS_DIAS", description="Agenda — working days ahead offered for booking")
    PORTAL_COMENTARIOS_RETENCION_DIAS: int = Field(
        default=1095, env="PORTAL_COMENTARIOS_RETENCION_DIAS",
        description="Shared documentation — days a comment is kept (personal data; legal hold prevails; 0: keep)")
    PORTAL_ADOPCION_DIAS: int = Field(
        default=30, env="PORTAL_ADOPCION_DIAS",
        description="Adoption — a portal user counts as active if they entered in the last so many days")
    PORTAL_COMPARATIVA_MINIMO: int = Field(
        default=5, env="PORTAL_COMPARATIVA_MINIMO",
        description="Anonymous benchmark — minimum number of comparable customers for it to be shown (fewer: hidden, it would not be anonymous)")
    PORTAL_MODO_DEMO: bool = Field(
        default=False, env="PORTAL_MODO_DEMO",
        description="Sales demo mode — lets the team open the portal as a customer of the demo data (refused in production)")
    # ── Almacenamiento local (respaldo sin S3; plataforma, solo .env) ──
    ALMACEN_LOCAL_CUOTA_MB: int = Field(
        default=2048, env="ALMACEN_LOCAL_CUOTA_MB",
        description="Local storage fallback (no S3) — total quota of uploads/ in MB; above it uploads are refused with almacen_local_lleno (0: no quota)")
    ALMACEN_LOCAL_AVISO_PCT: int = Field(
        default=80, env="ALMACEN_LOCAL_AVISO_PCT",
        description="Local storage fallback — % of the quota from which Settings → Storage warns")
    ALMACEN_LOCAL_MAX_MB_POR_TIPO: str = Field(
        default="video:200,presentacion:50,documento:50,imagen:10,otro:25", env="ALMACEN_LOCAL_MAX_MB_POR_TIPO",
        description="Local storage fallback — max MB per file by kind (video, presentacion, documento, imagen, otro); above it the upload is refused with almacen_local_fichero_grande")
