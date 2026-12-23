"""PENDIENTE 155: reloj fijo para los tests y README corto."""
import re
from datetime import UTC, date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
#: Ficheros de tests que leen el reloj real (`date.today()`, `datetime.now()`, `datetime.utcnow()`).
#: 22-12-2026: 90. 23-12-2026 (PENDIENTE 158): 1. El resto usa `reloj_fijo` (pytestmark por fichero) y `timeutil`.
#: Queda `test_bi_metrics_equivalencia.py`: compara contra una copia congelada del código viejo
#: (tests/_fixtures/metrics_pre_refactor.py) que llama a `datetime.now(timezone.utc)` directamente, fuera de timeutil,
#: y su fixture de módulo no puede pedir `reloj_fijo`; con reloj fijo en uno y real en el otro no cuadraría.
#: Solo puede bajar: un test nuevo que dependa del día usa la fixture `reloj_fijo` (tests/conftest.py).
CUOTA_RELOJ_REAL = 1
_RELOJ_REAL = re.compile(r"\bdate\.today\(\)|\bdatetime\.(now|utcnow)\(\)")
#: El README es la entrada (qué es, arranque, índice); la guía de implantación y el manual funcional, en docs/.
MAX_LINEAS_README = 300


def test_el_reloj_real_en_tests_solo_baja():
    usan = sorted(f.name for f in (RAIZ / "tests").glob("test_*.py")
                  if f.name != Path(__file__).name and _RELOJ_REAL.search(f.read_text(encoding="utf-8")))
    assert len(usan) <= CUOTA_RELOJ_REAL, f"{len(usan)} > {CUOTA_RELOJ_REAL}: use la fixture reloj_fijo"


def test_la_fixture_fija_y_avanza_la_hora(reloj_fijo):
    from app.core import timeutil
    reloj_fijo.fijar(datetime(2026, 1, 31, 23, 59, tzinfo=UTC))
    assert timeutil.utcnow_aware() == datetime(2026, 1, 31, 23, 59, tzinfo=UTC)
    assert timeutil.utcnow() == datetime(2026, 1, 31, 23, 59)
    reloj_fijo.avanzar(minutes=2)
    assert timeutil.utcnow_aware().date() == date(2026, 2, 1)


def test_readme_corto_y_manual_aparte():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert len(readme.splitlines()) <= MAX_LINEAS_README
    for doc in ("docs/MANUAL_FUNCIONAL.md", "docs/GUIA_DE_IMPLANTACION.md"):
        assert doc in readme
        assert (RAIZ / doc).is_file()
