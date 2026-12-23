"""Descubrimiento de vSphere/vCenter para la CMDB (PENDIENTE 47, agente W2, 09-12-2026).

Probado contra `vcsim` (el simulador oficial de vCenter de govmomi) en Docker:
`tests/docker/test_vsphere_vcsim_docker.py`.

Antes se leía cada máquina atributo a atributo (`obj.config`, `obj.runtime`, `obj.guest`…): varias
llamadas SOAP por máquina, el objeto `runtime` entero aunque solo hiciera falta su `powerState`, y
la sesión quedaba abierta si algo fallaba. Contra vcsim, además, leer `runtime` entero falla en el
cliente (un enum vacío), así que no salía ninguna máquina. Ahora:

- una sola vista y el `PropertyCollector` con **solo las propiedades que se usan**;
- **por páginas**: `RetrievePropertiesEx` con `maxObjects` = `CONECTOR_TAM_PAGINA` y
  `ContinueRetrievePropertiesEx` con el token, tope `CONECTOR_MAX_PAGINAS`;
- la vista se destruye y la sesión se cierra siempre (`finally`);
- el certificado del vCenter se puede **verificar con su CA** (`ca_cert`, PEM, guardado cifrado con
  la conexión de la empresa) en lugar de desactivar la verificación.
"""
from __future__ import annotations

import json
import logging
import ssl
from contextlib import contextmanager
from typing import Any, Iterator

logger = logging.getLogger(__name__)

#: Propiedades que se piden de cada tipo (lo que acaba en el CI, nada más).
PROPIEDADES_VM = ("name", "config.instanceUuid", "config.guestFullName", "config.template",
                  "config.hardware.numCPU", "config.hardware.memoryMB", "guest.ipAddress",
                  "guest.hostName", "runtime.powerState")
PROPIEDADES_HOST = ("name", "runtime.connectionState", "hardware.systemInfo.vendor",
                    "hardware.systemInfo.model", "summary.hardware.cpuModel", "summary.hardware.numCpuCores",
                    "summary.hardware.memorySize", "config.product.fullName")


def contexto_tls(conf: dict[str, Any]) -> ssl.SSLContext:
    """TLS verificado: con la CA de la conexión (`ca_cert`) si la hay; sin verificar solo si se pidió."""
    ctx = ssl.create_default_context()
    if conf.get("ca_cert"):
        ctx.load_verify_locations(cadata=str(conf["ca_cert"]))
    if conf.get("disable_ssl_verification"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


@contextmanager
def sesion(conf: dict[str, Any]) -> Iterator[Any]:
    """`ServiceInstance` conectado con la credencial de la conexión; se desconecta siempre."""
    # import tardío: pyVim.connect no se carga al arrancar
    from pyVim.connect import Disconnect, SmartConnect

    si = SmartConnect(host=conf.get("host", ""), user=conf.get("user", ""), pwd=conf.get("password", ""),
                      port=int(conf.get("port", 443)), sslContext=contexto_tls(conf))
    try:
        yield si
    finally:
        try:
            Disconnect(si)
        except Exception:  # la sesión caduca sola en el servidor
            logger.debug("vSphere: Disconnect falló", exc_info=True)


def propiedades_por_paginas(si, tipos: dict[Any, tuple[str, ...]], tam: int | None = None,
                            solo_una: bool = False) -> tuple[list[tuple[Any, dict]], int]:
    """(objeto, {propiedad: valor}) de todos los objetos de esos tipos, por páginas; y las páginas leídas.

    `solo_una`: la primera página y se cancela el resto (prueba de conexión).
    """
    # import tardío: pyVmomi no se carga al arrancar
    from pyVmomi import vmodl

    from app.core.config import settings
    pc = vmodl.query.PropertyCollector
    contenido = si.RetrieveContent()
    vista = contenido.viewManager.CreateContainerView(contenido.rootFolder, list(tipos), True)
    try:
        filtro = pc.FilterSpec(
            objectSet=[pc.ObjectSpec(obj=vista, skip=True, selectSet=[
                pc.TraversalSpec(name="vista", path="view", skip=False, type=type(vista))])],
            propSet=[pc.PropertySpec(type=t, pathSet=list(rutas)) for t, rutas in tipos.items()])
        tope = max(1, int(settings.CONECTOR_MAX_PAGINAS))
        colector = contenido.propertyCollector
        r = colector.RetrievePropertiesEx([filtro], pc.RetrieveOptions(maxObjects=tam or int(settings.CONECTOR_TAM_PAGINA)))
        salida, paginas = [], 0
        while r is not None:
            paginas += 1
            salida += [(o.obj, {p.name: p.val for p in (o.propSet or [])}) for o in (r.objects or [])]
            if not r.token:
                break
            if solo_una or paginas >= tope:
                _cancelar(colector, r.token)
                if solo_una:
                    break
                raise RuntimeError(f"tope de {tope} páginas")
            r = colector.ContinueRetrievePropertiesEx(r.token)
        return salida, paginas
    finally:
        vista.Destroy()


def _cancelar(colector, token) -> None:
    """Libera el resto del resultado en el servidor. vcsim no lo implementa (`MethodNotFound`); el token caduca solo."""
    try:
        colector.CancelRetrievePropertiesEx(token)
    except Exception:  # motivo: vcsim no lo implementa y el token caduca solo
        logger.debug("vSphere: CancelRetrievePropertiesEx falló", exc_info=True)


def vm_como_ci(obj, p: dict, ahora: str, proveedor: str) -> dict[str, Any]:
    nombre = p.get("name") or obj._moId
    estado = str(p.get("runtime.powerState") or "poweredOff")
    return {
        "external_id": p.get("config.instanceUuid") or obj._moId,
        "name": nombre,
        "ci_type": "virtual_machine",
        "status": "active" if estado == "poweredOn" else "maintenance",
        "environment": "production",
        "ip_address": p.get("guest.ipAddress") or "",
        "hostname": p.get("guest.hostName") or nombre,
        "version": p.get("config.guestFullName") or "",
        "description": f"VMware VM — {estado}",
        "attributes": json.dumps({
            "num_cpu": p.get("config.hardware.numCPU") or 0,
            "memory_mb": p.get("config.hardware.memoryMB") or 0,
            "guest_os": p.get("config.guestFullName") or "",
            "power_state": estado,
            "moref": obj._moId,
        }),
        "discovery_provider": proveedor,
        "last_discovered_at": ahora,
    }


def host_como_ci(obj, p: dict, ahora: str, proveedor: str) -> dict[str, Any]:
    nombre = p.get("name") or obj._moId
    estado = str(p.get("runtime.connectionState") or "disconnected")
    memoria = p.get("summary.hardware.memorySize") or 0
    return {
        "external_id": obj._moId,
        "name": nombre,
        "ci_type": "server",
        "status": "active" if estado == "connected" else "maintenance",
        "environment": "production",
        "ip_address": nombre,
        "hostname": nombre,
        "version": p.get("config.product.fullName") or p.get("hardware.systemInfo.model") or "",
        "description": f"VMware ESXi Host — {estado}",
        "attributes": json.dumps({
            "vendor": p.get("hardware.systemInfo.vendor") or "",
            "model": p.get("hardware.systemInfo.model") or "",
            "cpu_model": p.get("summary.hardware.cpuModel") or "",
            "cpu_cores": p.get("summary.hardware.numCpuCores") or 0,
            "memory_mb": int(memoria) // (1024 * 1024) if memoria else 0,
        }),
        "discovery_provider": proveedor,
        "last_discovered_at": ahora,
    }


def descubrir(conf: dict[str, Any], proveedor: str, ahora: str) -> list[dict[str, Any]]:
    """Máquinas virtuales (sin plantillas) y hosts ESXi como CI."""
    # import tardío: pyVmomi no se carga al arrancar
    from pyVmomi import vim

    with sesion(conf) as si:
        objetos, paginas = propiedades_por_paginas(si, {vim.VirtualMachine: PROPIEDADES_VM,
                                                        vim.HostSystem: PROPIEDADES_HOST})
    logger.info("vSphere: %d objetos en %d páginas", len(objetos), paginas)
    salida = []
    for obj, p in objetos:
        if isinstance(obj, vim.VirtualMachine):
            if not p.get("config.template"):
                salida.append(vm_como_ci(obj, p, ahora, proveedor))
        else:
            salida.append(host_como_ci(obj, p, ahora, proveedor))
    return salida


def probar(conf: dict[str, Any]) -> dict[str, Any]:
    """Prueba de conexión: inicia sesión, versión de la API y permiso de leer el inventario (una página de 1)."""
    # import tardío: pyVmomi no se carga al arrancar
    from pyVmomi import vim

    with sesion(conf) as si:
        about = si.RetrieveContent().about
        propiedades_por_paginas(si, {vim.VirtualMachine: ("name",)}, tam=1, solo_una=True)
    return {"ok": True, "verificado": "credencial_y_uso", "version": f"{about.fullName} (API {about.apiVersion})"}
