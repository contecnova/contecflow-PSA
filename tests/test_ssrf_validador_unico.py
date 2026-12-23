"""PENDIENTE 134 (22-12-2026): el validador SSRF es único (`app/core/outbound_url.py`).

Lo prometía la cabecera de `outbound_url.py` y no existía. Vigila por AST todo `app/`:

- Un cliente HTTP suelto (`httpx.get/post/put/patch/delete/head/request/stream`, `httpx.Client`,
  `httpx.AsyncClient`, `requests.*`, `urllib.request.urlopen`, `aiohttp.ClientSession`) solo puede estar en un
  fichero de `REVISADOS`, con el motivo por el que su URL **no** sale de datos del usuario ni de una respuesta
  remota (host fijo de la plataforma, ajuste del `.env`, región validada como etiqueta DNS…).
- Todo lo demás usa `validate_outbound_url` / `cliente_httpx` / `cliente_httpx_async` / `peticion` / `abrir`,
  que validan la URL, cada redirección y la IP a la que de verdad se conecta (DNS rebinding).

Medido el 22-12-2026: 18 ficheros con clientes sueltos (19 antes del arreglo), todos revisados aquí; el que seguía URLs de
respuestas remotas sin validar (`reuniones/conectores`: `@odata.nextLink` de Graph y `download_url` de Zoom,
con redirecciones) pasa ahora por `cliente_httpx`. Documentado en `docs/seguridad/entrada_y_salida.md`.
"""
from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"

VALIDADOR = "app/core/outbound_url.py"

_HTTPX = {"get", "post", "put", "patch", "delete", "head", "options", "request", "stream", "Client", "AsyncClient"}
_REQUESTS = {"get", "post", "put", "patch", "delete", "head", "options", "request", "Session"}

#: fichero → por qué su URL no es configurable por el usuario (o qué la valida antes).
REVISADOS: dict[str, str] = {
    "app/services/actualizaciones/ejecutor.py": "salud de la propia instalación (ajustes de actualizaciones del .env)",
    "app/services/actualizaciones/origen.py": "origen de versiones fijado por la plataforma (.env)",
    "app/services/bi_o365_service.py": "Graph Reports: settings.MICROSOFT_GRAPH_BASE (plataforma)",
    "app/services/cab_service/integraciones.py": "Google Calendar: host fijo www.googleapis.com (el id va escapado)",
    "app/services/collaboration/_integrations.py": "token_url del proveedor OAuth: settings (GitHub, GitLab, Google, Microsoft)",
    "app/services/collaboration/_integrations_clients.py": "googleapis.com y settings.MICROSOFT_GRAPH_BASE",
    "app/services/conocimiento/medios.py": "servidor de transcripción LOCAL de la empresa (IA local, decisión del "
                                           "producto): solo hosts locales (`proveedores._host_local`)",
    "app/services/exchange_rate_service.py": "BCE y OpenExchangeRates: settings (TIPOS_BCE_URL, OPEN_EXCHANGE_RATES_URL)",
    "app/services/m365_bi_embed_service.py": "Graph (GRAPH_BASE) y Power BI fijos; el webhook de Teams va por cliente_httpx",
    "app/services/m365_service.py": "Graph y login de Microsoft: settings (MICROSOFT_GRAPH_BASE, MICROSOFT_OAUTH_BASE)",
    "app/services/reuniones/bots/recall.py": "https://{región}.recall.ai con la región validada como etiqueta DNS",
    "app/services/service_desk/buzones.py": "Graph: settings.MICROSOFT_GRAPH_BASE",
    "app/services/service_desk/canal_slack.py": "response_url solo si es https y su host es el fijo de Slack",
    "app/services/stripe_service.py": "api.stripe.com fijo",
    "app/services/stt/azure_stt.py": "https://{región}.stt.speech.microsoft.com con la región validada (regex)",
    "app/services/stt/google_stt.py": "speech.googleapis.com fijo",
    "app/services/stt/openai_stt.py": "settings.OPENAI_API_URL (plataforma)",
    "app/services/teams_bot.py": "token de Bot Framework (settings) y serviceUrl con lista blanca (service_url_valido)",
}


def _llamadas_sueltas(arbol: ast.AST) -> list[tuple[int, str]]:
    salida = []
    for n in ast.walk(arbol):
        if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Attribute):
            continue
        f = n.func
        base = f.value
        if isinstance(base, ast.Name):
            if base.id == "httpx" and f.attr in _HTTPX:
                salida.append((n.lineno, f"httpx.{f.attr}"))
            elif base.id == "requests" and f.attr in _REQUESTS:
                salida.append((n.lineno, f"requests.{f.attr}"))
            elif base.id == "aiohttp" and f.attr == "ClientSession":
                salida.append((n.lineno, "aiohttp.ClientSession"))
        elif (isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name) and base.value.id == "urllib"
              and base.attr == "request" and f.attr == "urlopen"):
            salida.append((n.lineno, "urllib.request.urlopen"))
    return salida


def _importes_sueltos(arbol: ast.AST) -> list[tuple[int, str]]:
    """`from httpx import Client`, `from urllib.request import urlopen`…: esconderían la llamada al vigilante."""
    salida = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module in ("httpx", "requests", "aiohttp", "urllib.request"):
            for a in n.names:
                if a.name in _HTTPX | _REQUESTS | {"urlopen", "ClientSession"}:
                    salida.append((n.lineno, f"from {n.module} import {a.name}"))
    return salida


def _ficheros_con_clientes_sueltos() -> dict[str, list[tuple[int, str]]]:
    encontrados: dict[str, list[tuple[int, str]]] = {}
    for ruta in sorted(APP.rglob("*.py")):
        rel = ruta.relative_to(RAIZ).as_posix()
        if rel == VALIDADOR:
            continue
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        hallados = _llamadas_sueltas(arbol) + _importes_sueltos(arbol)
        if hallados:
            encontrados[rel] = hallados
    return encontrados


def test_los_clientes_http_sueltos_estan_revisados():
    fuera = {f: h for f, h in _ficheros_con_clientes_sueltos().items() if f not in REVISADOS}
    detalle = "\n".join(f"  {f}: " + ", ".join(f"{q} (línea {n})" for n, q in h) for f, h in fuera.items())
    assert not fuera, ("Cliente HTTP sin el validador SSRF único. Usa cliente_httpx/cliente_httpx_async/peticion/"
                       "abrir de app/core/outbound_url.py o, si la URL es fija de la plataforma, añade el fichero a "
                       f"REVISADOS con su motivo:\n{detalle}")


def test_revisados_vigentes():
    sobran = sorted(set(REVISADOS) - set(_ficheros_con_clientes_sueltos()))
    assert not sobran, f"Ya no tienen clientes sueltos; quítalos de REVISADOS: {sobran}"


def test_revisados_con_motivo():
    assert all(len(m.strip()) >= 15 for m in REVISADOS.values())


def test_el_validador_detecta_un_cliente_suelto():
    """Que el vigilante no pase en vacío."""
    arbol = ast.parse("import httpx\nimport urllib.request\n"
                      "def f(u):\n    httpx.get(u)\n    with httpx.Client() as c: c.get(u)\n"
                      "    urllib.request.urlopen(u)\n")
    assert [q for _, q in sorted(_llamadas_sueltas(arbol))] == ["httpx.get", "httpx.Client", "urllib.request.urlopen"]
    assert _importes_sueltos(ast.parse("from httpx import AsyncClient\n"))


def test_los_conectores_de_reuniones_pasan_por_el_validador(monkeypatch):
    """La URL de una respuesta remota (nextLink, download_url) no puede llevar a una red interna."""
    import httpx
    import pytest

    from app.core.codigos_de_error import ErrorConCodigo
    from app.services.reuniones import conectores

    llamadas = []
    monkeypatch.setattr(conectores, "_transporte",
                        httpx.MockTransport(lambda req: llamadas.append(req) or httpx.Response(200)))
    with pytest.raises(ErrorConCodigo):
        conectores.http("GET", "http://169.254.169.254/latest/meta-data/", plataforma="Zoom")
    with pytest.raises(ErrorConCodigo):
        conectores.http("GET", "file:///etc/passwd", plataforma="Zoom")
    assert not llamadas
