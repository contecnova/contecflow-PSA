"""PENDIENTE 59 (09-12-2026): capacidades, privilegios y SoD de toda la API, medidos y sin nada sin clasificar.

`scripts/revision_de_privilegios.py` recorre cada par (método, ruta) de `/api/` con su grafo de dependencias.
Este vigilante exige que toda escritura sin capacidad, toda lectura sensible abierta a empleado o subcontratado y
toda aprobación sin la regla «quien pide no aprueba» esté en `scripts/privilegios_clasificados.py` con su motivo,
y que no sobre ninguna (una entrada que ya no aplica se quita). Resultado en
`docs/seguridad/guardas_por_capacidad.md` §«Revisión del 09-12-2026».

Segunda parte (09-12-2026, decisión del usuario en docs/DECISIONES.md): los 23 huecos de lecturas sensibles y los
7 de aprobaciones se cerraron. Ya no se acepta ningún hueco a la espera de decisión («DECISIÓN PENDIENTE»): 0 huecos.
"""
from __future__ import annotations

import pytest

#: Prefijo con que se apuntaban los huecos medidos a la espera de que el usuario decidiera.
HUECO = "DECISIÓN PENDIENTE"

#: Lo que la segunda parte cerró: ninguna de estas rutas puede volver a quedar abierta ni sin SoD.
LECTURAS_CERRADAS = {
    "GET /abac/attribute-definitions", "GET /abac/policies", "GET /abac/policies/{policy_id}",
    "GET /profitability/{project_id}/milestones", "GET /rate-cards", "GET /rate-cards/effective",
    "GET /rate-cards/{table_id}", "GET /sd/metrics/agent-performance", "GET /sd/voice/sessions",
    "GET /sd/voice/sessions/{session_id}",
    *(f"GET /security-observability/soc/{r}" for r in (
        "detections", "detections/{detection_id}", "events", "incidents", "incidents/{incident_id}",
        "login-anomalies", "metrics/attack-indicators", "metrics/auth-heatmap", "metrics/mttd-mttr",
        "metrics/timeline", "metrics/top-ips", "overview")),
}
APROBACIONES_CERRADAS = {
    "POST /alm/invoices/{fid}/accept", "POST /cmdb/software/baselines/{baseline_id}/approve",
    "POST /cmdb/software/instances/{instance_id}/approve-baseline", "POST /deliverables/{project_id}/{del_id}/accept",
    "POST /deliverables/{project_id}/{del_id}/reject", "POST /gdpr/requests/{request_id}/reject",
    "POST /sd/problems/{problem_id}/approve-rca",
}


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


def test_cero_huecos_pendientes_de_decision():
    """Segunda parte: ningún hueco queda aceptado a la espera de decisión (se cierra o se clasifica con motivo)."""
    from scripts import privilegios_clasificados as c
    huecos = [k for nombre in ("ESCRITURAS_SIN_CAPACIDAD", "LECTURAS_SENSIBLES_ABIERTAS", "APROBACIONES_SIN_SOD")
              for k, motivo in getattr(c, nombre).items() if motivo.strip().startswith(HUECO)]
    assert huecos == [], f"Huecos sin cerrar: {huecos}"


def test_los_huecos_cerrados_siguen_cerrados(medida):
    abiertas = LECTURAS_CERRADAS & set(medida["lecturas_sensibles_abiertas"])
    sin_sod = APROBACIONES_CERRADAS & set(medida["aprobaciones_sin_sod"])
    assert not abiertas, f"Lecturas sensibles que vuelven a estar abiertas: {sorted(abiertas)}"
    assert not sin_sod, f"Aprobaciones que vuelven a no tener SoD: {sorted(sin_sod)}"
