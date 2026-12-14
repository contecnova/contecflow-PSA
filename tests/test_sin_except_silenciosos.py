"""Auditoria 2026-11 (#25): ningun `except Exception` se traga el error sin rastro.

Habia 207. Se corrigieron con scripts/codemods/except_silenciosos.py (log con la
traza: warning si el try hace E/S, debug si no). Esto impide que vuelvan.
"""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "app"
LOG = {"debug", "info", "warning", "error", "exception", "critical", "log", "print_exc", "capture_exception", "warn"}


def _amplio(t):
    if t is None:
        return True
    n = t.id if isinstance(t, ast.Name) else (t.attr if isinstance(t, ast.Attribute) else None)
    return n in ("Exception", "BaseException")


#: 10-12-2026 (PENDIENTE 62): funciones que reciben la excepción y siempre dejan rastro (log o raise; lo comprueba
#: `test_los_delegados_dejan_rastro`). PENDIENTE 55 [A3] sacó a ellas los 71 `except` de métricas y OLAP que
#: devolvían `[]` (ahora 503 con código) y los dos de la pregunta analítica (`logger.exception` + evento de fallo).
DELEGADOS = {
    "metrica_fallida": "services/metrics/_registro.py",
    "_fallo": "services/olap/query_engine.py",
    "_ev_sin_empezar": "services/analitica/pregunta/flujo.py",
    "_ev_de_fallo": "services/analitica/pregunta/flujo.py",
    # 14-12-2026 (punto 62): el fallo de Redis de la caché común y el de la réplica de lectura se registran (warning)
    # en una sola función para no repetir el mensaje en cada `except`.
    "_fallo_redis": "core/cache_compartida.py",
    "marcar_caida": "db/lectura.py",
}


def _deja_rastro(body):
    for nodo in ast.walk(ast.Module(body=body, type_ignores=[])):
        if isinstance(nodo, ast.Raise):
            return True
        if isinstance(nodo, ast.Call):
            f = nodo.func
            if (f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")) in LOG:
                return True
    return False


def _delega(body):
    return any(isinstance(n, ast.Call) and getattr(n.func, "id", None) in DELEGADOS
               for n in ast.walk(ast.Module(body=body, type_ignores=[])))


def test_ningun_except_amplio_silencioso():
    fuera = []
    for f in RAIZ.rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ExceptHandler) and _amplio(n.type) and not (_deja_rastro(n.body) or _delega(n.body)):
                fuera.append(f"{f.relative_to(RAIZ).as_posix()}:{n.lineno}")
    assert fuera == [], "except Exception sin log ni raise:\n" + "\n".join(fuera)


def test_los_delegados_dejan_rastro():
    for nombre, fichero in DELEGADOS.items():
        arbol = ast.parse((RAIZ / fichero).read_text(encoding="utf-8"))
        defs = [n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == nombre]
        assert len(defs) == 1 and _deja_rastro(defs[0].body), f"{fichero}:{nombre} no deja rastro"
