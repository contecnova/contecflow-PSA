"""PENDIENTE 145 (22-12-2026): el registro de controles GRC es válido y cubre el inventario.

`docs/grc/REGISTRO_DE_CONTROLES.md` es lo que se entrega a un auditor externo (una fila por control, con dueño,
frecuencia y evidencia); `docs/INVENTARIO_GRC_BPM.md` es el diario por cambio. Estas pruebas usan
`scripts/registro_de_controles.py` y fallan si:

1. una fila tiene un campo vacío, un id repetido, un dueño, tipo o frecuencia fuera de las listas, una evidencia
   (fichero, función o tarea programada) que no existe o una sección del inventario que no existe;
2. una subsección `7.x` del inventario no la cita ningún control y no está en la lista de exentas con motivo;
3. una exenta ya la cita un control (la lista no debe quedarse vieja) o ya no existe en el inventario;
4. el inventario deja de avisar de que es el diario y el registro es lo auditable.
"""
from __future__ import annotations

import importlib.util
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[1]

# Subsecciones 7.x del inventario sin control propio, con el motivo. Solo puede bajar.
EXENTAS = {
    "7.46": "Detalle de solo lectura de los playbooks y pantalla del Gantt: no cambia quién ve ni quién edita, ni "
            "guarda nada; no añade ningún control.",
}


def _script():
    ruta = RAIZ / "scripts" / "registro_de_controles.py"
    espec = importlib.util.spec_from_file_location("registro_de_controles", ruta)
    modulo = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(modulo)
    return modulo


def test_el_registro_es_valido():
    errores = _script().validar()
    assert not errores, "Registro de controles no válido:\n  - " + "\n  - ".join(errores)


def test_cada_seccion_7x_del_inventario_la_cita_un_control_o_esta_exenta():
    rc = _script()
    sin_control = [s for s in rc.secciones_7x_sin_control() if s not in EXENTAS]
    assert not sin_control, (
        "Subsecciones del inventario que ningún control del registro cita (añade el control en "
        f"docs/grc/REGISTRO_DE_CONTROLES.md o exenta con motivo en este test): {sin_control}"
    )


def test_las_exentas_siguen_siendo_necesarias():
    rc = _script()
    secciones = set(rc.secciones_7x_del_inventario())
    sin_control = set(rc.secciones_7x_sin_control())
    for s, motivo in EXENTAS.items():
        assert motivo.strip(), f"La exenta {s} no lleva motivo"
        assert s in secciones, f"La exenta {s} ya no es un título del inventario: quítala de EXENTAS"
        assert s in sin_control, f"La exenta {s} ya la cita un control: quítala de EXENTAS"


def test_las_cifras_son_coherentes():
    c = _script().cifras()
    assert c["controles"] >= 100
    assert sum(c["por_dominio"].values()) == c["controles"]
    assert sum(c["por_ejecucion"].values()) == c["controles"]
    assert sum(c["por_frecuencia"].values()) == c["controles"]
    # Cada dominio pedido por la auditoría tiene controles.
    assert set(c["por_dominio"]) == set(_script().DOMINIOS)
    # Un control sin evidencia en prueba ni en tarea programada sería solo intención.
    assert c["con_evidencia_en_prueba"] >= c["controles"] * 0.9


def test_el_inventario_avisa_de_que_es_el_diario():
    inventario = (RAIZ / "docs" / "INVENTARIO_GRC_BPM.md").read_text(encoding="utf-8")
    assert "grc/REGISTRO_DE_CONTROLES.md" in inventario[:2500]
