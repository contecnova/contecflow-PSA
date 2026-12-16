"""Flujo de negocio: carpeta reservada con un documento → nadie más la ve → se concede lectura a una persona → lo lee,
pero no lo cambia ni lo comparte → se retira el acceso y deja de verlo."""
import re
import uuid

import pytest
from playwright.sync_api import expect

from conftest import URL, datos, rechazado

API = "/api/v1/documents"
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


@pytest.mark.uat("UAT-MIT-171", "UAT-MIT-175", "UAT-MIT-177", "UAT-MIT-178", "UAT-MIT-180")
def test_documento_reservado_compartido_y_retirado(como, api):
    marca, pm, luis = uuid.uuid4().hex[:6], api("pm"), api("employee")
    luis_id, titulo = datos(luis.get("/api/v1/auth/me"))["id"], f"Plan reservado {marca}"

    # 1. La PM crea una carpeta que no hereda permisos y sube un PDF.
    carpeta = datos(pm.post(f"{API}/carpetas", data={"nombre": f"Reservado {marca}", "hereda_permisos": False}))
    subida = pm.post(f"{API}/upload", multipart={
        "title": titulo, "carpeta_id": carpeta["id"],
        "file": {"name": "plan.pdf", "mimeType": "application/pdf", "buffer": PDF}})
    doc = datos(subida)
    doc_id = doc.get("id") or doc["document_id"]
    ruta = f"{API}/{doc_id}"

    # 2. Luis no lo ve ni en la lista, ni en el árbol, ni con la dirección.
    def lo_ve() -> bool:
        en_lista = titulo in luis.get(API, params={"search": titulo}).text()
        en_arbol = carpeta["id"] in luis.get(f"{API}/carpetas").text()
        detalle = luis.get(ruta).status
        assert en_lista == en_arbol == (detalle == 200), (en_lista, en_arbol, detalle)
        return en_lista

    assert not lo_ve()
    rechazado(luis.get(ruta), 403, 404)

    # 3. Con lectura lo abre en pantalla, pero no lo cambia, no lo tira ni lo comparte.
    permiso = {"user_id": luis_id, "access_level": "viewer"}
    datos(pm.post(f"{API}/carpetas/{carpeta['id']}/permisos", data=permiso))
    assert lo_ve()
    pagina = como("employee")
    pagina.goto(f"{URL}/documents?doc={doc_id}")
    expect(pagina.get_by_text(titulo).first).to_be_visible(timeout=20_000)
    expect(pagina.get_by_role("tab", name="Versiones")).to_be_visible()
    expect(pagina.locator("main")).not_to_contain_text(re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-"))
    rechazado(luis.patch(ruta, data={"title": "Otro"}), 403)
    rechazado(luis.post(f"{ruta}/papelera"), 403)
    rechazado(luis.post(f"{ruta}/permissions", data={**permiso, "access_level": "admin"}), 403)

    # 4. Se retira el acceso: deja de verlo al momento.
    concesiones = datos(pm.get(f"{API}/carpetas/{carpeta['id']}/permisos"))
    concesiones = concesiones["items"] if isinstance(concesiones, dict) else concesiones
    suya = next(c for c in concesiones if c.get("user_id") == luis_id)
    datos(pm.delete(f"{API}/carpetas/{carpeta['id']}/permisos/{suya['id']}"))
    assert not lo_ve()
