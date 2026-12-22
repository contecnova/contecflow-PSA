"""Logotipo de cada empresa (PENDIENTE 96, migración 380, docs/DECISIONES.md §14).

Lo que se mide:
- subir (PNG) → la marca lo dice (`tiene_logotipo`, `logotipo_url` con versión), la imagen se sirve con caché privada,
  queda en el almacén con la empresa en la ruta y deja rastro en la auditoría; cambiarlo borra el anterior; quitarlo
  lo borra del almacén, audita y la imagen pasa a 404;
- tipo no válido: SVG (riesgo XSS), un SVG renombrado a .png, GIF, una imagen rota y un fichero vacío;
- tamaño: por encima de `MARCA_LOGOTIPO_MAX_MB` → 413 y nada en el almacén;
- permisos: sin `org.administrar` no se sube (403);
- aislamiento: otra empresa no lo ve, no lo cambia ni lo quita (404); el portal solo da el de la empresa de su sesión;
- PDF: `marca_de_organizacion` lo trae en la paleta y la factura lo dibuja.
"""
from __future__ import annotations

import io
import uuid

import pytest

from tests.conftest import auth

B = "/api/v1/orgs/{org}/branding"
CLAVE_PORTAL = "Clave-de-prueba-123!"


class _AlmacenEnMemoria:
    """El contrato de `s3_service.file_storage` que usa el logotipo, sin disco ni S3."""

    def __init__(self):
        self.ficheros: dict[str, tuple[bytes, str]] = {}

    def put_bytes(self, clave, contenido, tipo="application/octet-stream", organization_id=None):
        self.ficheros[clave] = (contenido, tipo)
        return len(contenido)

    def get_file_bytes(self, clave, organization_id=None):
        if clave not in self.ficheros:
            raise FileNotFoundError(clave)
        return self.ficheros[clave][0]

    def delete_file(self, clave, organization_id=None):
        return self.ficheros.pop(clave, None) is not None


@pytest.fixture()
def almacen(monkeypatch):
    from app.core import cache_compartida
    from app.services import s3_service
    falso = _AlmacenEnMemoria()
    monkeypatch.setattr(s3_service, "file_storage", falso)
    cache_compartida.vaciar_memoria()
    yield falso
    cache_compartida.vaciar_memoria()


def _png(ancho=40, alto=20, color=(200, 30, 30, 255)) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA", (ancho, alto), color).save(buf, format="PNG")
    return buf.getvalue()


def _subir(client, token, org="1", contenido=None, nombre="logo.png", tipo="image/png"):
    return client.post(f"{B.format(org=org)}/logotipo", headers=auth(token),
                       files={"file": (nombre, contenido if contenido is not None else _png(), tipo)})


def _otra_empresa(db):
    """Empresa B con su administrador (mismo patrón que test_organization_tenant_isolation)."""
    from app.core.security import create_access_token, get_password_hash
    from app.models.mfa import Organization
    from app.models.user import User, UserRole
    org = Organization(id=str(uuid.uuid4()), name="Empresa B", slug=f"empresa-b-{uuid.uuid4().hex[:6]}",
                       admin_email=f"admin@{uuid.uuid4().hex[:6]}.example", plan="enterprise", is_active=True)
    db.add(org)
    db.commit()
    sufijo = uuid.uuid4().hex[:8]
    admin = User(id=str(uuid.uuid4()), username=f"b{sufijo}", email=f"b{sufijo}@example.test", full_name="Admin B",
                 hashed_password=get_password_hash("Zx8!qWer4_pl"), role=UserRole.admin, is_active=True,
                 organization_id=org.id)
    db.add(admin)
    db.commit()
    return org, create_access_token(subject=admin.id, extra={"role": admin.role})


def _auditoria(db, accion):
    from app.models.enterprise import AuditLog
    return (db.query(AuditLog)
            .filter(AuditLog.resource == "org_branding", AuditLog.action == accion,
                    AuditLog.resource_name == "logotipo")
            .all())


def test_subir_ver_cambiar_y_quitar(client, db, admin_token, almacen):
    contenido = _png()
    r = _subir(client, admin_token, contenido=contenido)
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["tiene_logotipo"] is True
    assert datos["logotipo_url"].startswith("/api/v1/orgs/1/branding/logotipo?v=")
    assert datos["logotipo_max_mb"] >= 1 and "image/png" in datos["logotipo_tipos"]
    # Nunca la clave del almacén en la respuesta.
    assert "documents/" not in r.text
    [clave] = list(almacen.ficheros)
    assert clave.startswith("documents/1/marca/v1/") and clave.endswith(".png")

    marca = client.get(B.format(org="1"), headers=auth(admin_token)).json()["data"]
    assert marca["logotipo_url"] == datos["logotipo_url"]

    img = client.get(f"{B.format(org='1')}/logotipo", headers=auth(admin_token))
    assert img.status_code == 200
    assert img.content == contenido
    assert img.headers["content-type"].startswith("image/png")
    assert img.headers["cache-control"].startswith("private")
    assert img.headers["x-content-type-options"] == "nosniff"

    huella = __import__("hashlib").sha256(contenido).hexdigest()
    assert any(huella in (a.new_values or "") for a in _auditoria(db, "UPDATE"))

    # Cambiarlo: otra clave (otra versión en la URL) y el anterior fuera del almacén.
    r2 = _subir(client, admin_token, contenido=_png(color=(0, 0, 255, 255)))
    assert r2.status_code == 200, r2.text
    assert r2.json()["data"]["logotipo_url"] != datos["logotipo_url"]
    assert clave not in almacen.ficheros and len(almacen.ficheros) == 1

    # Quitarlo: 204, fuera del almacén, auditado; la imagen ya no está y la marca vuelve a sin logotipo.
    assert client.delete(f"{B.format(org='1')}/logotipo", headers=auth(admin_token)).status_code == 204
    assert almacen.ficheros == {}
    assert _auditoria(db, "DELETE")
    assert client.get(f"{B.format(org='1')}/logotipo", headers=auth(admin_token)).status_code == 404
    marca = client.get(B.format(org="1"), headers=auth(admin_token)).json()["data"]
    assert marca["tiene_logotipo"] is False and marca["logotipo_url"] is None
    # Idempotente.
    assert client.delete(f"{B.format(org='1')}/logotipo", headers=auth(admin_token)).status_code == 204


@pytest.mark.parametrize("nombre,tipo,contenido,estado", [
    ("logo.svg", "image/svg+xml", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', 415),
    ("logo.png", "image/png", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', 415),
    ("logo.gif", "image/gif", b"GIF89a\x01\x00\x01\x00\x00\x00\x00;", 415),
    ("logo.png", "image/png", b"\x89PNG\r\n\x1a\n" + b"no es una imagen" * 10, 415),
    ("logo.png", "image/png", b"", 400),
])
def test_tipo_no_valido(client, admin_token, almacen, nombre, tipo, contenido, estado):
    r = _subir(client, admin_token, contenido=contenido, nombre=nombre, tipo=tipo)
    assert r.status_code == estado, r.text
    assert almacen.ficheros == {}


def test_tamano_maximo_del_ajuste(client, admin_token, almacen, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "MARCA_LOGOTIPO_MAX_MB", 1)
    grande = b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 10)
    r = _subir(client, admin_token, contenido=grande)
    assert r.status_code == 413, r.text
    assert r.json().get("code") == "fichero_demasiado_grande"
    assert almacen.ficheros == {}


def test_sin_permiso_no_se_sube_ni_se_quita(client, dev_token, almacen):
    assert _subir(client, dev_token).status_code == 403
    assert client.delete(f"{B.format(org='1')}/logotipo", headers=auth(dev_token)).status_code == 403
    assert almacen.ficheros == {}


def test_aislamiento_entre_empresas(client, db, admin_token, almacen):
    assert _subir(client, admin_token).status_code == 200
    _, token_b = _otra_empresa(db)
    client.cookies.clear()   # solo la cabecera de B: la cookie del administrador de la empresa 1 no cuenta
    url = f"{B.format(org='1')}/logotipo"
    assert client.get(url, headers=auth(token_b)).status_code == 404
    assert _subir(client, token_b).status_code == 404
    assert client.delete(url, headers=auth(token_b)).status_code == 404
    assert len(almacen.ficheros) == 1          # el de la empresa 1 sigue ahí
    from app.models.white_label import OrgBranding
    db.expire_all()
    assert db.query(OrgBranding).filter(OrgBranding.organization_id == "1").one().logo_clave


def _cliente_del_portal(client, db, pm_token, email):
    from app.models.clients import Client
    from app.models.client_portal import ClientUser
    from app.models.project import Project
    c = Client(organization_id="1", name="Cliente Logo", short_name="LOG1", is_active=True)
    db.add(c)
    db.flush()
    p = Project(organization_id="1", code="LOG1", name="Servicio Logo", project_type="consulting",
                status="active", client_id=c.id, budget_hours=10)
    db.add(p)
    db.commit()
    r = client.post("/api/v1/portal/clients", headers=auth(pm_token), json={
        "project_ids": [p.id], "full_name": "Ana Cliente", "email": email, "password": CLAVE_PORTAL})
    assert r.status_code == 200, r.text
    cu = db.query(ClientUser).filter(ClientUser.email == email).first()
    cu.client_org_id = c.id
    db.commit()
    client.cookies.clear()
    assert client.post("/api/v1/portal/auth/login", json={"email": email, "password": CLAVE_PORTAL}).status_code == 200


def test_portal_solo_el_de_su_empresa(client, db, admin_token, pm_token, almacen):
    _cliente_del_portal(client, db, pm_token, "logo-portal@cli.example")
    # Sin logotipo: 404 y la marca sin ruta de logotipo.
    assert client.get("/api/v1/portal/servicio/marca/logotipo").status_code == 404

    propio = _png(color=(10, 200, 10, 255))
    assert _subir(client, admin_token, contenido=propio).status_code == 200
    # Otra empresa con su propio logotipo: el cliente de la empresa 1 nunca lo recibe.
    org_b, token_b = _otra_empresa(db)
    ajeno = _png(color=(1, 2, 3, 255))
    assert _subir(client, token_b, org=org_b.id, contenido=ajeno).status_code == 200

    marca = client.get("/api/v1/portal/servicio/marca").json()["data"]
    assert marca["logo_url"].startswith("/api/v1/portal/servicio/marca/logotipo?v=")
    img = client.get("/api/v1/portal/servicio/marca/logotipo")
    assert img.status_code == 200 and img.content == propio


def test_el_pdf_lleva_el_logotipo(client, db, admin_token, almacen):
    from app.services._pdf_marca import PALETA_DE_FACTURA, logotipo_de_cabecera, marca_de_organizacion
    from app.services.invoice_pdf import generate_invoice_pdf
    # Sin logotipo: como antes.
    assert logotipo_de_cabecera(PALETA_DE_FACTURA) == []
    contenido = _png(200, 60)
    assert _subir(client, admin_token, contenido=contenido).status_code == 200
    db.expire_all()
    marca = marca_de_organizacion(db, "1", base=PALETA_DE_FACTURA)
    assert marca.paleta.logotipo == contenido
    assert len(logotipo_de_cabecera(marca.paleta)) == 2
    from datetime import date
    pdf = generate_invoice_pdf(
        invoice_number="F-1", issue_date=date(2026, 12, 21), due_date=date(2027, 1, 20), client_name="Cliente S.L.",
        client_address=None, client_vat=None, client_email=None,
        lines=[{"description": "Concepto", "unit": "h", "quantity": 1, "unit_price": 10.0, "amount": 10.0}],
        subtotal=10.0, tax_rate=21.0, tax_amount=2.1, total=12.1, currency="EUR", simbolo="€",
        company_name=marca.nombre, paleta=marca.paleta)
    assert pdf.startswith(b"%PDF") and b"/Subtype /Image" in pdf
