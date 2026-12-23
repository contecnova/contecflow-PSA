"""Prueba de carga reproducible (PENDIENTE 104, 22-12-2026).

Mide la API con varias personas a la vez: peticiones por segundo, p50/p95/p99, errores y rechazos ordenados (503 del
control de admisión), por nivel de concurrencia y por ruta. La configuración (rutas con su peso, proporción de
escrituras, niveles, umbrales) está en `docs/rendimiento/carga.json`; si un nivel no cumple los umbrales sale con
código 1.

Dos modos:

    # 1) Aislada: PostgreSQL y Redis PROPIOS (contenedores de usar y tirar), migrada, rol RLS y datos de volumen
    #    (`scripts/datos_de_volumen.py`). Nunca toca la base del `.env`.
    python scripts/prueba_de_carga.py preparar
    python scripts/prueba_de_carga.py medir [--workers 4] [--niveles 1 10 30 60] [--segundos 40] [--json salida.json]
    python scripts/prueba_de_carga.py limpiar

    # 2) Contra una instalación que ya existe (staging), solo lectura salvo que se pida:
    CARGA_USUARIO=... CARGA_CLAVE=... CARGA_EMPRESA=... \
      python scripts/prueba_de_carga.py contra https://staging.ejemplo.com [--escritura] [--niveles ...]

En Windows con Docker Desktop los tiempos absolutos salen peores que en Linux (red virtual y CPU compartida): la cifra
que vale para dimensionar es la de Linux (PENDIENTE 127). Ver docs/RENDIMIENTO.md («Prueba de carga»).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "docs" / "rendimiento" / "carga.json"
ESTADO = RAIZ / ".carga_estado.json"


def cargar_config(ruta: Path = CONFIG) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


# ── Parte pura (probada en tests/test_prueba_de_carga_104.py) ───────────────────────────────────────────────────

def percentiles(latencias: list[float]) -> dict:
    """p50/p95/p99/máx en ms, redondeados."""
    if not latencias:
        return {"p50": 0, "p95": 0, "p99": 0, "max": 0}
    if len(latencias) < 3:
        m = max(latencias)
        return {"p50": round(statistics.median(latencias)), "p95": round(m), "p99": round(m), "max": round(m)}
    q = statistics.quantiles(latencias, n=100, method="inclusive")
    return {"p50": round(q[49]), "p95": round(q[94]), "p99": round(q[98]), "max": round(max(latencias))}


def clasificar(codigo: int | str) -> str:
    """ok (2xx/3xx), rechazo (503 ordenado), cliente (4xx: la prueba está mal hecha) o error (5xx o red)."""
    if isinstance(codigo, int):
        if codigo < 400:
            return "ok"
        if codigo == 503:
            return "rechazo"
        if codigo < 500:
            return "cliente"
    return "error"


def evaluar(nivel: dict, umbrales: dict) -> list[str]:
    """Lo que el nivel incumple (lista vacía si cumple)."""
    fallos = []
    total = max(nivel["peticiones"], 1)
    if nivel["p95"] > umbrales["p95_ms"]:
        fallos.append(f"p95 {nivel['p95']} ms > {umbrales['p95_ms']}")
    if nivel["p99"] > umbrales["p99_ms"]:
        fallos.append(f"p99 {nivel['p99']} ms > {umbrales['p99_ms']}")
    pct_error = 100 * (nivel["errores"] + nivel["cliente"]) / total
    if pct_error > umbrales["errores_pct"]:
        fallos.append(f"errores {pct_error:.2f} % > {umbrales['errores_pct']} %")
    pct_rechazo = 100 * nivel["rechazos"] / total
    if pct_rechazo > umbrales["rechazados_503_pct"]:
        fallos.append(f"rechazos 503 {pct_rechazo:.2f} % > {umbrales['rechazados_503_pct']} %")
    return fallos


def elegir_ruta(rnd: random.Random, lectura: list[dict]) -> str:
    return rnd.choices([r["ruta"] for r in lectura], weights=[r["peso"] for r in lectura])[0]


# ── Carga ─────────────────────────────────────────────────────────────────────────────────────────────────────

async def _un_nivel(base: str, cookies: dict, cabeceras: dict, n: int, segundos: int, cfg: dict,
                    tareas: list[str], escribir: bool) -> dict:
    import httpx
    lat: list[float] = []
    por_ruta: dict[str, list[float]] = {}
    cuenta = {"ok": 0, "rechazo": 0, "cliente": 0, "error": 0}
    codigos: dict[str, int] = {}
    fin = time.perf_counter() + segundos
    limites = httpx.Limits(max_connections=n + 5, max_keepalive_connections=n + 5)
    proporcion = cfg["escritura"]["proporcion"] if (escribir and tareas) else 0.0

    async with httpx.AsyncClient(base_url=base, cookies=cookies, headers=cabeceras, timeout=60, limits=limites) as c:
        async def persona(i: int) -> None:
            rnd = random.Random(i)
            while time.perf_counter() < fin:
                es_escritura = rnd.random() < proporcion
                ruta = (f"/api/v1/tasks/{rnd.choice(tareas)}/comments" if es_escritura
                        else elegir_ruta(rnd, cfg["lectura"]))
                t = time.perf_counter()
                try:
                    r = (await c.post(ruta, json={"content": cfg["escritura"]["comentario"]}) if es_escritura
                         else await c.get(ruta))
                    codigo: int | str = r.status_code
                except Exception as exc:  # noqa: BLE001 — un fallo de red cuenta como error de la prueba
                    codigo = type(exc).__name__
                ms = (time.perf_counter() - t) * 1000
                cuenta[clasificar(codigo)] += 1
                codigos[str(codigo)] = codigos.get(str(codigo), 0) + 1
                lat.append(ms)
                clave = "POST comentario" if es_escritura else ruta.split("?")[0].replace("/api/v1", "")
                por_ruta.setdefault(clave, []).append(ms)

        t0 = time.perf_counter()
        await asyncio.gather(*(persona(i) for i in range(n)))
        duracion = time.perf_counter() - t0

    return {"concurrentes": n, "peticiones": len(lat), "rps": round(len(lat) / duracion, 1), **percentiles(lat),
            "errores": cuenta["error"], "cliente": cuenta["cliente"], "rechazos": cuenta["rechazo"],
            "codigos": codigos,
            "por_ruta": {k: {"n": len(v), **percentiles(v)} for k, v in sorted(por_ruta.items())}}


def _cabeceras(cookies: dict) -> dict:
    """Lo que manda el navegador en una escritura: el token CSRF y su `Origin` (23-12-2026: sin `Origin` la defensa
    CSRF rechazaba cada comentario con 403 y la prueba contaba ~10 % de errores que no eran de la aplicación)."""
    origen = os.environ.get("CARGA_ORIGEN")
    if not origen:
        from app.core.config import settings
        origen = (settings.ALLOWED_ORIGINS or [""])[0]
    return {"X-CSRF-Token": cookies.get("csrf_token", ""), "Origin": origen}


def _tareas_de(cliente, cfg: dict) -> list[str]:
    r = cliente.get(cfg["escritura"]["ruta_tareas"])
    if r.status_code != 200:
        return []
    return [t["id"] for t in (r.json().get("items") or []) if t.get("id")]


def ejecutar(base: str, cookies: dict, cabeceras: dict, cfg: dict, niveles: list[int], segundos: int,
             escribir: bool, tareas: list[str]) -> tuple[list[dict], list[str]]:
    resultados, incumplidos = [], []
    for n in niveles:
        nivel = asyncio.run(_un_nivel(base, cookies, cabeceras, n, segundos, cfg, tareas, escribir))
        fallos = evaluar(nivel, cfg["umbrales"])
        nivel["cumple"] = not fallos
        nivel["incumple"] = fallos
        resultados.append(nivel)
        print(f"{n:>4} a la vez: {nivel['rps']:>7} pet/s  p50 {nivel['p50']:>6}  p95 {nivel['p95']:>6}  "
              f"p99 {nivel['p99']:>6} ms  errores {nivel['errores']}  4xx {nivel['cliente']}  "
              f"503 {nivel['rechazos']}  {'OK' if not fallos else 'NO CUMPLE: ' + '; '.join(fallos)}", flush=True)
        incumplidos += [f"{n} a la vez: {f}" for f in fallos]
    return resultados, incumplidos


# ── Entorno aislado ───────────────────────────────────────────────────────────────────────────────────────────

def _dv():
    sys.path.insert(0, str(RAIZ / "scripts"))
    import datos_de_volumen as dv
    dv.ESTADO = RAIZ / ".carga_dv.json"
    return dv


def _comprobar_aislada(dv, estado: dict, cfg: dict) -> None:
    """Nunca la base ni el Redis del `.env`: solo los puertos propios de la prueba."""
    e = cfg["entorno_aislado"]
    u = dv._urls(estado)
    for clave in ("dueno", "app"):
        if f"127.0.0.1:{e['puerto_postgres']}" not in u[clave]:
            raise SystemExit(f"destino inesperado para {clave}: no es la base propia de la prueba")
    if f"127.0.0.1:{e['puerto_redis']}" not in u["redis"]:
        raise SystemExit("destino inesperado para Redis: no es el propio de la prueba")


def preparar(cfg: dict) -> None:
    dv = _dv()
    e = cfg["entorno_aislado"]
    estado = dv.levantar({"entorno": e})
    _comprobar_aislada(dv, estado, cfg)
    ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    dv.migrar(estado)
    dv.rol_de_aplicacion(estado)
    r = subprocess.run([sys.executable, "scripts/datos_de_volumen.py", "sembrar", "--empresas", str(e["empresas"]),
                        "--escala", str(e["escala"])], cwd=str(RAIZ), env=dv._entorno(estado), text=True,
                       encoding="utf-8", errors="replace", check=False)
    if r.returncode != 0:
        raise SystemExit("la siembra falló")
    dv._psql(estado, "VACUUM ANALYZE")
    print("preparada: `python scripts/prueba_de_carga.py medir`", flush=True)


def _arrancar(dv, estado: dict, puerto: int, workers: int, registro: Path) -> subprocess.Popen:
    import httpx
    u = dv._urls(estado)
    entorno = dv._entorno(estado, VIGIA_BUCLE_ACTIVO="0", ENABLE_APSCHEDULER="0", ENABLE_CELERY_BEAT="0",
                          CACHE_COMPARTIDA_ACTIVA="1", RATE_LIMIT_DEFAULT="1000000/minute", LOG_LEVEL="WARNING")
    entorno["DATABASE_URL"] = u["app"]          # rol sin privilegios: RLS como en producción
    entorno["DATABASE_MIGRATIONS_URL"] = ""     # nunca la del .env
    salida = open(registro, "w", encoding="utf-8")  # noqa: SIM115 — vive lo que el proceso
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port",
                             str(puerto), "--workers", str(workers), "--no-access-log"],
                            cwd=str(RAIZ), env=entorno, stdout=salida, stderr=subprocess.STDOUT)
    for _ in range(300):
        if proc.poll() is not None:
            raise SystemExit(f"la API terminó al arrancar (código {proc.returncode}); ver {registro}")
        try:
            if httpx.get(f"http://127.0.0.1:{puerto}/health", timeout=2).status_code < 500:
                return proc
        except httpx.HTTPError:
            pass
        time.sleep(1)
    _parar(proc)
    raise SystemExit(f"la API no respondió en 300 s; ver {registro}")


def _parar(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False)  # noqa: S607 — taskkill del sistema
    else:
        proc.terminate()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()


def medir(cfg: dict, niveles: list[int], segundos: int, workers: int, salida: Path | None) -> int:
    import httpx
    dv = _dv()
    if not ESTADO.exists():
        raise SystemExit("primero `python scripts/prueba_de_carga.py preparar`")
    estado = json.loads(ESTADO.read_text(encoding="utf-8"))
    _comprobar_aislada(dv, estado, cfg)
    e = cfg["entorno_aislado"]
    proc = _arrancar(dv, estado, e["puerto_api"], workers, RAIZ / ".carga_api.log")
    try:
        base = f"http://127.0.0.1:{e['puerto_api']}"
        with httpx.Client(base_url=base, timeout=60) as c:
            dv._entrar(c, e["persona"], dv.CLAVE_ADMIN)
            for r in cfg["lectura"]:  # calentar
                c.get(r["ruta"])
            tareas = _tareas_de(c, cfg)
            cookies = dict(c.cookies)
        resultados, incumplidos = ejecutar(base, cookies, _cabeceras(cookies), cfg,
                                           niveles, segundos, True, tareas)
    finally:
        _parar(proc)
    return _informe(resultados, incumplidos, {"modo": "aislada", "workers": workers}, salida)


def contra(cfg: dict, base: str, niveles: list[int], segundos: int, escribir: bool, salida: Path | None) -> int:
    import httpx
    usuario, clave = os.environ.get("CARGA_USUARIO"), os.environ.get("CARGA_CLAVE")
    if not usuario or not clave:
        raise SystemExit("faltan CARGA_USUARIO y CARGA_CLAVE")
    dv = _dv()
    with httpx.Client(base_url=base, timeout=60) as c:
        dv._entrar(c, {"usuario": usuario, "empresa": os.environ.get("CARGA_EMPRESA")}, clave)
        tareas = _tareas_de(c, cfg) if escribir else []
        cookies = dict(c.cookies)
    resultados, incumplidos = ejecutar(base, cookies, _cabeceras(cookies), cfg,
                                       niveles, segundos, escribir, tareas)
    return _informe(resultados, incumplidos, {"modo": "contra", "escritura": escribir}, salida)


def _informe(resultados: list[dict], incumplidos: list[str], meta: dict, salida: Path | None) -> int:
    if salida:
        salida.write_text(json.dumps({**meta, "niveles": resultados}, ensure_ascii=False, indent=1), encoding="utf-8")
    if incumplidos:
        print("NO CUMPLE:\n  " + "\n  ".join(incumplidos))
        return 1
    print("cumple los umbrales de docs/rendimiento/carga.json")
    return 0


def limpiar(cfg: dict) -> None:
    _dv().limpiar_contenedores({"entorno": cfg["entorno_aislado"]})
    ESTADO.unlink(missing_ok=True)


def main(argv: list[str]) -> int:
    cfg = cargar_config()
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="orden", required=True)
    sub.add_parser("preparar")
    sub.add_parser("limpiar")
    for nombre in ("medir", "contra"):
        s = sub.add_parser(nombre)
        if nombre == "contra":
            s.add_argument("base")
            s.add_argument("--escritura", action="store_true", help="incluye comentarios en tareas (escribe datos)")
        else:
            s.add_argument("--workers", type=int, default=1)
        s.add_argument("--niveles", type=int, nargs="+", default=cfg["niveles"])
        s.add_argument("--segundos", type=int, default=cfg["segundos_por_nivel"])
        s.add_argument("--json", type=Path)
    a = p.parse_args(argv)
    if a.orden == "preparar":
        preparar(cfg)
        return 0
    if a.orden == "limpiar":
        limpiar(cfg)
        return 0
    if a.orden == "medir":
        return medir(cfg, a.niveles, a.segundos, a.workers, a.json)
    return contra(cfg, a.base, a.niveles, a.segundos, a.escritura, a.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
