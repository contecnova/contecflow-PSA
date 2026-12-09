"""Pruebas de intrusión automáticas (PENDIENTE 54) sin Docker: lectura de salidas, umbral e informe.

Las salidas de ejemplo tienen la forma real de nuclei v3 (`-jsonl`) y del informe JSON de ZAP 2.16. La ejecución
de verdad con contenedores está en tests/docker/test_intrusion_docker.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import pruebas_intrusion as pi  # noqa: E402

NUCLEI = "\n".join(json.dumps(x) for x in (
    {"template-id": "contecflow-ficheros-sensibles", "info": {"name": "ficheros", "severity": "high"},
     "matched-at": "http://x/.env"},
    {"template-id": "contecflow-cabeceras-de-seguridad", "info": {"name": "cabeceras", "severity": "medium"},
     "matched-at": "http://x/health", "matcher-name": "falta-csp"},
)) + "\n"

ZAP = {"@version": "2.16.1", "site": [{"@name": "http://x", "alerts": [
    {"pluginid": "10021", "alert": "X-Content-Type-Options Header Missing", "riskcode": "1", "count": "3",
     "instances": [{"uri": "http://x/a"}]},
    {"pluginid": "40018", "alert": "SQL Injection", "riskcode": "3", "count": "1", "instances": [{"uri": "http://x/b"}]},
    {"pluginid": "10049", "alert": "Storable and Cacheable Content", "riskcode": "0", "instances": []},
]}]}


def test_lee_nuclei_y_zap():
    h = pi.hallazgos_nuclei(NUCLEI) + pi.hallazgos_zap(ZAP, "zap-api")
    assert [x["gravedad"] for x in h] == ["high", "medium", "low", "high", "info"]
    assert h[1]["detalle"] == "falta-csp" and h[3]["regla"] == "zap-40018"
    assert pi.recuento(h) == {"info": 1, "low": 1, "medium": 1, "high": 2, "critical": 0}


def test_umbral_de_fallo():
    h = pi.hallazgos_zap(ZAP, "zap-api")
    assert pi.falla(h, "high")
    assert not pi.falla([x for x in h if x["gravedad"] != "high"], "high")
    assert pi.falla([x for x in h if x["gravedad"] == "low"], "low")
    with pytest.raises(pi.ErrorDeIntrusion):
        pi.falla(h, "grave")


def test_informe_ordena_por_gravedad_y_omite_info():
    h = pi.hallazgos_zap(ZAP, "zap-api")
    md = pi.resumen_markdown({"fecha": "f", "objetivo": "http://x", "herramientas": ["ZAP API scan"],
                              "recuento": pi.recuento(h), "falla_desde": "high", "falla": True, "hallazgos": h})
    assert "**Resultado: NO SUPERADA**" in md
    assert md.index("SQL Injection") < md.index("X-Content-Type-Options")
    assert "Storable and Cacheable" not in md
    vacio = pi.resumen_markdown({"fecha": "f", "objetivo": "u", "herramientas": [], "recuento": pi.recuento([]),
                                 "falla_desde": "high", "falla": False, "hallazgos": []})
    assert "sin hallazgos" in vacio and "SUPERADA" in vacio


def test_plantillas_del_producto_bien_formadas():
    plantillas = sorted(pi.PLANTILLAS.glob("*.yaml"))
    assert len(plantillas) == 8
    for ruta in plantillas:
        p = yaml.safe_load(ruta.read_text(encoding="utf-8"))
        assert p["id"].startswith("contecflow-"), ruta.name
        assert p["info"]["severity"] in pi.GRAVEDADES, ruta.name
        assert p["http"], ruta.name


def test_valores_de_partida_iguales_que_env_example():
    texto = (RAIZ / ".env.example").read_text(encoding="utf-8")
    for clave, valor in pi.AJUSTES.items():
        assert f"{clave}={valor}" in texto, clave


def test_escaneo_autenticado_quita_las_rutas_que_cierran_su_sesion(tmp_path, monkeypatch):
    """PENDIENTE 55 [A2]: el token va por el entorno (nunca en la orden) y no se escanean logout/revocaciones."""
    import json
    import pruebas_intrusion as pi
    f = tmp_path / "openapi.json"
    f.write_text(json.dumps({"paths": {"/api/v1/auth/sessions/revoke-all": {}, "/api/v1/auth/logout": {},
                                       "/api/v1/users": {}}}))
    assert pi.quitar_operaciones_de_sesion(f, pi.AJUSTES["INTRUSION_EXCLUIR_AUTENTICADO"]) == 2
    assert list(json.loads(f.read_text())["paths"]) == ["/api/v1/users"]
    monkeypatch.delenv("INTRUSION_TOKEN", raising=False)
    assert pi.entorno_de_autenticacion() == {}
    monkeypatch.setenv("INTRUSION_TOKEN", "abc")
    assert pi.entorno_de_autenticacion()["ZAP_AUTH_HEADER_VALUE"] == "Bearer abc"
