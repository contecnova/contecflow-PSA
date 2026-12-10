"""10-12-2026 (PENDIENTE 62): las escrituras de /documents con `Depends(_LECTOR)` (`documentos.ver`, que abre el módulo)
exigen además el nivel sobre ESE documento (`check_document_access` editor/admin, o la reserva, que lo exige) o ABAC
al crear. Sin esto, «ver» bastaría para escribir. Medido: 14 escrituras, todas con su comprobación."""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FICHERO = RAIZ / "app/api/v1/endpoints/documents.py"
ESCRITURA = {"post", "put", "patch", "delete"}
COMPROBACIONES = ("check_document_access", "enforce_abac", "_reserva.reservar", "_reserva.liberar")
#: Escrituras exentas, con su motivo (hoy ninguna: todas comprueban).
SIN_DOCUMENTO: dict[str, str] = {}


def _escrituras_con_lector():
    arbol = ast.parse(FICHERO.read_text(encoding="utf-8"))
    for nodo in arbol.body:
        if not isinstance(nodo, ast.FunctionDef):
            continue
        metodos = {d.func.attr for d in nodo.decorator_list
                   if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)}
        fuente = ast.get_source_segment(FICHERO.read_text(encoding="utf-8"), nodo) or ""
        if metodos & ESCRITURA and "Depends(_LECTOR)" in fuente:
            yield nodo.name, fuente


def test_cada_escritura_con_lector_exige_nivel_sobre_el_documento():
    escrituras = list(_escrituras_con_lector())
    assert len(escrituras) >= 14, f"se esperaban al menos 14 escrituras con _LECTOR y hay {len(escrituras)}"
    sin = [n for n, f in escrituras if n not in SIN_DOCUMENTO and not any(c in f for c in COMPROBACIONES)]
    assert not sin, f"escrituras de /documents que solo exigen «ver»: {sin}"


def test_la_reserva_exige_editor_y_forzar_admin():
    fuente = (RAIZ / "app/services/reserva_de_documentos.py").read_text(encoding="utf-8")
    assert "DocumentAccessLevel.editor" in fuente and "DocumentAccessLevel.admin" in fuente
