"""Los procesos que el backend siembra en castellano son traducibles en el frontend.

`PROCESS_CATALOGUE` siembra los procesos con nombre, descripción y pasos en
castellano. Los que tienen diagrama propio en el catálogo del frontend
(`pages/bpm/catalogo/estructura.ts`; 30-11-2026: + `ticket_to_pr`, del ticket al PR,
con sus salidas de rechazo, bloqueo y cancelación) no cuentan como lineales; los
otros 58 viven en `estructuraLineal.ts` con sus textos por idioma en `textosLineales/`. Si se
añade un proceso a la semilla sin darle textos en los tres idiomas, o se cambia
su castellano en un sitio y no en el otro, este test lo detecta.
"""
import json
import re
from pathlib import Path

import pytest

from app.services.bpmn_process_service import PROCESS_CATALOGUE

CATALOGO = Path(__file__).resolve().parents[1] / "frontend" / "src" / "pages" / "bpm" / "catalogo"


def _ids_estructura() -> set[str]:
    texto = (CATALOGO / "estructura.ts").read_text(encoding="utf8")
    return set(re.findall(r"^    id: '([^']+)'", texto, re.M))


def _lineales() -> dict[str, dict]:
    texto = (CATALOGO / "estructuraLineal.ts").read_text(encoding="utf8")
    return {
        m.group(1): {"category": m.group(2), "pasos": int(m.group(3))}
        for m in re.finditer(r"\{ id: '([^']+)', category: '([^']+)', pasos: (\d+) \}", texto)
    }


def _textos(idioma: str) -> dict[str, dict]:
    texto = (CATALOGO / "textosLineales" / f"{idioma}.ts").read_text(encoding="utf8")
    cuerpo = texto.split("const textos: TextosLineales = ", 1)[1].rsplit("\n\nexport default", 1)[0]
    return json.loads(cuerpo)


def test_cada_proceso_sembrado_tiene_diagrama_propio_o_es_lineal():
    propios = _ids_estructura()
    lineales = _lineales()
    claves = {e["key"] for e in PROCESS_CATALOGUE}
    assert claves <= propios | set(lineales)
    # Ninguno queda sin traducir: los que no tienen diagrama propio son los lineales.
    assert set(lineales) == claves - propios
    assert len(lineales) == 100  # 13-12-2026: + 4 de PENDIENTE 76 bloques 5-7 (portal_security_alert, portal_training_assignment, portal_self_service, local_storage_migration); 13-12-2026: + 4 de PENDIENTE 76 (portal de valor: portal_client_approval, portal_online_payment, portal_executive_report, portal_request_voting); 13-12-2026: + 5 de PENDIENTE 75 (FDE: fde_deployment_onboarding, fde_value_tracking, fde_data_onboarding, fde_field_to_product, fde_client_stay); 09-12-2026: + sso_federated_access (PENDIENTE 63 [M4], entrada y alta por SSO); 09-12-2026: + pentest_automatico (PENDIENTE 54, intrusión); + dr_drill (PENDIENTE 54, prueba de recuperación); + 5 de PENDIENTE 54 (pam_elevacion, information_classification, encryption_key_rotation, period_close, cmdb_zones_conduits); + storage_destination_change (PENDIENTE 52); + form_ai_answers (PENDIENTE 49); 09-12-2026: + platform_update (PENDIENTE 53); 09-12-2026: + document_image_analysis (PENDIENTE 50); 06-12-2026: + portal_user_access (PENDIENTE 22); 30-11-2026: + audit_ai_assist (auditorías F7); 30-11-2026: + workflow_common_core (D-01, núcleo común de los flujos); 30-11-2026: + external_audit y supplier_audit (auditorías F5); 30-11-2026: + 12 del inventario GRC/BPM (docs/INVENTARIO_GRC_BPM.md); 30-11-2026: + audit_program, layered_process_audit y lpa_escalation (auditorías F3); 30-11-2026: + document_media_transcription y portal_knowledge_question (gestor documental F5); 24-11-2026: + portal_conversation (chat del portal); + 3 de Certificaciones (migración 212); 29-11-2026: + product_release; + bot_identity_link (multitenant §6.2); 30-11-2026: + superadmin_company_access (multitenant §5.1); + 2 del motor analítico F6; + document_periodic_review y document_retention_disposition (gestor documental F1); + audit_execution y audit_nonconformity_capa (auditorías F0); + audit_template_publication (auditorías F1)


@pytest.mark.parametrize("idioma", ("es", "en", "zh"))
def test_los_textos_lineales_cubren_cada_proceso_y_paso(idioma):
    lineales = _lineales()
    textos = _textos(idioma)
    assert set(textos) == set(lineales)
    for clave, x in textos.items():
        assert x["name"].strip() and x["description"].strip(), clave
        assert len(x["steps"]) == lineales[clave]["pasos"], clave
        assert all(p.strip() for p in x["steps"]), clave


def test_el_castellano_de_los_textos_es_el_de_la_semilla():
    textos = _textos("es")
    for e in PROCESS_CATALOGUE:
        if e["key"] not in textos:
            continue
        assert textos[e["key"]]["name"] == e["name"], e["key"]
        assert textos[e["key"]]["description"] == e["description"], e["key"]
        assert textos[e["key"]]["steps"] == e["steps"], e["key"]


def _categorias_frontend() -> dict[str, str]:
    """Categoría de cada proceso en el catálogo del frontend (con diagrama propio y lineales)."""
    propios = (CATALOGO / "estructura.ts").read_text(encoding="utf8")
    cats = {m.group(1): m.group(2)
            for m in re.finditer(r"^    id: '([^']+)',\n    category: '([^']+)'", propios, re.M)}
    cats.update({k: v["category"] for k, v in _lineales().items()})
    return cats


def test_del_ticket_al_pr_se_siembra_con_diagrama_propio():
    """30-11-2026 (docs/integraciones/TICKET_A_PR.md §7): sembrado y con diagrama propio (no lineal),
    sus 9 pasos y el enlace a su configuración."""
    entrada = next(e for e in PROCESS_CATALOGUE if e["key"] == "ticket_to_pr")
    assert "ticket_to_pr" in _ids_estructura() and "ticket_to_pr" not in _lineales()
    assert len(entrada["steps"]) == 9 and entrada["category"] == "servicedesk"
    assert "/settings/ticket-a-pr" in entrada["description"]
    for idioma in ("es", "en", "zh"):
        texto = (CATALOGO / "textos" / f"{idioma}.ts").read_text(encoding="utf8")
        assert "  ticket_to_pr: {" in texto and "/settings/ticket-a-pr" in texto, idioma


def test_la_categoria_sembrada_es_la_del_catalogo_del_frontend():
    """Revisión BPM 2026-11-16: el backend sembraba con categorías propias
    (incident, ai-ml, governance…) que no existen en la barra lateral de /bpm."""
    cats = _categorias_frontend()
    distintas = {e["key"]: (e["category"], cats.get(e["key"])) for e in PROCESS_CATALOGUE
                 if e["category"] != cats.get(e["key"])}
    assert distintas == {}


def _pasos_propios_es() -> dict[str, list[str]]:
    """Pasos en castellano de cada proceso con diagrama propio (`textos/es.ts`)."""
    texto = (CATALOGO / "textos" / "es.ts").read_text(encoding="utf8")
    pasos = {}
    for m in re.finditer(r"^  (\w+): \{\n.*?^    steps: \[(.*?)\],$", texto, re.M | re.S):
        pasos[m.group(1)] = [s.replace("\\'", "'") for s in re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(2))]
    return pasos


def test_los_diagramas_propios_sembrados_llevan_los_pasos_de_la_semilla():
    """01-12-2026 (cierre, docs/auditoria/PENDIENTE.md): un proceso sembrado y sin editar se ve con el
    diagrama del catálogo del frontend (`BPMPage`: «el diagrama traducido del catálogo manda»), así que
    sus pasos en castellano tienen que ser los de la semilla, que salen del código. Antes 32 procesos
    con diagrama propio enseñaban una plantilla genérica distinta de lo que hace la herramienta."""
    propios = _pasos_propios_es()
    distintos = {e["key"]: (e["steps"], propios.get(e["key"])) for e in PROCESS_CATALOGUE
                 if e["key"] in propios and propios[e["key"]] != e["steps"]}
    assert distintos == {}
    # 09-12-2026 (PENDIENTE 38): + 11 que solo tenían diagrama en el frontend y describen flujos reales.
    assert sum(1 for e in PROCESS_CATALOGUE if e["key"] in propios) == 44  # 32 alineados el 01-12-2026 + ticket_to_pr + 11


def test_ningun_diagrama_propio_queda_sin_sembrar():
    """09-12-2026 (PENDIENTE 38, docs/BPM.md §13): el catálogo del frontend tenía 29 plantillas de diagrama propio
    que el backend no sembraba; `BPMPage` las enseñaba a todas las empresas como procesos y se podían iniciar.
    11 describían flujos reales y se sembraron con sus pasos; 18 se retiraron (duplicadas de otro proceso sembrado
    o sin código detrás). Desde ahora todo diagrama propio es un proceso sembrado."""
    assert _ids_estructura() - {e["key"] for e in PROCESS_CATALOGUE} == set()
    assert len(_ids_estructura()) == 44


def test_ningun_paso_sembrado_ensena_nombres_tecnicos():
    """Nada de identificadores ante las personas: ni ajustes en mayúsculas ni claves con guion bajo."""
    malos = {e["key"]: p for e in PROCESS_CATALOGUE for p in e["steps"] + [e["name"]]
             if re.search(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b|\b[a-z]+_[a-z_]+\b", p)}
    assert malos == {}
