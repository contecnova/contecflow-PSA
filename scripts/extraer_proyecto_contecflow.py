"""Extrae el historial del propio proyecto a un fichero de datos para la demo (PENDIENTE 77, §B).

    python scripts/extraer_proyecto_contecflow.py            # escribe app/data/demo/proyecto_contecflow.json
    python scripts/extraer_proyecto_contecflow.py --salida X # a otra ruta

Fuente: `git log` (fecha, hash corto, asunto, ficheros tocados agregados por área y líneas +/-),
`CHANGELOG.md` (versiones), `docs/auditoria/PENDIENTE.md` (filas con su estado) y `docs/DECISIONES.md`.
El contenedor de la demo no tiene `.git`: por eso se extrae una vez y el JSON va versionado.

Privacidad (RGPD): sin correos, sin nombres de autor ni de quien hace el commit (se sustituyen por perfiles
inventados repartidos de forma determinista por los ficheros que toca cada commit), sin rutas de usuario y
sin nada con forma de secreto. Sin diffs: solo asuntos recortados. Determinista: mismo HEAD, mismo fichero.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "app" / "data" / "demo" / "proyecto_contecflow.json"
DESDE = "2026-04-14"
MAX_ASUNTO, MAX_TITULO, MAX_DETALLE = 140, 160, 280

#: Área (épica) → palabras que la delatan en la ruta del fichero; gana la primera que encaja.
AREAS = (
    ("ia_agentes", "Agentes de IA y del ticket al PR", ("ticket_a_pr", "nexus", "ai_", "/ia_", "agente", "llm", "mcp",
                                                         "ai-", "asistente", "copilot")),
    ("fde", "Forward Deployed Engineering", ("fde",)),
    ("cuaderno", "Cuaderno colaborativo", ("cuaderno", "notebook", "collaboration", "colabora")),
    ("service_desk", "Service desk", ("service_desk", "servicedesk", "service-desk", "ticket", "sla", "itsm", "incident",
                                      "problem", "major_incident")),
    ("portal", "Portal de clientes", ("client_portal", "portal")),
    ("auditorias", "Auditorías y certificaciones", ("auditorias", "certificacion", "formularios")),
    ("alm", "ALM y licencias", ("/alm", "alm_", "licen")),
    ("cmdb", "CMDB y activos", ("cmdb", "activo", "asset")),
    ("finanzas", "Presupuestos y finanzas", ("budget", "presupuesto", "invoice", "factura", "financ", "expense", "gasto",
                                             "currency", "divisa", "billing", "coste", "cost_", "rentabil")),
    ("bi", "BI y analítica", ("analitica", "metrics", "/bi", "dashboard", "report", "charts", "informe", "kpi")),
    ("documentos", "Gestor documental y conocimiento", ("document", "conocimiento", "wiki", "/kb", "knowledge")),
    ("proyectos", "Proyectos y recursos", ("project", "proyecto", "task", "sprint", "epic", "gantt", "resource",
                                           "imputa", "timesheet", "booking", "demanda", "cartera", "portfolio")),
    ("crm", "CRM y contratos", ("client", "opportunit", "crm", "contract", "pipeline", "comercial")),
    ("personas", "Personas y RRHH", ("user", "ausencia", "rrhh", "/hr", "skill", "employee", "evaluac", "nomina")),
    ("aprobaciones", "Aprobaciones y BPM", ("approval", "aprobac", "bpm", "workflow", "flujo", "automat")),
    ("seguridad", "Seguridad, GRC y RGPD", ("security", "segur", "rgpd", "gdpr", "audit", "privileg", "sod", "auth",
                                            "sso", "mfa", "politic", "bloqueo_legal", "zap")),
    ("reuniones", "Reuniones y comunicación", ("reunion", "meeting", "calendar", "teams", "m365", "graph")),
    ("plataforma", "Plataforma, setup y despliegue", ("alembic", "docker", "setup", "scripts/", "app/core", "app/db",
                                                      "worker", "main.py", ".github", "requirements", "nginx", "makefile",
                                                      ".env")),
    ("experiencia", "Experiencia de usuario y diseño", ("components/", "i18n", "styles", ".css", "design")),
    ("calidad", "Calidad y pruebas", ("tests", "e2e")),
    # Lo que queda del frontend sin módulo reconocible (páginas genéricas, utilidades).
    ("experiencia", "Experiencia de usuario y diseño", ("frontend/",)),
)
AREA_POR_DEFECTO = ("gestion", "Gestión del proyecto y documentación")

#: Perfil inventado → palabras en la ruta (se cuentan por fichero; gana el que más ficheros suma).
PERFILES = (
    ("qa", "QA", ("tests/", "tests_e2e", "__tests__", ".test.", ".spec.")),
    ("devops", "DevOps", ("docker", "setup.", ".github", "nginx", "helm", "terraform", "makefile", "scripts/", "compose")),
    ("seguridad", "Seguridad y GRC", ("security", "segur", "rgpd", "gdpr", "audit", "privileg", "bloqueo_legal", "sod")),
    ("fde", "FDE", ("fde",)),
    ("ux", "UX", ("components/", "styles", ".css", "i18n", "design")),
    ("frontend", "Frontend", ("frontend/",)),
    ("pm", "PM", ("docs/", "changelog", "readme", "pendiente", ".md")),
    ("arquitecto", "Arquitectura", ("alembic", "app/models", "app/core", "app/db")),
    ("backend", "Backend", ("app/",)),
)

_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_MENCION = re.compile(r"(?<![\w.])@[\w-]+")
_RUTA_USUARIO = re.compile(r"(?i)(?:[a-z]:[\\/]+users[\\/]+|/(?:c/)?users/|/home/)[^\s`'\"()]*")
_SECRETO = re.compile(r"(?i)\b(?:gh[pousr]_|github_pat_|sk-|xox[abpr]-|akia)[\w-]{6,}|\b[A-Za-z0-9+/_-]{36,}\b")
_ENLACE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
#: Los productos de los que salió contecflow ya no existen en él (vigilante `tests/test_sin_producto_de_origen.py`):
#: en los asuntos se nombran por lo que eran. Los patrones se escriben partidos para no nombrarlos aquí tampoco.
_PRODUCTOS_DE_ORIGEN = ((re.compile("(?i)contec_?" + "mind"), "el gestor documental"),
                        (re.compile("(?i)contec_?" + "intelligence"), "el motor analítico"))
_FECHA_ESTADO = re.compile(r"(?i)(hecho|en curso)\s*(\d{1,2})-(\d{1,2})")


# ── git ──────────────────────────────────────────────────────────────────────
def _git(*args: str) -> str:
    # git del PATH con argumentos fijos de este script (sin entrada de usuario).
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True,  # noqa: S607
                          encoding="utf-8", errors="replace", check=True).stdout


def _nombres_de_autor() -> list[str]:
    nombres = set(_git("log", "--format=%an%n%cn").split("\n"))
    # Los nombres de producto genéricos que firman merges (p. ej. la web del alojamiento) no son personas.
    return sorted((n.strip() for n in nombres if n.strip() and n.strip().lower() != "github"), key=len, reverse=True)


def limpiar(texto: str, autores: list[str]) -> str:
    """Quita correos, menciones, nombres de autor, rutas de usuario, cosas con forma de secreto y los productos de
    origen."""
    texto = _CORREO.sub("[correo]", texto)
    texto = _RUTA_USUARIO.sub("[ruta]", texto)
    texto = _SECRETO.sub("[secreto]", texto)
    texto = _MENCION.sub("[mención]", texto)
    for patron, nombre in _PRODUCTOS_DE_ORIGEN:
        texto = patron.sub(nombre, texto)
    for nombre in autores:
        texto = re.sub(rf"(?i)\b{re.escape(nombre)}\b", "el equipo", texto)
    return " ".join(texto.split())


def _recortar(texto: str, tope: int) -> str:
    return texto if len(texto) <= tope else texto[: tope - 1].rstrip() + "…"


def _clasificar(ruta: str, reglas) -> str | None:
    r = ruta.lower()
    return next((clave for clave, _n, palabras in reglas if any(p in r for p in palabras)), None)


def _mayoria(rutas: list[str], reglas, defecto: str) -> str:
    cuenta = Counter(c for c in (_clasificar(r, reglas) for r in rutas) if c)
    if not cuenta:
        return defecto
    orden = [c for c, _n, _p in reglas]
    return max(cuenta, key=lambda c: (cuenta[c], -orden.index(c)))


def _leer_commits() -> list[dict]:
    """Un dict por commit con sus ficheros y líneas (del más antiguo al más reciente)."""
    salida = _git("log", "--reverse", f"--since={DESDE}T00:00:00", "--numstat", "--date=format:%Y-%m-%d %H",
                  "--format=format:\x1e%h\x1f%ad\x1f%s")
    commits = []
    for bloque in salida.split("\x1e")[1:]:
        cabecera, *lineas = bloque.strip("\n").split("\n")
        corto, fecha, asunto = cabecera.split("\x1f", 2)
        c = {"h": corto, "fecha": fecha[:10], "hora": int(fecha[11:13]), "asunto": asunto, "rutas": [], "mas": 0, "menos": 0}
        for linea in lineas:
            partes = linea.split("\t")
            if len(partes) == 3:
                c["mas"] += int(partes[0]) if partes[0].isdigit() else 0
                c["menos"] += int(partes[1]) if partes[1].isdigit() else 0
                c["rutas"].append(partes[2])
        commits.append(c)
    return commits


def commits(autores: list[str]) -> list[list]:
    """[fecha, hora, hash corto, área, perfil, asunto, líneas +, líneas −, ficheros] por commit."""
    filas = []
    for c in _leer_commits():
        area = _mayoria(c["rutas"], AREAS, AREA_POR_DEFECTO[0])
        perfil = _mayoria(c["rutas"], PERFILES, "backend")
        asunto = _recortar(limpiar(c["asunto"], autores), MAX_ASUNTO)
        filas.append([c["fecha"], c["hora"], c["h"], area, perfil, asunto, c["mas"], c["menos"], len(c["rutas"])])
    return filas


def migraciones() -> list[list]:
    """[número, nombre legible, fecha en que se añadió] de las migraciones numeradas."""
    salida = _git("log", "--reverse", "--diff-filter=A", "--name-only", "--date=format:%Y-%m-%d",
                  "--format=format:\x1e%ad", "--", "alembic/versions")
    vistas, filas = set(), []
    for bloque in salida.split("\x1e")[1:]:
        fecha, *rutas = bloque.strip("\n").split("\n")
        for ruta in rutas:
            m = re.match(r"alembic/versions/(\d{3})_(.+)\.py$", ruta.strip())
            if m and m.group(1) not in vistas:
                vistas.add(m.group(1))
                filas.append([m.group(1), m.group(2).replace("_", " "), fecha])
    return sorted(filas)


# ── documentos ───────────────────────────────────────────────────────────────
def _texto_md(celda: str, autores: list[str]) -> str:
    celda = _ENLACE.sub(r"\1", celda).replace("**", "").replace("`", "")
    return limpiar(celda, autores)


def versiones(autores: list[str]) -> list[list]:
    """[fecha, título] de cada entrada fechada del CHANGELOG (del más antiguo al más reciente)."""
    filas = []
    for linea in (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8").splitlines():
        fechas = re.findall(r"(\d{2})-(\d{2})-(20\d{2})", linea) if linea.startswith("## ") else []
        if not fechas:
            continue
        d, m, a = fechas[-1]
        titulo = re.sub(r"^## \d{2}-\d{2}-\d{4} — |^## ", "", linea)
        titulo = re.sub(r"\s*\([^)]*\d{2}-\d{2}-20\d{2}[^)]*\)", "", titulo)
        filas.append([f"{a}-{m}-{d}", _recortar(_texto_md(titulo, autores), MAX_TITULO)])
    return sorted(filas, key=lambda f: f[0])


def _estado(celda: str) -> tuple[str, str | None]:
    m = _FECHA_ESTADO.search(celda)
    fecha = f"2026-{int(m.group(3)):02d}-{int(m.group(2)):02d}" if m else None
    baja = celda.lower()
    if "hecho" in baja and m and m.group(1).lower() == "hecho":
        return "hecho", fecha
    if "en curso" in baja:
        return "en_curso", fecha
    return "pendiente", None


def pendiente(autores: list[str]) -> list[dict]:
    """Filas de la lista única con fase, título, estado (hecho / en_curso / pendiente), impacto y esfuerzo."""
    filas, fase = [], None
    for linea in (RAIZ / "docs" / "auditoria" / "PENDIENTE.md").read_text(encoding="utf-8").splitlines():
        if linea.startswith("## "):
            fase = _recortar(_texto_md(linea[3:], autores), 80)
            continue
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if not linea.startswith("| ") or len(celdas) < 5 or not re.match(r"^\d+[a-z]?$", celdas[0]):
            continue
        estado, fecha = _estado(celdas[2])
        filas.append({"n": celdas[0], "fase": fase, "titulo": _recortar(_texto_md(celdas[1], autores), MAX_TITULO),
                      "estado": estado, "fecha": fecha, "detalle": _recortar(_texto_md(celdas[2], autores), MAX_DETALLE),
                      "impacto": _recortar(_texto_md(celdas[3], autores), 40),
                      "esfuerzo": _recortar(_texto_md(celdas[4], autores), 30)})
    return filas


def _linea_de_decision(linea: str) -> str:
    """El texto útil de una línea: la columna «Decisión» de una tabla o el párrafo sin viñeta."""
    linea = linea.strip()
    if not linea.startswith("|"):
        return linea.lstrip("-* ")
    celdas = [c.strip() for c in linea.strip("|").split("|")]
    if len(celdas) < 2 or set(celdas[0]) <= set("-: ") or celdas[0].lower() == "fecha":
        return ""
    return celdas[1].rstrip(".") + "."


def decisiones(autores: list[str]) -> list[dict]:
    """Secciones numeradas de DECISIONES.md con su primer párrafo como resumen."""
    filas, actual = [], None
    for linea in (RAIZ / "docs" / "DECISIONES.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\d+)\. (.+)$", linea)
        if m:
            actual = {"n": int(m.group(1)), "titulo": _recortar(_texto_md(m.group(2), autores), MAX_TITULO), "resumen": ""}
            filas.append(actual)
        elif actual is not None and len(actual["resumen"]) < MAX_DETALLE:
            texto = _linea_de_decision(linea)
            if texto:
                actual["resumen"] = _recortar(f"{actual['resumen']} {_texto_md(texto, autores)}".strip(), MAX_DETALLE)
    return filas


def extraer() -> dict:
    autores = _nombres_de_autor()
    filas = commits(autores)
    return {
        "version": 1,
        "fuente": "Historial del repositorio de contecflow, anonimizado (sin correos ni nombres reales)",
        "desde": DESDE, "hasta": filas[-1][0] if filas else DESDE,
        "columnas_commits": ["fecha", "hora", "hash", "area", "perfil", "asunto", "lineas_mas", "lineas_menos", "ficheros"],
        "areas": {c: n for c, n, _p in AREAS} | {AREA_POR_DEFECTO[0]: AREA_POR_DEFECTO[1]},
        "perfiles": {c: n for c, n, _p in PERFILES},
        "commits": filas, "migraciones": migraciones(), "versiones": versiones(autores),
        "pendiente": pendiente(autores), "decisiones": decisiones(autores),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args()
    datos = extraer()
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    args.salida.write_text(texto + "\n", encoding="utf-8", newline="\n")
    print(f"{args.salida.name}: {len(texto.encode('utf-8')) / 1024:.0f} KB · commits {len(datos['commits'])}"
          f" · migraciones {len(datos['migraciones'])} · versiones {len(datos['versiones'])}"
          f" · filas de PENDIENTE {len(datos['pendiente'])} · decisiones {len(datos['decisiones'])}")


if __name__ == "__main__":
    main()
