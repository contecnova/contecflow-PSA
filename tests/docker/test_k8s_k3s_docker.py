"""Descubrimiento de Kubernetes de la CMDB contra un k3s real (PENDIENTE 47).

`discover_kubernetes` y `probar_kubernetes` con el kubeconfig que escribe k3s
(tests/docker/salida/kubeconfig.yaml, con el puerto publicado): nodos y namespaces,
paginación con `limit`/`continue` (página de 1), credencial mala y que la
configuración global del paquete `kubernetes` no cambia (aislamiento entre empresas).
"""
from __future__ import annotations

import time

import pytest

from tests.docker.conftest import CARPETA, exigir


@pytest.fixture
def kubeconfig():
    puerto = exigir("k3s", plazo=90)
    ruta = CARPETA / "salida" / "kubeconfig.yaml"
    fin = time.monotonic() + 90
    while not (ruta.exists() and ruta.stat().st_size) and time.monotonic() < fin:
        time.sleep(2)
    if not ruta.exists():
        pytest.skip("k3s no ha escrito el kubeconfig")
    return ruta.read_text().replace("https://127.0.0.1:6443", f"https://127.0.0.1:{puerto}")


def _esperar_nodo(conf):
    from app.services.cmdb import discovery
    fin = time.monotonic() + 120
    while time.monotonic() < fin:
        cis = discovery.discover_kubernetes(conf)
        if any(c["ci_type"] != "service" for c in cis):
            return cis
        time.sleep(3)
    pytest.fail("k3s no registró su nodo en 120 s")


def test_descubre_nodo_y_namespaces_sin_tocar_la_configuracion_global(kubeconfig):
    from kubernetes import client as k8s_client
    from app.services.cmdb import discovery
    antes = k8s_client.Configuration.get_default_copy().host
    conf = {"kubeconfig": kubeconfig}

    prueba = discovery.probar_kubernetes(conf)
    assert prueba["ok"] is True and prueba["version"].startswith("v1.30")

    cis = _esperar_nodo(conf)
    nombres = {c["name"] for c in cis}
    assert {"k8s-ns-default", "k8s-ns-kube-system"} <= nombres
    nodo = next(c for c in cis if c["ci_type"] != "service")
    assert nodo["external_id"] and nodo["discovery_provider"] == discovery.PROVIDER_K8S
    assert k8s_client.Configuration.get_default_copy().host == antes, "no debe cambiar la configuración global"


def test_pagina_con_continue(kubeconfig, monkeypatch):
    from app.core.config import settings
    from app.services.cmdb import discovery
    conf = {"kubeconfig": kubeconfig}
    todos = [c for c in discovery.discover_kubernetes(conf) if c["ci_type"] == "service"]
    monkeypatch.setattr(settings, "CONECTOR_TAM_PAGINA", 1)
    paginados = [c for c in discovery.discover_kubernetes(conf) if c["ci_type"] == "service"]
    assert len(todos) >= 4 and {c["name"] for c in paginados} == {c["name"] for c in todos}


def test_credencial_mala(kubeconfig):
    import yaml
    from kubernetes.client.exceptions import ApiException
    from app.services.cmdb import discovery
    datos = yaml.safe_load(kubeconfig)
    usuario = datos["users"][0]["user"]
    usuario.pop("client-certificate-data", None)
    usuario.pop("client-key-data", None)
    usuario["token"] = "token-falso"
    with pytest.raises(ApiException) as e:
        discovery.probar_kubernetes({"kubeconfig": datos})
    assert e.value.status == 401
