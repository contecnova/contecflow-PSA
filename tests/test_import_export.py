"""Importación de ficheros (PENDIENTE 94).

Antes este test pedía `/api/v1/import` y `/api/v1/export?type=projects`, que no existen, y aceptaba el 404: salía
verde sin probar nada. Ahora prueba la importación real de CSV/XLSX de las tablas de referencia de las políticas
(`POST /policies/tables/{id}/import`, que solo lee y devuelve las filas para revisarlas, sin guardar).
"""
from tests.conftest import auth

_ASSET_CORRUPTO = "tests/assets/corrupt_file.xlsx"


def _tabla(client, token) -> str:
    r = client.post("/api/v1/policies/tables", headers=auth(token),
                    json={"nombre": "Dietas", "tipo_de_valor": "numero"})
    assert r.status_code == 200, r.text
    return r.json()["data"]["id"]


def test_importar_csv_devuelve_filas_y_errores_por_fila(client, admin_token, db):
    tid = _tabla(client, admin_token)
    csv = "pais,categoria,valor\nES,comidas,30\nFR,comidas,abc\n".encode()
    r = client.post(f"/api/v1/policies/tables/{tid}/import", headers=auth(admin_token),
                    files={"file": ("tabla.csv", csv, "text/csv")})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert [(f["pais"], f["valor"]) for f in data["filas"]] == [("ES", 30.0)]
    assert [e["fila"] for e in data["errores"]] == [1]


def test_importar_fichero_vacio_es_422(client, admin_token, db):
    tid = _tabla(client, admin_token)
    r = client.post(f"/api/v1/policies/tables/{tid}/import", headers=auth(admin_token),
                    files={"file": ("vacia.csv", b"", "text/csv")})
    assert r.status_code == 422, r.text
    assert r.json().get("code") == "fichero_vacio", r.text


def test_importar_xlsx_danado_es_422_fichero_ilegible(client, admin_token, db):
    """PENDIENTE 94 D: antes un .xlsx dañado llegaba a openpyxl y daba 500 (BadZipFile)."""
    tid = _tabla(client, admin_token)
    with open(_ASSET_CORRUPTO, "rb") as f:
        r = client.post(f"/api/v1/policies/tables/{tid}/import", headers=auth(admin_token),
                        files={"file": ("tabla.xlsx", f.read(),
                                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 422, r.text
    assert r.json().get("code") == "fichero_ilegible", r.text


def test_crear_y_editar_una_tabla_deja_rastro_en_la_auditoria(client, admin_token, db):
    """PENDIENTE 94 D: las tablas de referencia (y las políticas) no dejaban nada en la cadena `audit_logs`."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.enterprise import AuditLog
    tid = _tabla(client, admin_token)
    r = client.put(f"/api/v1/policies/tables/{tid}/rows", headers=auth(admin_token),
                   json={"filas": [{"pais": "ES", "categoria": "comidas", "valor": 30}]})
    assert r.status_code == 200, r.text
    with sin_filtro_de_tenant(db):
        acciones = [a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "politica_tablas",
                                                                   AuditLog.resource_id == tid)]
    assert sorted(acciones) == ["CREATE", "UPDATE"], acciones
