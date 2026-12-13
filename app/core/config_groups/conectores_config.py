"""
Conectores del marketplace con código (09-12-2026, PENDIENTE 42): SAP S/4HANA, NetSuite, Workday,
BambooHR, Greenhouse, Azure DevOps y Google Workspace, más la salida de Salesforce.

Las credenciales NUNCA van aquí: son de cada empresa y viven cifradas en el almacén común
(`conexion.marketplace`, una por instalación). Aquí solo las direcciones públicas de cada API
(cambiables para un proxy o un entorno de pruebas del proveedor) y los límites de la sincronización.

Referenced by: app/services/conectores_marketplace/*

NOTE: This is a *mixin* — see `app.core.config_groups` package docstring.
"""
from pydantic import Field


class ConectoresSettingsMixin:
    # Reintentos ante 429/502/503/504 o fallo de red, y espera máxima por reintento (Retry-After se
    # respeta hasta este tope; sin él, espera exponencial 1, 2, 4… s).
    CONECTOR_REINTENTOS: int = Field(default=3, env="CONECTOR_REINTENTOS")
    CONECTOR_ESPERA_MAXIMA_SEGUNDOS: float = Field(default=30.0, env="CONECTOR_ESPERA_MAXIMA_SEGUNDOS")
    # Páginas que se leen como mucho por entidad y sincronización, y tamaño de página pedido.
    CONECTOR_MAX_PAGINAS: int = Field(default=50, env="CONECTOR_MAX_PAGINAS")
    CONECTOR_TAM_PAGINA: int = Field(default=100, env="CONECTOR_TAM_PAGINA")
    # PENDIENTE 47: pausa entre peticiones a NVD. Su límite público es 5 peticiones cada 30 s sin
    # clave y 50 con clave (https://nvd.nist.gov/developers/start-here); por eso 6 s y 0,6 s.
    NVD_PAUSA_SIN_CLAVE_SEGUNDOS: float = Field(default=6.0, env="NVD_PAUSA_SIN_CLAVE_SEGUNDOS")
    NVD_PAUSA_CON_CLAVE_SEGUNDOS: float = Field(default=0.6, env="NVD_PAUSA_CON_CLAVE_SEGUNDOS")
    # PENDIENTE 47: direcciones de los tipos de cambio (antes fijas en el código). Públicas por defecto.
    TIPOS_BCE_URL: str = Field(default="https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml",
                               env="TIPOS_BCE_URL")
    # PENDIENTE 77: histórico completo del BCE (desde 1999), gratuito.
    TIPOS_BCE_HISTORICO_URL: str = Field(default="https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml",
                                         env="TIPOS_BCE_HISTORICO_URL")
    OPEN_EXCHANGE_RATES_URL: str = Field(default="https://openexchangerates.org/api", env="OPEN_EXCHANGE_RATES_URL")
    # Ventana de fechas de ausencias y eventos de calendario (días hacia atrás y hacia delante).
    CONECTOR_DIAS_ATRAS: int = Field(default=90, env="CONECTOR_DIAS_ATRAS")
    CONECTOR_DIAS_ADELANTE: int = Field(default=180, env="CONECTOR_DIAS_ADELANTE")
    # Workday: personas cuyas ausencias se leen como mucho (una llamada por persona).
    CONECTOR_WORKDAY_MAX_PERSONAS_AUSENCIAS: int = Field(default=500, env="CONECTOR_WORKDAY_MAX_PERSONAS_AUSENCIAS")
    # Direcciones públicas de las API (documentación oficial de cada proveedor).
    CONECTOR_BAMBOOHR_API_BASE: str = Field(default="https://api.bamboohr.com/api/gateway.php",
                                            env="CONECTOR_BAMBOOHR_API_BASE")
    CONECTOR_GREENHOUSE_API_BASE: str = Field(default="https://harvest.greenhouse.io/v1",
                                              env="CONECTOR_GREENHOUSE_API_BASE")
    CONECTOR_AZURE_DEVOPS_API_BASE: str = Field(default="https://dev.azure.com", env="CONECTOR_AZURE_DEVOPS_API_BASE")
    CONECTOR_AZURE_DEVOPS_API_VERSION: str = Field(default="7.1", env="CONECTOR_AZURE_DEVOPS_API_VERSION")
    CONECTOR_NETSUITE_DOMINIO: str = Field(default="suitetalk.api.netsuite.com", env="CONECTOR_NETSUITE_DOMINIO")
    CONECTOR_GOOGLE_DIRECTORY_BASE: str = Field(default="https://admin.googleapis.com/admin/directory/v1",
                                                env="CONECTOR_GOOGLE_DIRECTORY_BASE")
    CONECTOR_GOOGLE_CALENDAR_BASE: str = Field(default="https://www.googleapis.com/calendar/v3",
                                               env="CONECTOR_GOOGLE_CALENDAR_BASE")
    CONECTOR_GOOGLE_DRIVE_BASE: str = Field(default="https://www.googleapis.com/drive/v3",
                                            env="CONECTOR_GOOGLE_DRIVE_BASE")
    # Salesforce: renovación del token (OAuth 2.0 refresh_token) si la instalación no da la suya.
    CONECTOR_SALESFORCE_LOGIN_URL: str = Field(default="https://login.salesforce.com",
                                               env="CONECTOR_SALESFORCE_LOGIN_URL")
