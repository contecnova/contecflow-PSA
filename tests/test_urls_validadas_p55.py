"""PENDIENTE 55 [A2]: ningún campo de URL de entrada sin validar el esquema (antes 41 de texto libre)."""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

from app.schemas._enlaces import EnlaceSeguro, UrlHttp

RAIZ = Path(__file__).resolve().parent.parent
#: No son URLs que se pinten ni a las que se llame, con su motivo.
PERMITIDOS = {
    "MessageCreate.linked_task_id", "MessageCreate.linked_ticket_id", "MessageCreate.linked_deliverable_id",
    "MessageCreate.linked_risk_id",       # identificadores, no URLs
    "AssetLinkIn.link_type",              # tipo de enlace del CMDB (texto de catálogo)
    "ErrorDelFrontend.url",               # la página donde falló el frontend: se guarda como texto, no se pinta
    "PersonaVisible.avatar_url",          # esquema de SALIDA (el de entrada valida `_url_de_avatar`)
}
_NOMBRE = re.compile(r"(url|link|href|website|endpoint|webhook)", re.I)


def _sin_validar():
    for p in [*(RAIZ / "app/schemas").rglob("*.py"), *(RAIZ / "app/api").rglob("*.py")]:
        arbol = ast.parse(p.read_text(encoding="utf-8"))
        for c in ast.walk(arbol):
            if not isinstance(c, ast.ClassDef) or re.search(r"(Out|Public|Response|Read)$", c.name):
                continue
            validados = {a.value for n in ast.walk(c) if isinstance(n, ast.FunctionDef) for d in n.decorator_list
                         if isinstance(d, ast.Call) and getattr(d.func, "id", "") in ("field_validator", "validator")
                         for a in d.args if isinstance(a, ast.Constant)}
            for st in c.body:
                if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                    nombre, tipo = st.target.id, ast.unparse(st.annotation)
                    if (_NOMBRE.search(nombre) and re.search(r"\bstr\b", tipo) and nombre not in validados
                            and f"{c.name}.{nombre}" not in PERMITIDOS):
                        yield f"{p.relative_to(RAIZ)}:{st.lineno} {c.name}.{nombre}"


def test_vigilante_urls_de_entrada_validadas():
    assert list(_sin_validar()) == [], "usa EnlaceSeguro / UrlHttp / UrlHttpOpcional de app/schemas/_enlaces.py"


class _M(BaseModel):
    pintado: EnlaceSeguro = None
    destino: UrlHttp


@pytest.mark.parametrize("malo", ["javascript:alert(1)", "java\tscript:alert(1)", "data:text/html,x", "file:///etc/passwd"])
def test_esquemas_peligrosos_rechazados(malo):
    with pytest.raises(ValidationError):
        _M(pintado=malo, destino="https://ok.example")
    with pytest.raises(ValidationError):
        _M(destino=malo)


def test_destino_exige_servidor_y_enlace_admite_ruta_propia():
    with pytest.raises(ValidationError):
        _M(destino="/api/v1/x")
    assert _M(pintado="/uploads/logo.png", destino="https://hooks.example/x").pintado == "/uploads/logo.png"


def test_branding_rechaza_javascript(client, admin_token):
    from tests.conftest import auth
    r = client.put("/api/v1/orgs/1/branding", json={"privacy_url": "javascript:alert(1)"}, headers=auth(admin_token))
    assert r.status_code == 422 and "privacy_url" in r.text, r.text
