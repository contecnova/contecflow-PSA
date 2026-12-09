"""PENDIENTE 59 (09-12-2026): capacidades, privilegios y SoD de toda la API, medidos y sin nada sin clasificar.

`scripts/revision_de_privilegios.py` recorre cada par (método, ruta) de `/api/` con su grafo de dependencias.
Este vigilante exige que toda escritura sin capacidad, toda lectura sensible abierta a empleado o subcontratado y
toda aprobación sin la regla «quien pide no aprueba» esté en `scripts/privilegios_clasificados.py` con su motivo,
y que no sobre ninguna (una entrada que ya no aplica se quita). Resultado en
`docs/seguridad/guardas_por_capacidad.md` §«Revisión del 09-12-2026».
"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="module")
def medida():
    from scripts.revision_de_privilegios import medir
    return medir()


@pytest.mark.parametrize("clave", ["escrituras_sin_capacidad", "lecturas_sensibles", "aprobaciones_sin_sod"])
def test_todo_clasificado_con_motivo(medida, clave):
    sin_motivo, sobrantes = medida[f"{clave}_sin_motivo"], medida[f"{clave}_sobrantes"]
    detalle = {k: medida["_detalle"].get(k) for k in sin_motivo}
    assert not sin_motivo, f"{clave}: sin motivo en scripts/privilegios_clasificados.py:\n{detalle}"
    assert not sobrantes, f"{clave}: ya no aplican, quítalas de scripts/privilegios_clasificados.py: {sobrantes}"


def test_los_motivos_no_estan_vacios():
    from scripts import privilegios_clasificados as c
    for nombre in ("ESCRITURAS_SIN_CAPACIDAD", "LECTURAS_SENSIBLES_ABIERTAS", "APROBACIONES_SIN_SOD"):
        for clave, motivo in getattr(c, nombre).items():
            assert len(motivo.strip()) >= 15, f"{nombre}[{clave!r}]: motivo demasiado corto"
