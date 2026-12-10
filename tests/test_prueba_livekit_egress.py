"""10-12-2026: prueba de conexión de `livekit_egress` (docs/integraciones/pruebas_de_conexion.md).

Con dobles: sin credenciales completas no llama a nada; con ellas, ListEgress y head_bucket."""
from types import SimpleNamespace

from app.services import integration_test_service as its
from app.services.portal_conversation_service import egress


def _conf(**kw):
    base = dict(api_url="https://lk.ejemplo.test", api_key="k", api_secret="s", s3_bucket="b", s3_region="",
                s3_endpoint="", s3_access_key="a", s3_secret_key="z", s3_prefix="", s3_force_path_style=False)
    base.update(kw)
    return egress.ConfigEgress(**base)


def test_sin_credenciales_no_llama(monkeypatch):
    monkeypatch.setattr(egress, "config", lambda db, org: _conf(api_secret=""))
    monkeypatch.setattr(egress.ClienteEgress, "_llamar", lambda *a: (_ for _ in ()).throw(AssertionError("llamó")))
    r = its._probar_livekit_egress({}, None)
    assert r["ok"] is False and r["code"] == "portal_grabacion_servidor_sin_configurar"


def test_lista_egress_y_bucket(monkeypatch):
    llamadas = []
    monkeypatch.setattr(egress, "config", lambda db, org: _conf())
    monkeypatch.setattr(egress.ClienteEgress, "_llamar",
                        lambda self, m, c: llamadas.append(m) or {"items": [{}, {}]})
    s3 = SimpleNamespace(head_bucket=lambda Bucket: llamadas.append(("head", Bucket)))
    monkeypatch.setattr(egress.ClienteEgress, "_s3", lambda self: s3)
    r = its._probar_livekit_egress({}, None)
    assert r["ok"] is True and r["verificado"] == "credencial_y_uso"
    assert llamadas == ["ListEgress", ("head", "b")]


def test_fallo_del_bucket_no_da_ok(monkeypatch):
    monkeypatch.setattr(egress, "config", lambda db, org: _conf())
    monkeypatch.setattr(egress.ClienteEgress, "_llamar", lambda self, m, c: {})

    def _falla(Bucket):
        raise RuntimeError("403")
    monkeypatch.setattr(egress.ClienteEgress, "_s3", lambda self: SimpleNamespace(head_bucket=_falla))
    r = its._probar_livekit_egress({}, None)
    assert r["ok"] is False and "S3" in r["detail"]
