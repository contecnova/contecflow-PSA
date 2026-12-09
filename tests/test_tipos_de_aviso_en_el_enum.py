"""Todo tipo de aviso que se manda está en `NotificationType` (migración 304, PENDIENTE 55 [A1], 09-12-2026).

En PostgreSQL `notifications.type` es un enum nativo: un tipo que no está en él hace fallar el INSERT y deja la sesión
inservible. Midiendo el rendimiento en Docker, el primer login desde una IP nueva daba 500 por la alerta de seguridad
(`security_alert`); otros seis tipos estaban igual. En SQLite (los tests) el enum es texto y nunca fallaba: por eso este
vigilante lee el código (AST) en vez de esperar a que falle una petición.
"""
from __future__ import annotations

import ast
from pathlib import Path

from app.models.avisos import NotificationType

RAIZ = Path(__file__).resolve().parent.parent
FUNCIONES = {"notify_user", "notify_role", "notify_users"}


def _constantes_de_modulo(arbol: ast.Module) -> dict[str, str]:
    salida = {}
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and isinstance(nodo.value, ast.Constant) and isinstance(nodo.value.value, str):
            for destino in nodo.targets:
                if isinstance(destino, ast.Name):
                    salida[destino.id] = nodo.value.value
    return salida


def _tipos_mandados() -> dict[str, list[str]]:
    usos: dict[str, list[str]] = {}
    for fichero in (RAIZ / "app").rglob("*.py"):
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        constantes = _constantes_de_modulo(arbol)
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.Call):
                continue
            nombre = getattr(nodo.func, "id", None) or getattr(nodo.func, "attr", None)
            if nombre not in FUNCIONES or len(nodo.args) < 3:
                continue
            arg = nodo.args[2]
            valor = arg.value if isinstance(arg, ast.Constant) else constantes.get(getattr(arg, "id", ""))
            if isinstance(valor, str):
                usos.setdefault(valor, []).append(f"{fichero.relative_to(RAIZ)}:{nodo.lineno}")
    return usos


def test_los_tipos_de_aviso_que_se_mandan_estan_en_el_enum():
    validos = {t.value for t in NotificationType}
    usos = _tipos_mandados()
    assert len(usos) >= 5, "el vigilante no encuentra llamadas a notify_*: revisar el análisis"
    faltan = {t: sitios for t, sitios in usos.items() if t not in validos}
    assert not faltan, ("tipos de aviso que PostgreSQL rechazaría (añadir a NotificationType y al enum con una "
                        f"migración): {faltan}")


def test_la_migracion_304_anade_al_enum_los_tipos_nuevos():
    texto = (RAIZ / "alembic" / "versions" / "304_tipos_de_aviso_que_faltaban.py").read_text(encoding="utf-8")
    for t in ("security_alert", "alm_onboarding", "alm_offboarding", "aviso_seguridad", "cierre_reapertura", "info",
              "pam_elevacion"):
        assert f'"{t}"' in texto and t in {x.value for x in NotificationType}, t
