"""setup.bat y setup.sh hacen lo mismo (PENDIENTE 83): mismas órdenes, mismos programas y misma ayuda."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BAT = (RAIZ / "setup.bat").read_text(encoding="utf-8")
SH = (RAIZ / "setup.sh").read_text(encoding="utf-8")


def _de_la_ayuda(texto: str, lanzador: str) -> set[str]:
    return set(re.findall(rf'echo "?\s+{re.escape(lanzador)} ([a-z0-9-]+)', texto))


def test_la_ayuda_ofrece_las_mismas_ordenes():
    de_bat, de_sh = _de_la_ayuda(BAT, "setup.bat"), _de_la_ayuda(SH, "./setup.sh")
    assert len(de_bat) > 15
    assert de_bat == de_sh


def test_llaman_a_los_mismos_programas():
    programas = [set(re.findall(r"scripts[\\/](\w+\.py)", re.sub(r"(?m)^\s*(?:#|::|REM ).*$", "", t))) for t in (BAT, SH)]
    assert programas[0] == programas[1]


def test_windows_no_pierde_argumentos():
    """`pruebas-intrusion <url> --opción`: antes solo pasaba el primero."""
    for programa in ("prueba_recuperacion", "pruebas_intrusion", "migrar_almacen_a_s3"):
        assert f'{programa}.py" %2 %3 %4 %5 %6' in BAT
