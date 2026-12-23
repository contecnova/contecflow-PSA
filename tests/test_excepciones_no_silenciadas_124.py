"""Vigilante 124: un `except` que solo registra en debug o hace `pass` debe decir por que.

Mide en `app/` los `except` cuyo cuerpo es solo `logger.debug(...)`/`pass` y que no
llevan comentario con el motivo (en la linea del `except`, en el cuerpo o en la
linea justo encima). Esa cuota solo puede bajar. En los modulos criticos (dinero,
seguridad, auditoria, integraciones) la cuota es cero: ahi un fallo se registra en
`warning`/`exception` o se propaga.
"""
from __future__ import annotations

import ast
import io
import tokenize
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
APP = RAIZ / "app"

# Medido el 22-12-2026 tras el barrido (antes: 178). Solo puede bajar. Quedan 4 en app/main.py (no se tocó en este encargo).
CUOTA_SIN_MOTIVO = 4

# Fragmentos de ruta de los modulos criticos: cuota cero.
CRITICOS = (
    "cobro", "factur", "invoice", "billing", "cadena_auditoria", "settings_audit",
    "app/core/security", "seguridad_de_cuentas/", "session_security", "abac",
    "integration_credentials", "approval_engine/por_correo", "auth_service/",
    "ticket_a_pr/", "antivirus", "csrf",
)


def _es_silencio(h: ast.ExceptHandler) -> bool:
    for s in h.body:
        if isinstance(s, ast.Pass):
            continue
        if (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                and isinstance(s.value.func, ast.Attribute) and s.value.func.attr == "debug"):
            continue
        return False
    return True


def _sin_motivo():
    res = []
    for p in sorted(APP.rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        src = p.read_text(encoding="utf-8", errors="ignore")
        try:
            arbol = ast.parse(src)
        except SyntaxError:
            continue
        lineas = src.splitlines()
        comentarios = set()
        try:
            for t in tokenize.generate_tokens(io.StringIO(src).readline):
                if t.type == tokenize.COMMENT:
                    comentarios.add(t.start[0])
        except tokenize.TokenError:
            pass
        for h in ast.walk(arbol):
            if not isinstance(h, ast.ExceptHandler) or not _es_silencio(h):
                continue
            fin = h.body[-1].end_lineno
            if any(n in comentarios for n in range(h.lineno, fin + 1)):
                continue
            previa = h.lineno - 1
            if previa in comentarios and lineas[previa - 1].lstrip().startswith("#"):
                continue
            res.append(f"{rel}:{h.lineno}")
    return res


def test_cuota_de_excepciones_sin_motivo_solo_baja():
    medido = _sin_motivo()
    assert len(medido) <= CUOTA_SIN_MOTIVO, (
        f"{len(medido)} `except` silenciosos sin motivo (cuota {CUOTA_SIN_MOTIVO}): "
        + ", ".join(medido[:15]))


def test_modulos_criticos_sin_excepciones_silenciosas():
    malos = [m for m in _sin_motivo() if any(c in m for c in CRITICOS)]
    assert not malos, "En modulos criticos registra en warning/exception o propaga: " + ", ".join(malos)
