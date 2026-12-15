"""Defectos encontrados al repasar el UAT (15-12-2026): escala de riesgos, firma y casillas de la wiki."""
from app.models.documents import Document
from app.models.esign import ESignEnvelope, ESignStatus
from app.services import esign_service
from app.services.risk_scoring import IMPACT_SCORE, PROB_SCORE, risk_level, risk_score
from tests.conftest import auth
from tests.test_epics_delete import _create_wiki_space

WIKI = "/api/v1/epics/wiki"


def test_la_matriz_de_riesgos_usa_la_escala_que_puntua_los_riesgos(client, dev_token):
    r = client.get("/api/v1/risks/all/scale", headers=auth(dev_token))
    assert r.status_code == 200, r.text
    escala = r.json()["data"]
    assert escala == {p: {i: risk_level(risk_score(p, i)) for i in IMPACT_SCORE} for p in PROB_SCORE}
    assert escala["very_low"]["critical"] == "low" and escala["very_high"]["critical"] == "critical"


def test_el_resumen_de_firma_cuenta_solo_lo_que_se_ve_en_la_lista(client, db, dev_token):
    db.add(Document(id="doc-x", organization_id="1", title="Contrato", created_by="admin-test-id"))
    db.flush()
    for n, (autor, estado) in enumerate((("dev-test-id", ESignStatus.sent), ("admin-test-id", ESignStatus.completed))):
        db.add(ESignEnvelope(id=f"sobre-{n}", organization_id="1", document_id="doc-x", created_by_id=autor,
                             subject="Contrato", status=estado))
    db.commit()
    r = client.get("/api/v1/esign/summary/stats", headers=auth(dev_token))
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert (datos["total"], datos["pending"], datos["completed"]) == (1, 1, 0)
    assert esign_service.get_stats(db)["total"] == 2


def test_la_casilla_de_la_wiki_se_guarda_y_no_marca_otra_si_la_pagina_cambio(client, pm_token, dev_token):
    espacio = _create_wiki_space(client, pm_token, slug="casillas")
    pagina = client.post(f"{WIKI}/spaces/{espacio}/pages", headers=auth(pm_token), json={
        "title": "Acta", "slug": "acta",
        "content": [{"type": "paragraph", "content": "Hola"}, {"type": "task_list", "content": "Llamar"}]})
    assert pagina.status_code == 200, pagina.text
    pagina = pagina.json()["data"]
    ruta = f"{WIKI}/pages/{pagina['id']}/task"
    marcar = {"bloque": 1, "texto": "Llamar", "hecha": True}

    assert client.patch(ruta, headers=auth(dev_token), json=marcar).status_code == 403
    assert client.patch(ruta, headers=auth(pm_token), json=marcar).status_code == 200
    leida = client.get(f"{WIKI}/pages/{pagina['id']}", headers=auth(dev_token)).json()["data"]
    assert leida["content"][1]["checked"] is True and "checked" not in leida["content"][0]

    for malo in ({"bloque": 1, "texto": "Otra"}, {"bloque": 0, "texto": "Hola"}, {"bloque": 9, "texto": ""}):
        r = client.patch(ruta, headers=auth(pm_token), json={**malo, "hecha": False})
        assert r.status_code == 409, r.text
    versiones = client.get(f"{WIKI}/pages/{pagina['id']}/versions", headers=auth(pm_token)).json()["items"]
    assert len(versiones) == 1   # marcar no llena el historial
