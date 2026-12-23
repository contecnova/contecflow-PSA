"""Base de las pruebas extremo a extremo (docs/uat/README.md, «Pruebas automáticas»).

Solo corren dentro de `python scripts/e2e.py`, que levanta una copia aislada y pasa `E2E_URL` y `E2E_CLAVE`.
Sin ellas, todo se salta: nunca se apunta a la aplicación del usuario.

- `entrar(page, usuario)`: entra por la pantalla de entrada, como una persona.
- `api(usuario)`: cliente HTTP con la sesión de esa persona, para preparar datos o comprobar el resultado.
- `@pytest.mark.uat("UAT-…")`: casos del UAT que comprueba el flujo. Al final se escribe
  `e2e/resultados/ultima_pasada.md` (fuera de git) con cada flujo, sus casos, el resultado y los errores de consola.
"""
from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path

import pytest

from recorrido import CAPTURAS, IDIOMAS, Recorrido

URL = os.environ.get("E2E_URL", "")
CLAVE = os.environ.get("E2E_CLAVE", "")
RESULTADOS = Path(os.environ.get("E2E_RESULTADOS", Path(__file__).parent / "resultados"))

#: Personas de la demo por rol (app/db/seed_parts/core.py), por nombre de usuario: los correos dependen de la
#: instalación (`SEED_USERS_DATA_PATH`, dominio de la empresa) y el nombre no. Las que faltan se crean en el flujo.
USUARIOS = {
    "superadmin": "admin",
    # El superadmin con la empresa de la demo ya elegida (sin elegirla, el servidor contesta 409 a todo lo de empresa).
    "direccion": "admin",
    "pm": "ana.torres",
    "pm2": "carlos.ruiz",
    "hr": "rrhh",
    "employee": "luis.vega",
    "employee2": "diego.mora",
}

#: Empresa donde el sembrado crea a las personas de arriba (además existe la empresa por defecto, vacía).
EMPRESA_DE_LA_DEMO = "contecflow-demo"

_filas: list[dict] = []


def pytest_collection_modifyitems(config, items):
    if not URL:
        salto = pytest.mark.skip(reason="solo con `python scripts/e2e.py` (copia aislada)")
        for it in items:
            it.add_marker(salto)
        return
    if EN_MOVIL:   # las capturas del manual son de escritorio: en el teléfono no se repiten
        salto = pytest.mark.skip(reason="recorrido del manual: solo en escritorio")
        for it in items:
            if it.path.name.startswith("test_2"):
                it.add_marker(salto)


@pytest.fixture(scope="session")
def base_url() -> str:
    return URL


#: Pantalla de la pasada (PENDIENTE 143, 22-12-2026): escritorio (1440×900) o, con `python scripts/e2e.py --movil`
#: (`E2E_PANTALLA=movil`), un teléfono de 360×740 con pantalla táctil. Los flujos son los mismos; los recorridos del
#: manual (capturas) se quedan en escritorio porque sus imágenes son las del manual.
PANTALLAS = {
    "escritorio": {"viewport": {"width": 1440, "height": 900}},
    "movil": {"viewport": {"width": 360, "height": 740}, "is_mobile": True, "has_touch": True, "device_scale_factor": 2},
}
PANTALLA = os.environ.get("E2E_PANTALLA", "escritorio")
if PANTALLA not in PANTALLAS:
    raise pytest.UsageError(f"E2E_PANTALLA no válida: {PANTALLA!r} (escritorio o movil)")
EN_MOVIL = PANTALLA == "movil"


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "es-ES", **PANTALLAS[PANTALLA]}


@pytest.fixture
def errores_de_consola(page, errores_de_consola_globales):
    """Errores de consola y respuestas 5xx de `page` durante el flujo (van al informe)."""
    _vigilar(page, errores_de_consola_globales)
    return errores_de_consola_globales


def entrar(page, usuario: str, *, idioma: str = "es") -> None:
    """Entra con la persona (`USUARIOS[rol]` o un correo) por la pantalla de entrada."""
    correo = USUARIOS.get(usuario, usuario)
    page.goto(f"{URL}/login")
    page.evaluate(f"localStorage.setItem('contecflow_operator_lang', '{idioma}')")
    page.locator("#login_username").fill(correo)
    page.locator("#login_password").fill(CLAVE)
    page.locator("form button[type=submit]").first.click()
    page.wait_for_url(lambda u: "/login" not in u, timeout=30_000)


def _login_api(playwright, usuario: str):
    """Contexto HTTP con sesión. La entrada admite 5 intentos/minuto por IP (y eso se prueba aparte): si salta el
    429, se espera lo que dice el servidor y se reintenta."""
    # `Origin`: como el navegador. Sin él, la protección CSRF rechaza con 403 toda escritura, y una prueba que espere
    # «sin permiso» pasaría por el motivo equivocado.
    ctx = playwright.request.new_context(base_url=URL, extra_http_headers={"Origin": URL})
    for _ in range(6):
        r = ctx.post("/api/v1/auth/login", data={"username": USUARIOS.get(usuario, usuario), "password": CLAVE})
        if r.status != 429:
            break
        time.sleep(int(r.headers.get("retry-after") or 0) or 15)
    assert r.ok, f"login de {usuario}: {r.status} {r.text()[:300]}"
    if usuario == "direccion":
        _elegir_empresa(ctx)
    return ctx


def _elegir_empresa(ctx) -> None:
    """Como en la barra superior: el superadmin elige la empresa de las personas de la demo, con su motivo."""
    r = ctx.get("/api/v1/plataforma/acceso-empresa/empresas")
    assert r.ok, r.text()
    datos = r.json()["data"]
    empresas = datos if isinstance(datos, list) else datos["empresas"]
    demo = next((e for e in empresas if e["slug"] == EMPRESA_DE_LA_DEMO), None)
    assert demo, f"no está la empresa de la demo: {[e.get('name') for e in empresas]}"
    r = ctx.post("/api/v1/plataforma/acceso-empresa",
                 data={"organization_id": demo["id"], "motivo": "Prueba extremo a extremo"})
    assert r.ok, r.text()


@pytest.fixture(scope="session")
def api(playwright):
    """`api("pm")` → contexto HTTP con la sesión de esa persona (una entrada por persona y pasada)."""
    abiertos = {}

    def _api(usuario: str):
        # La sesión dura menos que una pasada completa: si ha caducado, se entra otra vez.
        if usuario in abiertos and abiertos[usuario].get("/api/v1/auth/me").status == 401:
            abiertos.pop(usuario).dispose()
        if usuario not in abiertos:
            abiertos[usuario] = _login_api(playwright, usuario)
        return abiertos[usuario]

    yield _api
    for ctx in abiertos.values():
        ctx.dispose()


@pytest.fixture
def como(browser, api, errores_de_consola_globales):
    """`como("employee")` → página del navegador ya dentro con esa persona (reutiliza su sesión de `api`)."""
    abiertos, en_otro_idioma = [], []

    def _idioma_del_perfil(usuario: str, idioma: str) -> None:
        r = api(usuario).patch("/api/v1/users/me/preferences", data={"language": idioma})
        assert r.ok, r.text()

    def _como(usuario: str, idioma: str = "es"):
        if idioma != "es":   # el idioma guardado en el perfil manda sobre el del navegador
            en_otro_idioma.append(usuario)
            _idioma_del_perfil(usuario, idioma)
        ctx = browser.new_context(storage_state=api(usuario).storage_state(), locale="es-ES", **PANTALLAS[PANTALLA])
        # `cf_authed`: la marca con la que el frontend sabe que hay sesión y pide `/auth/me` (AuthContext.tsx);
        # la entrada por pantalla la pone sola, la que llega por cookie no.
        ctx.add_init_script(f"localStorage.setItem('contecflow_operator_lang', '{idioma}');"
                            "localStorage.setItem('cf_authed', '1')")
        abiertos.append(ctx)
        pagina = ctx.new_page()
        _vigilar(pagina, errores_de_consola_globales)
        return pagina

    yield _como
    for ctx in abiertos:
        ctx.close()
    for usuario in en_otro_idioma:
        _idioma_del_perfil(usuario, "es")


@pytest.fixture(params=IDIOMAS if CAPTURAS else IDIOMAS[:1])
def recorrido(request) -> Recorrido:
    """Una persona siguiendo el manual (en castellano; en los tres idiomas al sacar las capturas)."""
    return Recorrido(request.param)


#: Peticiones en vuelo de cada página (por `id(page)`), para `esperar_quietud` sin `networkidle`.
_EN_VUELO: dict[int, set] = {}
QUIETUD_MS = 300        # sin peticiones en vuelo durante este tiempo = la pantalla ha cargado lo suyo
TOPE_DE_CARGA_MS = 8_000   # pantallas con sondeo continuo: se sigue al llegar al tope (como hacía `networkidle`)


def _seguir_peticiones(page) -> set:
    if id(page) not in _EN_VUELO:
        vuelo: set = set()
        page.on("request", lambda r: vuelo.add(r))
        page.on("requestfinished", lambda r: vuelo.discard(r))
        page.on("requestfailed", lambda r: vuelo.discard(r))
        _EN_VUELO[id(page)] = vuelo
    return _EN_VUELO[id(page)]


def esperar_quietud(page, quietud_ms: int = QUIETUD_MS, tope_ms: int = TOPE_DE_CARGA_MS) -> bool:
    """Espera a que la página lleve `quietud_ms` sin peticiones en vuelo (código de la pantalla y llamadas a la API).

    Sustituye a `networkidle` (500 ms fijos de silencio y 15 s de tope en las pantallas que sondean)."""
    vuelo = _seguir_peticiones(page)
    limite = time.monotonic() + tope_ms / 1000
    quieta_desde = None
    while time.monotonic() < limite:
        page.wait_for_timeout(50)   # deja a Playwright repartir los eventos de red
        if vuelo:
            quieta_desde = None
        elif quieta_desde is None:
            quieta_desde = time.monotonic()
        elif time.monotonic() - quieta_desde >= quietud_ms / 1000:
            return True
    return False


def ir(page, ruta: str, *, recargar: bool = False) -> bool:
    """Abre `ruta` como lo haría el menú: sin recargar la aplicación si ya está abierta (navegación del enrutador).

    Recargar la SPA en cada pantalla (`page.goto`) baja otra vez todo el código con Vite; era casi todo el tiempo de
    los recorridos. Con `recargar=True`, o si la página aún no está en la aplicación, entra con `goto`. Devuelve si
    la pantalla quedó en calma antes del tope."""
    _seguir_peticiones(page)
    if recargar or not page.url.startswith(URL):
        page.goto(f"{URL}{ruta}", wait_until="domcontentloaded")
    else:
        # React Router (BrowserRouter) escucha `popstate` y lee `window.location`: misma ruta que un <Link>.
        page.evaluate("""ruta => {
            const idx = ((history.state && history.state.idx) || 0) + 1
            history.pushState({ usr: null, key: 'e2e' + idx, idx }, '', ruta)
            dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
        }""", ruta)
    return esperar_quietud(page)


def _vigilar(page, vistos: list[str]) -> None:
    _seguir_peticiones(page)
    page.on("console", lambda m: vistos.append(f"consola: {m.text[:300]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: vistos.append(f"excepción: {str(e)[:300]}"))
    page.on("response", lambda r: vistos.append(f"HTTP {r.status} {r.request.method} {r.url}")
            if r.status >= 500 else None)


@pytest.fixture
def errores_de_consola_globales():
    return []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    salida = yield
    rep = salida.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.outcome != "passed"):
        casos = [c for m in item.iter_markers("uat") for c in m.args]
        errores = item.funcargs.get("errores_de_consola_globales") or []
        _filas.append(dict(flujo=item.nodeid, casos=casos, resultado=rep.outcome,
                           segundos=round(getattr(rep, "duration", 0), 1), errores=list(errores),
                           detalle=str(rep.longrepr)[-1500:] if rep.failed else ""))


def pytest_sessionfinish(session, exitstatus):
    if not URL or not _filas:
        return
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    ok = sum(f["resultado"] == "passed" for f in _filas)
    casos_ok = sorted({c for f in _filas if f["resultado"] == "passed" for c in f["casos"]})
    casos_ko = sorted({c for f in _filas if f["resultado"] == "failed" for c in f["casos"]})
    lineas = [f"# Pasada extremo a extremo ({PANTALLA}) · {datetime.now():%d-%m-%Y %H:%M}", "",
              f"Flujos: {ok}/{len(_filas)} OK · casos UAT comprobados OK: {len(casos_ok)} · KO: {len(casos_ko)}", "",
              "| Flujo | Casos UAT | Resultado | s | Errores de consola/5xx |", "|---|---|---|---|---|"]
    for f in _filas:
        lineas.append(f"| `{f['flujo']}` | {', '.join(f['casos'])} | {f['resultado']} | {f['segundos']} | "
                      f"{len(f['errores'])} |")
    for f in _filas:
        if f["resultado"] != "passed" or f["errores"]:
            lineas += ["", f"## {f['flujo']}", "", "```", f["detalle"], *f["errores"][:30], "```"]
    informe = RESULTADOS / ("ultima_pasada_movil.md" if EN_MOVIL else "ultima_pasada.md")
    informe.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"\n[e2e] informe: {informe}")


def datos(r):
    """`data`, la lista o el cuerpo tal cual (`/auth/me`) de una respuesta correcta; si no lo es, la prueba falla diciendo qué contestó el servidor."""
    assert r.ok, f"{r.status} {r.url}: {r.text()[:600]}"
    cuerpo = r.json()
    return cuerpo.get("data", cuerpo.get("items", cuerpo)) if isinstance(cuerpo, dict) else cuerpo


def rechazado(r, *estados: int) -> None:
    """El servidor dice que no por permisos o reglas, no por la protección CSRF ni por un error suyo."""
    assert r.status in estados and "CSRF" not in r.text(), f"{r.status}: {r.text()[:300]}"


def esperar(cond, segundos: float = 15, paso: float = 0.5):
    """Espera a que `cond()` sea verdadera (para efectos asíncronos del servidor)."""
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if cond():
            return True
        time.sleep(paso)
    return False
