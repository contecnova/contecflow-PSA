"""Una sola colaboración de paneles (D4, 30-11-2026).

Sustituye a `tests/test_bi_dashboard_collab.py`, que probaba la colaboración duplicada
`/bi/collab/*` (borrada). Lo único que tenía y la que queda no eran las reacciones: aquí se
prueban sobre `/bi/collaboration/*`, con la misma clave de `app_settings` de antes.
"""
import json
from pathlib import Path

from tests.conftest import auth

RAIZ = Path(__file__).resolve().parents[1]


def _comentario(client, token, texto="react to me"):
    r = client.post("/api/v1/bi/collaboration/comments", headers=auth(token),
                    json={"dashboard_key": "dash-r", "widget_id": "w1", "message": texto})
    assert r.status_code == 200, r.text
    return r.json()["data"]["comment"]["id"]


def test_reaccion_se_pone_y_se_quita(client, admin_token):
    cid = _comentario(client, admin_token)
    r = client.post("/api/v1/bi/collaboration/reactions", headers=auth(admin_token),
                    json={"target_id": cid, "target_type": "comment", "emoji": "👍"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["action"] == "added" and r.json()["data"]["count"] == 1

    listado = client.get("/api/v1/bi/collaboration/reactions", headers=auth(admin_token),
                         params={"target_id": cid, "target_type": "comment"})
    assert listado.status_code == 200
    assert [x["emoji"] for x in listado.json()["items"]] == ["👍"]

    r = client.post("/api/v1/bi/collaboration/reactions", headers=auth(admin_token),
                    json={"target_id": cid, "target_type": "comment", "emoji": "👍"})
    assert r.json()["data"]["action"] == "removed" and r.json()["data"]["count"] == 0


def test_los_comentarios_traen_sus_reacciones(client, admin_token):
    cid = _comentario(client, admin_token, "con reacción")
    client.post("/api/v1/bi/collaboration/reactions", headers=auth(admin_token),
                json={"target_id": cid, "target_type": "comment", "emoji": "👍"})
    r = client.get("/api/v1/bi/collaboration/comments", headers=auth(admin_token),
                   params={"dashboard_key": "dash-r"})
    assert r.status_code == 200
    item = next(c for c in r.json()["items"] if c["id"] == cid)
    assert item["reactions"] == [{"emoji": "👍", "count": 1, "mine": True}]


def test_tipo_de_objetivo_no_valido_es_422(client, admin_token):
    r = client.post("/api/v1/bi/collaboration/reactions", headers=auth(admin_token),
                    json={"target_id": "x", "target_type": "otro", "emoji": "👍"})
    assert r.status_code == 422


def test_misma_clave_y_forma_que_la_duplicada(db):
    """Sin migración: la clave y la forma del JSON son las de `bi_dashboard_collab_service`."""
    from app.models.settings import AppSetting
    from app.services import bi_collaboration_service as svc
    from tests.conftest import organizaciones

    organizaciones(db, "org-reac")
    db.add(AppSetting(key="bi.collab.reactions", organization_id="org-reac", value=json.dumps({
        "comment:c1:👍": {"target_id": "c1", "target_type": "comment", "emoji": "👍", "users": ["u1"], "count": 1},
    })))
    db.commit()
    assert svc.REACTIONS_KEY == "bi.collab.reactions"
    assert svc.list_reactions(db, organization_id="org-reac", target_id="c1", target_type="comment")[0]["users"] == ["u1"]
    hecho = svc.toggle_reaction(db, organization_id="org-reac", target_id="c1", target_type="comment",
                                user_id="u2", emoji="👍")
    assert hecho["count"] == 2


def test_reacciones_exigen_sesion(client):
    assert client.get("/api/v1/bi/collaboration/reactions", params={"target_id": "x"}).status_code == 401


def test_no_queda_la_colaboracion_duplicada(client, admin_token):
    assert not (RAIZ / "app/services/bi_dashboard_collab_service.py").exists()
    assert not (RAIZ / "app/api/v1/endpoints/bi_dashboard_collab.py").exists()
    assert client.get("/api/v1/bi/collab/comments", headers=auth(admin_token)).status_code == 404
