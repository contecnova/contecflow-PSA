"""Traducción del manual (scripts/manual_traducir.py, docs/MANUAL.md): solo se traduce lo que cambia."""
import importlib.util
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("manual_traducir", RAIZ / "scripts" / "manual_traducir.py")
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)

PAGINA = "---\ntitulo: Horas\n---\n## Uno\n\nPulsa {{a.b}}.\n\n## Dos\n\nTexto.\n"


@pytest.fixture
def manual(tmp_path):
    (tmp_path / "contenido" / "es").mkdir(parents=True)
    (tmp_path / "contenido" / "es" / "horas.md").write_text(PAGINA, encoding="utf-8")
    return tmp_path


def _estado(manual):
    return json.loads((manual / "estado.json").read_text(encoding="utf-8"))


def test_traduce_una_vez_y_luego_solo_la_seccion_que_cambia(manual):
    pedidas = []

    def traducir(texto, idioma):
        pedidas.append((texto.splitlines()[0], idioma))
        return texto.replace("Texto", "Text")

    assert mt.actualizar(manual, traducir=traducir, avisar=lambda _m: None) == 0
    assert len(pedidas) == 6 and _estado(manual) == {"horas": {"en": "sin_revisar", "zh": "sin_revisar"}}
    mt.dar_por_revisada(manual, "horas", "en")
    assert _estado(manual) == {"horas": {"zh": "sin_revisar"}}

    pedidas.clear()
    (manual / "contenido" / "es" / "horas.md").write_text(PAGINA.replace("Pulsa", "Elige"), encoding="utf-8")
    assert mt.actualizar(manual, traducir=traducir, avisar=lambda _m: None) == 0
    assert pedidas == [("## Uno", "en"), ("## Uno", "zh")]
    assert "Text." in (manual / "contenido" / "en" / "horas.md").read_text(encoding="utf-8")


def test_sin_proveedor_avisa_y_no_rompe_lo_traducido(manual):
    mt.actualizar(manual, traducir=lambda t, _i: t, avisar=lambda _m: None)
    (manual / "contenido" / "es" / "horas.md").write_text(PAGINA + "\n## Tres\n\nNuevo.\n", encoding="utf-8")
    assert mt.actualizar(manual, traducir=None, avisar=lambda _m: None) == 2
    assert _estado(manual)["horas"] == {"en": "desfasada", "zh": "desfasada"}
    assert (manual / "contenido" / "en" / "horas.md").exists()


def test_una_traduccion_que_toca_un_boton_no_se_guarda(manual):
    assert mt.actualizar(manual, traducir=lambda t, _i: t.replace("{{a.b}}", "Save"), avisar=lambda _m: None) == 2
    assert not (manual / "contenido" / "en" / "horas.md").exists()


def test_el_manual_de_verdad_esta_al_dia():
    """Si falla: `python scripts/manual_traducir.py` (o traducir a mano y `--revisada`)."""
    huellas = json.loads((mt.MANUAL / "huellas.json").read_text(encoding="utf-8"))
    atrasadas = [f"{f.stem} ({i})" for f in (mt.MANUAL / "contenido" / "es").glob("*.md") for i in mt.DESTINOS
                 if huellas.get(f.stem, {}).get(i) != [mt.huella(s) for s in mt.secciones(f.read_text(encoding="utf-8"))]]
    assert atrasadas == []


def test_una_traduccion_escrita_fuera_se_apunta_sin_darla_por_revisada(manual):
    (manual / "contenido" / "en").mkdir(parents=True)
    (manual / "contenido" / "en" / "horas.md").write_text(PAGINA, encoding="utf-8")
    assert mt.registrar(manual) == 1 and mt.registrar(manual) == 0
    assert _estado(manual) == {"horas": {"en": "sin_revisar"}}
