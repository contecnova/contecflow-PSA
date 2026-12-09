"""Reintentos comunes (429/503 con Retry-After) y fuentes NVD/OSV con dobles HTTP fieles (PENDIENTE 47).

Los dobles sustituyen `app.core.outbound_url.peticion` (la única salida a red) y devuelven
`httpx.Response` con la forma documentada de cada API:
- NVD CVE API 2.0: `resultsPerPage`, `startIndex`, `totalResults`, `format: NVD_CVE`, `vulnerabilities[].cve`.
- OSV `POST /v1/querybatch`: `results[]` alineado con `queries[]`, cada uno con `vulns[]` y, si hay
  más, `next_page_token` (se repite la consulta de ese paquete con `page_token`).
Contra las APIs reales sin clave: tests/test_fuentes_red_publica.py (marca `red_publica`).
"""
from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest


@pytest.fixture
def esperas(monkeypatch):
    from app.core import reintentos_http
    vistas: list[float] = []
    monkeypatch.setattr(reintentos_http, "dormir", vistas.append)
    return vistas


def _resp(status=200, json=None, headers=None, url="https://api.prueba.test/x"):
    return httpx.Response(status, json=json, headers=headers, request=httpx.Request("GET", url))


# ── con_reintentos ───────────────────────────────────────────────────────────

def test_429_con_retry_after_espera_lo_que_dice_y_reintenta(esperas):
    from app.core.reintentos_http import con_reintentos
    respuestas = iter([_resp(429, headers={"Retry-After": "2"}), _resp(503), _resp(200, json={"ok": 1})])
    r = con_reintentos(lambda: next(respuestas), reintentos=3, tope=30)
    assert r.status_code == 200 and esperas == [2.0, 2.0]   # 2 s del Retry-After; luego 2**1 s


def test_sin_reintentos_que_queden_devuelve_la_ultima(esperas):
    from app.core.reintentos_http import con_reintentos
    r = con_reintentos(lambda: _resp(429, headers={"Retry-After": "999"}), reintentos=2, tope=5)
    assert r.status_code == 429 and esperas == [5.0, 5.0]   # nunca más que el tope


def test_un_400_no_se_reintenta_y_el_fallo_de_red_si(esperas):
    from app.core.reintentos_http import con_reintentos
    assert con_reintentos(lambda: _resp(400), reintentos=3).status_code == 400 and esperas == []
    llamadas = []

    def red():
        llamadas.append(1)
        if len(llamadas) == 1:
            raise httpx.ConnectError("caída")
        return _resp(200)
    assert con_reintentos(red, reintentos=1, tope=10).status_code == 200 and esperas == [1.0]


def test_retry_after_como_fecha_http():
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime
    from app.core.reintentos_http import espera_de
    fecha = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=20), usegmt=True)
    assert 15 <= espera_de(fecha, 0, 60) <= 20
    assert espera_de("no-es-nada", 3, 60) == 8.0


# ── NVD ──────────────────────────────────────────────────────────────────────

def _cve(n: int) -> dict:
    return {"cve": {"id": f"CVE-2024-{n:05d}", "sourceIdentifier": "cve@mitre.org", "published": "2024-01-02T10:15:00.000",
                    "lastModified": "2024-02-01T10:15:00.000", "vulnStatus": "Analyzed",
                    "descriptions": [{"lang": "en", "value": f"Fallo {n}"}],
                    "metrics": {"cvssMetricV31": [{"source": "nvd@nist.gov", "type": "Primary", "cvssData": {
                        "version": "3.1", "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
                        "baseScore": 9.8, "baseSeverity": "CRITICAL"}}]},
                    "configurations": [{"nodes": [{"operator": "OR", "negate": False, "cpeMatch": [{
                        "vulnerable": True, "criteria": "cpe:2.3:a:f5:nginx:*:*:*:*:*:*:*:*",
                        "versionEndExcluding": "1.25.4", "matchCriteriaId": "0000"}]}]}]}}


def _pagina_nvd(inicio: int, total: int, n: int) -> dict:
    return {"resultsPerPage": n, "startIndex": inicio, "totalResults": total, "format": "NVD_CVE", "version": "2.0",
            "timestamp": "2026-12-09T09:00:00.000", "vulnerabilities": [_cve(inicio + i) for i in range(n)]}


@pytest.fixture
def nvd(monkeypatch, esperas):
    from app.core import outbound_url
    from app.services.cmdb_software import ajustes, avisos, fuentes
    pedidas, guardados = [], []
    paginas = {("f5:nginx", 0): _pagina_nvd(0, 3, 2), ("f5:nginx", 2): _pagina_nvd(2, 3, 1),
               ("apache:http_server", 0): _pagina_nvd(0, 0, 0)}
    primera = {"hecha": False}

    def peticion(metodo, url, **kw):
        p = kw["params"]
        pedidas.append((p["virtualMatchString"], p["startIndex"], (kw.get("headers") or {}).get("apiKey")))
        if not primera["hecha"]:            # la primera vez, NVD dice «espera»
            primera["hecha"] = True
            return _resp(429, headers={"Retry-After": "1"})
        clave = p["virtualMatchString"].removeprefix("cpe:2.3:a:")
        return _resp(200, json=paginas[(clave, p["startIndex"])])
    monkeypatch.setattr(outbound_url, "peticion", peticion)
    monkeypatch.setattr(fuentes, "cpes_del_catalogo", lambda db, org: [("f5", "nginx"), ("apache", "http_server")])
    monkeypatch.setattr(avisos, "guardar_avisos", lambda db, org, d, f: guardados.extend(d) or {"created": len(d), "updated": 0})
    monkeypatch.setattr(ajustes, "secreto", lambda db, org, campo: None)
    return SimpleNamespace(pedidas=pedidas, guardados=guardados, esperas=esperas)


def _conf(**kw):
    return {"nvd_url_effective": "https://services.nvd.nist.gov/rest/json/cves/2.0", "max_queries": 100,
            "timeout_seconds": 20, "osv_url_effective": "https://api.osv.dev", **kw}


def test_nvd_pagina_respeta_el_limite_sin_clave_y_reintenta_el_429(nvd):
    from app.core.config import settings
    from app.services.cmdb_software import fuentes
    run = SimpleNamespace(queries=0, vulnerabilities=0)
    fuentes.sincronizar_nvd(None, "org", _conf(), run)
    assert [(c, i) for c, i, _ in nvd.pedidas] == [
        ("cpe:2.3:a:f5:nginx", 0), ("cpe:2.3:a:f5:nginx", 0), ("cpe:2.3:a:f5:nginx", 2),
        ("cpe:2.3:a:apache:http_server", 0)]
    assert run.queries == 3 and len(nvd.guardados) == 3 and run.vulnerabilities == 3
    pausa = settings.NVD_PAUSA_SIN_CLAVE_SEGUNDOS
    assert nvd.esperas == [1.0, pausa, pausa]   # Retry-After del 429 y la pausa entre peticiones


def test_nvd_con_clave_la_manda_y_espera_menos(nvd, monkeypatch):
    from app.core.config import settings
    from app.services.cmdb_software import ajustes, fuentes
    monkeypatch.setattr(ajustes, "secreto", lambda db, org, campo: "clave-nvd")
    fuentes.sincronizar_nvd(None, "org", _conf(), SimpleNamespace(queries=0, vulnerabilities=0))
    assert {k for *_, k in nvd.pedidas} == {"clave-nvd"}
    assert settings.NVD_PAUSA_CON_CLAVE_SEGUNDOS in nvd.esperas
    assert settings.NVD_PAUSA_SIN_CLAVE_SEGUNDOS not in nvd.esperas


def test_nvd_max_queries_corta_tambien_los_productos(nvd):
    from app.services.cmdb_software import fuentes
    run = SimpleNamespace(queries=0, vulnerabilities=0)
    fuentes.sincronizar_nvd(None, "org", _conf(max_queries=1), run)
    assert run.queries == 1, "antes seguía con el siguiente producto pasado el tope"
    assert all("apache" not in c for c, *_ in nvd.pedidas)


# ── OSV ──────────────────────────────────────────────────────────────────────

def test_osv_sigue_next_page_token_de_cada_paquete(monkeypatch, esperas):
    from app.core import outbound_url
    from app.services.cmdb_software import avisos, fuentes
    cuerpos, detalles = [], []

    def peticion(metodo, url, **kw):
        if metodo == "POST":
            q = kw["json"]["queries"]
            cuerpos.append(q)
            if len(cuerpos) == 1:
                return _resp(200, json={"results": [
                    {"vulns": [{"id": "GHSA-aaaa-bbbb-cccc", "modified": "2024-01-01T00:00:00Z"}],
                     "next_page_token": "pagina-2"},
                    {}]})
            assert q == [{"package": {"purl": "pkg:npm/lodash@4.17.20"}, "page_token": "pagina-2"}]
            return _resp(200, json={"results": [{"vulns": [{"id": "GHSA-dddd-eeee-ffff", "modified": "2024-01-01T00:00:00Z"}]}]})
        detalles.append(url.rsplit("/", 1)[1])
        return _resp(200, json={"id": url.rsplit("/", 1)[1], "modified": "2024-01-01T00:00:00Z", "affected": []})
    monkeypatch.setattr(outbound_url, "peticion", peticion)
    monkeypatch.setattr(fuentes, "purls_con_version", lambda db, org: ["pkg:npm/lodash@4.17.20", "pkg:npm/left-pad@1.3.0"])
    monkeypatch.setattr(avisos, "guardar_avisos", lambda db, org, d, f: {"created": len(d), "updated": 0})
    run = SimpleNamespace(queries=0, vulnerabilities=0)
    fuentes.sincronizar_osv(None, "org", _conf(), run)
    assert len(cuerpos) == 2 and sorted(detalles) == ["GHSA-aaaa-bbbb-cccc", "GHSA-dddd-eeee-ffff"]
    assert run.vulnerabilities == 2
