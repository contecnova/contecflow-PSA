"""Descubrimiento de Google Compute Engine para la CMDB (PENDIENTE 47, agente W2, 09-12-2026).

No hay emulador de Compute Engine (DECISIONES §8). Se prueba el SDK real (`google-cloud-compute`,
transporte REST) contra un doble HTTP fiel a la API documentada: el flujo OAuth 2.0 de la cuenta de
servicio (JWT firmado con su clave contra `token_uri`) y `instances.aggregatedList` con `pageToken`
(`tests/test_cmdb_gcp_2026_12_09.py`).

Respecto a lo anterior:
- la prueba de conexión existe (una página de 1 instancia con la credencial de la empresa);
- el 429 (`TooManyRequests`) se reintenta además del 503 que el SDK ya reintentaba, con el tope de
  `CONECTOR_REINTENTOS` y espera máxima `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`;
- las zonas sin instancias (vienen con `warning`, p. ej. `NO_RESULTS_ON_PAGE`) se saltan sin error;
- `api_endpoint` (opcional, en la conexión) para un endpoint privado (Private Service Connect).
"""
from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


def cliente(conf: dict[str, Any]):
    """`InstancesClient` con la cuenta de servicio de la conexión (cifrada) o, si se permite, la del servidor."""
    # import tardío: google.cloud no se carga al arrancar
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cmdb.discovery import _exigir_credenciales_explicitas
    from google.cloud import compute_v1  # import tardío: ídem
    # import tardío: google.oauth2 no se carga al arrancar
    from google.oauth2 import service_account

    opciones = {"api_endpoint": conf["api_endpoint"]} if conf.get("api_endpoint") else None
    cuenta = conf.get("service_account_json")
    if cuenta:
        info = cuenta if isinstance(cuenta, dict) else json.loads(cuenta)
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/compute.readonly"])
        return compute_v1.InstancesClient(credentials=creds, client_options=opciones, transport="rest")
    _exigir_credenciales_explicitas("GCP", "service_account_json")
    if conf.get("service_account_file"):
        creds = service_account.Credentials.from_service_account_file(
            conf["service_account_file"], scopes=["https://www.googleapis.com/auth/compute.readonly"])
        return compute_v1.InstancesClient(credentials=creds, client_options=opciones, transport="rest")
    return compute_v1.InstancesClient(client_options=opciones, transport="rest")


def reintentos():
    """503 y 429 con retroceso exponencial; tope total = reintentos × espera máxima (ajustes comunes)."""
    # import tardío: google.api_core no se carga al arrancar
    from google.api_core import exceptions, retry

    from app.core.config import settings
    tope = float(settings.CONECTOR_ESPERA_MAXIMA_SEGUNDOS)
    return retry.Retry(initial=1.0, maximum=tope, multiplier=2.0,
                       timeout=tope * max(1, int(settings.CONECTOR_REINTENTOS)),
                       predicate=retry.if_exception_type(exceptions.TooManyRequests, exceptions.ServiceUnavailable,
                                                         exceptions.DeadlineExceeded))


def instancia_como_ci(vm, proyecto: str, proveedor: str, ahora: str) -> dict[str, Any]:
    labels = dict(vm.labels or {})
    nic0 = (list(vm.network_interfaces or []) or [None])[0]
    zona = vm.zone.split("/")[-1] if vm.zone else ""
    return {
        "external_id": vm.id and str(vm.id) or vm.name,
        "name": vm.name,
        "ci_type": "virtual_machine",
        "status": "active" if vm.status == "RUNNING" else "maintenance",
        "environment": labels.get("environment", "production"),
        "ip_address": nic0.network_i_p if nic0 else "",
        "hostname": vm.name,
        "version": vm.machine_type.split("/")[-1] if vm.machine_type else "",
        "description": f"GCP Compute VM — {zona} — {vm.status}",
        "attributes": json.dumps({
            "project_id": proyecto,
            "zone": zona,
            "machine_type": vm.machine_type,
            "labels": labels,
            "disks": [d.source.split("/")[-1] for d in (vm.disks or []) if d.source],
        }),
        "discovery_provider": proveedor,
        "last_discovered_at": ahora,
    }


def descubrir(conf: dict[str, Any], proyecto: str, proveedor: str, ahora: str) -> list[dict[str, Any]]:
    """Todas las instancias de todas las zonas; el SDK sigue `nextPageToken` (`CONECTOR_TAM_PAGINA` por página)."""
    from app.core.config import settings
    salida = []
    peticion = {"project": proyecto, "max_results": int(settings.CONECTOR_TAM_PAGINA)}
    for zona, lista in cliente(conf).aggregated_list(request=peticion, retry=reintentos()):
        if lista.warning and lista.warning.code and not lista.instances:
            logger.debug("GCP %s: %s", zona, lista.warning.code)
        salida += [instancia_como_ci(vm, proyecto, proveedor, ahora) for vm in (lista.instances or [])]
    return salida


def probar(conf: dict[str, Any]) -> dict[str, Any]:
    """Prueba de conexión: token de la cuenta de servicio y permiso de listar (1 instancia, 1 página)."""
    proyecto = (conf.get("project_id") or "").strip()
    if not proyecto:
        return {"ok": False, "code": "integracion_no_configurada"}
    paginas = cliente(conf).aggregated_list(request={"project": proyecto, "max_results": 1}, retry=reintentos())
    next(iter(paginas.pages), None)
    return {"ok": True, "verificado": "credencial_y_uso", "proyecto": proyecto}
