"""Descubrimiento de máquinas virtuales de Azure para la CMDB (PENDIENTE 47, agente W2, 09-12-2026).

No hay emulador de Azure Resource Manager (Azurite es solo almacenamiento; DECISIONES §8). Se prueba
el SDK real (`azure-identity` + `azure-mgmt-compute`) contra un doble HTTPS fiel a la API documentada:
el token de Entra ID por `client_credentials` (MSAL, con su descubrimiento OpenID) y ARM con
`nextLink`, `statusOnly=true` y un 429 con `Retry-After` (`tests/test_cmdb_azure_2026_12_09.py`).

Respecto a lo anterior:
- el estado de encendido ya no cuesta **una llamada por máquina** (`instance_view`): con la
  suscripción entera se pide una vez `statusOnly=true` y se cruza por `id`. Con un grupo de recursos
  (`list` no admite `statusOnly`; `$expand=instanceView` exige `$filter`) se sigue pidiendo por máquina;
- reintentos de azure-core (429/5xx con `Retry-After`) con `CONECTOR_REINTENTOS` y espera máxima
  `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`;
- el cliente y la credencial se cierran siempre; un `id` raro ya no rompe con `IndexError`;
- prueba de conexión (token y primera página); `authority` y `resource_manager_url` opcionales para
  nubes soberanas (Azure China, US Gov) o Azure Stack.
"""
from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from typing import Any, Iterator

logger = logging.getLogger(__name__)


def grupo_de_recursos(recurso_id: str) -> str:
    """El grupo de recursos de un id de ARM (`/subscriptions/…/resourceGroups/<rg>/…`), o vacío."""
    partes = (recurso_id or "").split("/")
    for i, parte in enumerate(partes[:-1]):
        if parte.lower() == "resourcegroups":
            return partes[i + 1]
    return ""


def _opciones_http() -> dict[str, Any]:
    from app.core.config import settings
    return {"retry_total": int(settings.CONECTOR_REINTENTOS),
            "retry_backoff_max": float(settings.CONECTOR_ESPERA_MAXIMA_SEGUNDOS)}


def _autoridad(autoridad: str | None) -> dict[str, Any]:
    """`authority` de la nube (China, US Gov) tal cual; una propia (Azure Stack, ADFS) sin el descubrimiento de
    instancia de MSAL, que si no consulta login.microsoftonline.com y la rechaza (medido con el doble)."""
    if not autoridad:
        return {}
    # import tardío: azure.identity no se carga al arrancar
    from azure.identity import AzureAuthorityHosts
    conocidas = {h.rstrip("/").lower() for h in vars(AzureAuthorityHosts).values() if isinstance(h, str) and "." in h}
    host = autoridad.rstrip("/").lower()
    host = host if "://" in host else f"https://{host}"
    if host in {c if "://" in c else f"https://{c}" for c in conocidas}:
        return {"authority": autoridad}
    return {"authority": autoridad, "disable_instance_discovery": True}


@contextmanager
def cliente(conf: dict[str, Any]) -> Iterator[Any]:
    """`ComputeManagementClient` con el principal de servicio de la conexión (cifrada); se cierra siempre."""
    # import tardío: azure.identity no se carga al arrancar
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cmdb.discovery import _exigir_credenciales_explicitas
    from azure.identity import ClientSecretCredential, DefaultAzureCredential  # import tardío: ídem
    # import tardío: azure.mgmt.compute no se carga al arrancar
    from azure.mgmt.compute import ComputeManagementClient

    extra = _autoridad(conf.get("authority"))
    if conf.get("tenant_id") and conf.get("client_id") and conf.get("client_secret"):
        credencial = ClientSecretCredential(tenant_id=conf["tenant_id"], client_id=conf["client_id"],
                                            client_secret=conf["client_secret"], **extra, **_opciones_http())
    else:
        _exigir_credenciales_explicitas("Azure", "tenant_id / client_id / client_secret")
        credencial = DefaultAzureCredential(**extra)
    opciones = _opciones_http()
    if conf.get("resource_manager_url"):
        base = conf["resource_manager_url"].rstrip("/")
        opciones.update(base_url=base, credential_scopes=[f"{base}/.default"])
    try:
        with ComputeManagementClient(credencial, conf.get("subscription_id", ""), **opciones) as c:
            yield c
    finally:
        credencial.close()


def _encendido(vista) -> str:
    for estado in (getattr(vista, "statuses", None) or []):
        if estado.code and estado.code.startswith("PowerState/"):
            return estado.code.replace("PowerState/", "")
    return "unknown"


def estados_por_id(c) -> dict[str, str]:
    """`statusOnly=true`: el estado de encendido de todas las VM de la suscripción, por id (en minúsculas)."""
    return {(vm.id or "").lower(): _encendido(vm.instance_view) for vm in c.virtual_machines.list_all(status_only="true")}


def vm_como_ci(vm, estado: str, proveedor: str, ahora: str) -> dict[str, Any]:
    perfil = vm.storage_profile
    imagen = perfil.image_reference if perfil else None
    return {
        "external_id": vm.id or vm.name,
        "name": vm.name,
        "ci_type": "virtual_machine",
        "status": "active" if estado == "running" else "maintenance",
        "environment": (vm.tags or {}).get("Environment", "production"),
        "ip_address": "",
        "hostname": vm.name,
        "version": (imagen.sku or "") if imagen else "",
        "description": f"Azure VM — {vm.location} — {estado}",
        "attributes": json.dumps({
            "location": vm.location,
            "vm_size": vm.hardware_profile.vm_size if vm.hardware_profile else "",
            "os_type": str(perfil.os_disk.os_type) if perfil and perfil.os_disk else "",
            "power_state": estado,
            "resource_group": grupo_de_recursos(vm.id),
        }),
        "discovery_provider": proveedor,
        "last_discovered_at": ahora,
    }


def descubrir(conf: dict[str, Any], proveedor: str, ahora: str) -> list[dict[str, Any]]:
    grupo = conf.get("resource_group")
    salida = []
    with cliente(conf) as c:
        vms = list(c.virtual_machines.list(grupo) if grupo else c.virtual_machines.list_all())
        estados: dict[str, str] = {}
        if not grupo:
            try:
                estados = estados_por_id(c)
            except Exception:  # sin statusOnly: se pide por máquina
                logger.info("Azure: statusOnly no disponible; estado por máquina", exc_info=True)
        for vm in vms:
            estado = estados.get((vm.id or "").lower())
            if estado is None:
                try:
                    estado = _encendido(c.virtual_machines.instance_view(grupo_de_recursos(vm.id), vm.name))
                except Exception:  # el CI sale igual, con estado desconocido
                    logger.debug("Azure: instance_view de %s falló", vm.name, exc_info=True)
                    estado = "unknown"
            salida.append(vm_como_ci(vm, estado, proveedor, ahora))
    return salida


def probar(conf: dict[str, Any]) -> dict[str, Any]:
    """Prueba de conexión: token del principal y permiso de listar VM (solo la primera página)."""
    with cliente(conf) as c:
        grupo = conf.get("resource_group")
        paginas = (c.virtual_machines.list(grupo) if grupo else c.virtual_machines.list_all()).by_page()
        next(paginas, None)
    return {"ok": True, "verificado": "credencial_y_uso"}
