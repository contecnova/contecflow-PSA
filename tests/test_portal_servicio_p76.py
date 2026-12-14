"""Portal de servicio, bloques 5-7 (PENDIENTE 76, migración 340). Ver docs/portal/PORTAL_SERVICIO.md.

Lo que se mide:
- centro de alertas: borrador → revisión → aprobación con SoD (quien redacta no aprueba; sin la capacidad, 403) →
  publicación → el cliente la ve, el banner la muestra y los acuses «leída» y «medida aplicada» llegan al seguimiento;
- formación del portal: contenido con cuestionario, aprobación con SoD, publicación, asignación obligatoria a
  todos, «Mi formación», cuestionario aprobado → certificado `CER-` en PDF;
- autoservicio: petición de horas, la resuelve el equipo y el cliente ve el estado; papeles solo del administrador;
- integraciones: URL interna rechazada (SSRF); clave de API que sirve para exportar sin sesión y deja de servir al
  revocarla;
- fuentes automáticas: un CVE de la NVD (doble) entra solo como borrador y no se repite;
- almacén local: límite por tipo y cuota total con su código de error;
- retención y bloqueo legal: los tipos nuevos existen y las purgas están registradas;
- aislamiento: otra empresa cliente no ve la alerta dirigida a una persona concreta.
"""
from __future__ import annotations

import pytest

from tests.conftest import auth

P = "/api/v1/portal/servicio"
AL = "/api/v1/portal-alertas"
FO = "/api/v1/formacion-portal"
AU = "/api/v1/portal-autoservicio"
CLAVE = "Clave-de-prueba-123!"


def _cuenta(db, nombre="Acme Servicio", codigo="SRV1"):
    from app.models.clients import Client
    from app.models.project import Project
    c = Client(organization_id="1", name=nombre, short_name=codigo, is_active=True)
    db.add(c)
    db.flush()
    p = Project(organization_id="1", code=codigo, name=f"Servicio {nombre}", project_type="consulting",
                status="active", client_id=c.id, budget_hours=100)
    db.add(p)
    db.commit()
    return c, p


def _portal(client, db, pm_token, pid, email, client_id):
    from app.models.client_portal import ClientUser
    r = client.post("/api/v1/portal/clients", headers=auth(pm_token), json={
        "project_ids": [pid], "full_name": "Lucía Cliente", "email": email, "password": CLAVE})
    assert r.status_code == 200, r.text
    cu = db.query(ClientUser).filter(ClientUser.email == email).first()
    cu.client_org_id = client_id
    db.commit()
    _entrar(client, email)
    return cu


def _entrar(client, email):
    client.cookies.clear()
    assert client.post("/api/v1/portal/auth/login", json={"email": email, "password": CLAVE}).status_code == 200


def test_alerta_con_aprobacion_sod_publicacion_y_acuses(client, db, pm_token, admin_token, dev_token):
    c, p = _cuenta(db)
    cu = _portal(client, db, pm_token, p.id, "alertas1@cli.example", c.id)
    otro_c, otro_p = _cuenta(db, "Otra Empresa", "SRV2")
    _portal(client, db, pm_token, otro_p.id, "alertas2@cli.example", otro_c.id)

    assert client.get(AL, headers=auth(dev_token)).status_code == 403          # sin portal.alertas.gestionar
    r = client.post(AL, headers=auth(pm_token), json={
        "tipo": "vulnerabilidad", "gravedad": "critica", "titulo": "Log4Shell: actualice Log4j",
        "cuerpo": "Ejecución remota.", "pasos": "Actualice a 2.17.", "pide_medida": True,
        "destino": {"modo": "personas", "personas": [cu.id]}})
    assert r.status_code == 200, r.text
    cod = r.json()["data"]["codigo"]
    assert cod.startswith("ALR-") and r.json()["data"]["estado"] == "borrador"
    # Sin aprobar no se publica.
    assert client.post(f"{AL}/{cod}/publicar", headers=auth(pm_token)).status_code == 409
    assert client.post(f"{AL}/{cod}/enviar", headers=auth(pm_token)).json()["data"]["estado"] == "revision"
    # Quien redacta no tiene portal.alertas.aprobar (solo administración): 403 por la guarda.
    assert client.post(f"{AL}/{cod}/decision", headers=auth(pm_token), json={"aprobar": True}).status_code == 403
    r = client.post(f"{AL}/{cod}/decision", headers=auth(admin_token), json={"aprobar": True, "nota": "Ok"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["estado"] == "aprobada"
    assert client.post(f"{AL}/{cod}/publicar", headers=auth(pm_token)).json()["data"]["estado"] == "publicada"

    # El cliente la ve, en el banner (crítica) y marca los acuses.
    _entrar(client, "alertas1@cli.example")
    mias = client.get(f"{P}/alertas").json()["data"]
    assert [a["codigo"] for a in mias["vigentes"]] == [cod] and mias["sin_leer"] == 1
    assert cod in str(client.get(f"{P}/alertas/banner").json()["data"])
    assert client.post(f"{P}/alertas/{cod}/acuse", json={"accion": "leida"}).status_code == 200
    assert client.post(f"{P}/alertas/{cod}/acuse", json={"accion": "aplicada", "nota": "Parcheado"}).status_code == 200
    # La otra empresa no la ve.
    _entrar(client, "alertas2@cli.example")
    assert cod not in str(client.get(f"{P}/alertas").json()["data"])

    seg = client.get(f"{AL}/{cod}/seguimiento", headers=auth(pm_token)).json()["data"]
    assert "leidas" in str(seg) and "1" in str(seg)


def test_sod_quien_redacta_no_aprueba(client, db, admin_token, pm_token):
    c, p = _cuenta(db, "Acme SoD", "SOD1")
    cu = _portal(client, db, pm_token, p.id, "sod@cli.example", c.id)
    cod = client.post(AL, headers=auth(admin_token), json={
        "tipo": "novedad", "gravedad": "info", "titulo": "Novedad propia",
        "destino": {"modo": "personas", "personas": [cu.id]}}).json()["data"]["codigo"]
    assert client.post(f"{AL}/{cod}/enviar", headers=auth(admin_token)).status_code == 200
    r = client.post(f"{AL}/{cod}/decision", headers=auth(admin_token), json={"aprobar": True})
    assert r.status_code in (403, 409), r.text


def test_formacion_aprobacion_asignacion_cuestionario_y_certificado(client, db, pm_token, admin_token, hr_token):
    c, p = _cuenta(db, "Acme Formación", "FOR1")
    _portal(client, db, pm_token, p.id, "formacion@cli.example", c.id)
    r = client.post(f"{FO}/cursos", headers=auth(admin_token), json={
        "titulo": "Test de phishing", "tipo": "cuestionario", "con_certificado": True, "validez_meses": 12,
        "cuestionario": {"preguntas": [{"texto": "¿Pulsa el enlace?", "opciones": ["Sí", "No"], "correcta": 1}]}})
    assert r.status_code == 200, r.text
    cod = r.json()["data"]["codigo"]
    assert cod.startswith("CUR-")
    assert client.post(f"{FO}/cursos/{cod}/publicar", headers=auth(admin_token)).status_code == 409   # sin aprobar
    assert client.post(f"{FO}/cursos/{cod}/aprobar", headers=auth(admin_token)).status_code in (403, 409)  # SoD
    assert client.post(f"{FO}/cursos/{cod}/aprobar", headers=auth(hr_token)).status_code == 200
    assert client.post(f"{FO}/cursos/{cod}/publicar", headers=auth(admin_token)).status_code == 200
    r = client.post(f"{FO}/asignaciones", headers=auth(admin_token), json={
        "curso": cod, "nivel": "todos", "obligatoria": True, "plazo_dias": 30})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["inscripciones"] >= 1

    _entrar(client, "formacion@cli.example")
    assert cod in str(client.get(f"{P}/formacion").json()["data"])
    visor = client.get(f"{P}/formacion/{cod}").json()["data"]
    assert "correcta" not in str(visor)                       # la respuesta buena no viaja al cliente
    r = client.post(f"{P}/formacion/{cod}/cuestionario", json={"respuestas": [1]})
    assert r.status_code == 200, r.text
    certs = client.get(f"{P}/formacion/certificados").json()["data"]
    assert certs and str(certs[0]["codigo"]).startswith("CER-")
    pdf = client.get(f"{P}/formacion/certificados/{certs[0]['codigo']}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    # La formación interna no ve las inscripciones del portal.
    lista = client.get("/api/v1/training/courses", headers=auth(admin_token))
    assert lista.status_code != 200 or cod not in lista.text


def test_autoservicio_horas_resuelta_por_el_equipo(client, db, pm_token, admin_token):
    c, p = _cuenta(db, "Acme Horas", "HOR1")
    cu = _portal(client, db, pm_token, p.id, "horas@cli.example", c.id)
    r = client.post(f"{P}/peticiones", json={"tipo": "horas", "horas": 16})
    assert r.status_code == 200, r.text
    pet = r.json()["data"]
    assert pet["codigo"].startswith("PET-") and pet["estado"] == "pendiente"   # sin administradores: al equipo
    # Sin papel de administrador no da papeles.
    assert client.post(f"{P}/usuarios/papel", json={"usuario": cu.id, "papel": "administrador"}).status_code == 403
    r = client.post(f"{AU}/peticiones/{pet['codigo']}/resolver", headers=auth(pm_token),
                    json={"estado": "hecha", "nota": "Cargadas en su bolsa"})
    assert r.status_code == 200, r.text
    _entrar(client, "horas@cli.example")
    assert "hecha" in str(client.get(f"{P}/peticiones").json()["data"])


def test_integraciones_ssrf_y_clave_de_api(client, db, pm_token):
    from app.services.portal_servicio import comun
    c, p = _cuenta(db, "Acme API", "API1")
    cu = _portal(client, db, pm_token, p.id, "api@cli.example", c.id)
    comun_papel = __import__("app.services.portal_servicio.peticiones", fromlist=["poner_papel"])
    comun_papel.poner_papel(db, "1", c.id, cu.id, comun.PAPEL_ADMIN, False)
    db.commit()
    _entrar(client, "api@cli.example")
    r = client.post(f"{P}/integraciones", json={"tipo": "webhook", "nombre": "Interna",
                                                "url": "http://127.0.0.1:8080/x", "eventos": ["alerta"]})
    assert r.status_code in (400, 422), r.text
    r = client.post(f"{P}/claves-api", json={"nombre": "BI"})
    assert r.status_code == 200, r.text
    secreto, clave = r.json()["data"]["secreto"], r.json()["data"]["clave"]
    client.cookies.clear()
    assert client.get(f"{P}/api/exportar", headers={"X-Api-Key": secreto}).status_code == 200
    assert client.get(f"{P}/api/exportar", headers={"X-Api-Key": "cfp_mala"}).status_code == 401
    _entrar(client, "api@cli.example")
    assert client.delete(f"{P}/claves-api/{clave}").status_code == 200
    client.cookies.clear()
    assert client.get(f"{P}/api/exportar", headers={"X-Api-Key": secreto}).status_code == 401


def test_fuente_nvd_solo_crea_borradores_sin_repetir(db, monkeypatch):
    import json
    from app.models.portal_alertas import AlertaDelPortal
    from app.services.portal_servicio import alertas_fuentes, comun

    class Aj:
        PORTAL_ALERTAS_FUENTES = "nvd"
        PORTAL_ALERTAS_FUENTE_NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
        PORTAL_ALERTAS_FUENTE_CERT_URL = ""
        PORTAL_ALERTAS_CVSS_MINIMO = 7.0
        PORTAL_ALERTAS_FUENTES_HORAS = 6

    datos = {"vulnerabilities": [
        {"cve": {"id": "CVE-2099-0001", "descriptions": [{"lang": "en", "value": "RCE"}],
                 "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 9.8}}]}}},
        {"cve": {"id": "CVE-2099-0002", "descriptions": [{"lang": "en", "value": "Minor"}],
                 "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 3.1}}]}}}]}
    monkeypatch.setattr(comun, "ajustes", lambda db, org: Aj)
    monkeypatch.setattr(alertas_fuentes, "_descargar", lambda url, params=None, db=None: json.dumps(datos).encode())
    assert alertas_fuentes.leer(db, "1") == 1
    assert alertas_fuentes.leer(db, "1") == 0                 # no se repite
    a = db.query(AlertaDelPortal).filter(AlertaDelPortal.fuente_ref == "CVE-2099-0001").one()
    assert a.estado == "borrador" and a.automatica and a.creado_por is None
    assert not db.query(AlertaDelPortal).filter(AlertaDelPortal.fuente_ref == "CVE-2099-0002").count()


def test_almacen_local_limite_por_tipo_y_cuota(monkeypatch):
    from app.core.errores import ErrorDeDominio
    from app.core.config import settings
    from app.services import almacen_local
    monkeypatch.setattr(almacen_local, "limites", lambda: {"video": 1, "otro": 1})
    monkeypatch.setattr(settings, "ALMACEN_LOCAL_CUOTA_MB", 2)
    monkeypatch.setattr(almacen_local, "uso_bytes", lambda refrescar=False: 0)
    with pytest.raises(ErrorDeDominio) as e:
        almacen_local.comprobar(2 * 1024 * 1024, "clip.mp4")
    assert e.value.status_code == 413 and e.value.code == "almacen_local_fichero_grande"
    almacen_local.comprobar(512 * 1024, "nota.txt")                       # cabe
    monkeypatch.setattr(almacen_local, "uso_bytes", lambda refrescar=False: 2 * 1024 * 1024)
    with pytest.raises(ErrorDeDominio) as e:
        almacen_local.comprobar(1024, "nota.txt")
    assert e.value.status_code == 507 and e.value.code == "almacen_local_lleno"


def test_retencion_y_bloqueo_legal_registrados():
    from app.db.bloqueo_legal import RETENCIONES, TIPOS
    for tipo in ("portal_alerta_acuses", "portal_formacion", "portal_formacion_certificados",
                 "portal_doc_comentarios"):
        assert tipo in TIPOS
    assert RETENCIONES["app/services/portal_servicio/alertas.py::purgar_acuses"] == "tipo:portal_alerta_acuses"
