#!/usr/bin/env python3
"""Qué hallazgos de la línea base multitenant pueden correr SIN filtro de empresa (PENDIENTE 57).

`scripts/audit_tenant_isolation.py` marca consultas sin pista de empresa en el texto, pero en tiempo
de ejecución casi todas corren en una sesión de empresa (filtro del ORM, `app/db/session.py`, y RLS):
la petición la publica `get_current_user` y las tareas por empresa `en_cada_organizacion`/`con_empresa`.
Las peligrosas son las que corren en estado `libre`. Este script las separa con un grafo de llamadas
estático (AST de `app/`) y lista las entradas de la línea base alcanzables desde un contexto libre:

Raíces (estado libre):
  - cuerpo de `with sin_filtro_de_tenant / contexto_de_sistema / trabajo_de_sistema(...)`;
  - funciones que llaman a `declarar_sistema(` o ponen `bypass_tenant_filter`;
  - tareas Celery de `app/worker.py` (`TareaDeSistema` = trabajo de sistema declarado);
  - rutas de plataforma (`auth.py`, `organizations.py`) y rutas con `Depends(sesion_de_sistema(...))`;
  - funciones lanzadas fuera de la petición (`encolar` sin `_sesion`/`_organizacion`, `add_task`,
    `Thread(target=...)`, `add_job`, `submit`...).
Corte: dentro de `with con_empresa/como_organizacion(...)` y, en una función, las llamadas posteriores
a la primera que fija empresa (`publicar_empresa`, `publicar_contexto_de_tenant`, `fijar_contexto(x, org)`,
`info["is_superadmin"] = False`...) o a una función que la fija (hasta el punto fijo).
OJO: `publicar_contexto_de_tenant` de un superadmin sin empresa elegida deja `libre`; los sitios que
podían recibir un superadmin se arreglaron el 09-12-2026 (`entrada_service.fijar_empresa_fuera_de_peticion`).

Resolución de llamadas: `f()` local o importada, `modulo.f()`, `self.f()`; `obj.f()` por nombre solo si
hay como mucho `--ambiguedad` definiciones (por defecto 1: con más, el grafo se llena de caminos falsos).
Es una ayuda de revisión, no una prueba: lo que lista se lee a mano.

Uso: python scripts/alcance_sin_filtro.py [--ambiguedad N] [--pendientes] [--json salida.json]
  --pendientes: solo las entradas sin motivo «revisado 09-12-2026» ni «leída 09-12-2026».
  --sin-leer: cuenta y lista las clasificadas por herramienta («sin camino») cuyo motivo aún no
    dice «leída» (lectura una a una, PENDIENTE 57; las 98 de motivo propio se leyeron a mano antes).
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "scripts" / "tenant_audit_baseline.txt"
LIBRES = {"sin_filtro_de_tenant", "contexto_de_sistema", "trabajo_de_sistema", "modo_plataforma"}
EMPRESA = {"con_empresa", "como_organizacion", "en_cada_organizacion", "publicar_contexto_de_tenant",
           "fijar_contexto", "publicar_empresa", "fijar_empresa_fuera_de_peticion"}
#: Las que dejan la sesión en una empresa para lo que sigue (sin `with`): marcan el corte.
PUBLICAN = {"publicar_empresa", "publicar_contexto_de_tenant", "fijar_contexto", "fijar_empresa_fuera_de_peticion"}
LANZADORES = {"encolar", "add_task", "add_job", "submit", "run_in_executor", "Thread", "Timer", "create_task",
              "apply_async", "delay"}
RUTAS_DE_PLATAFORMA = {"app/api/v1/endpoints/auth.py", "app/api/v1/endpoints/organizations.py"}
SIN_CORTE = 10 ** 9


def _nombre(call: ast.Call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else getattr(f, "attr", None)


class Funcion:
    def __init__(self, mod, ruta, qual, node):
        self.mod, self.ruta, self.qual, self.node = mod, ruta, qual, node
        self.llamadas: list = []          # fuera de bloques libres o de empresa
        self.llamadas_libres: list = []   # dentro de un bloque libre
        self.lineas_libres: set = set()
        self.lanza: list = []
        self.declara_sistema = False
        self.corte = SIN_CORTE            # línea de la primera llamada que fija empresa
        self.sesion_de_sistema = any("sesion_de_sistema(" in ast.unparse(d)
                                     for d in node.args.defaults + node.args.kw_defaults if d is not None)
        self.decoradores = [ast.unparse(d) for d in node.decorator_list]


def _visitar(fn: Funcion, n, en_libre: bool, en_empresa: bool) -> None:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
        return
    if isinstance(n, (ast.With, ast.AsyncWith)):
        libre, empresa = en_libre, en_empresa
        for item in n.items:
            c = item.context_expr
            if isinstance(c, ast.Call):
                libre = libre or _nombre(c) in LIBRES
                empresa = empresa or _nombre(c) in EMPRESA
            _visitar(fn, c, en_libre, en_empresa)
        if libre and not empresa:
            fn.lineas_libres.update(x.lineno for b in n.body for x in ast.walk(b) if hasattr(x, "lineno"))
        for b in n.body:
            _visitar(fn, b, libre and not empresa, empresa)
        return
    if isinstance(n, ast.Call):
        nm = _nombre(n)
        if nm == "declarar_sistema":
            fn.declara_sistema = True
        if nm in PUBLICAN and not (nm == "fijar_contexto" and len(n.args) > 1
                                  and isinstance(n.args[1], ast.Constant) and n.args[1].value is None):
            fn.corte = min(fn.corte, n.lineno)
        if nm in LANZADORES:
            kws = {k.arg: k.value for k in n.keywords}
            en_su_empresa = nm == "encolar" and ("_sesion" in kws or (
                "_organizacion" in kws and not (isinstance(kws["_organizacion"], ast.Constant)
                                                and kws["_organizacion"].value is None)))
            refs = [] if en_su_empresa else list(n.args[:2]) + [kws[k] for k in ("target", "func") if k in kws]
            fn.lanza += [r for r in refs if isinstance(r, (ast.Name, ast.Attribute))]
        if nm and not en_empresa:
            (fn.llamadas_libres if en_libre else fn.llamadas).append(n)
    if (isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and n.value.value is False
            and any(isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant)
                    and t.slice.value == "is_superadmin" for t in n.targets)):
        fn.corte = min(fn.corte, n.lineno)   # `info["is_superadmin"] = False`: publica la empresa a mano
    if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and n.slice.value == "bypass_tenant_filter":
        fn.declara_sistema = True
    for c in ast.iter_child_nodes(n):
        _visitar(fn, c, en_libre, en_empresa)


def _modulo(p: Path) -> str:
    partes = list(p.relative_to(ROOT).with_suffix("").parts)
    return ".".join(partes[:-1] if partes[-1] == "__init__" else partes)


def indexar():
    funciones: list[Funcion] = []
    imports: dict = defaultdict(dict)
    defs: dict = defaultdict(lambda: defaultdict(list))
    ficheros = sorted((ROOT / "app").rglob("*.py"))
    modulos = {_modulo(p) for p in ficheros}
    for p in ficheros:
        mod, ruta = _modulo(p), p.relative_to(ROOT).as_posix()
        try:
            arbol = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        paquete = mod if p.name == "__init__.py" else mod.rsplit(".", 1)[0]
        for n in ast.walk(arbol):
            if isinstance(n, ast.Import):
                for a in n.names:
                    imports[mod][a.asname or a.name.split(".")[0]] = ("mod", a.name if a.asname else a.name.split(".")[0])
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level:
                    pk = paquete.split(".")
                    pk = pk[: len(pk) - (n.level - 1)] if n.level > 1 else pk
                    base = ".".join(pk + ([n.module] if n.module else []))
                for a in n.names:
                    full = f"{base}.{a.name}"
                    imports[mod][a.asname or a.name] = ("mod", full) if full in modulos else ("sym", base, a.name)

        def bajar(nodo, prefijo):
            for h in ast.iter_child_nodes(nodo):
                if isinstance(h, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    f = Funcion(mod, ruta, prefijo + h.name, h)
                    for b in h.body:
                        _visitar(f, b, False, False)
                    funciones.append(f)
                    defs[mod][h.name].append(f)
                    bajar(h, prefijo + h.name + ".")
                elif isinstance(h, ast.ClassDef):
                    bajar(h, prefijo + h.name + ".")
                elif not isinstance(h, ast.Lambda):
                    bajar(h, prefijo)
        bajar(arbol, "")
    return funciones, imports, defs


def alcance(ambiguedad: int) -> dict:
    funciones, imports, defs = indexar()
    por_nombre: dict = defaultdict(list)
    for f in funciones:
        por_nombre[f.qual.split(".")[-1]].append(f)

    def simbolo(mod, name, prof=0):
        if prof > 6:
            return []
        if defs[mod].get(name):
            return defs[mod][name]
        imp = imports[mod].get(name)
        return simbolo(imp[1], imp[2], prof + 1) if imp and imp[0] == "sym" else []

    def resolver(f, fn):
        if isinstance(fn, ast.Name):
            return simbolo(f.mod, fn.id)
        if isinstance(fn, ast.Attribute):
            v = fn.value
            if isinstance(v, ast.Name):
                if v.id in ("self", "cls"):
                    return defs[f.mod].get(fn.attr, [])
                imp = imports[f.mod].get(v.id)
                if imp and imp[0] == "mod":
                    return simbolo(imp[1], fn.attr)
                if imp and imp[0] == "sym":
                    return defs[imp[1]].get(fn.attr, [])
            candidatas = por_nombre.get(fn.attr, [])
            if len(candidatas) <= ambiguedad and not fn.attr.startswith("__"):
                return candidatas
        return []

    # Una llamada a una función que fija empresa (p. ej. `_leer` de la aprobación por correo, que acaba
    # en `publicar_empresa`) corta lo que viene después en quien la llama. Hasta el punto fijo.
    cambiado = True
    while cambiado:
        cambiado = False
        for f in funciones:
            for call in f.llamadas:
                if call.lineno < f.corte and any(g.corte < SIN_CORTE and g is not f for g in resolver(f, call.func)):
                    f.corte, cambiado = call.lineno, True

    raices: dict = {}
    for f in funciones:
        motivo = None
        if f.declara_sistema:
            motivo = "declara sistema"
        if f.sesion_de_sistema:
            motivo = "ruta con sesion_de_sistema"
        if f.ruta == "app/worker.py" and any("task" in d for d in f.decoradores):
            motivo = "tarea Celery"
        if f.ruta in RUTAS_DE_PLATAFORMA and f.decoradores:
            motivo = "ruta de plataforma"
        if motivo:
            raices[id(f)] = motivo
    for f in funciones:
        for ref in f.lanza:
            for g in resolver(f, ref):
                raices.setdefault(id(g), f"lanzada desde {f.ruta}:{f.qual}")
    libre: dict = {}
    pila = []
    for f in funciones:
        if id(f) in raices:
            libre[id(f)] = [f"{f.ruta}:{f.qual} ({raices[id(f)]})"]
            pila.append(f)
    for f in funciones:
        for call in f.llamadas_libres:
            for g in resolver(f, call.func):
                if id(g) not in libre:
                    libre[id(g)] = [f"{f.ruta}:{f.qual} (bloque libre)", f"{g.ruta}:{g.qual}"]
                    pila.append(g)
    while pila:
        f = pila.pop()
        for call in f.llamadas:
            if call.lineno > f.corte:
                continue
            for g in resolver(f, call.func):
                if id(g) not in libre:
                    libre[id(g)] = libre[id(f)] + [f"{g.ruta}:{g.qual}"]
                    pila.append(g)
    salida: dict = defaultdict(list)
    for f in funciones:
        salida[f.ruta].append({"qual": f.qual, "ini": f.node.lineno, "fin": f.node.end_lineno,
                               "libre": libre.get(id(f)), "lineas_libres": f.lineas_libres, "corte": f.corte})
    return salida


def entradas(grafo: dict) -> list[dict]:
    """Cada entrada de la línea base con su función y, si la hay, la cadena desde un contexto libre."""
    cache: dict = {}
    out = []
    for raw in BASELINE.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        ident, _, motivo = raw.partition("  ## ")
        ruta, _, sent = ident.strip().partition(":")
        if ruta not in cache:
            p = ROOT / ruta
            cache[ruta] = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
        lineas = [i + 1 for i, linea in enumerate(cache[ruta]) if re.sub(r"\s+", " ", linea.strip()) == sent]
        cadenas, en_bloque, funcs = [], False, []
        for n in lineas:
            f = max((x for x in grafo.get(ruta, []) if x["ini"] <= n <= x["fin"]), key=lambda x: x["ini"], default=None)
            if f is None:
                continue
            funcs.append(f["qual"])
            en_bloque = en_bloque or n in f["lineas_libres"]
            if f["libre"] and n <= f["corte"]:
                cadenas.append(f["libre"])
        out.append({"ident": ident.strip(), "motivo": motivo.strip(), "lineas": lineas, "funciones": funcs,
                    "en_bloque_libre": en_bloque, "cadena": cadenas[0] if cadenas else None})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ambiguedad", type=int, default=1)
    ap.add_argument("--pendientes", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--sin-leer", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    if args.sin_leer:
        sin_leer = [r.partition("  ## ")[0] for r in BASELINE.read_text(encoding="utf-8").splitlines()
                    if r.strip() and not r.startswith("#") and "sin camino" in r.partition("  ## ")[2]
                    and not r.partition("  ## ")[2].startswith("leída ")]
        print("\n".join(sin_leer))
        print(f"[alcance] sin leer una a una: {len(sin_leer)}")
        return 0
    filas = entradas(alcance(args.ambiguedad))
    riesgo = [e for e in filas if e["cadena"] or e["en_bloque_libre"]]
    if args.pendientes:
        riesgo = [e for e in riesgo if not any(m in e["motivo"] for m in ("revisado 09-12-2026", "leída 09-12-2026"))]
    for e in riesgo:
        cadena = " > ".join(c.split(":")[-1] for c in (e["cadena"] or ["(bloque libre)"]))
        print(f"{e['ident'][:160]}\n    {cadena}")
    print(f"[alcance] entradas: {len(filas)}; alcanzables sin filtro: "
          f"{sum(1 for e in filas if e['cadena'] or e['en_bloque_libre'])}; listadas: {len(riesgo)}")
    if args.json:
        Path(args.json).write_text(json.dumps(filas, ensure_ascii=False, default=list), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
