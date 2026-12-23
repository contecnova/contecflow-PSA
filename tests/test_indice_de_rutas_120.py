"""PENDIENTE 120: coste fijo por petición (índice de rutas por prefijo y middlewares ASGI puros)."""
import hashlib
import inspect
import re
import uuid
from pathlib import Path

from starlette.routing import Match, Router

from app.core.indice_de_rutas import _clave_de_plantilla, candidatas, indice
from app.main import app

RAIZ = Path(__file__).resolve().parents[1]
#: Huella de `Router.app` de Starlette 1.3.1, copiado en `instalar_en_router`. Si Starlette cambia ese método, este
#: test falla: hay que revisar la copia (y entonces actualizar la huella).
HUELLA_ROUTER_APP = "fcc830362c49f85b234bbdd2032f13b624218289e1b6eba54d0124fc4ed10133"


def _scope(path, metodo="GET", tipo="http"):
    return {"type": tipo, "path": path, "method": metodo, "root_path": "", "headers": [], "query_string": b""}


def _resolver(rutas, scope):
    """En una pasada: la primera que casa entera, la primera parcial (405) y la ÚLTIMA entera (slowapi)."""
    primera = parcial = ultima = None
    for ruta in rutas:
        m, _ = ruta.matches(scope)
        if m == Match.FULL:
            primera = primera or ruta
            if hasattr(ruta, "endpoint"):
                ultima = ruta.endpoint
        elif m == Match.PARTIAL and parcial is None:
            parcial = ruta
    return primera, parcial, ultima


def test_la_copia_de_router_app_es_de_esta_version_de_starlette():
    actual = hashlib.sha256(inspect.getsource(Router.app).encode()).hexdigest()
    assert actual == HUELLA_ROUTER_APP


def test_clave_de_plantilla():
    assert _clave_de_plantilla("/api/v1/tasks/{id}") == ("api", "v1", "tasks")
    assert _clave_de_plantilla("/api/v1/tasks") == ("api", "v1", "tasks")
    assert _clave_de_plantilla("/api/v1/ta{x}") is None
    assert _clave_de_plantilla("/health") is None


def test_mismo_resultado_que_recorrer_todas_las_rutas():
    """Una de cada `PASO` rutas de la app (con ids de ejemplo), con y sin barra final: la primera que casa, la
    parcial y la última (slowapi) coinciden recorriendo todo o solo las candidatas. Muestra para que dure segundos
    (recorrer las 3 499 enteras por cada una de las 3 499 son minutos)."""
    PASO = 15
    rutas = app.router.routes
    casos = 0
    for ruta in list(rutas)[::PASO]:
        plantilla = getattr(ruta, "path", None)
        if not isinstance(plantilla, str):
            continue
        muestra = re.sub(r"\{[^}]+\}", lambda m: "a/b" if ":path" in m.group(0) else str(uuid.uuid4()), plantilla)
        for path in {muestra, muestra.rstrip("/") + "/"}:
            s = _scope(path, "GET")
            assert _resolver(rutas, s) == _resolver(candidatas(rutas, s), s), path
            casos += 1
    for path in ("/", "/api", "/api/v1", "/api/v1/", "/api/v1/no-existe/x", "/no-existe", "/health"):
        s = _scope(path, "POST")
        assert _resolver(rutas, s) == _resolver(candidatas(rutas, s), s), path
    assert casos > 200


def test_el_indice_reduce_de_verdad_las_rutas_a_probar():
    ix = indice(app.router.routes)
    mayor = max(len(v) for v in ix.por_clave.values())
    assert mayor < len(app.router.routes) / 4, (mayor, len(app.router.routes))
    assert len(ix.siempre) < 200


def test_el_router_de_la_app_usa_el_indice_y_responde_igual(client):
    assert app.router.middleware_stack.__func__.__module__ == "app.core.indice_de_rutas"
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/no-existe-120").status_code == 404


def test_main_sin_base_http_middleware():
    """Cada `BaseHTTPMiddleware` (o `@app.middleware("http")`) añade una tarea y un canal de memoria por petición."""
    fuente = (RAIZ / "app" / "main.py").read_text(encoding="utf-8")
    assert '@app.middleware("http")' not in fuente
    assert "(BaseHTTPMiddleware)" not in fuente
