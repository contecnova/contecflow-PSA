"""Prueba de conexión de los proveedores de descubrimiento y paginación de Kubernetes (PENDIENTE 47).

Contra un k3s real: tests/docker/test_k8s_k3s_docker.py. Aquí, sin Docker: la ruta
(guarda, empresa, configuración descifrada), el tipo sin prueba y `limit`/`continue`.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

URL = "/api/v1/sd/cmdb/discovery/providers/{}/test"


@pytest.fixture()
def proveedores(db):
    from app.models.cmdb import CMDBDiscoveryProvider
    from app.services.cmdb.parser import guardar_config
    from tests.conftest import organizaciones
    organizaciones(db, "1", "org-ajena-k8s")
    k8s = CMDBDiscoveryProvider(id="prov-k8s", name="Clúster", provider_type="kubernetes",
                                organization_id="1", is_active=True)
    vs = CMDBDiscoveryProvider(id="prov-vs", name="vCenter", provider_type="vsphere",
                               organization_id="1", is_active=True)
    ajeno = CMDBDiscoveryProvider(id="prov-ajeno", name="Clúster ajeno", provider_type="kubernetes",
                                  organization_id="org-ajena-k8s", is_active=True)
    db.add_all([k8s, vs, ajeno])
    db.flush()
    guardar_config(db, k8s, {"kubeconfig": "apiVersion: v1\nkind: Config\n"})
    db.commit()
    return k8s


def test_kubernetes_prueba_con_su_configuracion_descifrada(client, admin_token, proveedores, monkeypatch):
    from app.services.cmdb import discovery
    vistas = []
    monkeypatch.setattr(discovery, "probar_kubernetes",
                        lambda conf: vistas.append(conf) or {"ok": True, "version": "v1.30.4+k3s1"})
    h = {"Authorization": f"Bearer {admin_token}"}
    r = client.post(URL.format("prov-k8s"), headers=h)
    assert r.status_code == 200 and r.json()["data"]["ok"] is True, r.text
    assert vistas == [{"kubeconfig": "apiVersion: v1\nkind: Config\n"}]

    # vSphere tiene su prueba desde el agente W2 (probada contra vcsim): aquí, sin servidor, falla la conexión y
    # se dice la clase, no el texto.
    datos = client.post(URL.format("prov-vs"), headers=h).json()["data"]
    assert datos["ok"] is False and "code" not in datos and datos["error"]
    assert client.post(URL.format("prov-ajeno"), headers=h).status_code == 404


def test_un_fallo_dice_la_clase_y_el_estado_no_el_texto_remoto(client, admin_token, proveedores, monkeypatch):
    from app.services.cmdb import discovery

    class ApiException(Exception):
        status = 401

    def falla(conf):
        raise ApiException("Unauthorized: cuerpo remoto con datos internos")
    monkeypatch.setattr(discovery, "probar_kubernetes", falla)
    r = client.post(URL.format("prov-k8s"), headers={"Authorization": f"Bearer {admin_token}"})
    assert r.json()["data"] == {"ok": False, "error": "ApiException", "status": 401}


def test_paginacion_con_continue_y_tope(monkeypatch):
    from app.core.config import settings
    from app.services.cmdb import discovery
    paginas = {None: (["a", "b"], "t1"), "t1": (["c", "d"], "t2"), "t2": (["e"], None)}
    pedidas = []

    def listar(limit, _continue=None):
        pedidas.append((limit, _continue))
        items, sig = paginas[_continue]
        return SimpleNamespace(items=items, metadata=SimpleNamespace(_continue=sig))
    monkeypatch.setattr(settings, "CONECTOR_TAM_PAGINA", 2)
    assert discovery._listar_paginado(listar) == ["a", "b", "c", "d", "e"]
    assert pedidas == [(2, None), (2, "t1"), (2, "t2")]

    monkeypatch.setattr(settings, "CONECTOR_MAX_PAGINAS", 2)
    assert discovery._listar_paginado(listar) == ["a", "b", "c", "d"]   # corta en el tope y lo anota
