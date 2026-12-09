"""APIs públicas sin clave, de verdad (PENDIENTE 47; marca `red_publica`).

BCE (tipos de referencia), NVD, OSV, EPSS y KEV. Se saltan sin salida a internet; en la
máquina del usuario: `pytest -m red_publica tests/test_fuentes_red_publica.py`. Comprueban
que el contrato que usa el código (rutas, parámetros y campos leídos) sigue siendo el real.
"""
from __future__ import annotations

from urllib.parse import urlparse

import httpx
import pytest

pytestmark = pytest.mark.red_publica


def _exigir_red(url: str) -> None:
    try:
        httpx.head(f"https://{urlparse(url).hostname}/", timeout=8, follow_redirects=True)
    except httpx.HTTPError:
        pytest.skip(f"sin salida a {urlparse(url).hostname}")


def test_bce_xml_diario(db):
    from app.core.config import settings
    from app.services.exchange_rate_service import sync_ecb_rates
    _exigir_red(settings.TIPOS_BCE_URL)
    r = sync_ecb_rates(db, force=True)
    assert r["ok"] is True and r["upserted"] >= 20, r


def test_nvd_un_cve_y_una_busqueda_por_cpe():
    from app.services.cmdb_software import ajustes, avisos, fuentes
    url = ajustes.URLS_POR_DEFECTO["nvd_url"]
    _exigir_red(url)
    d = fuentes._get(url, params={"cveId": "CVE-2021-44228"})
    assert d["format"] == "NVD_CVE" and d["totalResults"] == 1
    aviso = avisos.desde_nvd(d["vulnerabilities"][0])
    assert aviso and "CVE-2021-44228" in str(aviso)
    p = fuentes._get(url, params={"virtualMatchString": "cpe:2.3:a:f5:nginx", "startIndex": 0, "resultsPerPage": 5})
    assert p["resultsPerPage"] <= 5 and p["totalResults"] > 5   # hay más páginas: startIndex las recorre


def test_osv_querybatch_y_detalle():
    from app.services.cmdb_software import ajustes, avisos, fuentes
    base = ajustes.URLS_POR_DEFECTO["osv_url"]
    _exigir_red(base)
    r = fuentes._post(f"{base}/v1/querybatch", {"queries": [{"package": {"purl": "pkg:npm/lodash@4.17.20"}}]})
    ids = [v["id"] for v in r["results"][0]["vulns"]]
    assert ids
    assert avisos.desde_osv(fuentes._get(f"{base}/v1/vulns/{ids[0]}"))


def test_epss_y_kev():
    from app.services.cmdb_software import ajustes, fuentes
    _exigir_red(ajustes.URLS_POR_DEFECTO["epss_url"])
    e = fuentes._get(ajustes.URLS_POR_DEFECTO["epss_url"], params={"cve": "CVE-2021-44228,CVE-2014-0160"})
    assert {d["cve"] for d in e["data"]} == {"CVE-2021-44228", "CVE-2014-0160"}
    assert all(0 <= float(d["epss"]) <= 1 and 0 <= float(d["percentile"]) <= 1 for d in e["data"])
    _exigir_red(ajustes.URLS_POR_DEFECTO["kev_url"])
    k = fuentes._get(ajustes.URLS_POR_DEFECTO["kev_url"])
    assert any(v["cveID"] == "CVE-2021-44228" and v["dateAdded"] for v in k["vulnerabilities"])
