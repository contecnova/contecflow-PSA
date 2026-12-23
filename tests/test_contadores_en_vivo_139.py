"""PENDIENTE 139 (22-12-2026): los contadores de la barra superior llegan por WebSocket en vez de sondearse.

`app/services/contadores_en_vivo.py` mira lo que escribe cada transacción y, al confirmarse, manda a cada persona
afectada `{"type": "contadores", "claves": [...]}`. Aquí se comprueba a quién y con qué claves (sin socket: se
intercepta el envío), que una transacción deshecha no avisa y que es un mensaje por persona con las claves juntas.
"""
from __future__ import annotations

import uuid

import pytest

ORG = "1"


@pytest.fixture()
def enviados(monkeypatch):
    lista: list = []
    import app.services.contadores_en_vivo  # noqa: F401  (registra el oyente; en la app lo cargan main y worker)
    import app.services.notifications as n
    monkeypatch.setattr(n, "_push_ws_notification", lambda uid, carga: lista.append((uid, carga)))
    return lista


def _contadores(enviados) -> dict:
    return {uid: carga["claves"] for uid, carga in enviados if carga.get("type") == "contadores"}


def test_mencion_y_aviso_en_un_mensaje(db, enviados):
    from app.models.enterprise import Notification
    from app.models.epics import Mention
    db.add(Mention(id=str(uuid.uuid4()), organization_id=ORG, mentioned_user="admin-test-id", entity_type="task",
                   entity_id="t-139"))
    db.add(Notification(id=str(uuid.uuid4()), organization_id=ORG, user_id="admin-test-id", title="Hola"))
    db.commit()
    assert _contadores(enviados) == {"admin-test-id": ["avisos", "menciones"]}


def test_deshacer_no_avisa(db, enviados):
    from app.models.epics import Mention
    db.add(Mention(id=str(uuid.uuid4()), organization_id=ORG, mentioned_user="admin-test-id", entity_type="task",
                   entity_id="t-139b"))
    db.flush()
    db.rollback()
    assert _contadores(enviados) == {}


def test_alerta_de_empresa_a_quien_ve_alertas(db, enviados):
    from app.models.alert import Alert
    from app.models.user import User
    db.add(Alert(id=str(uuid.uuid4()), organization_id=ORG, title="Alerta 139"))
    db.commit()
    recibe = _contadores(enviados)
    admins = {u for (u,) in db.query(User.id).filter(User.role == "admin", User.is_active.is_(True)).all()}
    assert admins and admins <= set(recibe)
    assert all(claves == ["alertas"] for claves in recibe.values())


def test_aviso_de_aprobacion_mueve_las_aprobaciones(db, enviados):
    from app.models.enterprise import Notification, NotificationType
    db.add(Notification(id=str(uuid.uuid4()), organization_id=ORG, user_id="admin-test-id", title="Aprueba",
                        type=NotificationType.approval_requested))
    db.commit()
    assert _contadores(enviados) == {"admin-test-id": ["aprobaciones", "avisos"]}


def test_lo_que_no_es_contador_no_avisa(db, enviados):
    from app.models.project import Project, ProjectStatus
    db.add(Project(id="p-139", code="P-139", name="Sin contador", status=ProjectStatus.active,
                   project_type="consulting", organization_id=ORG))
    db.commit()
    assert _contadores(enviados) == {}
