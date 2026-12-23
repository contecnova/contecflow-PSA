"""PENDIENTE 112 (22-12-2026): `resumen_de_error` no deja salir el texto interno de una excepción."""
from __future__ import annotations

from app.core.codigos_de_error import ErrorConCodigo, error, texto
from app.core.resumen_de_error import resumen_de_error


def test_una_excepcion_cualquiera_sale_con_el_codigo_generico_y_sin_su_texto():
    r = resumen_de_error(RuntimeError("connection refused to http://10.0.0.5:5432 password=xyz"))
    assert r["code"] == "error_interno"
    assert r["error"] == texto("error_interno")
    assert "10.0.0.5" not in r["error"] and "password" not in r["error"]


def test_un_servicio_externo_lleva_su_nombre():
    r = resumen_de_error(TimeoutError("read timeout"), codigo="servicio_externo_fallido", servicio="DocuSign")
    assert r["code"] == "servicio_externo_fallido"
    assert r["params"] == {"servicio": "DocuSign"}
    assert r["error"].startswith("DocuSign ")
    assert "timeout" not in r["error"]


def test_un_error_con_codigo_conserva_el_suyo():
    r = resumen_de_error(ErrorConCodigo("integracion_inactiva"))
    assert r["code"] == "integracion_inactiva"
    assert r["error"] == texto("integracion_inactiva")


def test_un_error_de_dominio_conserva_codigo_y_datos():
    r = resumen_de_error(error(404, "integracion_desconocida", proveedor="Zendesk"))
    assert r["code"] == "integracion_desconocida"
    assert r["params"] == {"proveedor": "Zendesk"}
    assert "Zendesk" in r["error"]
