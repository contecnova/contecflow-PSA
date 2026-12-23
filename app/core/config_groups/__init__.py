"""
Configuration mixins grouped by domain.

These mixins are merged into the main `Settings` class in `app.core.config` to
keep that file focused on cross-cutting concerns (security, secrets, validators)
while domain-specific knobs live next to their logical group.

Each mixin is a plain Python class with pydantic Field annotations. They are
inherited by `Settings(BaseSettings)` — pydantic-settings 2.x merges field
definitions from mixins seamlessly as long as the mixins themselves are NOT
subclasses of BaseSettings.
"""
from app.core.config_groups.ai_config import AISettingsMixin
from app.core.config_groups.sla_config import SLASettingsMixin
from app.core.config_groups.health_config import HealthSettingsMixin
from app.core.config_groups.semantic_config import SemanticSettingsMixin
from app.core.config_groups.service_desk_config import ServiceDeskSettingsMixin
from app.core.config_groups.automations_config import AutomationsSettingsMixin
from app.core.config_groups.proceso_config import INTERRUPTORES_DE_PROCESO, ProcesoSettingsMixin
from app.core.config_groups.escalas_config import EscalasSettingsMixin
from app.core.config_groups.empresa_config import EmpresaSettingsMixin
from app.core.config_groups.politicas_config import PoliticasSettingsMixin
from app.core.config_groups.proyectos_config import ProyectosSettingsMixin
from app.core.config_groups.alm_uso_config import ALMUsoSettingsMixin
from app.core.config_groups.alm_integracion_config import ALMIntegracionSettingsMixin
from app.core.config_groups.traduccion_config import TraduccionSettingsMixin
from app.core.config_groups.umbrales_config import UmbralesSettingsMixin
from app.core.config_groups.valores_de_negocio_config import ValoresDeNegocioSettingsMixin
from app.core.config_groups.seguridad_salida_config import SeguridadSalidaSettingsMixin
from app.core.config_groups.seguridad_de_cuentas_config import SeguridadDeCuentasSettingsMixin
from app.core.config_groups.analitica_config import AnaliticaSettingsMixin
from app.core.config_groups.conectores_config import ConectoresSettingsMixin
from app.core.config_groups.actualizaciones_config import ActualizacionesSettingsMixin
from app.core.config_groups.certificacion_config import CertificacionSettingsMixin
from app.core.config_groups.portal_valor_config import PortalValorSettingsMixin
from app.core.config_groups.portal_servicio_config import PortalServicioSettingsMixin
from app.core.config_groups.mantenimiento_base_config import MantenimientoBaseSettingsMixin
from app.core.config_groups.limites_de_peticiones_config import LimitesDePeticionesSettingsMixin
from app.core.config_groups.plazos_de_negocio_config import PlazosDeNegocioSettingsMixin

__all__ = [
    "LimitesDePeticionesSettingsMixin",
    "PlazosDeNegocioSettingsMixin",
    "PortalValorSettingsMixin",
    "PortalServicioSettingsMixin",
    "MantenimientoBaseSettingsMixin",
    "ConectoresSettingsMixin",
    "ActualizacionesSettingsMixin",
    "CertificacionSettingsMixin",
    "AnaliticaSettingsMixin",
    "SeguridadSalidaSettingsMixin",
    "SeguridadDeCuentasSettingsMixin",
    "ValoresDeNegocioSettingsMixin",
    "UmbralesSettingsMixin",
    "TraduccionSettingsMixin",
    "ALMIntegracionSettingsMixin",
    "ALMUsoSettingsMixin",
    "ProyectosSettingsMixin",
    "PoliticasSettingsMixin",
    "AISettingsMixin",
    "SLASettingsMixin",
    "HealthSettingsMixin",
    "SemanticSettingsMixin",
    "ServiceDeskSettingsMixin",
    "AutomationsSettingsMixin",
    "ProcesoSettingsMixin",
    "EscalasSettingsMixin",
    "EmpresaSettingsMixin",
    "INTERRUPTORES_DE_PROCESO",
]
