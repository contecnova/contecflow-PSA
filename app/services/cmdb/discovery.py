"""
CMDB Discovery Orchestration — Cloud & Infrastructure Discovery
=================================================================
Funciones de descubrimiento de múltiples proveedores (AWS, K8s, vSphere, Azure, GCP, SNMP)
y orquestación de jobs de descubrimiento.
"""
import json
import logging
from contextvars import ContextVar
from datetime import timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.cmdb import CMDBDiscoveryJob, CMDBDiscoveryProvider
from app.services.cmdb.parser import guardar_config, load_config, snmp_get_interfaces
from app.services.cmdb.utils import (
    utcnow, PROVIDER_AWS, PROVIDER_K8S, PROVIDER_VSPHERE, PROVIDER_AZURE, PROVIDER_GCP, PROVIDER_SNMP
)
from app.services.cmdb.models import reconcile_cis
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)

# Auditoría 22-11-2026 (C2): cada barrido tragaba sus errores y devolvía una
# lista vacía o a medias; `reconcile_cis` retiraba entonces todos los CIs que
# «faltaban» y el job quedaba «ok». Ahora cada fallo se anota aquí y
# `run_discovery_for_provider` solo retira con un inventario COMPLETO.
_ERRORES_DEL_BARRIDO: ContextVar[list | None] = ContextVar("cmdb_errores_del_barrido", default=None)

#: Si un barrido trae menos de esta fracción de los CIs activos del proveedor
#: (con al menos `_MINIMO_PARA_ANOMALIA` activos), se trata como anómalo: no retira.
_FRACCION_ANOMALA = 0.5
_MINIMO_PARA_ANOMALIA = 10


def _exigir_credenciales_explicitas(proveedor: str, que_falta: str) -> None:
    """Auditoría 22-11-2026 (02 A18, «confused deputy»): sin credenciales propias,
    el discovery caía en las del SERVIDOR (cadena por defecto de boto3, kubeconfig
    local o in-cluster, `DefaultAzureCredential`, ADC de GCP o un fichero del
    disco) y una empresa inventariaba la nube de la plataforma. Solo se permite
    con `CMDB_DISCOVERY_ALLOW_PLATFORM_CREDENTIALS=1` (despliegue de una sola
    empresa que lo decide a propósito)."""
    from app.core.config import settings
    if not getattr(settings, "CMDB_DISCOVERY_ALLOW_PLATFORM_CREDENTIALS", False):
        raise ErrorConCodigo("cmdb_credenciales_explicitas", proveedor=proveedor, falta=que_falta)


def _anotar_error(que: str, exc: BaseException) -> None:
    logger.warning("%s discovery error: %s", que, exc)
    errores = _ERRORES_DEL_BARRIDO.get()
    if errores is not None:
        errores.append(f"{que}: {type(exc).__name__}")


# ═══════════════════════════════════════════════════════════════════════════════
# AWS DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════

def discover_aws(provider_config: dict[str, Any]) -> list[dict[str, Any]]:
    """Descubre activos EC2 + RDS en AWS.

    Args:
        provider_config: Configuración con region_name, aws_access_key_id, aws_secret_access_key

    Returns:
        Lista de diccionarios con atributos de instancias descubiertas
    """
    try:
        import boto3
    except ImportError as exc:
        raise ImportError(
            "El proveedor AWS requiere boto3. Instálalo con: pip install boto3"
        ) from exc

    # 19-11-2026: sin región fija (antes us-east-1): la de la integración o AWS_REGION.
    from app.core.config import settings
    region = provider_config.get("region_name") or settings.AWS_REGION
    session_kwargs: dict[str, Any] = {"region_name": region}
    if provider_config.get("aws_access_key_id"):
        session_kwargs["aws_access_key_id"] = provider_config["aws_access_key_id"]
        session_kwargs["aws_secret_access_key"] = provider_config.get("aws_secret_access_key", "")
    else:
        _exigir_credenciales_explicitas("AWS", "aws_access_key_id / aws_secret_access_key")

    boto_session = boto3.Session(**session_kwargs)
    discovered: list[dict] = []

    # EC2 instances
    try:
        ec2 = boto_session.resource("ec2")
        for instance in ec2.instances.all():
            name_tag = next(
                (t["Value"] for t in (instance.tags or []) if t["Key"] == "Name"),
                instance.id,
            )
            discovered.append({
                "external_id": instance.id,
                "name": name_tag,
                "ci_type": "server",
                "status": "active" if instance.state["Name"] == "running" else "maintenance",
                "environment": next(
                    (t["Value"] for t in (instance.tags or []) if t["Key"].lower() in ("env", "environment")),
                    "production",
                ),
                "ip_address": instance.private_ip_address or "",
                "hostname": instance.public_dns_name or instance.id,
                "version": instance.instance_type,
                "description": f"AWS EC2 {instance.instance_type} — {instance.state['Name']}",
                "attributes": json.dumps({
                    "instance_type": instance.instance_type,
                    "ami": instance.image_id,
                    "az": instance.placement.get("AvailabilityZone", ""),
                    "vpc_id": instance.vpc_id or "",
                }),
                "discovery_provider": PROVIDER_AWS,
                "last_discovered_at": utcnow().isoformat(),
            })
    except Exception as exc:
        logger.warning("discover_aws: excepcion ignorada", exc_info=True)
        _anotar_error("AWS EC2", exc)

    # RDS instances
    try:
        rds_client = boto_session.client("rds")
        paginator = rds_client.get_paginator("describe_db_instances")
        for page in paginator.paginate():
            for db in page.get("DBInstances", []):
                discovered.append({
                    "external_id": db["DBInstanceIdentifier"],
                    "name": db["DBInstanceIdentifier"],
                    "ci_type": "database",
                    "status": "active" if db["DBInstanceStatus"] == "available" else "maintenance",
                    "environment": "production",
                    "ip_address": db.get("Endpoint", {}).get("Address", ""),
                    "hostname": db.get("Endpoint", {}).get("Address", ""),
                    "version": f"{db.get('Engine', '')} {db.get('EngineVersion', '')}",
                    "description": f"AWS RDS {db.get('Engine', '')} — {db['DBInstanceStatus']}",
                    "attributes": json.dumps({
                        "engine": db.get("Engine", ""),
                        "engine_version": db.get("EngineVersion", ""),
                        "instance_class": db.get("DBInstanceClass", ""),
                        "multi_az": db.get("MultiAZ", False),
                    }),
                    "discovery_provider": PROVIDER_AWS,
                    "last_discovered_at": utcnow().isoformat(),
                })
    except Exception as exc:
        logger.warning("discover_aws: excepcion ignorada", exc_info=True)
        _anotar_error("AWS RDS", exc)

    logger.info("AWS discovery: %d activos encontrados", len(discovered))
    return discovered


# ═══════════════════════════════════════════════════════════════════════════════
# KUBERNETES DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════

def _cliente_kubernetes(provider_config: dict[str, Any]):
    """Un `ApiClient` propio de esta configuración, por cualquiera de las tres vías.

    PENDIENTE 47 (probado con k3s): antes `load_kube_config_from_dict` cambiaba la
    configuración GLOBAL del paquete `kubernetes`; dos descubrimientos de empresas
    distintas a la vez (worker con varios hilos) podían usar el clúster de la otra.
    Ahora cada llamada lleva su cliente y no toca el global.
    """
    from kubernetes import client as k8s_client, config as k8s_config

    # 22-11-2026 (02 A18): `kubeconfig` (el YAML en la propia configuración,
    # cifrada) es la vía de una empresa; in-cluster, una ruta del disco o el
    # kubeconfig del servidor son credenciales de la plataforma.
    contenido = provider_config.get("kubeconfig")
    if not contenido:
        _exigir_credenciales_explicitas("Kubernetes", "kubeconfig")
    try:
        if contenido:
            import yaml
            return k8s_config.new_client_from_config_dict(
                contenido if isinstance(contenido, dict) else yaml.safe_load(contenido))
        if provider_config.get("in_cluster"):
            configuracion = k8s_client.Configuration()
            k8s_config.load_incluster_config(client_configuration=configuracion)
            return k8s_client.ApiClient(configuracion)
        if provider_config.get("kubeconfig_path"):
            return k8s_config.new_client_from_config(config_file=provider_config["kubeconfig_path"])
        return k8s_config.new_client_from_config()
    except Exception as exc:
        raise RuntimeError(f"No se pudo cargar kubeconfig: {exc}") from exc


def _listar_paginado(listar) -> list:
    """Todas las páginas de una lista de la API de Kubernetes (`limit` y `continue`).

    PENDIENTE 47: antes se pedía todo de una vez; en un clúster grande la API corta o
    tarda. Tamaño y tope de páginas: `CONECTOR_TAM_PAGINA` y `CONECTOR_MAX_PAGINAS`.
    """
    from app.core.config import settings
    tam, tope = int(settings.CONECTOR_TAM_PAGINA), int(settings.CONECTOR_MAX_PAGINAS)
    elementos, continuar = [], None
    for _ in range(max(1, tope)):
        r = listar(limit=tam, _continue=continuar) if continuar else listar(limit=tam)
        elementos += list(r.items or [])
        continuar = getattr(r.metadata, "_continue", None) if r.metadata else None
        if not continuar:
            return elementos
    _anotar_error("K8s paginación", RuntimeError(f"tope de {tope} páginas"))
    return elementos


def probar_kubernetes(provider_config: dict[str, Any]) -> dict[str, Any]:
    """Prueba de conexión: versión del clúster y permiso de listar nodos y namespaces (1 elemento)."""
    from kubernetes import client as k8s_client
    with _cliente_kubernetes(provider_config) as api:
        version = k8s_client.VersionApi(api).get_code()
        v1 = k8s_client.CoreV1Api(api)
        v1.list_node(limit=1)
        v1.list_namespace(limit=1)
    return {"ok": True, "verificado": "credencial_y_uso", "version": version.git_version}


def _ip_interna(estado) -> str:
    """La IP interna del nodo, si la publica."""
    for direccion in (estado.addresses or []):
        if direccion.type == "InternalIP":
            return direccion.address
    return ""


def _nodo_como_ci(node) -> dict[str, Any]:
    """Un nodo de Kubernetes como elemento de configuración."""
    meta = node.metadata
    estado = node.status
    condiciones = {c.type: c.status for c in (estado.conditions or [])}
    info = estado.node_info
    etiquetas = meta.labels or {}

    return {
        "external_id": meta.uid,
        "name": meta.name,
        "ci_type": "server",
        # Un nodo que no está `Ready` no está caído: está fuera de servicio, y
        # `maintenance` es lo que eso significa en el CMDB.
        "status": "active" if condiciones.get("Ready") == "True" else "maintenance",
        "environment": etiquetas.get("environment", "production"),
        "ip_address": _ip_interna(estado),
        "hostname": meta.name,
        "version": info.kubelet_version if info else "",
        "description": f"K8s Node — kubelet {getattr(info, 'kubelet_version', '')}",
        "attributes": json.dumps({
            "os": getattr(info, "os_image", ""),
            "arch": getattr(info, "architecture", ""),
            "container_runtime": getattr(info, "container_runtime_version", ""),
            "labels": etiquetas,
        }),
        "discovery_provider": PROVIDER_K8S,
        "last_discovered_at": utcnow().isoformat(),
    }


def _namespace_como_ci(ns) -> dict[str, Any]:
    """Un namespace de Kubernetes como elemento de configuración."""
    meta = ns.metadata
    fase = ns.status.phase if ns.status else "Active"
    etiquetas = meta.labels or {}

    return {
        "external_id": f"ns:{meta.uid}",
        "name": f"k8s-ns-{meta.name}",
        "ci_type": "service",
        "status": "active" if fase == "Active" else "decommissioned",
        "environment": etiquetas.get("environment", "production"),
        "ip_address": "",
        "hostname": "",
        "version": "",
        "description": f"Kubernetes Namespace: {meta.name}",
        "attributes": json.dumps({"namespace": meta.name, "labels": etiquetas}),
        "discovery_provider": PROVIDER_K8S,
        "last_discovered_at": utcnow().isoformat(),
    }


def discover_kubernetes(provider_config: dict[str, Any]) -> list[dict[str, Any]]:
    """Descubre nodos y namespaces de un cluster Kubernetes.

    Los dos barridos son independientes: si uno falla, el otro sigue y se
    devuelve lo que se haya podido leer. Un descubrimiento parcial es más útil
    que ninguno, y el aviso queda en el registro.
    """
    try:
        from kubernetes import client as k8s_client
    except ImportError as exc:
        raise ImportError(
            "El proveedor Kubernetes requiere: pip install kubernetes"
        ) from exc

    descubiertos: list[dict] = []
    with _cliente_kubernetes(provider_config) as api:
        v1 = k8s_client.CoreV1Api(api)
        for listar, convertir, que in (
            (v1.list_node, _nodo_como_ci, "nodes"),
            (v1.list_namespace, _namespace_como_ci, "namespaces"),
        ):
            try:
                descubiertos += [convertir(item) for item in _listar_paginado(listar)]
            except Exception as exc:
                logger.debug("discover_kubernetes: excepcion ignorada", exc_info=True)
                _anotar_error(f"K8s {que}", exc)

    logger.info("K8s discovery: %d activos encontrados", len(descubiertos))
    return descubiertos


# ═══════════════════════════════════════════════════════════════════════════════
# VSPHERE DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════

def discover_vsphere(provider_config: dict[str, Any]) -> list[dict[str, Any]]:
    """Descubre VMs y hosts ESXi de vSphere/vCenter."""
    host = provider_config.get("host", "")
    user = provider_config.get("user", "")
    password = provider_config.get("password", "")
    port = int(provider_config.get("port", 443))
    disable_ssl = provider_config.get("disable_ssl_verification", False)

    discovered: list[dict] = []

    try:
        from pyVim.connect import SmartConnect, Disconnect
        from pyVmomi import vim
        import ssl

        ssl_ctx = ssl.create_default_context()
        if disable_ssl:
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl.CERT_NONE

        si = SmartConnect(host=host, user=user, pwd=password, port=port, sslContext=ssl_ctx)
        content = si.RetrieveContent()
        container = content.viewManager.CreateContainerView(
            content.rootFolder, [vim.VirtualMachine, vim.HostSystem], True
        )

        for obj in container.view:
            if isinstance(obj, vim.VirtualMachine):
                cfg = obj.config
                if not cfg:
                    continue
                runtime = obj.runtime
                guest = obj.guest
                ip = getattr(guest, "ipAddress", "") or ""
                hostname = getattr(guest, "hostName", cfg.name) or cfg.name
                power = getattr(runtime, "powerState", "poweredOff")

                discovered.append({
                    "external_id": cfg.instanceUuid or cfg.name,
                    "name": cfg.name,
                    "ci_type": "virtual_machine",
                    "status": "active" if power == "poweredOn" else "maintenance",
                    "environment": "production",
                    "ip_address": ip,
                    "hostname": hostname,
                    "version": getattr(cfg, "guestFullName", "") or "",
                    "description": f"VMware VM — {power}",
                    "attributes": json.dumps({
                        "num_cpu": cfg.hardware.numCPU if cfg.hardware else 0,
                        "memory_mb": cfg.hardware.memoryMB if cfg.hardware else 0,
                        "guest_os": getattr(cfg, "guestFullName", ""),
                        "power_state": power,
                    }),
                    "discovery_provider": PROVIDER_VSPHERE,
                    "last_discovered_at": utcnow().isoformat(),
                })

            elif isinstance(obj, vim.HostSystem):
                runtime = obj.runtime
                hw = obj.hardware
                hostname = obj.name
                connection_state = getattr(runtime, "connectionState", "disconnected")

                discovered.append({
                    "external_id": obj._moId or hostname,
                    "name": hostname,
                    "ci_type": "server",
                    "status": "active" if connection_state == "connected" else "maintenance",
                    "environment": "production",
                    "ip_address": hostname,
                    "hostname": hostname,
                    "version": getattr(hw, "systemInfo", None) and hw.systemInfo.model or "",
                    "description": f"VMware ESXi Host — {connection_state}",
                    "attributes": json.dumps({
                        "vendor": hw.systemInfo.vendor if hw and hw.systemInfo else "",
                        "model": hw.systemInfo.model if hw and hw.systemInfo else "",
                        "cpu_model": hw.cpuInfo.hz if hw and hw.cpuInfo else 0,
                    }),
                    "discovery_provider": PROVIDER_VSPHERE,
                    "last_discovered_at": utcnow().isoformat(),
                })

        container.Destroy()
        Disconnect(si)

    except ImportError as exc:
        _anotar_error("vSphere (pyVmomi no instalado)", exc)
    except Exception as exc:
        logger.debug("discover_vsphere: excepcion ignorada", exc_info=True)
        _anotar_error("vSphere", exc)

    logger.info("vSphere discovery: %d activos encontrados", len(discovered))
    return discovered


# ═══════════════════════════════════════════════════════════════════════════════
# AZURE DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════

def discover_azure(provider_config: dict[str, Any]) -> list[dict[str, Any]]:
    """Descubre VMs y recursos de Azure Resource Manager."""
    subscription_id = provider_config.get("subscription_id", "")
    resource_group = provider_config.get("resource_group")
    tenant_id = provider_config.get("tenant_id")
    client_id_sp = provider_config.get("client_id")
    client_secret = provider_config.get("client_secret")

    discovered: list[dict] = []

    try:
        from azure.identity import ClientSecretCredential, DefaultAzureCredential
        from azure.mgmt.compute import ComputeManagementClient
    except ImportError as exc:
        raise ImportError(
            "Azure discovery requiere: pip install azure-mgmt-compute azure-identity"
        ) from exc

    try:
        if tenant_id and client_id_sp and client_secret:
            credential = ClientSecretCredential(
                tenant_id=tenant_id,
                client_id=client_id_sp,
                client_secret=client_secret,
            )
        else:
            _exigir_credenciales_explicitas("Azure", "tenant_id / client_id / client_secret")
            credential = DefaultAzureCredential()

        compute_client = ComputeManagementClient(credential, subscription_id)

        vm_iter = (
            compute_client.virtual_machines.list_by_resource_group(resource_group)
            if resource_group
            else compute_client.virtual_machines.list_all()
        )
        for vm in vm_iter:
            vm_id = vm.id or vm.name
            power_state = "unknown"
            try:
                instance_view = compute_client.virtual_machines.instance_view(
                    vm.id.split("/")[4], vm.name,
                )
                for status in (instance_view.statuses or []):
                    if status.code and status.code.startswith("PowerState/"):
                        power_state = status.code.replace("PowerState/", "")
                        break
            except Exception:
                logger.debug("discover_azure: fallo best-effort ignorado", exc_info=True)

            discovered.append({
                "external_id": vm_id,
                "name": vm.name,
                "ci_type": "virtual_machine",
                "status": "active" if power_state == "running" else "maintenance",
                "environment": (vm.tags or {}).get("Environment", "production"),
                "ip_address": "",
                "hostname": vm.name,
                "version": vm.storage_profile.image_reference.sku if vm.storage_profile and vm.storage_profile.image_reference else "",
                "description": f"Azure VM — {vm.location} — {power_state}",
                "attributes": json.dumps({
                    "location": vm.location,
                    "vm_size": vm.hardware_profile.vm_size if vm.hardware_profile else "",
                    "os_type": str(vm.storage_profile.os_disk.os_type) if vm.storage_profile and vm.storage_profile.os_disk else "",
                    "power_state": power_state,
                    "resource_group": vm.id.split("/")[4] if vm.id else "",
                }),
                "discovery_provider": PROVIDER_AZURE,
                "last_discovered_at": utcnow().isoformat(),
            })
    except Exception as exc:
        logger.warning("discover_azure: excepcion ignorada", exc_info=True)
        _anotar_error("Azure", exc)

    logger.info("Azure discovery: %d activos encontrados", len(discovered))
    return discovered


# ═══════════════════════════════════════════════════════════════════════════════
# GCP DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════

def discover_gcp(provider_config: dict) -> list[dict]:
    """Descubre activos de Google Cloud (Compute Engine VMs)."""
    project_id = (provider_config.get("project_id") or "").strip()
    if not project_id:
        raise ErrorConCodigo("integracion_no_configurada", detail="GCP discovery requiere project_id en provider config", nombre="GCP")

    discovered: list[dict] = []

    try:
        from google.cloud import compute_v1
        from google.oauth2 import service_account
    except ImportError as exc:
        raise ImportError(
            "GCP discovery requiere: pip install google-cloud-compute"
        ) from exc

    try:
        service_account_file = provider_config.get("service_account_file")
        cuenta = provider_config.get("service_account_json")
        if cuenta:
            # 22-11-2026 (02 A18): la clave JSON viaja en la configuración cifrada.
            info = cuenta if isinstance(cuenta, dict) else json.loads(cuenta)
            creds = service_account.Credentials.from_service_account_info(info)
            instances_client = compute_v1.InstancesClient(credentials=creds)
        elif service_account_file:
            _exigir_credenciales_explicitas("GCP", "service_account_json")
            creds = service_account.Credentials.from_service_account_file(service_account_file)
            instances_client = compute_v1.InstancesClient(credentials=creds)
        else:
            _exigir_credenciales_explicitas("GCP", "service_account_json")
            instances_client = compute_v1.InstancesClient()

        for instance in instances_client.aggregated_list(project=project_id):
            scoped_list = instance[1]
            for vm in (scoped_list.instances or []):
                labels = dict(vm.labels or {})
                net_ifaces = list(vm.network_interfaces or [])
                nic0 = net_ifaces[0] if net_ifaces else None
                ip = nic0.network_i_p if nic0 else ""

                discovered.append({
                    "external_id": vm.id and str(vm.id) or vm.name,
                    "name": vm.name,
                    "ci_type": "virtual_machine",
                    "status": "active" if vm.status == "RUNNING" else "maintenance",
                    "environment": labels.get("environment", "production"),
                    "ip_address": ip,
                    "hostname": vm.name,
                    "version": vm.machine_type.split("/")[-1] if vm.machine_type else "",
                    "description": f"GCP Compute VM — {vm.zone.split('/')[-1] if vm.zone else ''} — {vm.status}",
                    "attributes": json.dumps({
                        "project_id": project_id,
                        "zone": vm.zone.split("/")[-1] if vm.zone else "",
                        "machine_type": vm.machine_type,
                        "labels": labels,
                        "disks": [d.source.split("/")[-1] for d in (vm.disks or []) if d.source],
                    }),
                    "discovery_provider": PROVIDER_GCP,
                    "last_discovered_at": utcnow().isoformat(),
                })
    except Exception as exc:
        logger.warning("discover_gcp: excepcion ignorada", exc_info=True)
        _anotar_error("GCP", exc)

    logger.info("GCP discovery: %d activos encontrados", len(discovered))
    return discovered


# ═══════════════════════════════════════════════════════════════════════════════
# ═══════════════════════════════════════════════════════════════════════════════
# SNMP DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════
#
# Auditoria 2026-08 (hallazgo 18 + duplicacion encontrada de paso).
# `discover_snmp` (20) y `discover_snmp_network` (23) eran DOS FUNCIONES CASI
# IDENTICAS de un centenar de lineas cada una. Lo unico que las diferenciaba:
#
#   · el escaneo opcional de interfaces via ifTable
#   · el texto del log final
#
# Todo lo demas estaba duplicado literalmente: la expansion de hosts CIDR, los
# cinco OID de sistema, el ayudante de autenticacion v2c/v3, el mapeo de
# var_binds y —lo que mas importa— **la tabla de clasificacion por descripcion**.
#
# Esa duplicacion no es solo fea: es peligrosa. Anadir un fabricante a una copia
# y no a la otra hace que el MISMO dispositivo se clasifique distinto segun por
# donde entre el descubrimiento — `run_discovery_for_provider` llama a
# `discover_snmp`, y el endpoint de CMDB llama a `discover_snmp_network`. Las dos
# estan vivas.
#
# Ahora el sondeo es uno y las dos entradas son envoltorios de una linea.


# Palabras clave de la descripcion del sistema, en orden, y el tipo de activo que
# implican. El orden importa: se toma la primera que coincide.
#
# Windows y Linux van en filas separadas aunque las dos den "server" — asi
# estaba, y separarlas permite darles tipos distintos sin tocar el resto.
_CLASIFICACION_POR_DESCRIPCION = (
    (("cisco", "juniper", "arista", "router", "switch", "firewall"), "network_device"),
    (("windows", "microsoft"), "server"),
    (("linux", "ubuntu", "centos", "debian", "rhel"), "server"),
    (("printer", "hp laserjet", "xerox"), "printer"),
    (("ups", "apc"), "ups"),
)

# Lo que se responde cuando la descripcion no dice nada reconocible. Coincide con
# el primer tipo de la tabla, y eso es intencionado: un equipo que responde a
# SNMP y no se identifica es, casi siempre, equipamiento de red.
_CI_TYPE_POR_DEFECTO = "network_device"

# Los OID de la MIB de sistema (RFC 1213) que se consultan de cada equipo.
_OIDS_DE_SISTEMA = {
    "sys_descr": "1.3.6.1.2.1.1.1.0",
    "sys_name": "1.3.6.1.2.1.1.5.0",
    "sys_location": "1.3.6.1.2.1.1.6.0",
    "sys_contact": "1.3.6.1.2.1.1.4.0",
    "sys_objectid": "1.3.6.1.2.1.1.2.0",
}

# Tope de direcciones que se expanden de un rango CIDR. Un /16 son 65.534
# equipos y sondearlos de uno en uno con dos segundos de espera cada uno son
# mas de 36 horas: el tope evita que una mascara mal puesta convierta el
# descubrimiento en un barrido interminable.
_MAX_IPS_POR_RANGO = 1024


def _expandir_hosts(raw_hosts: list[str]) -> list[str]:
    """Convierte la lista de hosts en direcciones concretas.

    Acepta tanto rangos CIDR como nombres o IPs sueltas: lo que no se puede
    interpretar como red se pasa tal cual, porque puede ser un nombre DNS.
    """
    import ipaddress

    host_ips: list[str] = []
    for h in raw_hosts:
        try:
            net = ipaddress.ip_network(h, strict=False)
            host_ips.extend(str(ip) for ip in list(net.hosts())[:_MAX_IPS_POR_RANGO])
        except ValueError:
            host_ips.append(h)
    return host_ips


def _clasificar_por_descripcion(sys_descr: str) -> str:
    """Deduce el tipo de activo de la descripcion que devuelve el equipo."""
    descr = (sys_descr or "").lower()
    for palabras, ci_type in _CLASIFICACION_POR_DESCRIPCION:
        if any(kw in descr for kw in palabras):
            return ci_type
    return _CI_TYPE_POR_DEFECTO


def _valores_de_var_binds(var_binds) -> dict[str, str]:
    """Indexa la respuesta SNMP por nombre de campo.

    La comparacion es por `in` y no por igualdad porque el OID que devuelve el
    equipo puede traer sufijos; asi estaba y asi se conserva.
    """
    valores: dict[str, str] = {}
    for var_bind in var_binds:
        oid_str = str(var_bind[0])
        val_str = str(var_bind[1])
        for campo, oid in _OIDS_DE_SISTEMA.items():
            if oid in oid_str:
                valores[campo] = val_str
                break
    return valores


def _version_snmp_con_credenciales(provider_config: dict[str, Any]) -> str:
    """La versión SNMP configurada; error si faltan sus credenciales.

    M73 (auditoría 22-11-2026): sin valores por defecto inseguros. Ni la
    comunidad «public» (v2c) ni usuario «admin» con claves vacías (v3): sin
    credenciales configuradas el sondeo no se hace (error explícito).
    """
    version = provider_config.get("version", "v2c")
    if version == "v3":
        if not (provider_config.get("v3_user") and provider_config.get("v3_auth_key")
                and provider_config.get("v3_priv_key")):
            raise ErrorConCodigo("campo_obligatorio", campo="v3_user/v3_auth_key/v3_priv_key")
    elif not provider_config.get("community"):
        raise ErrorConCodigo("campo_obligatorio", campo="community")
    return version


def _anotar_interfaces(attributes: dict, ifaces) -> None:
    """Interfaces del equipo y sus MAC (las vacías o «0x» no cuentan)."""
    if not ifaces:
        return
    attributes["interfaces"] = ifaces
    attributes["interface_count"] = len(ifaces)
    macs = [
        iface.get("ifPhysAddress", "")
        for iface in ifaces
        if iface.get("ifPhysAddress") and iface.get("ifPhysAddress") != "0x"
    ]
    if macs:
        attributes["mac_addresses"] = macs


def _atributos_snmp(valores: dict[str, str], version: str) -> dict:
    return {
        "sys_location": valores.get("sys_location", ""),
        "sys_contact": valores.get("sys_contact", ""),
        "sys_objectid": valores.get("sys_objectid", ""),
        "snmp_version": version,
        # 22-11-2026 (02 A19): la comunidad SNMPv2c es un secreto
        # compartido y se guardaba EN CLARO en los atributos del CI
        # (visible a cualquiera que lea la CMDB). Ya vive cifrada en la
        # configuración del proveedor; aquí solo el modo.
        "snmp_auth": "community" if version == "v2c" else "usm",
    }


def _ci_descubierto_por_snmp(ip: str, valores: dict[str, str], attributes: dict) -> dict[str, Any]:
    """El CI descubierto con los valores de sistema del equipo."""
    sys_descr = valores.get("sys_descr", "")
    sys_name = valores.get("sys_name", ip)
    return {
        "external_id": f"snmp:{ip}",
        "name": sys_name or ip,
        "ci_type": _clasificar_por_descripcion(sys_descr),
        "status": "active",
        "environment": "production",
        "ip_address": ip,
        "hostname": sys_name or ip,
        "version": "",
        "description": sys_descr[:500] if sys_descr else f"SNMP device at {ip}",
        "attributes": json.dumps(attributes),
        "discovery_provider": PROVIDER_SNMP,
        "last_discovered_at": utcnow().isoformat(),
    }


def _sondear_snmp(
    provider_config: dict[str, Any],
    *,
    escanear_interfaces: bool,
    etiqueta_log: str,
) -> list[dict[str, Any]]:
    """El sondeo SNMP, uno para las dos entradas publicas.

    `escanear_interfaces` es la unica diferencia de comportamiento entre
    `discover_snmp` y `discover_snmp_network`.
    """
    try:
        from pysnmp.hlapi import (
            CommunityData, ContextData, ObjectIdentity, ObjectType,
            SnmpEngine, UdpTransportTarget, getCmd,
        )
        from pysnmp.hlapi import UsmUserData, usmHMACSHAAuthProtocol, usmAesCfb128Protocol
    except ImportError as exc:
        raise ImportError(
            "SNMP discovery requiere: pip install pysnmp"
        ) from exc

    community = provider_config.get("community")
    version = _version_snmp_con_credenciales(provider_config)
    port = int(provider_config.get("port", 161))
    timeout = int(provider_config.get("timeout", 2))
    retries = int(provider_config.get("retries", 1))

    host_ips = _expandir_hosts(provider_config.get("hosts", []))

    def _auth_data():
        if version == "v3":
            return UsmUserData(
                provider_config["v3_user"],
                authKey=provider_config["v3_auth_key"],
                privKey=provider_config["v3_priv_key"],
                authProtocol=usmHMACSHAAuthProtocol,
                privProtocol=usmAesCfb128Protocol,
            )
        return CommunityData(community, mpModel=1)  # noqa: S508

    engine = SnmpEngine()
    discovered: list[dict] = []

    for ip in host_ips:
        try:
            transport = UdpTransportTarget((ip, port), timeout=timeout, retries=retries)
            # Los `ObjectType` se construyen DENTRO del bucle, como en el
            # original: reutilizarlos entre llamadas daria por hecho que pysnmp
            # no los modifica al resolverlos, y eso no esta comprobado.
            oids = [ObjectType(ObjectIdentity(oid)) for oid in _OIDS_DE_SISTEMA.values()]
            error_indication, error_status, _, var_binds = next(
                getCmd(engine, _auth_data(), transport, ContextData(), *oids)
            )
            if error_indication or error_status:
                continue

            valores = _valores_de_var_binds(var_binds)
            attributes = _atributos_snmp(valores, version)
            if escanear_interfaces:
                _anotar_interfaces(attributes, snmp_get_interfaces(ip, port, _auth_data(), engine))
            discovered.append(_ci_descubierto_por_snmp(ip, valores, attributes))

        except Exception as exc:
            logger.debug("SNMP host %s error: %s", ip, exc)

    logger.info(
        "%s: %d activos encontrados de %d hosts sondeados",
        etiqueta_log, len(discovered), len(host_ips),
    )
    return discovered


def discover_snmp(provider_config: dict[str, Any]) -> list[dict[str, Any]]:
    """Descubre activos de red mediante SNMP v2c/v3."""
    return _sondear_snmp(
        provider_config, escanear_interfaces=False, etiqueta_log="SNMP discovery"
    )


def discover_snmp_network(provider_config: dict[str, Any]) -> list[dict[str, Any]]:
    """Enhanced SNMP discovery with interface-level data via ifTable walk."""
    return _sondear_snmp(
        provider_config,
        escanear_interfaces=bool(provider_config.get("scan_interfaces", True)),
        etiqueta_log="SNMP network scan",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# ORCHESTRATION
# ═══════════════════════════════════════════════════════════════════════════════

def proveedores_visibles(db: Session, current_user) -> list[CMDBDiscoveryProvider]:
    """Los proveedores de discovery que puede ver el sujeto, mas los globales.

    Auditoria 2026-08 (hallazgo 22): la consulta estaba en el endpoint, pero el
    filtro **si** estaba y era el correcto. Se mueve verbatim.
    """
    q = db.query(CMDBDiscoveryProvider)
    if (not getattr(current_user, "is_superadmin", False)
            and getattr(current_user, "organization_id", None)):
        q = q.filter(
            (CMDBDiscoveryProvider.organization_id == current_user.organization_id)
            | (CMDBDiscoveryProvider.organization_id.is_(None))
        )
    return q.order_by(CMDBDiscoveryProvider.created_at.desc()).all()


def crear_proveedor(db: Session, current_user, datos: dict) -> CMDBDiscoveryProvider:
    """Da de alta un proveedor de discovery en la organizacion del sujeto.

    No hace `commit`: la frontera de transaccion se queda en el endpoint, que
    es donde esta el resto de las de este router.
    """
    import uuid
    proveedor = CMDBDiscoveryProvider(
        id=str(uuid.uuid4()),
        name=datos["name"],
        provider_type=datos["provider_type"],
        is_active=datos.get("is_active", True),
        scan_interval_minutes=datos.get("scan_interval_minutes", 60),
        organization_id=getattr(current_user, "organization_id", None),
        created_by=getattr(current_user, "id", None),
    )
    db.add(proveedor)
    # D-16 (migración 258): la configuración con credenciales, al almacén común, cifrada.
    guardar_config(db, proveedor, datos.get("config"), actor_id=getattr(current_user, "id", None))
    return proveedor


def jobs_de_un_proveedor(
    db: Session, current_user, provider_id: str, *, page: int, page_size: int
):
    """El historial de ejecuciones de un proveedor ya comprobado, y su total.

    La comprobacion de a quien pertenece el proveedor se hace **aqui**, no en
    el endpoint: antes estaba alli, con un comentario que la explicaba, y era
    lo unico que impedia listar los jobs de otro cliente. Dentro del servicio
    no se puede olvidar.

    La consulta de jobs no lleva filtro de organizacion, y es correcto: se
    busca por `provider_id` de un proveedor ya verificado, asi que el ambito
    llega por la clave padre.
    """
    from app.core.tenancy import org_scoped_or_404

    org_scoped_or_404(
        db, CMDBDiscoveryProvider, provider_id, current_user,
        detail="Provider not found")

    q = (
        db.query(CMDBDiscoveryJob)
        .filter(CMDBDiscoveryJob.provider_id == provider_id)
        .order_by(CMDBDiscoveryJob.started_at.desc())
    )
    total = q.count()
    filas = q.offset((page - 1) * page_size).limit(page_size).all()
    return filas, total


def probar_proveedor(provider: CMDBDiscoveryProvider) -> dict[str, Any]:
    """Prueba de conexión de un proveedor de descubrimiento, sin guardar nada (PENDIENTE 47).

    Kubernetes: versión del clúster y permiso de listar (probado contra k3s). Las
    conexiones de escaneo (`sw_*`): la prueba de `escaneos` (SSH probado contra OpenSSH).
    El resto (AWS, vSphere, Azure, GCP, SNMP) aún no tiene prueba propia: lo dice el
    código `cmdb_discovery_sin_prueba` y su barrido real se ve en el job.
    Nunca devuelve el texto del error remoto: solo su clase o el estado HTTP.
    """
    from app.services.cmdb.parser import load_config
    tipo = provider.provider_type or ""
    if tipo.startswith("sw_"):
        from app.services.cmdb_software.escaneos import probar
        return probar(None, provider)
    if tipo != PROVIDER_K8S:
        return {"ok": False, "code": "cmdb_discovery_sin_prueba"}
    try:
        return probar_kubernetes(load_config(provider))
    except ImportError:
        return {"ok": False, "code": "sw_dependencia_no_instalada", "paquete": "kubernetes"}
    except Exception as exc:  # noqa: BLE001 - la prueba informa, no rompe
        logger.info("probar_proveedor k8s: %s", type(exc).__name__)
        return {"ok": False, "error": type(exc).__name__, "status": getattr(exc, "status", None)}


def run_discovery_for_provider(db: Session, provider: CMDBDiscoveryProvider,
                               triggered_by: str = "scheduler") -> CMDBDiscoveryJob:
    """Ejecuta discovery completo para un proveedor y registra el job.

    M73: `triggered_by` dice cómo se lanzó (`scheduler` o `manual` desde la
    pantalla); antes siempre «scheduler».
    """
    job = CMDBDiscoveryJob(
        id=str(uuid4()),
        provider_id=provider.id,
        status="running",
        started_at=utcnow(),
        triggered_by=(triggered_by or "scheduler")[:20],
    )
    db.add(job)
    db.commit()

    errores: list[str] = []
    marca = _ERRORES_DEL_BARRIDO.set(errores)
    try:
        config = load_config(provider)

        # CMDB de software (19-11-2026): conexiones de escaneo SSH, WinRM y API
        # (`sw_*`). Recogen el software de cada equipo, no la nube: su propio camino.
        if (provider.provider_type or "").startswith("sw_"):
            from app.services.cmdb_software.escaneos import para_el_descubrimiento
            stats = para_el_descubrimiento(db, provider)
            job.status = "partial" if stats["software"].get("errors") else "ok"
            job.cis_created, job.cis_updated, job.cis_deactivated = stats["created"], stats["updated"], 0
            job.summary_json = json.dumps(stats["software"], default=str)[:20000]
            return job

        if provider.provider_type == PROVIDER_AWS:
            discovered = discover_aws(config)
        elif provider.provider_type == PROVIDER_K8S:
            discovered = discover_kubernetes(config)
        elif provider.provider_type == PROVIDER_VSPHERE:
            discovered = discover_vsphere(config)
        elif provider.provider_type == PROVIDER_AZURE:
            discovered = discover_azure(config)
        elif provider.provider_type == PROVIDER_GCP:
            discovered = discover_gcp(config)
        elif provider.provider_type == PROVIDER_SNMP:
            discovered = discover_snmp(config)
        else:
            raise ErrorConCodigo("proveedor_no_soportado", proveedor=provider.provider_type)

        motivo = _motivo_para_no_retirar(db, provider, discovered, errores)
        stats = reconcile_cis(db, discovered, provider.provider_type, provider=provider,
                              retirar_ausentes=motivo is None)

        # C2: solo «ok» con inventario completo; con fallos, «partial» si algo
        # se leyó y «error» si nada. En los dos casos no se retira ningún CI.
        if motivo is None:
            job.status = "ok"
        else:
            job.status = "partial" if discovered else "error"
            job.error_message = motivo[:2000]
            stats["retirada_omitida"] = motivo
        job.cis_created = stats["created"]
        job.cis_updated = stats["updated"]
        job.cis_deactivated = stats["deactivated"]
        job.summary_json = json.dumps(stats)

    except Exception as exc:
        logger.error("Discovery error for provider %s: %s", provider.id, exc)
        job.status = "error"
        job.error_message = str(exc)[:2000]
    finally:
        _ERRORES_DEL_BARRIDO.reset(marca)
        job.finished_at = utcnow()
        provider.last_run_at = job.finished_at
        provider.last_run_status = job.status
        interval = max(1, getattr(provider, "scan_interval_minutes", 60) or 60)
        provider.next_run_at = job.finished_at + timedelta(minutes=interval)
        db.commit()

    return job


def _motivo_para_no_retirar(db: Session, provider, discovered: list, errores: list[str]):
    """None si el inventario es completo y válido; si no, el motivo (C2)."""
    # 30-11-2026: en el idioma de la empresa del proveedor (antes castellano fijo).
    from app.services.textos_de_salida import texto_para
    org = getattr(provider, "organization_id", None)
    if errores:
        return texto_para(db, "cmdb.no_retirar.errores", org_id=org, errores="; ".join(errores))
    if not discovered:
        return texto_para(db, "cmdb.no_retirar.vacio", org_id=org)
    from app.models.service_desk import ConfigurationItem
    from app.services.cmdb.models import _RETIRADO
    activos = db.query(ConfigurationItem.id).filter(
        ConfigurationItem.discovery_provider_id == provider.id,
        ConfigurationItem.is_discovered.is_(True),
        ConfigurationItem.status != _RETIRADO,
    ).count()
    if activos >= _MINIMO_PARA_ANOMALIA and len(discovered) < activos * _FRACCION_ANOMALA:
        return texto_para(db, "cmdb.no_retirar.anomalo", org_id=org, n=len(discovered), activos=activos)
    return None


def run_all_active_discoveries(db: Session) -> list[dict]:
    """Ejecuta discovery para todos los proveedores activos."""
    providers = (
        db.query(CMDBDiscoveryProvider)
        .filter(CMDBDiscoveryProvider.is_active.is_(True))
        .all()
    )

    results = []
    for provider in providers:
        try:
            job = run_discovery_for_provider(db, provider)
            results.append({
                "provider_id": provider.id,
                "provider_name": provider.name,
                "provider_type": provider.provider_type,
                "job_id": job.id,
                "status": job.status,
                "created": job.cis_created,
                "updated": job.cis_updated,
                "deactivated": job.cis_deactivated,
                "error": job.error_message,
            })
        except Exception as exc:
            logger.error("Fatal error for provider %s: %s", provider.id, exc)
            results.append({
                "provider_id": provider.id,
                "provider_name": provider.name,
                "status": "error",
                "error": str(exc),
            })

    return results


def run_due_discoveries(db: Session) -> list[dict]:
    """Ejecuta discovery sólo para proveedores cuya ventana de ejecución ha vencido."""
    now = utcnow()
    providers = (
        db.query(CMDBDiscoveryProvider)
        .filter(
            CMDBDiscoveryProvider.is_active.is_(True),
            (CMDBDiscoveryProvider.next_run_at.is_(None))
            | (CMDBDiscoveryProvider.next_run_at <= now),
        )
        .all()
    )

    logger.info("run_due_discoveries: %d provider(s) due for scan", len(providers))
    results = []
    for provider in providers:
        try:
            job = run_discovery_for_provider(db, provider)
            results.append({
                "provider_id": provider.id,
                "provider_name": provider.name,
                "provider_type": provider.provider_type,
                "job_id": job.id,
                "status": job.status,
                "created": job.cis_created,
                "updated": job.cis_updated,
                "deactivated": job.cis_deactivated,
                "drift_detected": job.status == "ok",
                "error": job.error_message,
            })
        except Exception as exc:
            logger.error("Fatal error for provider %s: %s", provider.id, exc)
            results.append({
                "provider_id": provider.id,
                "provider_name": provider.name,
                "status": "error",
                "error": str(exc),
            })

    return results
