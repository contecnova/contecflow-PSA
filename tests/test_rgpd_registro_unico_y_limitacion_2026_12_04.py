"""PENDIENTE 7 (04-12-2026, migración 263): un solo registro RGPD y limitación del tratamiento (art. 18).

- `/bi/gdpr/dsr` ya no guarda nada en el bloque `bi.gdpr.dsr` de `AppSetting`: todo va a `gdpr_requests`,
  también el interesado que solo existe en los consentimientos de BI (`subject_ref`).
- `restriction` tiene circuito: al procesarla se abre la limitación, BI la lee como «sin consentimiento»
  mientras dure, y se levanta con motivo.
"""
from app.db.session import sin_filtro_de_tenant
from app.models.cab import GDPRRequest
from app.models.settings import AppSetting
from tests.conftest import auth


def _usuario(client, token):
    filas = client.get("/api/v1/users", headers=auth(token)).json()
    filas = filas.get("items") or filas.get("data") or []
    return filas[-1]["id"]


def test_la_limitacion_se_abre_al_procesar_y_se_levanta(client, admin_token, db):
    sujeto = _usuario(client, admin_token)
    r = client.post("/api/v1/gdpr/requests", headers=auth(admin_token),
                    json={"request_type": "restriction", "subject_user_id": sujeto, "notes": "exactitud impugnada"})
    assert r.status_code == 200, r.text
    rid = r.json()["data"]["id"]
    r = client.post(f"/api/v1/gdpr/requests/{rid}/process", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    vigentes = client.get("/api/v1/gdpr/restrictions", headers=auth(admin_token)).json()["items"]
    assert len(vigentes) == 1 and vigentes[0]["motivo"] == "exactitud impugnada"
    consentimiento = client.get(f"/api/v1/bi/gdpr/consent/{sujeto}", headers=auth(admin_token)).json()["data"]
    assert consentimiento.get("consented") is False and consentimiento.get("restricted") is True
    r = client.post(f"/api/v1/gdpr/restrictions/{vigentes[0]['id']}/lift", headers=auth(admin_token),
                    json={"reason": "rectificado y avisado"})
    assert r.status_code == 200, r.text
    assert client.get("/api/v1/gdpr/restrictions", headers=auth(admin_token)).json()["items"] == []
    r = client.post(f"/api/v1/gdpr/restrictions/{vigentes[0]['id']}/lift", headers=auth(admin_token),
                    json={"reason": "otra vez"})
    assert r.status_code == 409


def test_el_interesado_solo_de_bi_va_al_registro_unico(client, admin_token, db):
    r = client.post("/api/v1/bi/gdpr/dsr", headers=auth(admin_token),
                    json={"subject_id": "visitante-anonimo-42", "request_type": "erasure"})
    assert r.status_code in (200, 201), r.text
    with sin_filtro_de_tenant(db):
        fila = db.query(GDPRRequest).filter(GDPRRequest.subject_ref == "visitante-anonimo-42").one()
        assert db.query(AppSetting).filter(AppSetting.key == "bi.gdpr.dsr").count() == 0
    lista = client.get("/api/v1/gdpr/requests", headers=auth(admin_token)).json()
    filas = lista.get("items") or lista.get("data") or []
    propia = next(x for x in filas if x["id"] == fila.id)
    assert propia["subject_bi"] is True and propia["subject_deleted"] is False
    r = client.post(f"/api/v1/gdpr/requests/{fila.id}/process", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    with sin_filtro_de_tenant(db):
        db.expire_all()
        fila = db.get(GDPRRequest, fila.id)
        assert fila.subject_ref.startswith("[erased:")   # la solicitud solo guarda el seudónimo
