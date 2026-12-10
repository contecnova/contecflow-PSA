"""PENDIENTE 67 (10-12-2026): la API ya no se queda parada — bucle de eventos bloqueado.

Medido en el Docker local: uvicorn 0.54 mata un worker cuando no contesta su latido en
`timeout_worker_healthcheck` s (5 por defecto). El latido lo contesta un HILO del worker, así que
solo lo pierde un proceso que retiene el GIL: un `time.sleep`/una consulta síncrona en el bucle
lo SUELTAN (latencia para todas las peticiones de ese worker, pero no la muerte); una recolección
completa del GC sobre los ~4,5 millones de objetos de la aplicación lo RETIENE (1,5-2 s medidos
en reposo). Estos tests cubren los tres arreglos:

1. el planificador de mensajes programados ya no hace consultas en el bucle (reproducción: una
   consulta que tarda 0,6 s —p. ej. esperando el bloqueo de una migración— congelaba el bucle);
2. `gc.freeze()` tras el arranque: la recolección completa deja de recorrer lo cargado al arrancar;
3. el vigía del bucle registra cualquier bloqueo futuro con la pila de quien lo causa;

y el vigilante estático: ninguna `async def` de `app/` llama a la sesión síncrona directamente.
"""
from __future__ import annotations

import ast
import asyncio
import gc
import logging
import pathlib
import time

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]


async def _retraso_maximo_mientras(coro, intervalo: float = 0.02) -> float:
    """Ejecuta `coro` y mide, con un latido en el mismo bucle, el mayor retraso del bucle (s)."""
    peor = 0.0
    fin = asyncio.Event()

    async def _latido():
        nonlocal peor
        bucle = asyncio.get_running_loop()
        while not fin.is_set():
            antes = bucle.time()
            await asyncio.sleep(intervalo)
            peor = max(peor, bucle.time() - antes - intervalo)

    tarea = asyncio.create_task(_latido())
    await asyncio.sleep(intervalo * 2)   # el latido ya corre
    try:
        await coro
    finally:
        fin.set()
        await tarea
    return peor


# ── 1. Reproducción: el planificador de mensajes programados bloqueaba el bucle ──────────────────

class _ConsultaLenta:
    """`db.query(...).filter(...).all()` que tarda como una consulta esperando un bloqueo de la BD."""

    def __init__(self, espera: float):
        self._espera = espera

    def filter(self, *a, **k):
        return self

    def all(self):
        time.sleep(self._espera)   # suelta el GIL, igual que psycopg2 esperando a PostgreSQL
        return []


class _SesionLenta:
    def __init__(self, espera: float):
        self.info: dict = {}
        self._espera = espera
        self.cerrada = False

    def get_bind(self):
        class _Dialecto:
            name = "postgresql"

        class _Motor:
            dialect = _Dialecto()
        return _Motor()

    def query(self, *a, **k):
        return _ConsultaLenta(self._espera)

    def close(self):
        self.cerrada = True


def test_el_planificador_de_mensajes_programados_no_bloquea_el_bucle(monkeypatch):
    """Antes: `_tick` corría `db.query(...).all()` en el bucle de eventos cada 30 s en cada worker;
    con la base bloqueada (la migración del 10-12) el bucle entero se paraba lo que durase la espera.
    Medido con este test antes del arreglo: retraso del bucle 0,60 s con una consulta de 0,6 s."""
    from app.db import session as modulo_sesion
    from app.services.collaboration import _scheduler

    sesiones: list[_SesionLenta] = []

    def _fabrica():
        s = _SesionLenta(0.6)
        sesiones.append(s)
        return s

    monkeypatch.setattr(modulo_sesion, "SessionLocal", _fabrica)
    retraso = asyncio.run(_retraso_maximo_mientras(_scheduler._tick()))
    assert sesiones and sesiones[0].cerrada, "la sesión del planificador se cierra siempre"
    assert retraso < 0.3, f"el bucle se quedó parado {retraso:.2f} s durante la consulta del planificador"


# ── 2. GC: la recolección completa ya no recorre lo cargado al arrancar ────────────────────────────

def test_congelar_el_monton_quita_la_pausa_del_gc():
    """Mecanismo medido en el Docker: `gc.collect()` completo 1,48 s con la app importada; tras
    `gc.freeze()` 0,000 s, y 0,055 s con 600.000 objetos nuevos. Aquí, con un montón de prueba."""
    from app.core import vigia_del_bucle as vigia

    montón = [{"i": i, "l": [i]} for i in range(400_000)]   # objetos rastreados por el GC
    try:
        t = time.perf_counter()
        gc.collect()
        antes = time.perf_counter() - t
        resumen = vigia.congelar_montón()
        try:
            t = time.perf_counter()
            gc.collect()
            despues = time.perf_counter() - t
            assert resumen["congelados"] >= 800_000
            assert despues < antes / 3, f"tras congelar: {despues:.3f} s; antes: {antes:.3f} s"
        finally:
            gc.unfreeze()
    finally:
        del montón


def test_el_arranque_congela_el_monton_y_arma_el_vigia_fuera_de_pruebas():
    """El arranque de la API (lifespan) llama a las dos cosas, y no en la suite de pruebas."""
    import inspect
    import app.main as main

    fuente = inspect.getsource(main._arrancar_vigia_del_bucle)
    assert "congelar_montón" in fuente and "arrancar" in fuente and "_is_testing" in fuente
    assert "_arrancar_vigia_del_bucle(_is_testing)" in inspect.getsource(main.lifespan)
    assert "_vigia_del_bucle.parar()" in inspect.getsource(main.lifespan)


# ── 3. Detector permanente: el vigía del bucle registra el bloqueo con su pila ─────────────────────

def _bloqueo_de_prueba_que_para_el_bucle(segundos: float) -> None:
    time.sleep(segundos)


def test_el_vigia_registra_el_bloqueo_con_la_pila_de_quien_lo_causa(caplog):
    from app.core import vigia_del_bucle as vigia

    async def _escenario():
        v = vigia.VigiaDelBucle(umbral_s=0.2, intervalo_s=0.05, volcado_s=0.0, gc_umbral_s=0.0)
        v.arrancar()
        try:
            await asyncio.sleep(0.15)
            _bloqueo_de_prueba_que_para_el_bucle(0.6)
            await asyncio.sleep(0.2)
        finally:
            v.parar()
        return v

    with caplog.at_level(logging.WARNING, logger="app.core.vigia_del_bucle"):
        v = asyncio.run(_escenario())
    avisos = [r.getMessage() for r in caplog.records if r.name == "app.core.vigia_del_bucle"]
    assert any("bucle de eventos bloqueado" in a and "_bloqueo_de_prueba_que_para_el_bucle" in a
               for a in avisos), avisos
    assert any("bucle de eventos recuperado" in a for a in avisos), avisos
    assert v.peor_retraso_s >= 0.5


def test_el_vigia_no_avisa_con_el_bucle_sano(caplog):
    from app.core import vigia_del_bucle as vigia

    async def _escenario():
        v = vigia.VigiaDelBucle(umbral_s=0.5, intervalo_s=0.05, volcado_s=0.0, gc_umbral_s=0.0)
        v.arrancar()
        try:
            await asyncio.sleep(0.4)
        finally:
            v.parar()

    with caplog.at_level(logging.WARNING, logger="app.core.vigia_del_bucle"):
        asyncio.run(_escenario())
    assert not [r for r in caplog.records if r.name == "app.core.vigia_del_bucle"]


def test_el_vigia_avisa_de_las_pausas_largas_del_gc(caplog):
    from app.core import vigia_del_bucle as vigia

    v = vigia.VigiaDelBucle(umbral_s=1.0, intervalo_s=0.05, volcado_s=0.0, gc_umbral_s=0.000001)
    v._enganchar_gc()
    try:
        with caplog.at_level(logging.WARNING, logger="app.core.vigia_del_bucle"):
            gc.collect()
    finally:
        v._soltar_gc()
    assert any("pausa del recolector" in r.getMessage() for r in caplog.records), caplog.text


def test_el_vigia_lee_sus_umbrales_de_los_ajustes():
    from app.core.config import settings
    from app.core import vigia_del_bucle as vigia

    v = vigia.VigiaDelBucle.desde_ajustes()
    assert v.umbral_s == settings.VIGIA_BUCLE_UMBRAL_S
    assert v.intervalo_s == settings.VIGIA_BUCLE_INTERVALO_S
    assert v.volcado_s == settings.VIGIA_BUCLE_VOLCADO_S
    assert v.gc_umbral_s == settings.VIGIA_GC_UMBRAL_S
    ejemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
    for var in ("VIGIA_BUCLE_ACTIVO", "VIGIA_BUCLE_UMBRAL_S", "VIGIA_BUCLE_INTERVALO_S",
                "VIGIA_BUCLE_VOLCADO_S", "VIGIA_GC_UMBRAL_S", "GC_CONGELAR_TRAS_ARRANQUE",
                "API_TIMEOUT_LATIDO_WORKER"):
        assert f"{var}=" in ejemplo, var


def test_compose_da_margen_al_latido_de_los_workers():
    """El volcado del vigía tiene que llegar ANTES de que uvicorn mate al worker; y el arranque de un
    worker (60-100 s medidos importando la app) no puede caer por el latido de 5 s (05:30:18)."""
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert '--timeout-worker-healthcheck "${API_TIMEOUT_LATIDO_WORKER:-' in compose
    from app.core.config import settings
    import re
    defecto = int(re.search(r"API_TIMEOUT_LATIDO_WORKER:-(\d+)", compose).group(1))
    assert settings.VIGIA_BUCLE_VOLCADO_S < defecto


# ── Vigilante: ninguna `async def` de app/ llama a la sesión síncrona directamente ─────────────────

#: Métodos de `Session` que van a la base (o pueden ir: `get`, `refresh`, autoflush de `add`).
_METODOS_DE_SESION = {"query", "execute", "commit", "flush", "add", "add_all", "get", "scalar",
                      "scalars", "refresh", "delete", "rollback", "merge"}
#: Nombres con los que el código llama a una sesión síncrona.
_NOMBRES_DE_SESION = {"db", "session", "sesion", "db_session"}


def _llamadas_sincronas_a_la_sesion(arbol: ast.AST):
    for fn in ast.walk(arbol):
        if not isinstance(fn, ast.AsyncFunctionDef):
            continue
        pendientes = list(fn.body)
        while pendientes:
            nodo = pendientes.pop()
            # Lo que está dentro de una función o lambda anidada corre donde la lleven (run_db).
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                continue
            if (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute)
                    and isinstance(nodo.func.value, ast.Name) and nodo.func.value.id in _NOMBRES_DE_SESION
                    and nodo.func.attr in _METODOS_DE_SESION):
                yield fn.name, nodo.lineno, f"{nodo.func.value.id}.{nodo.func.attr}"
            pendientes.extend(ast.iter_child_nodes(nodo))


def test_vigilante_ninguna_async_def_llama_a_la_sesion_sincrona():
    """Una consulta síncrona dentro de `async def` para el bucle de eventos de TODO el worker.
    Se pasa al pool de hilos con `run_db`/`run_db_y_soltar` (app/core/async_db.py) o se declara
    la ruta con `def`. Medido al crearlo (10-12-2026): 6 llamadas, todas en el planificador de
    mensajes programados; 0 tras el arreglo."""
    hallazgos = []
    for fichero in sorted((RAIZ / "app").rglob("*.py")):
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        for funcion, linea, llamada in _llamadas_sincronas_a_la_sesion(arbol):
            hallazgos.append(f"{fichero.relative_to(RAIZ)}:{linea} {funcion}() → {llamada}")
    assert not hallazgos, "consultas síncronas en el bucle de eventos:\n" + "\n".join(hallazgos)


def test_el_vigilante_detecta_el_patron_y_respeta_run_db():
    """El detector no da falsos negativos con el patrón ni falsos positivos con `run_db(lambda: ...)`."""
    malo = ast.parse("async def f(db):\n    return db.query(X).all()\n")
    bueno = ast.parse("async def f(db):\n    return await run_db(lambda: db.query(X).all())\n"
                      "async def g(db):\n    def _h():\n        db.commit()\n    await run_db(_h)\n")
    assert list(_llamadas_sincronas_a_la_sesion(malo)) == [("f", 2, "db.query")]
    assert list(_llamadas_sincronas_a_la_sesion(bueno)) == []


#: Funciones SÍNCRONAS a las que una `async def` puede pasar la sesión sin `run_db`, con su motivo.
_RECIBEN_LA_SESION_SIN_IR_A_LA_BASE = {
    "declarar_sistema": "solo escribe `session.info` (app/db/contexto_de_tenant.py)",
    "_declarar_sistema": "alias de declarar_sistema",
    "publicar_contexto_de_tenant": "solo escribe `session.info` con atributos ya cargados (app/db/session.py)",
    "_ConexionColab": "constructor: guarda la sesión; sus consultas van por run_db_y_soltar (collaboration/ws.py)",
    "_poll_and_send": "es `async def`: crea la corrutina para `asyncio.create_task`; consulta con _en_sesion",
    "_poll_and_send_client": "ídem",
}


def _llamadas_que_pasan_la_sesion_sin_hilo(arbol: ast.AST):
    """En `async def`: llamada NO esperada (`await`) que recibe la sesión y no va por run_db."""
    for fn in ast.walk(arbol):
        if not isinstance(fn, ast.AsyncFunctionDef):
            continue
        esperadas = {id(n.value) for n in ast.walk(fn) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)}
        pendientes = list(fn.body)
        while pendientes:
            nodo = pendientes.pop()
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                continue
            if isinstance(nodo, ast.Call) and id(nodo) not in esperadas:
                nombre = ast.unparse(nodo.func)
                if nombre in {"run_db", "run_db_y_soltar", "run_in_threadpool", "asyncio.to_thread"}:
                    continue   # lo que recibe corre en el pool de hilos
                argumentos = list(nodo.args) + [k.value for k in nodo.keywords]
                if (any(isinstance(a, ast.Name) and a.id in _NOMBRES_DE_SESION for a in argumentos)
                        and nombre.split(".")[-1] not in _RECIBEN_LA_SESION_SIN_IR_A_LA_BASE):
                    yield fn.name, nodo.lineno, nombre
            pendientes.extend(ast.iter_child_nodes(nodo))


def test_vigilante_ninguna_async_def_pasa_la_sesion_a_codigo_sincrono():
    """Segunda forma del mismo bloqueo: `servicio(db, ...)` sin `await` dentro de `async def` ejecuta
    las consultas del servicio en el bucle. Medido al crearlo: 4 (el planificador: `con_empresa`, `_notify_recipients`,
    `search_engine.index`, `_serialize_message`); 0 tras el arreglo."""
    hallazgos = []
    for fichero in sorted((RAIZ / "app").rglob("*.py")):
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        for funcion, linea, llamada in _llamadas_que_pasan_la_sesion_sin_hilo(arbol):
            hallazgos.append(f"{fichero.relative_to(RAIZ)}:{linea} {funcion}() → {llamada}(db…)")
    assert not hallazgos, "código síncrono con la sesión dentro del bucle de eventos:\n" + "\n".join(hallazgos)


def test_el_segundo_vigilante_detecta_el_patron():
    malo = ast.parse("async def f(db):\n    return servicio(db, 1)\n")
    bueno = ast.parse("async def f(db):\n    declarar_sistema(db, 'x')\n    await run_db(servicio, db, 1)\n"
                      "    return await asincrono(db)\n")
    assert list(_llamadas_que_pasan_la_sesion_sin_hilo(malo)) == [("f", 2, "servicio")]
    assert list(_llamadas_que_pasan_la_sesion_sin_hilo(bueno)) == []


def test_las_rutas_async_con_get_db_solo_usan_la_sesion_en_el_pool_de_hilos():
    """Auditoría 55 (A1 §3) dejó «aceptadas» 24 rutas `async def` con `Depends(get_db)`. Medido el
    10-12-2026 por AST: 17 usan la sesión solo dentro de `run_db`; 7 (m365 ×6, calendario de
    colaboración) se la pasan a funciones `async` que consultan con `run_db` (`get_graph_token`,
    `_webhook_de_teams`, `eventos_de_calendario`). Ninguna consulta en el bucle. Este test lo fija:
    en una ruta así, la sesión solo puede aparecer dentro de `run_db(...)`, de una función/lambda
    anidada, o como argumento de una llamada esperada (`await f(db)`, que también vigilan los
    dos vigilantes de arriba)."""
    rutas, fuera = 0, []
    for fichero in sorted((RAIZ / "app").rglob("*.py")):
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        for fn in ast.walk(arbol):
            if not isinstance(fn, ast.AsyncFunctionDef):
                continue
            args = fn.args.args + fn.args.kwonlyargs
            defectos = [None] * (len(fn.args.args) - len(fn.args.defaults)) + fn.args.defaults + fn.args.kw_defaults
            sesiones = {a.arg for a, d in zip(args, defectos) if d is not None and "get_db" in ast.unparse(d)}
            if not sesiones:
                continue
            rutas += 1
            esperadas = {id(n.value) for n in ast.walk(fn) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)}
            pendientes = [(n, False) for n in fn.body]
            while pendientes:
                nodo, seguro = pendientes.pop()
                if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                    continue
                if isinstance(nodo, ast.Call) and (id(nodo) in esperadas or ast.unparse(nodo.func) in
                                                   {"run_db", "run_db_y_soltar", "run_in_threadpool", "asyncio.to_thread"}):
                    seguro = True
                if isinstance(nodo, ast.Name) and nodo.id in sesiones and not seguro:
                    fuera.append(f"{fichero.relative_to(RAIZ)}:{nodo.lineno} {fn.name}")
                pendientes.extend((c, seguro) for c in ast.iter_child_nodes(nodo))
    assert rutas >= 24, rutas
    assert not fuera, "la sesión se usa en el bucle de eventos:\n" + "\n".join(fuera)


@pytest.mark.parametrize("ruta", ["app/core/vigia_del_bucle.py"])
def test_el_vigia_no_importa_nada_pesado(ruta):
    """El vigía corre en cada worker: solo biblioteca estándar."""
    arbol = ast.parse((RAIZ / ruta).read_text(encoding="utf-8"))
    modulos = {a.name.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.Import) for a in n.names}
    modulos |= {n.module.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom) and n.module}
    assert modulos <= {"__future__", "asyncio", "faulthandler", "gc", "logging", "os", "sys", "threading",
                       "time", "traceback", "typing", "app"}, modulos
