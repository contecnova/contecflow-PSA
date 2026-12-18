"""Vigilante de PENDIENTE 88: lo que el servidor deja editar tiene pantalla, y todo enlace con parámetro abre algo.

Lee el código del frontend una vez (sin base de datos). `test_rutas_del_frontend.py` mira el sentido contrario: que
lo que llama el frontend exista.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pytest

FRONT = Path("frontend/src")
_FUERA = {"__tests__", "langs", "manual"}

#: PATCH/PUT que ninguna pantalla llama con una ruta que se pueda leer, y por qué vale. Al hacer la pantalla, se quita.
_COMPUESTA = "Sí tiene pantalla: la ruta se compone al vuelo en "
SIN_PANTALLA: dict[str, str] = {
    **{f"PATCH /settings/{c}/{{item_id}}": _COMPUESTA + "services/api/catalogos.ts" for c in (
        "project-types", "client-industries", "expense-categories", "supplier-service-types", "supplier-billing-units",
        "project-statuses", "task-statuses")},
    **{f"PUT {r}/{{auditoria_id}}/respuestas": _COMPUESTA + "services/api/auditoriasExternos.ts" for r in (
        "/supplier-portal/autoevaluaciones", "/portal/autoevaluaciones", "/auditorias/externo/{token}/auditorias")},
    **{f"{v} /scim/v2/{{org_id}}/{r}": "Protocolo SCIM: lo llama el proveedor de identidad, no una persona" for v, r in (
        ("PUT", "Users/{user_id}"), ("PATCH", "Users/{user_id}"), ("PATCH", "Groups/{group_id}"))},
    # Otra ruta hace lo mismo y es la que usa la pantalla.
    "PUT /bi/platform/governance/field-sensitivity": "La pantalla usa /bi/governance/field-sensitivity",
    "PATCH /kb/{article_id}": "La pantalla usa /sd/kb",
    "PATCH /integrations/jira/configs/{config_id}": "La pantalla usa /integrations-hub/jira/config",
    "PATCH /esign/{envelope_id}/status": "Lo mueve el proveedor de firma; a mano se envía, se reenvía o se anula",
    # PENDIENTE 90 (18-12-2026): revisadas una a una.
    "PATCH /enterprise/project-permissions/{project_id}/{permission_id}":
        "La pantalla de permisos por proyecto cambia el nivel con /permissions/{project_id}/{permission_id}",
    "PATCH /policies/{politica_id}/rules/{regla_id}":
        "El editor de políticas cambia las reglas dentro del borrador y lo guarda entero (PUT /policies/{politica_id}), "
        "que valida el documento completo",
    "PATCH /dashboard/widgets/reorder": "Simulacro sin guardar nada (devuelve el orden recibido); ningún panel tiene "
                                        "widgets que ordenar",
    "PATCH /collaboration/tus/{uid}": "Protocolo de subida por trozos: lo llama el cliente de subidas, no una ficha",
    # Dominios enteros sin pantalla: decidir si se quieren es del usuario (hecho_analitica.md, punto 50).
    "PUT /abac/policies/{policy_id}": "ABAC no tiene pantalla: pendiente de decidir",
    **{f"{v} /security-observability/soc/{r}": "El SOC no tiene pantalla: pendiente de decidir" for v, r in (
        ("PUT", "detections/{detection_id}/status"), ("PATCH", "incidents/{incident_id}/resolve"),
        ("PATCH", "login-anomalies/{anomaly_id}/resolve"))},
    "PATCH /pipeline/stages/{stage_id}": "Nada usa las etapas configurables (el embudo las tiene fijas): editarlas no haría nada",
    "PUT /bi/governance/config": "Nada lee `require_approval_for_publish` ni `data_retention_days` (PENDIENTE 90): editarlos no haría nada",
    "PATCH /collaboration/workspace": "Nadie lee el nombre, el icono, el color ni los ajustes del espacio del chat "
                                      "(PENDIENTE 90): editarlos no haría nada",
    "PUT /sd/governance/quality-contract": "Nadie lee el contrato de calidad ni su GET tiene pantalla (PENDIENTE 90): no decide nada",
    "PUT /sd/multichannel/config": "Ni la entrada de correo/SMS ni los avisos leen esta configuración, solo el GET de estado "
                                   "sin pantalla (PENDIENTE 90): editarla no haría nada",
    # Hueco de verdad: nada se enseña a medias, pero falta la pantalla.
    **{k: "HUECO: sin pantalla" for k in (
    )},
}


@lru_cache(maxsize=1)
def _fuentes() -> dict[Path, str]:
    if not FRONT.exists():
        pytest.skip("no hay frontend en este árbol de trabajo")
    return {p: p.read_text(encoding="utf-8") for p in FRONT.rglob("*.ts*")
            if not _FUERA & set(p.parts) and ".test." not in p.name}


# ── Lo editable ─────────────────────────────────────────────────────────────────────────────────────────────────────
_HUECO = r"\$\{(?:[^{}]|\{[^{}]*\})*\}"
_TEXTO = rf"`(?:[^`$]|\$(?!\{{)|{_HUECO})*`|'[^'\n]*'"
_LLAMADA = re.compile(r"\.(patch|put)\s*(?:<(?:[^<>]|<[^<>]*>)*>)?\(\s*(?:apiUrl\(\s*)?"
                      rf"(?:({_TEXTO})|(\w+)\b)")
#: `const B = '/x'` y `const ruta = (id) => \`...\`` (también con varias rutas según una condición).
_AYUDANTE = re.compile(r"const (\w+)(?:\s*:\s*\w+)?\s*=\s*(?:\([^)]*\)\s*(?::\s*\w+\s*)?=>)?([^\n]*(?:\n\s+[?:][^\n]*)*)")


def _ayudantes(texto: str) -> dict[str, list[str]]:
    salida: dict[str, list[str]] = {}
    for nombre, cuerpo in _AYUDANTE.findall(texto):
        rutas = [t[1:-1] for t in re.findall(_TEXTO, cuerpo) if t[1:2] == "/" or t[1:3] == "${"]
        if rutas:
            salida.setdefault(nombre, []).extend(rutas)
    return salida


def _alternativas(hueco: str) -> list[str]:
    """`${tipo === 'a' ? 'x' : 'y'}` son dos rutas; cualquier otro hueco, un valor."""
    rama = re.search(r"\?\s*'([\w-]*)'\s*:\s*'([\w-]*)'", hueco)
    return list(rama.groups()) if rama else ["x"]


def _concretas(ruta: str, ayudantes: dict[str, list[str]], fondo: int = 0) -> list[str]:
    hueco = re.search(_HUECO, ruta)
    if not hueco:
        return [ruta.split("?")[0].rstrip("/")]
    nombre = re.match(r"\$\{(\w+)", hueco[0])[1] if re.match(r"\$\{(\w+)", hueco[0]) else ""
    valores = ayudantes[nombre] if hueco.start() == 0 and nombre in ayudantes and fondo < 4 else _alternativas(hueco[0])
    return [r for v in valores for r in _concretas(ruta[:hueco.start()] + v + ruta[hueco.end():], ayudantes, fondo + 1)]


def _ediciones_del_frontend() -> set[tuple[str, str]]:
    llamadas = set()
    for texto in _fuentes().values():
        if ".patch" not in texto and ".put" not in texto:
            continue
        ayudantes = _ayudantes(texto)
        for verbo, literal, nombre in _LLAMADA.findall(texto):
            for ruta in _concretas(literal[1:-1] if literal else f"${{{nombre}}}", ayudantes):
                if ruta.startswith("/"):
                    llamadas.add((verbo.upper(), ruta))
    return llamadas


def _sin_pantalla() -> set[str]:
    from starlette.routing import Match

    from app.main import app
    rutas = [(v, r) for r in app.routes if getattr(r, "path", "").startswith("/api/v1/")
             for v in (getattr(r, "methods", None) or set()) & {"PATCH", "PUT"}]
    usadas = set()
    for verbo, ruta in _ediciones_del_frontend():
        peticion = {"type": "http", "method": verbo, "path": f"/api/v1{ruta}", "root_path": "", "headers": [],
                    "query_string": b""}
        usadas |= {next(((v, r.path) for v, r in rutas if v == verbo and r.matches(peticion)[0] == Match.FULL), None)}
    return {f"{v} {r.path.removeprefix('/api/v1')}" for v, r in rutas if (v, r.path) not in usadas}


def test_lo_que_el_servidor_deja_editar_se_edita_en_una_pantalla():
    faltan = _sin_pantalla()
    nuevas, resueltas = faltan - SIN_PANTALLA.keys(), SIN_PANTALLA.keys() - faltan
    assert not nuevas, "El servidor deja editar esto y ninguna pantalla lo usa:\n  " + "\n  ".join(sorted(nuevas))
    assert not resueltas, "Ya tienen pantalla (o no existen): quítalas de SIN_PANTALLA:\n  " + "\n  ".join(sorted(resueltas))


# ── Los enlaces ─────────────────────────────────────────────────────────────────────────────────────────────────────
_ENLACE = re.compile(r"[`'\"](/[\w\-/]*)\?((?:[\w-]+=[^`'\"\s&]*&?)+)")
_IMPORT = re.compile(r"(?:from|import\()\s*'(\.[^']+)'")
#: Piezas comunes que leen la dirección por su cuenta: no prueban que la pantalla la lea.
_COMUNES = ("components/ui/", "components/fichas/", "components/layout/", "services/", "context/", "App.tsx")


def _fichero(desde: Path, ruta: str) -> Path | None:
    base = Path(*_sin_puntos((desde.parent / ruta).parts))
    return next((c for c in (base.with_name(base.name + e) for e in (".tsx", ".ts")) if c in _fuentes()),
                next((c for c in (base / "index.tsx", base / "index.ts") if c in _fuentes()), None))


def _sin_puntos(partes) -> list[str]:
    salida: list[str] = []
    for p in partes:
        salida.pop() if p == ".." else salida.append(p)
    return salida


def _paginas() -> dict[str, Path]:
    """`{ruta: fichero de su página}` de App.tsx y de las secciones de Configuración."""
    app = FRONT / "App.tsx"
    perezosas = {n: _fichero(app, r) for n, r in re.findall(r"const (\w+)\s*=\s*\w+\(\(\) => import\('([^']+)'\)", _fuentes()[app])}
    salida = {}
    for trozo in _fuentes()[app].split("<Route ")[1:]:
        ruta = re.match(r'path="([^"]+)"', trozo)
        pagina = next((perezosas[n] for n in re.findall(r"<(\w+)", trozo) if perezosas.get(n)), None)
        if ruta and pagina:
            salida[ruta[1]] = pagina
    ajustes = FRONT / "pages/settings/catalogoDeAjustes.tsx"
    for seccion, r in re.findall(r"\{ id: '([\w-]+)'[^\n]*import\('([^']+)'\)", _fuentes()[ajustes]):
        salida[f"/settings/{seccion}"] = _fichero(ajustes, r)
    return salida


@lru_cache(maxsize=None)
def _codigo_de_la_pagina(pagina: Path) -> str:
    vistos, cola = {pagina}, [pagina]
    while cola:
        actual = cola.pop()
        for r in _IMPORT.findall(_fuentes()[actual]):
            f = _fichero(actual, r)
            if f and f not in vistos and not f.relative_to(FRONT).as_posix().startswith(_COMUNES):
                vistos.add(f)
                cola.append(f)
    return "\n".join(_fuentes()[f] for f in vistos)


def _lee(codigo: str, parametro: str) -> bool:
    return bool(re.search(rf"""(?:\.(?:get|has)|\buse\w+)(?:<[^()]*>)?\(\s*['"]{parametro}['"]|prefijo: '{parametro}'""", codigo)
                or (parametro == "id" and "useFichaEnUrl()" in codigo))


def _enlaces() -> set[tuple[str, str, str]]:
    textos = list(_fuentes().items()) + [(p, p.read_text(encoding="utf-8")) for p in Path("app").rglob("*.py")]
    salida = set()
    for fichero, texto in textos:
        for m in _ENLACE.finditer(texto):
            salida |= {(m[1], k, fichero.as_posix()) for k in re.findall(r"(?:^|&)([\w-]+)=", m[2])}
    return salida


def test_toda_pagina_enlazada_con_un_parametro_lo_lee():
    paginas = _paginas()
    assert len(paginas) > 120, f"solo se leen {len(paginas)} páginas: el detector está roto"
    marco = _fuentes()[FRONT / "pages/SettingsPage.tsx"]   # lee `sub` y se lo pasa a su sección
    sordas = sorted(f"{ruta}?{parametro}=  ({fichero})" for ruta, parametro, fichero in _enlaces()
                    if paginas.get(ruta) and not _lee(_codigo_de_la_pagina(paginas[ruta]) + (marco if ruta.startswith("/settings/") else ""),
                                                      parametro))
    assert not sordas, "Enlaces que no abren nada: la página no lee su parámetro:\n  " + "\n  ".join(sordas)


def test_el_detector_ve_una_pagina_sorda():
    assert not _lee("const [p] = useSearchParams(); p.get('tab')", "id")
    assert _lee("const [id, abrir] = useFichaEnUrl()", "id") and _lee("params.get('ticket')", "ticket")
