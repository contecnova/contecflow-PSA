"""Ficha de una solicitud de aprobación (`GET /approvals/requests/{id}/detail`, 15-12-2026).

Qué se aprueba, el circuito (quién decidió, quién puede decidir y qué queda), quién la ve y cuántas consultas cuesta.
"""
from tests.conftest import auth
from tests.test_approvals import add_step, create_workflow
from tests.test_bandeja_gastos_horas_ausencias import _bandeja, _gasto_enviado

# Medido el 15-12-2026: 14 (con la sesión). Margen para el paso de las políticas.
MAX_CONSULTAS = 20


def _ficha(client, token, rid, esperado=200):
    r = client.get(f"/api/v1/approvals/requests/{rid}/detail", headers=auth(token))
    assert r.status_code == esperado, r.text
    return r.json().get("data")


def _solicitud_de_gasto_en_dos_pasos(client, admin_token, dev_token):
    wf = create_workflow(client, admin_token, entity_type="expense", is_default=True)
    add_step(client, admin_token, wf["id"], step_order=1, approver_role="admin")
    add_step(client, admin_token, wf["id"], step_order=2, approver_role="pm")
    gid = _gasto_enviado(client, dev_token)
    return next(p for p in _bandeja(client, admin_token) if p["entity_id"] == gid)


def test_la_ficha_dice_que_se_aprueba_y_todo_el_circuito(client, admin_token, dev_token, pm_token, db):
    rid = _solicitud_de_gasto_en_dos_pasos(client, admin_token, dev_token)["id"]

    f = _ficha(client, dev_token, rid)  # quien la pidió
    datos = {d["clave"]: d for d in f["datos"]}
    assert datos["importe"]["valor"] == 42.0 and datos["importe"]["moneda"] == "EUR"
    assert datos["descripcion"]["valor"] == "Taxi aeropuerto" and f["pantalla"] == "/expenses"
    assert [p["estado"] for p in f["circuito"]] == ["en_curso", "pendiente"]
    assert f["circuito"][0]["pueden_decidir"] and f["circuito"][0]["pueden_decidir_total"] >= 1
    assert f["puedo_decidir"] is False and f["paso_actual_desde"]
    assert "id" not in str(f["datos"]).lower().replace("'valor'", "")  # sin identificadores en los datos

    assert _ficha(client, admin_token, rid)["puedo_decidir"] is True
    r = client.post(f"/api/v1/approvals/requests/{rid}/decide", headers=auth(admin_token),
                    json={"decision": "approved", "note": "Conforme"})
    assert r.status_code == 200, r.text

    f = _ficha(client, pm_token, rid)  # el del segundo paso
    paso1, paso2 = f["circuito"]
    assert paso1["estado"] == "aprobado" and paso1["decisiones"][0]["nota"] == "Conforme"
    assert paso1["decisiones"][0]["quien"] and paso1["decisiones"][0]["cuando"]
    assert paso2["estado"] == "en_curso" and f["puedo_decidir"] is True


def test_quien_no_interviene_no_la_ve(client, admin_token, dev_token, hr_token, db):
    rid = _solicitud_de_gasto_en_dos_pasos(client, admin_token, dev_token)["id"]
    _ficha(client, hr_token, rid, esperado=404)
    _ficha(client, dev_token, "no-existe", esperado=404)


def test_la_ficha_cuesta_pocas_consultas(client, admin_token, dev_token, db):
    from sqlalchemy import event
    rid = _solicitud_de_gasto_en_dos_pasos(client, admin_token, dev_token)["id"]
    motor, cuenta = db.get_bind(), {"n": 0}

    def contar(*_):
        cuenta["n"] += 1

    event.listen(motor, "before_cursor_execute", contar)
    try:
        _ficha(client, admin_token, rid)
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert cuenta["n"] <= MAX_CONSULTAS, cuenta["n"]
