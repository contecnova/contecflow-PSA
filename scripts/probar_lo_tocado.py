"""Prueba de lo tocado: elige las pruebas a partir de `git diff` y las pasa una vez, en orden y sin solaparse.

Norma (18-12-2026, CLAUDE.md §Pruebas):
  nivel 1 (siempre):  pytest de los tests que usan lo cambiado + vigilantes de su ámbito, `vitest related` de lo
                      cambiado + vigilantes del frontend de su ámbito, tsc estricto y eslint de lo cambiado.
  nivel 2 (--e2e):    lo anterior + scripts/e2e.py. Para encargos grandes, migraciones, entrada, permisos o navegación.

Nunca corre dos baterías a la vez (vitest y pytest juntos dan tiempos agotados falsos). Lo que falla se repite una
vez solo: si entonces pasa, se informa como «inestable por carga», no como fallo.

    python scripts/probar_lo_tocado.py            # nivel 1 sobre lo no subido (árbol de trabajo + sin seguimiento)
    python scripts/probar_lo_tocado.py --desde origin/main   # sobre lo que va desde esa referencia
    python scripts/probar_lo_tocado.py --ver      # solo dice qué pasaría, no ejecuta nada
    python scripts/probar_lo_tocado.py --e2e      # nivel 2
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FRONT = RAIZ / "frontend"
PY = sys.executable
NPX = "npx.cmd" if os.name == "nt" else "npx"
GB_POR_WORKER = 1.3  # medido: cada worker de pytest con la app completa ronda 1,3 GB
MAX_WORKERS = 3
# Un módulo que importan más tests que esto es común (códigos de error, modelos…): no elige por él; ya lo cubren
# sus vigilantes. Sin este tope, tocar `codigos_de_error` arrastraría decenas de tests ajenos.
TOPE_COMUN = 12

# Vigilantes del servidor según lo tocado (prefijo de ruta → tests).
VIGILANTES_PY = [
    (re.compile(r"^app/.*\.py$"), ["tests/test_complejidad_no_empeora.py"]),
    (re.compile(r"^app/api/"), ["tests/test_guardas_deniegan.py", "tests/test_guardas_de_rol.py",
                                "tests/test_rutas_tapadas.py", "tests/test_todo_lo_editable_tiene_pantalla_2026_12.py"]),
    (re.compile(r"^app/core/codigos_de_error\.py$|^frontend/src/.*errores"), ["tests/test_errores_del_operador_turnos.py"]),
    (re.compile(r"^app/(models|services)/"), ["tests/test_multitenant_estructura_2026_11_29.py"]),
    (re.compile(r"^alembic/"), ["tests/test_alembic_schema_parity.py"]),
    (re.compile(r"^docs/INVENTARIO_GRC_BPM\.md$|^app/core/procesos_de_modulo\.py$"),
     ["tests/test_vigilantes_grc_bpm_2026_11_30.py", "tests/test_bpm_catalogo_traducible.py"]),
]
# Vigilantes del frontend según lo tocado.
VIGILANTES_VT = [
    (re.compile(r"^frontend/src/i18n/|^frontend/src/.*\.tsx$"), ["src/__tests__/i18nVigilanteDeClaves.test.ts"]),
    (re.compile(r"^frontend/src/.*\.(tsx|css)$"), ["src/__tests__/kitDiseno.test.tsx", "src/__tests__/rejillaDeCamposDelKit.test.ts",
                                                    "src/__tests__/ritmoDePagina.test.ts"]),
    (re.compile(r"^frontend/src/manual/|^frontend/src/App\.tsx$|^frontend/src/pages/settings/"),
     ["src/__tests__/Manual.test.tsx"]),
]


def sh(cmd: list[str], cwd: Path = RAIZ, timeout: int | None = None) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"tiempo agotado ({timeout} s)"


def cambiados(desde: str | None) -> list[str]:
    if desde:
        _, s = sh(["git", "diff", "--name-only", f"{desde}...HEAD"])
        _, w = sh(["git", "diff", "--name-only", "HEAD"])
        s += w
    else:
        _, s = sh(["git", "diff", "--name-only", "HEAD"])
    _, o = sh(["git", "ls-files", "-o", "--exclude-standard"])
    todos = {x.strip().replace("\\", "/") for x in (s + o).splitlines() if x.strip()}
    return sorted(f for f in todos if (RAIZ / f).exists())


def modulo(f: str) -> str:
    return f[:-3].replace("/", ".").removesuffix(".__init__")


def _importa(fuente: str, mod: str) -> bool:
    """¿El código importa `mod` (directo, por su paquete o por nombre)?"""
    if re.search(rf"\b{re.escape(mod)}\b", fuente):
        return True
    paquete, _, nombre = mod.rpartition(".")
    return bool(paquete) and re.search(rf"from\s+{re.escape(paquete)}\s+import\s+[^\n]*\b{re.escape(nombre)}\b",
                                       fuente) is not None


def rutas_por_modulo() -> dict[str, set[str]]:
    """Módulo del endpoint → partes fijas de sus rutas (sin /api/v1 y hasta el primer parámetro)."""
    codigo = ("import json,sys\nfrom app.main import app\nd={}\n"
              "for r in app.routes:\n  e=getattr(r,'endpoint',None)\n  p=getattr(r,'path','')\n"
              "  if e is None or not p.startswith('/api/v1/'): continue\n"
              "  f=p[len('/api/v1'):].split('{')[0].rstrip('/')\n"
              "  if f.count('/')>=2: d.setdefault(e.__module__,set()).add(f)\n"
              "print('@@RUTAS@@'+json.dumps({k:sorted(v) for k,v in d.items()}))\n")
    rc, out = sh([PY, "-c", codigo], timeout=300)
    if rc != 0:
        print("  (no se pudo cargar la app para mapear rutas; solo se usan los imports)")
        return {}
    import json
    linea = next((x for x in out.splitlines() if x.startswith("@@RUTAS@@")), None)
    if linea is None:
        print("  (la app no devolvió sus rutas; solo se usan los imports)")
        return {}
    return {k: set(v) for k, v in json.loads(linea[len("@@RUTAS@@"):]).items()}


def elegir_pytest(fich: list[str]) -> list[str]:
    tests = {f for f in fich if f.startswith("tests/") and Path(f).name.startswith("test_") and f.endswith(".py")}
    app_py = [f for f in fich if f.startswith("app/") and f.endswith(".py")]
    for rx, vs in VIGILANTES_PY:
        if any(rx.search(f) for f in fich):
            tests.update(v for v in vs if (RAIZ / v).exists())
    if not app_py:
        return sorted(tests)
    fuentes_tests = {str(p.relative_to(RAIZ)).replace("\\", "/"): p.read_text(encoding="utf-8", errors="replace")
                     for p in (RAIZ / "tests").glob("test_*.py")}
    mods = [modulo(f) for f in app_py]
    comunes = {m for m in mods if sum(_importa(src, m) for src in fuentes_tests.values()) > TOPE_COMUN}
    for m in sorted(comunes):
        print(f"  {m}: común, lo cubren sus vigilantes")
    mods = [m for m in mods if m not in comunes]
    # Un salto: los endpoints que importan un servicio cambiado también cuentan.
    fuentes_ep = {modulo(str(p.relative_to(RAIZ)).replace("\\", "/")): p.read_text(encoding="utf-8", errors="replace")
                  for p in (RAIZ / "app/api").rglob("*.py")}
    ep = {m for m in mods if m.startswith("app.api.")}
    ep |= {e for e, src in fuentes_ep.items() if any(_importa(src, m) for m in mods)}
    rutas = rutas_por_modulo() if ep else {}
    fijas = {r for e in ep for r in rutas.get(e, ())}
    for t, src in fuentes_tests.items():
        if any(_importa(src, m) for m in mods) or any(r in src for r in fijas):
            tests.add(t)
    return sorted(tests)


def elegir_vitest(fich: list[str]) -> tuple[list[str], list[str]]:
    """(ficheros fuente para `vitest related`, tests a pasar directamente)."""
    # Los ficheros de idiomas los importa todo: `related` arrastraría la batería entera. Los cubre su vigilante.
    fuente = [f[len("frontend/"):] for f in fich
              if f.startswith("frontend/src/") and re.search(r"\.(ts|tsx|mjs)$", f) and "__tests__" not in f
              and not f.startswith("frontend/src/i18n/langs/")]
    tests = {f[len("frontend/"):] for f in fich if f.startswith("frontend/src/__tests__/")}
    for rx, vs in VIGILANTES_VT:
        if any(rx.search(f) for f in fich):
            tests.update(v for v in vs if (FRONT / v).exists())
    return fuente, sorted(tests)


def workers() -> int:
    libre = 0.0
    if os.name == "nt":
        rc, out = sh(["powershell", "-NoProfile", "-c", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"])
        libre = int(re.sub(r"\D", "", out) or 0) / 1024 / 1024 if rc == 0 else 0
    else:
        try:
            libre = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024 ** 3
        except (ValueError, OSError):
            libre = 4
    n = max(1, min(MAX_WORKERS, int((libre - 1.5) / GB_POR_WORKER)))
    print(f"  memoria libre {libre:.1f} GB → pytest con {n} worker(s)")
    return n


#: Ficheros de test por tanda de pytest y tiempo máximo de cada una. 22-12-2026: con 538 ficheros de una vez se agotó
#: la hora y se perdió toda la salida; por tandas cada una informa al acabar y un cuelgue solo cuesta la suya.
TANDA_PYTEST = 40
TIEMPO_TANDA_PYTEST = 1500


def pasar_pytest(tests: list[str]) -> str:
    if not tests:
        return "pytest: nada que pasar"
    n = workers()
    base = [PY, "-m", "pytest", "-q", "--tb=short", "-rfE", "-p", "no:cacheprovider"] + (["-n", str(n)] if n > 1 else [])
    tandas = [tests[i:i + TANDA_PYTEST] for i in range(0, len(tests), TANDA_PYTEST)]
    fallados: set[str] = set()
    sin_resultado: list[str] = []
    totales = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    for k, tanda in enumerate(tandas, 1):
        t = time.time()
        rc, out = sh(base + tanda, timeout=TIEMPO_TANDA_PYTEST)
        resumenes = re.findall(r"^=*\s*(\d+ (?:passed|failed|error).*? in [\d.]+s.*?)\s*=*$", out, re.M)
        resumen = resumenes[-1] if resumenes else (out.strip().splitlines() or ["?"])[-1]
        for cifra, clase in re.findall(r"(\d+) (passed|failed|skipped|errors?)", resumen):
            totales["error" if clase.startswith("error") else clase] += int(cifra)
        print(f"  pytest tanda {k}/{len(tandas)} ({time.time() - t:.0f} s): {resumen}")
        if rc in (0, 5):
            continue
        propios = set(re.findall(r"^(?:FAILED|ERROR) (\S+)", out, re.M))
        if propios:
            fallados |= propios
            print(out[-3000:])
        else:
            sin_resultado += tanda
            print(out[-3000:])
    cifras = ", ".join(f"{v} {k}" for k, v in totales.items() if v)
    if not fallados and not sin_resultado:
        return f"pytest: {cifras}"
    repetir = sorted(fallados) + sin_resultado
    # Con cientos de fallos la lista no cabe en la línea de órdenes de Windows (WinError 206): va en un fichero
    # de argumentos de pytest (`@fichero`, pytest ≥ 8.2).
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("\n".join(repetir))
    try:
        rc2, out2 = sh([PY, "-m", "pytest", "-q", "--tb=short", "-rfE", "-p", "no:cacheprovider", f"@{f.name}"],
                       timeout=1800)
    finally:
        os.unlink(f.name)
    if rc2 == 0:
        return f"pytest: {cifras} → los {len(repetir)} fallados pasan solos (inestables por carga)"
    print(out2[-4000:])
    return f"pytest: FALLA — {(out2.strip().splitlines() or ['?'])[-1]}"


#: Ficheros por llamada a eslint o a `vitest related` (cabe de sobra en la línea de comandos de Windows).
TANDA_ESLINT = 60


def pasar_vitest(fuente: list[str], tests: list[str]) -> str:
    if not fuente and not tests:
        return "vitest: nada que pasar"
    partes = []
    # 22-12-2026: `related` por tandas, como eslint (con cientos de fuentes Windows corta la línea de comandos y
    # vitest ni arrancaba: salía «FALLA» sin ningún test).
    tandas = [(f"related {i // TANDA_ESLINT + 1}", [NPX, "vitest", "related", "--run", "--maxWorkers=2",
                                                   *fuente[i:i + TANDA_ESLINT]]) for i in range(0, len(fuente), TANDA_ESLINT)]
    for nombre, cmd in (*tandas,
                        ("vigilantes y tests tocados", [NPX, "vitest", "run", "--maxWorkers=2", *tests] if tests else None)):
        if not cmd:
            continue
        rc, out = sh(cmd, cwd=FRONT, timeout=1800)
        lineas = [x.strip() for x in out.splitlines() if re.match(r"\s*(Test Files|Tests)\s", x)]
        print(f"  vitest {nombre}: {' · '.join(lineas) or ('rc=' + str(rc))}")
        if rc == 0:
            partes.append(f"{nombre}: {' · '.join(lineas)}")
            continue
        fallados = sorted(set(re.findall(r"FAIL\s+(src/\S+?\.(?:tsx?|mts))", out)))
        print(out[-4000:])
        if fallados:
            rc2, out2 = sh([NPX, "vitest", "run", *fallados], cwd=FRONT, timeout=1200)
            if rc2 == 0:
                partes.append(f"{nombre}: {len(fallados)} fichero(s) fallan con carga y pasan solos")
                continue
            print(out2[-4000:])
        partes.append(f"{nombre}: FALLA — {' · '.join(lineas)}")
    return "vitest: " + " | ".join(partes)


def _modulos_con_tipos() -> list[str]:
    """Los ficheros de `files` en mypy.ini (PENDIENTE 146)."""
    import configparser
    ini = configparser.ConfigParser()
    if not ini.read(RAIZ / "mypy.ini", encoding="utf-8"):
        return []
    return [f.strip() for f in ini.get("mypy", "files", fallback="").replace("\n", ",").split(",") if f.strip()]


def pasar_tipos_y_estilo(fich: list[str]) -> list[str]:
    # Solo `frontend/src`: los scripts de Node (`frontend/scripts`) no están en el ámbito de eslint del proyecto.
    front = [f[len("frontend/"):] for f in fich if f.startswith("frontend/src/") and re.search(r"\.(ts|tsx|mjs)$", f)
             and not f.startswith("frontend/src/i18n/langs/")]
    py = [f for f in fich if f.endswith(".py") and f.startswith(("app/", "scripts/", "tests/", "alembic/"))]
    salida = []
    if py:
        # Por tandas, como eslint: con más de ~600 rutas Windows corta la línea (WinError 206, 22-12-2026).
        errores_ruff = []
        for i in range(0, len(py), TANDA_ESLINT * 4):
            rc, out = sh([PY, "-m", "ruff", "check", *py[i:i + TANDA_ESLINT * 4]], timeout=300)
            if rc != 0:
                errores_ruff.append(out[-2000:])
        salida.append("ruff: limpio" if not errores_ruff else "ruff: FALLA\n" + "\n".join(errores_ruff)[-4000:])
        # PENDIENTE 146: mypy gradual; los módulos de `mypy.ini` se pasan si se ha tocado alguno o el propio mypy.ini.
        lista = _modulos_con_tipos()
        if lista and (set(py) & set(lista) or "mypy.ini" in fich):
            rc, out = sh([PY, "-m", "mypy"], timeout=600)
            salida.append("mypy: limpio" if rc == 0 else f"mypy: FALLA\n{out[-2000:]}")
    if front:
        # PENDIENTE 146: el modo estricto (tsconfig.strict.json cubre todo src/, tests incluidos) es superconjunto del base.
        rc, out = sh([NPX, "tsc", "--noEmit", "-p", "tsconfig.strict.json"], cwd=FRONT, timeout=900)
        salida.append("tsc estricto: sin errores" if rc == 0 else f"tsc estricto: FALLA\n{out[-3000:]}")
        # 21-12-2026: por tandas; con cientos de ficheros Windows corta la línea («demasiado larga», ~8 000 caracteres).
        fallos = []
        for i in range(0, len(front), TANDA_ESLINT):
            rc, out = sh([NPX, "eslint", *front[i:i + TANDA_ESLINT]], cwd=FRONT, timeout=900)
            if rc != 0:
                fallos.append(out[-3000:])
        salida.append("eslint: limpio" if not fallos else "eslint: FALLA\n" + "\n".join(fallos)[-6000:])
    return salida


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):  # la consola de Windows no es UTF-8
        if hasattr(flujo, "reconfigure"):
            # line_buffering: redirigido a un fichero, sin él no se ve nada hasta el final (22-12-2026).
            flujo.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--desde", help="referencia de git desde la que contar lo tocado (p. ej. origin/main)")
    ap.add_argument("--ver", action="store_true", help="solo decir qué se pasaría")
    ap.add_argument("--e2e", action="store_true", help="nivel 2: añade scripts/e2e.py")
    a = ap.parse_args()

    fich = cambiados(a.desde)
    if not fich:
        print("Nada tocado.")
        return 0
    print(f"Tocados: {len(fich)} ficheros")
    t0 = time.time()
    pyt = elegir_pytest(fich)
    vt_fuente, vt_tests = elegir_vitest(fich)
    print(f"  pytest: {len(pyt)} ficheros de test")
    for t in pyt:
        print(f"    {t}")
    print(f"  vitest related de {len(vt_fuente)} fuentes + {len(vt_tests)} tests directos")
    if any(f.startswith("alembic/versions/") for f in fich) and not a.e2e:
        print("  AVISO: hay migraciones; conviene el nivel 2 (--e2e)")
    if a.ver:
        return 0

    resultados = [pasar_pytest(pyt), pasar_vitest(vt_fuente, vt_tests), *pasar_tipos_y_estilo(fich)]
    if a.e2e:
        rc, out = sh([PY, "scripts/e2e.py"], timeout=3600)
        resultados.append(f"e2e: {(out.strip().splitlines() or ['?'])[-1]}" if rc == 0 else f"e2e: FALLA\n{out[-4000:]}")
    print("\n=== Resultado ===")
    for r in resultados:
        print(r)
    print(f"({(time.time() - t0) / 60:.1f} min)")
    return 1 if any("FALLA" in r for r in resultados) else 0


if __name__ == "__main__":
    sys.exit(main())
