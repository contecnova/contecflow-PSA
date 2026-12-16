"""Con la cola caída, las peticiones no esperan (15-12-2026, `app/core/segundo_plano.py`)."""
import pytest
from kombu.exceptions import OperationalError

from app.core import segundo_plano as sp
from app.core.config import settings


def test_tras_un_fallo_no_se_vuelve_a_intentar_hasta_que_pasa_el_plazo(monkeypatch):
    intentos, reloj = [], [100.0]

    class _Caido:
        def send_task(self, nombre, **_):
            intentos.append(nombre)
            raise OperationalError("redis caído")

    monkeypatch.setattr(sp, "_celery", lambda: _Caido())
    monkeypatch.setattr(sp, "_sin_cola_hasta", 0.0)
    monkeypatch.setattr(sp.time, "monotonic", lambda: reloj[0])
    with pytest.raises(OperationalError):
        sp.enviar_tarea("t")
    with pytest.raises(sp.SinCola):
        sp.enviar_tarea("t")
    assert len(intentos) == 1
    reloj[0] += settings.CELERY_SEGUNDOS_SIN_COLA
    with pytest.raises(OperationalError):
        sp.enviar_tarea("t")
    assert len(intentos) == 2


def test_sin_redis_configurado_ni_se_intenta(monkeypatch):
    monkeypatch.setattr(sp, "en_pruebas", lambda: False)
    monkeypatch.setattr(settings, "REDIS_URL", "")
    monkeypatch.setattr(sp, "_celery", lambda: pytest.fail("no debe conectar"))
    with pytest.raises(sp.SinCola):
        sp.enviar_tarea("t")


def test_el_agente_sin_cola_lo_dice_y_no_se_queda_en_cola(db, client, admin_token, monkeypatch):
    from app.models.ai_chat import AIAgentExecution
    from tests.conftest import auth

    def _caida(*_, **__):
        raise sp.SinCola("caída")

    monkeypatch.setattr(sp, "enviar_tarea", _caida)
    r = client.post("/api/v1/ai/agent", headers=auth(admin_token), json={"instruction": "Lista mis proyectos activos"})
    assert r.status_code == 503 and r.json()["code"] == "agente_sin_cola", r.text
    assert [e.status for e in db.query(AIAgentExecution)] == ["failed"]


@pytest.mark.parametrize("backend", ["tfidf", "transformer"])
def test_la_empresa_nueva_empieza_con_el_modelo_del_ajuste(db, monkeypatch, backend):
    from app.models.semantic_engine import SemConfig
    monkeypatch.setattr(settings, "SEMANTIC_EMBEDDINGS_BACKEND", backend)
    cfg = SemConfig(organization_id="1")
    db.add(cfg)
    db.flush()
    assert cfg.local_model_name == (settings.EMBEDDING_MODEL_NAME if backend == "transformer" else "tfidf")
