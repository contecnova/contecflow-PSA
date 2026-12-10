"""10-12-2026 (PENDIENTE 65, DECISIONES §10): la cobertura solo informa; enseña lo que baja y los ficheros nuevos."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "cobertura", Path(__file__).resolve().parents[1] / "scripts" / "cobertura.py")
cob = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cob)


def test_enseña_lo_que_baja_y_los_nuevos():
    antes = {"backend": {"app/a.py": [90, 100], "app/b.py": [50, 100]}}
    ahora = {"backend": {"app/a.py": [80, 100], "app/b.py": [50, 100], "app/c.py": [9, 20]}}
    lineas = cob.comparar(antes, ahora, {"app/c.py"})
    assert "[backend] app/a.py: 90.0% -> 80.0% (BAJA)" in lineas
    assert "[backend] NUEVO app/c.py: 45.0% (9/20 líneas)" in lineas
    assert not any("app/b.py" in x for x in lineas)
    assert any(x.startswith("[backend] total:") for x in lineas)


def test_frontend_nuevo_con_su_prefijo_y_sin_cambios_no_dice_nada():
    antes = {"frontend": {"src/x.ts": [10, 10]}}
    ahora = {"frontend": {"src/x.ts": [10, 10], "src/y.ts": [0, 4]}}
    assert cob.comparar(antes, ahora, {"frontend/src/y.ts"}) == [
        "[frontend] total: 100.0% -> 71.4% (BAJA)", "[frontend] NUEVO src/y.ts: 0.0% (0/4 líneas)"]
    assert cob.comparar(antes, antes, set()) == []


def test_nunca_sale_con_error_por_un_porcentaje():
    fuente = (Path(cob.__file__)).read_text(encoding="utf-8")
    assert "sys.exit(1)" not in fuente and "--umbral" not in fuente
