"""PENDIENTE 24 (06-12-2026): refresco OAuth de las integraciones del chat.

Antes nadie usaba el `refresh_token`: al caducar el `access_token` (1 h en Google y Microsoft 365) el calendario
salía vacío sin avisar. Ahora `_token_vigente` refresca poco antes de caducar (y tras un 401); si el proveedor ya no
lo acepta, la integración queda marcada `requiere_autorizar` y quien la creó recibe UN aviso.
"""
from datetime import timedelta

import pytest

from app.core.timeutil import utcnow


def _integracion(db, nombre: str):
    from app.models.collaboration import CollaborationIntegration, CollaborationWorkspace
    from app.models.user import User
    from app.services.integration_credentials_service import CONEXION_COLABORACION, guardar_secreto_de_conexion
    admin = db.query(User).filter(User.username == "admin").first()
    ws = CollaborationWorkspace(organization_id=admin.organization_id, name=f"WS {nombre}")
    db.add(ws)
    db.flush()
    fila = CollaborationIntegration(organization_id=admin.organization_id, workspace_id=ws.id,
                                    kind="google_calendar", name=nombre, is_enabled=True, config={},
                                    created_by=admin.id, token_expires_at=utcnow() - timedelta(minutes=5))
    db.add(fila)
    db.flush()
    for clave, valor in (("access_token", "viejo"), ("refresh_token", "refresco-1")):
        guardar_secreto_de_conexion(db, proveedor=CONEXION_COLABORACION, conexion_id=fila.id, clave=clave,
                                    valor=valor, organization_id=fila.organization_id)
    db.commit()
    return admin, fila


@pytest.mark.asyncio
async def test_un_token_caducado_se_refresca_y_conserva_el_refresh_token(db, monkeypatch):
    from app.services.collaboration import _integrations_clients as cli
    _admin, fila = _integracion(db, "Refresco OK")
    pedidos = []

    async def refrescar(kind, refresh_token):
        pedidos.append((kind, refresh_token))
        return {"access_token": "nuevo", "expires_in": 3600}   # Google no repite el refresh_token

    monkeypatch.setattr("app.services.collaboration._integrations.refrescar_tokens", refrescar)
    assert await cli._token_vigente(fila) == "nuevo"
    assert pedidos == [("google_calendar", "refresco-1")]
    db.refresh(fila)
    assert cli._token_for(fila) == "nuevo"
    assert cli._token_for(fila, "refresh_token") == "refresco-1"
    assert not cli._caduca_ya(fila)
    # Vigente: no se vuelve a refrescar.
    assert await cli._token_vigente(fila) == "nuevo"
    assert len(pedidos) == 1


@pytest.mark.asyncio
async def test_si_el_proveedor_no_acepta_el_refresco_se_marca_y_se_avisa_una_vez(db, monkeypatch):
    from app.models.enterprise import Notification
    from app.services.collaboration import _integrations_clients as cli
    admin, fila = _integracion(db, "Refresco KO")

    async def rechazar(kind, refresh_token):
        return None

    monkeypatch.setattr("app.services.collaboration._integrations.refrescar_tokens", rechazar)
    antes = db.query(Notification).filter(Notification.user_id == admin.id,
                                          Notification.resource_id == fila.id).count()
    assert await cli._token_vigente(fila) is None
    assert await cli._token_vigente(fila) is None
    db.refresh(fila)
    assert (fila.config or {}).get(cli.MARCA_DE_AUTORIZAR) is True
    despues = db.query(Notification).filter(Notification.user_id == admin.id,
                                            Notification.resource_id == fila.id).count()
    assert despues - antes == 1, "el aviso de volver a autorizar tiene que salir una sola vez"

    # Autorizada otra vez (callback): la marca se quita.
    from app.services.collaboration.admin import guardar_tokens_de_oauth
    guardar_tokens_de_oauth(db, fila.id, {"access_token": "otra", "refresh_token": "r2", "expires_in": 3600},
                            fila.organization_id)
    db.refresh(fila)
    assert cli.MARCA_DE_AUTORIZAR not in (fila.config or {})
