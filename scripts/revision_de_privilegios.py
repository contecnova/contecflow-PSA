"""Revisión de capacidades, privilegios y segregación de funciones (SoD) de toda la API (PENDIENTE 59).

Mide sobre la aplicación montada (`app.main.app`), no a ojo: recorre cada ruta de `/api/` con su grafo de
dependencias resuelto por FastAPI (las del router incluidas) y clasifica cada par (método, ruta):

1. **Guarda**: capacidad (`requiere_capacidad`, con la audiencia = intersección de roles de sus capacidades),
   superadmin, portal (cliente o proveedor), anónima declarada (`sesion_de_sistema`), solo sesión o nada.
2. **Escrituras sin guarda de capacidad**: POST/PUT/PATCH/DELETE con sesión de usuario pero sin capacidad ni
   superadmin. Cada una debe estar en `ESCRITURAS_SIN_CAPACIDAD` con su motivo (el control va en el servicio:
   lo propio, el alcance del proyecto...).
3. **Lecturas sensibles**: GET cuyo camino es de un tema sensible (`TEMAS_SENSIBLES`: costes, nóminas,
   evaluaciones, auditoría, RGPD, seguridad, credenciales...) y cuya audiencia incluye al empleado o al
   subcontratado (o solo pide sesión). Cada una debe estar en `LECTURAS_SENSIBLES_ABIERTAS` con su motivo.
4. **SoD**: escrituras de aprobación (aprobar, rechazar, decidir, revisar, firmar, validar...). Se sigue la
   llamada (endpoint y funciones de `app/` que llama, hasta `PROFUNDIDAD`) buscando la regla «quien pide no
   aprueba» (`exigir_que_no_sea_suyo` y equivalentes en `MARCAS_SOD`). Cada una sin regla debe estar en
   `APROBACIONES_SIN_SOD` con su motivo (no hay solicitante, decide un tercero, es la propia persona...).

Uso: ``python scripts/revision_de_privilegios.py`` (informe) o ``--json`` (datos). Sale con 1 si hay algo sin
clasificar. El vigilante es `tests/test_revision_de_privilegios_2026_12_09.py`; el resultado, en
`docs/seguridad/guardas_por_capacidad.md` §«Revisión del 09-12-2026».
"""
from __future__ import annotations

import ast
import importlib
import inspect
import json
import os
import re
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

ESCRITURA = {"POST", "PUT", "PATCH", "DELETE"}
ROLES_AMPLIOS = {"employee", "subcontractor"}
PROFUNDIDAD = 4

#: Palabras del camino que hacen sensible una lectura (datos de personas, dinero o seguridad).
TEMAS_SENSIBLES = re.compile(
    r"(salar|payroll|nomina|n[oó]mina|user-costs|cost-rates|rate-cards|/costs?\b|profitab|rentabil|margin"
    r"|performance|evaluaci|appraisal|disciplin|medical|salud|sanci"
    r"|audit-log|/audit\b|auditoria-de|cadena|gdpr|rgpd|privacy|dsr|consent"
    r"|/security|seguridad|sessions|credential|secret|api-key|apikey|/tokens?\b|scim|\bsso\b|saml|oidc|mfa|passkey"
    r"|abac|grc|\bsod\b|/governance|\bsoc\b|key-management|encryption|backup)", re.IGNORECASE)

#: Último segmento fijo del camino que hace una escritura «de aprobación» (decidir sobre lo que otro pidió).
#: Se mira el verbo del final, no el módulo: `/certificaciones/...` o `/approvals/workflows` no son decisiones.
APROBACION = re.compile(
    r"^(approve|approve-rca|approve-baseline|approval|reject|decide|decidir|decision|review|revisar|revisada"
    r"|sign|firmar|firmas|accept|aceptar|confirm|confirmar|aprobar|rechazar|certificar|validate)$", re.IGNORECASE)

#: Lo que cuenta como regla «quien pide no aprueba» en el código que alcanza la ruta.
MARCAS_SOD = ("exigir_que_no_sea_suyo", "sod_no_puedes_aprobar_lo_tuyo", "registrar_violacion_sod",
              "comprobar_sod", "verificar_sod", "_no_es_el_solicitante", "sod_check", "exigir_segregacion")
#: La misma regla escrita en línea: «el que pidió (o el afectado) es quien decide» → corte.
MARCA_SOD_EN_LINEA = re.compile(
    r"\.(requested_by|requester_id|requester_user_id|solicitante_id|submitted_by|created_by|author_id|user_id"
    r"|target_user_id|creada_por|creado_por|solicitado_por|pedido_por|subject_user_id"
    r"|pedida_por_user_id|pedido_por_user_id)"  # 10-12-2026 (PENDIENTE 62): reaperturas de periodo (PENDIENTE 54)
    r"\s*==\s*(actor|usuario|user|current_user|cu|u|viewer|quien)\.id\b")


@dataclass
class Par:
    metodo: str
    ruta: str
    funcion: str
    fichero: str
    tipo: str                       # capacidad | superadmin | portal | anonima | sesion | nada
    capacidades: list = field(default_factory=list)
    audiencia: list = field(default_factory=list)
    modulos: list = field(default_factory=list)
    sod: bool | None = None


# ── Grafo de dependencias ────────────────────────────────────────────────────

def _llamadas(dependant) -> list:
    salida, pila = [], [dependant]
    while pila:
        d = pila.pop()
        for sub in d.dependencies:
            salida.append(sub.call)
            pila.append(sub)
    return salida


def _clasificar(llamadas) -> tuple[str, list]:
    from app.core import deps
    from app.core.deps import RequiereCapacidad
    capacidades = sorted({c.capacidad for c in llamadas if isinstance(c, RequiereCapacidad)})
    nombres = {getattr(c, "__name__", type(c).__name__) for c in llamadas}
    if capacidades:
        return "capacidad", capacidades
    if deps.require_superadmin in llamadas:
        return "superadmin", []
    if any(n in nombres for n in ("get_current_client", "get_current_portal_client", "usuario_del_proveedor",
                                  "proveedor_actual", "get_current_supplier_user", "auditor_externo")):
        return "portal", []
    if deps.get_current_user in llamadas or "get_current_user" in nombres:
        return "sesion", []
    if any(getattr(c, "motivo_de_sistema", None) for c in llamadas):
        return "anonima", []
    return "nada", []


def _audiencia(capacidades) -> tuple[list, list]:
    from app.core.capacidades import CAPACIDADES
    roles = None
    modulos = []
    for c in capacidades:
        cap = CAPACIDADES[c]
        roles = set(cap.roles) if roles is None else roles & set(cap.roles)
        if cap.modulo:
            modulos.append(cap.modulo)
    return sorted(roles or ()), sorted(set(modulos))


def _desenvolver(f):
    while hasattr(f, "__wrapped__"):
        f = f.__wrapped__
    return f


def _fichero(f) -> str:
    try:
        return os.path.relpath(inspect.getsourcefile(_desenvolver(f)) or "?", RAIZ).replace("\\", "/")
    except TypeError:
        return "?"


def pares() -> list[Par]:
    from fastapi.routing import APIRoute
    from app.main import app
    salida, vistos = [], set()
    for r in app.routes:
        if not isinstance(r, APIRoute) or not r.path.startswith("/api/"):
            continue
        tipo, capacidades = _clasificar(_llamadas(r.dependant))
        audiencia, modulos = _audiencia(capacidades)
        for m in sorted(r.methods - {"HEAD", "OPTIONS"}):
            if (m, r.path) in vistos:
                continue
            vistos.add((m, r.path))
            salida.append(Par(m, r.path, getattr(_desenvolver(r.endpoint), "__qualname__", "?"),
                              _fichero(r.endpoint), tipo, capacidades, audiencia, modulos))
            salida[-1]._endpoint = r.endpoint  # type: ignore[attr-defined]
    return salida


# ── SoD: el código que alcanza la ruta ───────────────────────────────────────

def _fuente(f) -> str:
    try:
        return textwrap.dedent(inspect.getsource(_desenvolver(f)))
    except (OSError, TypeError):
        return ""


def _llamadas_de(f) -> list:
    """Funciones de `app/` que `f` llama por nombre (nombre suelto o `modulo.nombre`)."""
    f = _desenvolver(f)
    texto = _fuente(f)
    if not texto:
        return []
    try:
        arbol = ast.parse(texto)
    except SyntaxError:
        return []
    globales = getattr(f, "__globals__", {})
    salida = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        objetivo = None
        if isinstance(nodo.func, ast.Name):
            objetivo = globales.get(nodo.func.id)
        elif isinstance(nodo.func, ast.Attribute) and isinstance(nodo.func.value, ast.Name):
            base = globales.get(nodo.func.value.id)
            objetivo = getattr(base, nodo.func.attr, None) if base is not None else None
        objetivo = _desenvolver(objetivo) if objetivo is not None else None
        if callable(objetivo) and (getattr(objetivo, "__module__", "") or "").startswith("app."):
            salida.append(objetivo)
    # Importaciones dentro de la función: `from app.x import y` y `y(...)`.
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and (nodo.module or "").startswith("app."):
            try:
                modulo = __import__(nodo.module, fromlist=["_"])
            except Exception:  # noqa: BLE001,S112 — un import que falla aquí no es asunto de la medida
                continue
            for alias in nodo.names:
                obj = getattr(modulo, alias.name, None)
                if obj is None:   # submódulo aún no importado: `from app.paquete import submodulo`
                    try:
                        obj = importlib.import_module(f"{nodo.module}.{alias.name}")
                    except Exception:  # noqa: BLE001
                        obj = None
                nombre = alias.asname or alias.name
                if inspect.ismodule(obj):   # `from app.x import modulo as m` y `m.funcion(...)`
                    for atributo in set(re.findall(rf"\b{re.escape(nombre)}\.(\w+)\s*\(", texto)):
                        funcion = getattr(obj, atributo, None)
                        if callable(funcion):
                            salida.append(_desenvolver(funcion))
                elif callable(obj) and re.search(rf"\b{re.escape(nombre)}\s*[\.(]", texto):
                    salida.append(_desenvolver(obj))
    return salida


def _no_se_sigue() -> set:
    """Lo que la búsqueda de SoD no recorre: la guarda de capacidad (10-12-2026, PENDIENTE 62).

    Con PENDIENTE 54 la guarda mira las elevaciones activas de quien llama (`pam._activas_de`, con
    `E.user_id == user.id`), y esa línea casaba con `MARCA_SOD_EN_LINEA`: toda ruta con `requiere_capacidad`
    «alcanzaba» una regla SoD que no es suya. La guarda decide QUIÉN puede, no si pide y aprueba la misma persona."""
    from app.core import deps
    return {id(deps.requiere_capacidad), id(deps.RequiereCapacidad), id(deps.RequiereCapacidad.__call__)}


def alcanza_sod(endpoint) -> bool:
    vistas, frontera = _no_se_sigue(), [endpoint]
    for _ in range(PROFUNDIDAD + 1):
        siguiente = []
        for f in frontera:
            if id(f) in vistas:
                continue
            vistas.add(id(f))
            texto = _fuente(f)
            if any(m in texto for m in MARCAS_SOD) or MARCA_SOD_EN_LINEA.search(texto):
                return True
            siguiente.extend(_llamadas_de(f))
        frontera = siguiente
    return False


def _ultimo_segmento(ruta: str) -> str:
    fijos = [s for s in ruta.split("/") if s and not s.startswith("{")]
    return fijos[-1] if fijos else ""


def es_aprobacion(p: Par) -> bool:
    """Escritura cuyo último segmento fijo es un verbo de decisión (aprobar, rechazar, firmar...).
    `.../validate` solo cuenta tras un recurso con id (`/tickets/{id}/.../validate`), no la validación de un grafo."""
    if p.metodo not in ESCRITURA:
        return False
    ultimo = _ultimo_segmento(p.ruta)
    if ultimo.lower() == "validate" and not re.search(r"\{[^}]+\}/[\w-]+/validate$", p.ruta):
        return False
    return bool(APROBACION.match(ultimo))


def es_lectura_sensible_abierta(p: Par) -> bool:
    if p.metodo != "GET" or not TEMAS_SENSIBLES.search(p.ruta):
        return False
    if p.tipo == "sesion":
        return True
    return p.tipo == "capacidad" and bool(ROLES_AMPLIOS & set(p.audiencia))


# ── Clasificación con motivo (el vigilante exige que no quede nada fuera) ────

def _ruta_sin_version(ruta: str) -> str:
    return re.sub(r"^/api/v\d+", "", ruta)


def medir() -> dict:
    from scripts.privilegios_clasificados import (APROBACIONES_SIN_SOD, ESCRITURAS_SIN_CAPACIDAD,
                                                  LECTURAS_SENSIBLES_ABIERTAS)
    todos = pares()
    por_tipo: dict[str, int] = {}
    for p in todos:
        por_tipo[p.tipo] = por_tipo.get(p.tipo, 0) + 1
    escrituras = [p for p in todos if p.metodo in ESCRITURA]
    sin_capacidad = [p for p in escrituras if p.tipo in ("sesion", "nada")]
    lecturas = [p for p in todos if es_lectura_sensible_abierta(p)]
    aprobaciones = [p for p in todos if es_aprobacion(p) and p.tipo not in ("anonima", "nada")]
    for p in aprobaciones:
        p.sod = alcanza_sod(p._endpoint)  # type: ignore[attr-defined]

    def _clave(p):
        return f"{p.metodo} {_ruta_sin_version(p.ruta)}"

    def _sin_motivo(lista, clasificados):
        return sorted({_clave(p) for p in lista} - set(clasificados))

    def _sobrantes(lista, clasificados):
        return sorted(set(clasificados) - {_clave(p) for p in lista})

    sin_sod = [p for p in aprobaciones if not p.sod]
    return {
        "pares": len(todos),
        "por_tipo": dict(sorted(por_tipo.items())),
        "escrituras": len(escrituras),
        "escrituras_con_capacidad": sum(1 for p in escrituras if p.tipo == "capacidad"),
        "escrituras_sin_capacidad": sorted({_clave(p) for p in sin_capacidad}),
        "escrituras_sin_capacidad_sin_motivo": _sin_motivo(sin_capacidad, ESCRITURAS_SIN_CAPACIDAD),
        "escrituras_sin_capacidad_sobrantes": _sobrantes(sin_capacidad, ESCRITURAS_SIN_CAPACIDAD),
        "escrituras_sin_guarda": sorted({_clave(p) for p in escrituras if p.tipo == "nada"}),
        "lecturas_sensibles_abiertas": sorted({_clave(p) for p in lecturas}),
        "lecturas_sensibles_sin_motivo": _sin_motivo(lecturas, LECTURAS_SENSIBLES_ABIERTAS),
        "lecturas_sensibles_sobrantes": _sobrantes(lecturas, LECTURAS_SENSIBLES_ABIERTAS),
        "aprobaciones": len({_clave(p) for p in aprobaciones}),
        "aprobaciones_con_sod": len({_clave(p) for p in aprobaciones if p.sod}),
        "aprobaciones_sin_sod": sorted({_clave(p) for p in sin_sod}),
        "aprobaciones_sin_sod_sin_motivo": _sin_motivo(sin_sod, APROBACIONES_SIN_SOD),
        "aprobaciones_sin_sod_sobrantes": _sobrantes(sin_sod, APROBACIONES_SIN_SOD),
        "_detalle": {_clave(p): {"tipo": p.tipo, "capacidades": p.capacidades, "audiencia": p.audiencia,
                                 "funcion": p.funcion, "fichero": p.fichero}
                     for p in sin_capacidad + lecturas + sin_sod},
    }


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    os.environ.setdefault("TESTING", "1")
    r = medir()
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(f"Pares (método, ruta) de /api: {r['pares']}  por guarda: {r['por_tipo']}")
        print(f"Escrituras: {r['escrituras']}  con capacidad: {r['escrituras_con_capacidad']}  "
              f"sin capacidad (sesión o nada): {len(r['escrituras_sin_capacidad'])}  "
              f"sin ninguna guarda: {len(r['escrituras_sin_guarda'])}")
        print(f"Lecturas sensibles abiertas a empleado/subcontratado o solo sesión: "
              f"{len(r['lecturas_sensibles_abiertas'])}")
        print(f"Aprobaciones: {r['aprobaciones']}  con regla SoD alcanzable: {r['aprobaciones_con_sod']}  "
              f"sin ella: {len(r['aprobaciones_sin_sod'])}")
        for clave in ("escrituras_sin_capacidad_sin_motivo", "lecturas_sensibles_sin_motivo",
                      "aprobaciones_sin_sod_sin_motivo", "escrituras_sin_capacidad_sobrantes",
                      "lecturas_sensibles_sobrantes", "aprobaciones_sin_sod_sobrantes"):
            if r[clave]:
                print(f"\n{clave} ({len(r[clave])}):")
                for k in r[clave]:
                    d = r["_detalle"].get(k, {})
                    print(f"  {k}  [{d.get('tipo', '')} {','.join(d.get('capacidades', []))} "
                          f"{'/'.join(d.get('audiencia', []))}] {d.get('fichero', '')}::{d.get('funcion', '')}")
    pendiente = any(r[k] for k in r if k.endswith("_sin_motivo") or k.endswith("_sobrantes"))
    return 1 if pendiente else 0


if __name__ == "__main__":
    raise SystemExit(main())
