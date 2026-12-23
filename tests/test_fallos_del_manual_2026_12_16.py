"""PENDIENTE 82 — fallos que destapó escribir el manual: llamadas del chat en las que no se podía entrar, informes
retirados que no se podían rehacer, el Excel de gastos negado a la plantilla y la demanda que se ejecutaba dos veces."""
import io
from datetime import timedelta

import pytest

from app.core import timeutil
from app.models.collaboration import CollaborationMessage
from app.models.enterprise import Notification
from app.models.user import User
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

C = "/api/v1/collaboration"


@pytest.fixture()
def directo(client, db, admin_token, dev_token):
    client.get(f"{C}/workspace", headers=auth(admin_token))     # crea los bots de la empresa
    dev = db.query(User).filter(User.username == "dev_test").first()
    r = client.post(f"{C}/direct/open", json={"user_id": dev.id}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    return d.get("conversation_id") or d["id"], dev


def _tarjeta(db, call_id):
    db.expire_all()
    return [m.metadata_json for m in db.query(CollaborationMessage).filter(CollaborationMessage.type == "bot")
            if (m.metadata_json or {}).get("card") == "call" and m.metadata_json.get("call_id") == call_id]


def test_la_llamada_se_anuncia_y_se_puede_entrar_hasta_que_acaba(client, db, admin_token, dev_token, directo):
    conv, dev = directo
    call = client.post(f"{C}/calls/start", json={"conversation_id": conv, "kind": "audio"},
                       headers=auth(admin_token)).json()["data"]["call_id"]
    assert _tarjeta(db, call) == [{"card": "call", "call_id": call, "kind": "audio"}]
    avisos = db.query(Notification).filter(Notification.resource_id == call).all()
    assert [(a.user_id, a.action_url) for a in avisos] == [(dev.id, f"/chat/call/{call}?kind=audio")]

    assert client.post(f"{C}/calls/{call}/join", headers=auth(dev_token)).status_code == 200
    client.post(f"{C}/calls/{call}/end", headers=auth(admin_token))
    assert _tarjeta(db, call)[0]["ended"] is True
    r = client.post(f"{C}/calls/{call}/join", headers=auth(dev_token))
    assert r.status_code == 409, r.text


def test_meet_pasa_por_la_misma_puerta(client, db, admin_token, directo):
    from app.services.collaboration.bots import SLASH_HANDLERS
    admin = db.query(User).filter(User.username == "admin").first()
    call = SLASH_HANDLERS["meet"](db, admin, directo[0], "")["call_id"]
    assert len(_tarjeta(db, call)) == 1


def test_un_informe_retirado_se_rehace_como_borrador(client, db, pm_token):
    from tests.test_portal_valor_p76 import E, _cuenta
    c, _p = _cuenta(db)
    periodo = (timeutil.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    crear = lambda: client.post(f"{E}/informes", headers=auth(pm_token), json={"client_id": c.id, "periodo": periodo})  # noqa: E731
    cod = crear().json()["data"]["codigo"]
    client.post(f"{E}/informes/{cod}/publicar", headers=auth(pm_token))
    assert crear().status_code == 409
    client.post(f"{E}/informes/{cod}/retirar", headers=auth(pm_token))
    d = crear().json()["data"]
    assert (d["codigo"], d["estado"]) == (cod, "borrador")


def test_cada_uno_exporta_sus_gastos_y_el_responsable_los_de_todos(client, db, admin_token, dev_token):
    from openpyxl import load_workbook
    for tk, nombre in ((admin_token, "Cena de dirección"), (dev_token, "Taxi de desarrollo")):
        r = client.post("/api/v1/expenses", headers=auth(tk), json={
            "description": nombre, "amount": 20, "category": "travel", "expense_date": "2026-03-15", "currency": "EUR"})
        assert r.status_code in (200, 201), r.text

    def textos(tk):
        r = client.get("/api/v1/expenses/export", headers=auth(tk))
        assert r.status_code == 200, r.text
        hoja = load_workbook(io.BytesIO(r.content)).active
        return " ".join(str(v) for fila in hoja.iter_rows(values_only=True) for v in fila)

    assert "Taxi de desarrollo" in textos(dev_token) and "Cena de dirección" not in textos(dev_token)
    assert "Taxi de desarrollo" in textos(admin_token) and "Cena de dirección" in textos(admin_token)


def test_el_cierre_que_ya_ejecuta_no_deja_ejecutar_otra_vez(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    from app.services.demanda import ejecucion as ej
    monkeypatch.setattr(ej, "flujo_de", lambda req: {"on_close_actions": [{"action": "create_portfolio_proposal"}]})
    monkeypatch.setitem(ej.ACCIONES, "create_portfolio_proposal", lambda *a: "p1")
    monkeypatch.setattr(ej, "registrar", lambda *a, **k: None)
    req = SimpleNamespace(executed_actions=None, result_kind=None, status="approved", code="DEM-1")
    ej.acciones_al_cerrar(SimpleNamespace(begin_nested=nullcontext), req, None, "approved")
    assert req.result_kind == "portfolio"


def test_el_resumen_sin_ia_no_cuenta_ceros_que_no_lo_son():
    """Una métrica sin certificar (None) salía como «0 proyectos en curso»."""
    from app.services.bi_storytelling import _fallback_narrative
    texto = _fallback_narrative({"active_projects": None, "open_tickets": 0, "hours_mtd": 12.5}, "es", "€")
    assert "Proyectos en curso" not in texto and "Tickets abiertos: 0." in texto and "12,5" in texto
    for idioma, frase in (("es", "sin certificar"), ("en", "not been certified"), ("zh", "尚未认证")):
        assert frase in _fallback_narrative({"source": "unavailable"}, idioma, "€")


def test_cada_tipo_de_aprobacion_tiene_nombre():
    """La bandeja enseñaba «portfolio_gate»: cada tipo del motor necesita su texto en los tres idiomas."""
    from pathlib import Path

    from app.services.approval_engine.fuentes import TIPOS
    for idioma in ("es", "en", "zh"):
        textos = Path(f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")
        assert [t for t in TIPOS if f" entity_{t}:" not in textos] == [], idioma
