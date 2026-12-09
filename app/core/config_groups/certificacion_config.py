"""
Certificar contecflow (PENDIENTE 54, 09-12-2026): elevación temporal (JIT), clasificación, cifrado en reposo con KMS,
cierre de periodos común y zonas y conductos de la CMDB.

Los ajustes por empresa (grupo `certificacion` de la configuración en vivo) se cambian en Configuración; los de la
instalación (clave maestra local, nube) solo en `.env`. Documentados en `.env.example`,
docs/REFERENCIA_DE_AJUSTES.md y los documentos de cada módulo (docs/seguridad/elevacion_temporal.md,
docs/seguridad/clasificacion_de_la_informacion.md, docs/seguridad/cifrado_en_reposo.md, docs/CIERRE_DE_PERIODOS.md,
docs/CMDB_ZONAS_Y_CONDUCTOS.md).

NOTE: This is a *mixin* — see `app.core.config_groups` package docstring.
"""
from pydantic import Field


class CertificacionSettingsMixin:
    # ── Elevación temporal (JIT) ──────────────────────────────────────────────
    PAM_ELEVACION_ACTIVA: bool = Field(default=True, description="Elevación temporal de privilegios (JIT) disponible en la empresa.")
    PAM_MINUTOS_POR_DEFECTO: int = Field(default=60, description="Minutos que dura una elevación si la petición no indica otros.")
    PAM_MINUTOS_MAX: int = Field(default=240, description="Máximo de minutos de una elevación.")
    PAM_SOLICITUD_CADUCA_HORAS: int = Field(default=24, description="Horas que espera una petición sin decidir antes de caducar.")
    PAM_CAPACIDADES_ELEVABLES: str = Field(default="", description="Capacidades que se pueden pedir (CSV del catálogo); vacío: todas las de empresa que la persona no tiene.")
    PAM_MOTIVO_MIN_CARACTERES: int = Field(default=10, description="Longitud mínima del motivo de una elevación.")
    # ── Clasificación de la información ───────────────────────────────────────
    CLASIFICACION_MAX_EXPORTACION: str = Field(default="confidencial", description="Nivel D6 más alto que sale en una exportación; por encima, las filas no se exportan.")
    # ── Cifrado en reposo con KMS ─────────────────────────────────────────────
    KMS_LOCAL_MASTER_KEY: str = Field(default="", description="Clave maestra del proveedor KMS «local» (32 bytes en base64). Secreto: solo en .env.")
    KMS_LOCAL_MASTER_KEY_PREVIOUS: str = Field(default="", description="Claves maestras locales anteriores (CSV), para desenvolver tras rotarla.")
    KMS_AZURE_ALGORITMO: str = Field(default="RSA-OAEP-256", description="Algoritmo de envoltura de Azure Key Vault.")
    KMS_CACHE_SEGUNDOS: int = Field(default=300, description="Segundos que una clave de datos desenvuelta se guarda en memoria.")
    CIFRADO_FICHEROS_LOCALES: bool = Field(default=True, description="Cifrar con la clave de la empresa los ficheros del almacén local (si la empresa tiene clave).")
    CIFRADO_INFORME_MAX_FICHEROS: int = Field(default=500, description="Ficheros que el informe de cifrado comprueba como muestra.")
    CIFRADO_BD_EVIDENCIA: str = Field(default="", description="Evidencia declarada del cifrado en reposo de la base de datos (p. ej. «RDS con KMS arn:...»).")
    # ── Cierre de periodos ────────────────────────────────────────────────────
    CIERRE_FACTURAS_CAMPOS_LIBRES: str = Field(default="status,paid_date,updated_at", description="Campos de una factura de periodo cerrado que sí se pueden cambiar (cobro).")
    CIERRE_REAPERTURA_CADUCA_HORAS: int = Field(default=72, description="Horas que espera una petición de reapertura sin decidir antes de caducar.")
    # ── Zonas y conductos (IEC 62443-3-2) ─────────────────────────────────────
    CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO: int = Field(default=2, description="Nivel de seguridad objetivo (SL-T, 1-4) de cada requisito fundamental de una zona nueva.")
