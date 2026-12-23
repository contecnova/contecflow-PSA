"""PENDIENTE 146: un único reloj, mypy gradual que solo crece y tsc estricto en la prueba final."""
import ast
import configparser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

#: Los módulos con tipos a 22-12-2026. La lista de mypy.ini puede crecer, nunca perder uno.
MINIMO_CON_TIPOS = {
    "app/core/timeutil.py", "app/core/dinero.py", "app/core/indice_de_rutas.py", "app/core/antivirus.py",
    "app/core/encryption.py", "app/services/analitica/pregunta/pertinencia.py",
}


def _lista_de_mypy() -> set[str]:
    ini = configparser.ConfigParser()
    ini.read(RAIZ / "mypy.ini", encoding="utf-8")
    return {f.strip() for f in ini.get("mypy", "files").replace("\n", ",").split(",") if f.strip()}


def test_la_lista_de_mypy_solo_crece():
    lista = _lista_de_mypy()
    assert MINIMO_CON_TIPOS <= lista
    assert all((RAIZ / f).is_file() for f in lista)


def test_un_unico_reloj_utc():
    """Nadie define su propia función de una línea `return datetime.now(<utc>)`: se usa app/core/timeutil.py."""
    copias = []
    for f in (RAIZ / "app").rglob("*.py"):
        if f.name == "timeutil.py" and f.parent.name == "core":
            continue
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.FunctionDef) and not nodo.args.args and len(nodo.body) == 1:
                cuerpo = ast.unparse(nodo.body[0])
                if cuerpo.startswith("return datetime.now(") and ("utc" in cuerpo.lower()) and cuerpo.endswith(")"):
                    copias.append(f"{f.relative_to(RAIZ)}:{nodo.lineno} {nodo.name}")
    assert not copias, copias


def test_la_prueba_final_usa_tsc_estricto_y_mypy():
    texto = (RAIZ / "scripts" / "probar_lo_tocado.py").read_text(encoding="utf-8")
    assert '"tsconfig.strict.json"' in texto
    assert '"mypy"' in texto
