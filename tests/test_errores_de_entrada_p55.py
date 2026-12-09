"""PENDIENTE 55 [A2]: entradas no válidas que el ZAP autenticado convertía en 500."""
from __future__ import annotations

import asyncio
import json

from tests.conftest import auth


def test_integrity_error_es_409_sin_detalles_de_la_base():
    import sqlite3

    from sqlalchemy.exc import IntegrityError
    from starlette.requests import Request

    from app.main import integridad_de_datos
    peticion = Request({"type": "http", "method": "POST", "path": "/api/v1/x", "headers": [], "query_string": b""})
    r = asyncio.run(integridad_de_datos(peticion, IntegrityError("INSERT INTO t", {}, sqlite3.IntegrityError(
        "FOREIGN KEY constraint failed"))))
    cuerpo = json.loads(r.body)
    assert r.status_code == 409 and cuerpo["code"] == "datos_relacionados_no_validos"
    assert "FOREIGN" not in r.body.decode() and "INSERT" not in r.body.decode()


def test_presencia_y_categoria_desconocidas_son_422(client, admin_token):
    r = client.post("/api/v1/collaboration/presence/me", json={"status": "'\""}, headers=auth(admin_token))
    assert r.status_code == 422, r.text
    r = client.post("/api/v1/skills/catalog", json={"name": "X", "category": "John Doe"}, headers=auth(admin_token))
    assert r.status_code == 422, r.text
    r = client.post("/api/v1/skills/catalog", json={"name": "Python P55", "category": "technical"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text


def test_zona_horaria_absurda_no_es_500(client, admin_token):
    """El ZAP mandó una zona de cientos de caracteres: `ZoneInfo` lanzaba OSError (nombre de fichero largo) → 500."""
    r = client.post("/api/v1/cmdb/sla-calendars", json={"name": "x", "timezone": "A" * 300}, headers=auth(admin_token))
    assert r.status_code in (400, 422), r.text
