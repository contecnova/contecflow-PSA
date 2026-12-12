"""Mide la experiencia en el navegador real, pantalla a pantalla (PENDIENTE 72).

Entra como en los E2E (`tests_e2e/conftest.py`: mismo login y elección de empresa del superadmin) y, por cada ruta,
abre la pantalla en frío dentro de la sesión y apunta:

- `main_ms`: hasta que se ve el `<main>` con contenido (lo que la persona percibe como «ya está»);
- `lcp_ms`: Largest Contentful Paint (PerformanceObserver);
- `api`: peticiones a `/api/` lanzadas al abrir, con su p50/p95/máx (tiempo de respuesta medido por el navegador);
- `kb`: bytes transferidos (con caché, casi 0); `js_n`/`js_kb`: ficheros y KB de JavaScript (comprimidos);
- `tbt_ms`: bloqueo del hilo principal (suma de lo que pasa de 50 ms en cada tarea larga) y cuántas tareas largas;
- las 3 peticiones más lentas.

Con `--cascada` imprime además, por pantalla, la cascada de recursos (inicio y fin en ms desde la navegación, KB y
recurso) y la marca del `<main>` con contenido: lo que hay a la izquierda de esa marca es lo que retrasa el pintado.

Uso (con la pila arriba; variables como los E2E):
    BASE_URL=http://localhost:8080 ADMIN_USER=admin ADMIN_PASS=... E2E_ORG=contecflow-demo \
      python scripts/medir_experiencia.py [--repeticiones 3] [--json salida.json] [rutas...]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tests_e2e"))

RUTAS = ["/", "/tasks", "/projects", "/inbox", "/imputar", "/approvals", "/expenses", "/absences", "/documents",
         "/clients", "/calendar", "/informes", "/metricas", "/cmdb", "/notebook", "/settings"]

_JS_LCP = """() => new Promise(r => { let v = 0;
  try { new PerformanceObserver(l => { for (const e of l.getEntries()) v = e.startTime; })
          .observe({type: 'largest-contentful-paint', buffered: true}); } catch (e) {}
  setTimeout(() => r(v), 50); })"""
_JS_RECURSOS = """() => performance.getEntriesByType('resource').map(e => ({u: e.name, t: e.initiatorType,
  d: e.duration, b: e.transferSize, c: e.encodedBodySize, s: e.startTime}))"""
# Tareas largas (>50 ms) del hilo principal desde la navegación: su exceso sobre 50 ms es el bloqueo (TBT).
_JS_INICIO = """() => { window.__largas = []; try { new PerformanceObserver(l => { for (const e of l.getEntries())
  window.__largas.push(e.duration); }).observe({type: 'longtask', buffered: true}); } catch (e) {} }"""


def _pct(datos: list[float], p: float) -> float:
    if not datos:
        return 0.0
    datos = sorted(datos)
    return datos[min(len(datos) - 1, int(round(p * (len(datos) - 1))))]


def _cascada(recursos: list[dict], main_nav: float) -> list[str]:
    """Recursos ordenados por inicio, con la marca del `<main>` con contenido intercalada."""
    filas, marcado = [], False
    for r in sorted(recursos, key=lambda r: r["s"]):
        if not marcado and r["s"] > main_nav:
            filas.append(f"{round(main_nav):6} ───── <main> con contenido ─────")
            marcado = True
        url = r["u"].split("//", 1)[-1].split("/", 1)[-1][:90]
        filas.append(f'{round(r["s"]):6} → {round(r["s"] + r["d"]):6}  {round((r["c"] or 0) / 1024):5} KB  {url}')
    if not marcado:
        filas.append(f"{round(main_nav):6} ───── <main> con contenido ─────")
    return filas


def medir_ruta(contexto, base: str, ruta: str) -> dict:
    page = contexto.new_page()
    try:
        page.add_init_script(_JS_INICIO)
        inicio = time.perf_counter()
        page.goto(base + ruta, wait_until="domcontentloaded")
        page.locator("main").first.wait_for(state="visible", timeout=30000)
        # «Con contenido»: el <main> ya no está vacío ni solo con el esqueleto de carga.
        page.wait_for_function("() => { const m = document.querySelector('main');"
                               " return m && m.innerText.trim().length > 20 && !m.querySelector('[aria-busy=\"true\"]'); }",
                               timeout=30000)
        main_ms = (time.perf_counter() - inicio) * 1000
        main_nav = page.evaluate("() => performance.now()")
        page.wait_for_load_state("networkidle", timeout=30000)
        lcp = page.evaluate(_JS_LCP)
        recursos = page.evaluate(_JS_RECURSOS)
        largas = page.evaluate("() => window.__largas || []")
        api = [r for r in recursos if "/api/" in r["u"]]
        tiempos = [r["d"] for r in api]
        lentas = sorted(api, key=lambda r: -r["d"])[:3]
        return {"ruta": ruta, "main_ms": round(main_ms), "lcp_ms": round(lcp), "api": len(api),
                "api_p50": round(_pct(tiempos, .5)), "api_p95": round(_pct(tiempos, .95)),
                "api_max": round(max(tiempos, default=0)),
                "kb": round(sum(r["b"] or 0 for r in recursos) / 1024),
                "js_kb": round(sum(r["c"] or 0 for r in recursos if r["u"].split("?")[0].endswith(".js")) / 1024),
                "js_n": sum(1 for r in recursos if r["u"].split("?")[0].endswith(".js")),
                "tbt_ms": round(sum(max(0, d - 50) for d in largas)), "largas": len(largas),
                "lentas": [f'{round(r["d"])} ms {r["u"].split("/api/", 1)[-1][:70]}' for r in lentas],
                "cascada": _cascada(recursos, main_nav)}
    except Exception as exc:  # noqa: BLE001 - la pantalla que no carga es un resultado, no un fallo del medidor
        return {"ruta": ruta, "error": f"{type(exc).__name__}: {str(exc)[:160]}"}
    finally:
        page.close()


def main() -> int:
    from playwright.sync_api import sync_playwright

    import conftest as e2e  # login y elección de empresa, los mismos que los E2E

    ap = argparse.ArgumentParser()
    ap.add_argument("rutas", nargs="*", default=RUTAS)
    ap.add_argument("--repeticiones", type=int, default=3)
    ap.add_argument("--json")
    ap.add_argument("--cascada", action="store_true", help="imprime la cascada de recursos de la última toma")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # la consola de Windows (cp1252) no tiene «→»
    with sync_playwright() as p:
        nav = p.chromium.launch()
        ctx = nav.new_context(viewport={"width": 1280, "height": 800}, locale="es-ES")
        pag = ctx.new_page()
        if not e2e._try_login(pag):
            print("No se pudo entrar (ADMIN_USER/ADMIN_PASS/BASE_URL)")
            return 2
        e2e._elegir_empresa_si_superadmin(pag)
        pag.close()
        filas = []
        for ruta in args.rutas:
            tomas = [medir_ruta(ctx, e2e.BASE_URL, ruta) for _ in range(args.repeticiones)]
            buenas = [t for t in tomas if "error" not in t]
            if not buenas:
                filas.append(tomas[0])
                print(f"{ruta:22} ERROR {tomas[0]['error']}")
                continue
            fila = {k: (round(statistics.median(t[k] for t in buenas)) if isinstance(buenas[0][k], (int, float))
                        else buenas[-1][k]) for k in buenas[0]}
            fila["ruta"] = ruta
            filas.append(fila)
            print(f"{ruta:22} main {fila['main_ms']:5} ms  LCP {fila['lcp_ms']:5} ms  api {fila['api']:3} "
                  f"p50 {fila['api_p50']:4} p95 {fila['api_p95']:5} máx {fila['api_max']:5}  "
                  f"{fila['kb']:5} KB (js {fila['js_kb']})  | {'; '.join(fila['lentas'])}", flush=True)
            if args.cascada:
                print("\n".join("    " + c for c in fila["cascada"]), flush=True)
        nav.close()
    if args.json:
        Path(args.json).write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
