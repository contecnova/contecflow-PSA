"""PENDIENTE 117: ninguna tarea sin tope, ninguna perdida al morir el worker y lo pesado en su cola."""
from pathlib import Path

from app.core.config import settings
from app.worker import TAREAS_DE_DOCUMENTOS, TAREAS_PESADAS, celery_app

RAIZ = Path(__file__).resolve().parents[1]


def test_toda_tarea_tiene_tope_y_se_confirma_al_terminar():
    c = celery_app.conf
    assert c.task_time_limit == settings.CELERY_TAREA_LIMITE_S
    assert c.task_soft_time_limit < c.task_time_limit
    assert c.task_acks_late and c.task_reject_on_worker_lost
    assert c.worker_prefetch_multiplier == 1
    assert c.task_ignore_result


def test_visibilidad_del_broker_supera_el_tope_mas_largo():
    largo = max(settings.CELERY_TAREA_LIMITE_S, settings.CELERY_TAREA_PESADA_LIMITE_S,
                settings.CELERY_AGENT_TASK_TIME_LIMIT)
    assert celery_app.conf.broker_transport_options["visibility_timeout"] > largo


def test_las_pesadas_existen_van_a_su_cola_y_tienen_tope_largo():
    registradas = set(celery_app.tasks)
    rutas = celery_app.conf.task_routes
    for t in TAREAS_PESADAS:
        assert t in registradas, t
        assert rutas[t]["queue"] == settings.CELERY_COLA_PESADAS
        assert celery_app.conf.task_annotations[t]["time_limit"] == settings.CELERY_TAREA_PESADA_LIMITE_S
    for t in TAREAS_DE_DOCUMENTOS:
        assert celery_app.conf.task_annotations[t]["time_limit"] == settings.CELERY_TAREA_PESADA_LIMITE_S


def test_algun_worker_consume_cada_cola():
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert "worker-pesadas:" in compose and "CELERY_COLA_PESADAS:-pesadas" in compose
    for f in ("setup.sh", "setup.bat"):
        assert "-Q celery,documentos,pesadas" in (RAIZ / f).read_text(encoding="utf-8"), f
