"""PENDIENTE 150: HSTS en nginx (solo sobre HTTPS), nada de la persona en el almacenamiento del navegador del portal y
sin documentación de la API en staging."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_hsts_en_nginx_solo_con_https_y_tambien_en_index_html():
    conf = (RAIZ / "frontend" / "nginx.frontend.conf").read_text(encoding="utf-8")
    assert re.search(r"map \$contecflow_forwarded_proto \$contecflow_hsts \{\s*https\s+\"max-age=\d+", conf)
    activas = [linea for linea in conf.splitlines() if not linea.strip().startswith("#")]
    assert sum("Strict-Transport-Security $contecflow_hsts always" in linea for linea in activas) == 2


def test_el_portal_no_guarda_el_perfil_en_el_navegador():
    src = RAIZ / "frontend" / "src"
    escrituras = []
    for f in list(src.rglob("*.ts")) + list(src.rglob("*.tsx")):
        if "__tests__" in f.parts or f.name.endswith((".test.ts", ".test.tsx")):
            continue
        texto = f.read_text(encoding="utf-8")
        if re.search(r"(setItem|guardarAlmacen)\(\s*'client_user'", texto):
            escrituras.append(f.name)
    assert not escrituras, escrituras
    contexto = (src / "pages" / "portal-client" / "portalClientContext.tsx").read_text(encoding="utf-8")
    pista = contexto.split("export function pistaDelPortal", 1)[1].split("\n}\n", 1)[0]
    for dato_personal in ("email", "name", "full_name", "id:", "phone", "company"):
        assert dato_personal not in pista, dato_personal


def test_sin_documentacion_de_la_api_en_staging():
    fuente = (RAIZ / "app" / "main.py").read_text(encoding="utf-8")
    assert 'settings.ENVIRONMENT not in ("production", "staging")' in fuente
