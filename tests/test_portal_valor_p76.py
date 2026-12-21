"""Portal de valor, bloques 1-4 (PENDIENTE 76, migración 330). Ver docs/portal/PORTAL_DE_VALOR.md.

Lo que se mide:
- portada «lo conseguido» con el valor que publica el FDE (sin importes sin `can_view_budget`);
- informe ejecutivo: borrador (plantilla sin IA) → editar → publicar → el cliente lo ve y descarga; enlace firmado
  que deja de valer al retirarlo; destinatarios solo con `can_approve_deliverables`;
- aprobación por el cliente con el motor común (paso `cliente`): firma con huella, decisión con
  `approver_client_user_id`, sin doble voto y sin permiso → 403; un interno no la ve en su bandeja;
- facturas: estado de cobro, previsión por hitos, pago online con el doble de pruebas (y rechazado en producción);
- estado y proyecto en vivo; asistente de la cuenta (por el asistente único, PENDIENTE 91) y propuesta → petición;
- votos: poner y quitar, y alimentan el peso de la necesidad del FDE;
- aislamiento: otra empresa cliente no ve nada; retención de votos con bloqueo legal.
"""
from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import auth

P = "/api/v1/portal/valor"
E = "/api/v1/portal-valor"
CLAVE = "Clave-de-prueba-123!"


def _cuenta(db, nombre="Acme Valor", codigo="VAL1"):
    from app.models.clients import Client
    from app.models.project import Project
    c = Client(organization_id="1", name=nombre, is_active=True)
    db.add(c)
    db.flush()
    p = Project(organization_id="1", code=codigo, name=f"Implantación {nombre}", project_type="consulting",
                status="active", client_id=c.id, budget_hours=100)
    db.add(p)
    db.commit()
    return c, p


def _portal(client, pm_token, pid, email, **permisos):
    r = client.post("/api/v1/portal/clients", headers=auth(pm_token), json={
        "project_ids": [pid], "full_name": "Lucía Cliente", "email": email, "password": CLAVE, **permisos})
    assert r.status_code == 200, r.text
    client.cookies.clear()
    assert client.post("/api/v1/portal/auth/login", json={"email": email, "password": CLAVE}).status_code == 200


def _entrar(client, email):
    client.cookies.clear()
    assert client.post("/api/v1/portal/auth/login", json={"email": email, "password": CLAVE}).status_code == 200


def test_portada_e_informe_ejecutivo(client, db, pm_token):
    from app.models.fde import ValorResultado
    c, p = _cuenta(db)
    db.add(ValorResultado(organization_id="1", client_id=c.id, codigo="VAL-0001", indicador="Tiempo de cierre",
                          unidad="días", valor_partida=10, objetivo=5, estado="conseguido", publicado_en_portal=True,
                          ahorro_anual=12000))
    db.commit()
    _portal(client, pm_token, p.id, "valor1@cli.example")
    d = client.get(f"{P}/portada").json()["data"]
    assert d["indicadores"]["resultados"] == 1 and d["resultados"][0]["indicador"] == "Tiempo de cierre"

    # El equipo prepara, corrige y publica el informe del mes anterior.
    periodo = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    r = client.post(f"{E}/informes", headers=auth(pm_token), json={"client_id": c.id, "periodo": periodo})
    assert r.status_code == 200, r.text
    inf = r.json()["data"]
    assert inf["estado"] == "borrador" and inf["motor"] == "plantilla" and inf["texto"]
    cod = inf["codigo"]
    assert client.put(f"{E}/informes/{cod}/texto", headers=auth(pm_token),
                      json={"texto": "Mes estable."}).json()["data"]["texto"] == "Mes estable."
    _entrar(client, "valor1@cli.example")
    assert client.get(f"{P}/informes").json()["data"] == []          # el borrador no se ve
    assert client.post(f"{E}/informes/{cod}/publicar", headers=auth(pm_token)).json()["data"]["estado"] == "publicado"
    _entrar(client, "valor1@cli.example")
    assert [i["codigo"] for i in client.get(f"{P}/informes").json()["data"]] == [cod]
    pdf = client.get(f"{P}/informes/{cod}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    # Enlace firmado: vale publicado, deja de valer retirado.
    from app.models.portal_valor import InformeEjecutivo
    from app.services.portal_valor import informes
    fila = db.query(InformeEjecutivo).filter(InformeEjecutivo.codigo == cod).first()
    token = informes.enlace(db, fila).split("token=")[1]
    client.cookies.clear()
    assert client.get(f"{P}/informe-firmado", params={"token": token}).status_code == 200
    assert client.post(f"{E}/informes/{cod}/retirar", headers=auth(pm_token)).status_code == 200
    client.cookies.clear()
    assert client.get(f"{P}/informe-firmado", params={"token": token}).status_code == 410


def test_destinatarios_solo_con_permiso(client, db, pm_token):
    _c, p = _cuenta(db, "Dest", "DST1")
    _portal(client, pm_token, p.id, "dest@cli.example", can_approve_deliverables=False)
    r = client.post(f"{P}/informes/destinatarios", json={"email": "ceo@cli.example"})
    assert r.status_code == 403 and r.json()["code"] == "portal_sin_permiso"


def test_aprobacion_con_firma_por_el_motor_comun(client, db, pm_token, dev_token):
    from app.models.billing_reports import ApprovalDecision, ApprovalRequest
    c, p = _cuenta(db, "Firma", "FIR1")
    r = client.post(f"{E}/aprobaciones", headers=auth(pm_token), json={
        "client_id": c.id, "proyecto": "FIR1", "tipo": "cambio_alcance", "titulo": "Ampliar el alcance",
        "importe": "4500.00", "moneda": "EUR"})
    assert r.status_code == 200, r.text
    cod = r.json()["data"]["codigo"]
    # Un interno no la tiene en su bandeja (el paso es del cliente).
    pendientes = client.get("/api/v1/approvals/requests/pending-my-action", headers=auth(dev_token)).json()
    assert cod not in str(pendientes)

    _portal(client, pm_token, p.id, "firma@cli.example")
    lista = client.get(f"{P}/aprobaciones").json()["data"]
    assert lista[0]["codigo"] == cod and lista[0]["puede_decidir"]
    sin_firma = client.post(f"{P}/aprobaciones/{cod}/decision", json={"decision": "aprobar", "nombre": "",
                                                                      "acepto": True})
    assert sin_firma.status_code == 422
    r = client.post(f"{P}/aprobaciones/{cod}/decision", json={
        "decision": "aprobar", "nombre": "Lucía Cliente", "cargo": "Directora", "acepto": True})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["estado"] == "aprobada" and len(d["firma"]["sha256"]) == 64 and "ip" not in d["firma"]
    req = db.query(ApprovalRequest).filter(ApprovalRequest.entity_type == "portal_aprobacion").first()
    db.refresh(req)
    assert req.status == "approved"
    dec = db.query(ApprovalDecision).filter(ApprovalDecision.request_id == req.id).one()
    assert dec.approver_id is None and dec.approver_client_user_id
    # Ya decidida: no se vota otra vez.
    assert client.post(f"{P}/aprobaciones/{cod}/decision", json={
        "decision": "rechazar", "nombre": "Lucía Cliente", "acepto": True}).status_code == 409


def test_aprobar_sin_permiso_403(client, db, pm_token):
    c, p = _cuenta(db, "SinPerm", "SPR1")
    cod = client.post(f"{E}/aprobaciones", headers=auth(pm_token), json={
        "client_id": c.id, "tipo": "hito", "titulo": "Hito 1"}).json()["data"]["codigo"]
    _portal(client, pm_token, p.id, "sinperm@cli.example", can_approve_deliverables=False)
    r = client.post(f"{P}/aprobaciones/{cod}/decision", json={"decision": "aprobar", "nombre": "X Y", "acepto": True})
    assert r.status_code == 403


def test_facturas_cobro_prevision_y_pago_de_pruebas(client, db, pm_token, monkeypatch):
    from app.models.billing_reports import Invoice
    from app.models.financial import ProjectMilestone
    c, p = _cuenta(db, "Pagos", "PAG1")
    hoy = date.today()
    db.add_all([
        Invoice(number="F-1", project_id=p.id, client_id=c.id, organization_id="1", issue_date=hoy - timedelta(60),
                due_date=hoy - timedelta(30), status="sent", total=100, currency="EUR"),
        Invoice(number="F-2", project_id=p.id, client_id=c.id, organization_id="1", issue_date=hoy,
                due_date=hoy + timedelta(30), status="sent", total=50, currency="EUR"),
        Invoice(number="F-0", project_id=p.id, client_id=c.id, organization_id="1", issue_date=hoy,
                status="draft", total=999, currency="EUR"),
        ProjectMilestone(organization_id="1", project_id=p.id, name="Go-live", due_date=hoy + timedelta(40),
                         billing_amount=2000, billing_status="pending"),
    ])
    db.commit()
    from app.services.settings_service import set_runtime_value
    set_runtime_value(db, "portal_valor", "PORTAL_PASARELA_DE_PAGO", "doble", "1")
    _portal(client, pm_token, p.id, "pagos@cli.example")
    d = client.get(f"{P}/facturas").json()["data"]
    assert {f["numero"]: f["cobro"] for f in d["facturas"]} == {"F-1": "vencida", "F-2": "pendiente"}
    assert d["prevision"][0]["hito"] == "Go-live" and d["pago_online"] is True
    assert client.get(f"{P}/facturas/pdf", params={"numero": "F-2"}).content[:4] == b"%PDF"
    pago = client.post(f"{P}/facturas/pagar", params={"numero": "F-2"}).json()["data"]
    assert pago["pasarela"] == "doble" and pago["codigo"] in pago["url"]
    assert client.post(f"{P}/pagos/{pago['codigo']}/confirmar").json()["data"]["estado"] == "completado"
    db.expire_all()
    f2 = db.query(Invoice).filter(Invoice.number == "F-2").one()
    assert str(getattr(f2.status, "value", f2.status)) == "paid"
    from app.models.cobros import Cobro  # el pago apunta su cobro como la pasarela real (P74)
    cobro = db.query(Cobro).filter(Cobro.invoice_id == f2.id).one()
    assert cobro.medio == "pasarela" and cobro.referencia == pago["codigo"] and cobro.importe == f2.total
    # En producción el doble no existe: sin pago online.
    from app.core.config import settings
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert client.post(f"{P}/facturas/pagar", params={"numero": "F-1"}).status_code == 501


def test_estado_proyecto_asistente_y_votos(client, db, pm_token):
    from app.models.client_portal import FeatureRequest
    from app.models.pipeline import Risk
    c, p = _cuenta(db, "Vivo", "VIV1")
    db.add(Risk(organization_id="1", project_id=p.id, code="RSK-001", title="Interno: proveedor lento",
                probability="high", impact="major", visible_en_portal=True,
                descripcion_cliente="Posible retraso de dos semanas en la integración"))
    fr = FeatureRequest(organization_id="1", project_id=p.id, code="FR-001", title="Exportar a Excel",
                        description="Exportar informes")
    db.add(fr)
    db.commit()
    _portal(client, pm_token, p.id, "vivo@cli.example")
    est = client.get(f"{P}/estado")
    assert est.status_code == 200, est.text
    viv = client.get(f"{P}/proyecto").json()["data"]
    riesgos = viv["proyectos"][0]["riesgos"]
    assert riesgos[0]["descripcion"].startswith("Posible retraso") and "Interno" not in str(riesgos)
    # Asistente sin IA: tarjetas de datos, sin texto inventado.
    a = client.post("/api/v1/portal/asistente", json={"mensaje": "¿Cuántas incidencias llevamos?"}).json()["data"]  # PENDIENTE 91: asistente único
    assert a["motor"] == "reglas" and a["respuesta"] is None and "cuenta_incidencias" in a["datos"]
    # Votos.
    v = client.post(f"{P}/votaciones/FR-001/voto").json()["data"]
    assert v == {"codigo": "FR-001", "votos": 1, "mio": True}
    assert client.get(f"{P}/votaciones").json()["data"][0]["votos"] == 1
    from app.services.fde.campo import peso
    assert peso("media", {"x"}, ({}, 0.0), 1, 0.02)["valor"] > peso("media", {"x"}, ({}, 0.0))["valor"]
    assert client.post(f"{P}/votaciones/FR-001/voto").json()["data"]["mio"] is False


def test_ficha_de_la_peticion_votada(client, db, pm_token):
    """La ficha trae la explicación entera y la respuesta del equipo; horas y coste solo para quien la pidió."""
    from app.models.client_portal import FeatureRequest
    _c, p = _cuenta(db, "Ficha", "FIC1")
    db.add(FeatureRequest(organization_id="1", project_id=p.id, code="FR-009", title="Exportar a Excel",
                          description="Explicación larga " * 40, business_justification="Ahorra horas al cierre",
                          affected_area="Informes", pm_response="Lo hacemos en el sprint 4",
                          estimated_delivery_weeks=3, estimated_hours=24, estimated_cost=1800))
    db.commit()
    _portal(client, pm_token, p.id, "ficha@cli.example")
    r = client.get(f"{P}/votaciones/FR-009")
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert len(d["descripcion"]) > 400 and d["justificacion"] == "Ahorra horas al cierre"
    assert d["respuesta"] == "Lo hacemos en el sprint 4" and d["semanas_estimadas"] == 3
    assert d["propia"] is False and d["horas_estimadas"] is None and d["coste_estimado"] is None
    assert "client_id" not in d and "id" not in d
    assert client.get(f"{P}/votaciones/FR-404").status_code == 404


def test_asistente_propone_y_confirma_peticion(client, db, pm_token, monkeypatch):
    """PENDIENTE 91: el asistente de la cuenta va por el asistente único del portal (`/portal/asistente`)."""
    import json as _json
    from app.services.portal_valor import asistente
    from app.services.service_desk import asistente_del_portal_ia
    _c, p = _cuenta(db, "Asis", "ASI1")
    # PENDIENTE 93: una sola llamada a la IA (elige herramientas, propone la petición y escribe la frase).
    respuestas = iter([_json.dumps({"herramientas": [{"nombre": "cuenta_valor", "args": {}}],
                                    "peticion": {"titulo": "Informe por sede", "descripcion": "Desglose"},
                                    "respuesta": "Te propongo la petición y te enseño vuestros resultados."})])
    monkeypatch.setattr(asistente, "_ia", lambda *a, **k: next(respuestas))
    monkeypatch.setattr(asistente_del_portal_ia, "_llamar_ia", lambda *a, **k: None)
    _portal(client, pm_token, p.id, "asis@cli.example", can_request_changes=True)
    d = client.post("/api/v1/portal/asistente", json={"mensaje": "Quiero un informe por sede"}).json()["data"]
    assert d["motor"] == "ia" and d["respuesta"] and d["propuesta"]["titulo"] == "Informe por sede"
    assert d["propuesta"]["tipo"] == "peticion"
    r = client.post(f"/api/v1/portal/asistente/acciones/{d['propuesta']['accion']}/confirmar")
    assert r.status_code == 200, r.text
    assert r.json()["data"]["codigo"].startswith("FR-")
    assert client.post(f"{P}/asistente", json={"mensaje": "x"}).status_code in (404, 405)   # la ruta antigua ya no está


def test_aislamiento_entre_empresas_cliente(client, db, pm_token):
    c1, p1 = _cuenta(db, "Uno", "UNO1")
    _c2, p2 = _cuenta(db, "Dos", "DOS1")
    cod = client.post(f"{E}/aprobaciones", headers=auth(pm_token), json={
        "client_id": c1.id, "tipo": "acta", "titulo": "Acta de la reunión"}).json()["data"]["codigo"]
    _portal(client, pm_token, p2.id, "dos@cli.example")
    assert client.get(f"{P}/aprobaciones").json()["data"] == []
    assert client.post(f"{P}/aprobaciones/{cod}/decision", json={
        "decision": "aprobar", "nombre": "Intruso X", "acepto": True}).status_code == 404


def test_retencion_de_votos_respeta_el_bloqueo_legal(client, db, pm_token):
    from app.models.client_portal import ClientUser, FeatureRequest
    from app.models.governance import LegalHold
    from app.models.portal_valor import VotoDelPortal
    from app.services.portal_valor import votos
    from app.services.settings_service import set_runtime_value
    c, p = _cuenta(db, "Ret", "RET1")
    _portal(client, pm_token, p.id, "ret@cli.example")
    cu = db.query(ClientUser).filter(ClientUser.email == "ret@cli.example").one()
    frs = [FeatureRequest(organization_id="1", project_id=p.id, code=f"FR-R{i}", title=f"P{i}", description="d")
           for i in range(2)]
    db.add_all(frs)
    db.flush()
    viejo = votos.comun.ahora() - timedelta(days=4000)
    for f in frs:
        db.add(VotoDelPortal(organization_id="1", client_id=c.id, feature_request_id=f.id, client_user_id=cu.id,
                             created_at=viejo))
    db.add(LegalHold(organization_id="1", case_reference="Litigio", entity="portal_votos",
                     field="feature_request_id", value=frs[0].id, is_active=True))
    db.commit()
    set_runtime_value(db, "portal_valor", "PORTAL_VOTOS_RETENCION_DIAS", 30, "1")
    assert votos.purgar(db, "1") == 1
    db.commit()
    assert db.query(VotoDelPortal).count() == 1
