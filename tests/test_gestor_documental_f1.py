"""Gestor documental F1 (30-11-2026, migración 222, docs/DOCUMENTOS.md).

Escritos en la ronda; se ejecutan en la prueba general. Cubren: herencia de permisos por
carpeta con excepciones (denegar, cortar la herencia), clasificación (D6) y su efecto en la IA
externa, tipos con metadatos, papelera con restauración y purga con bloqueo legal (también por
carpeta y su rama), retención por tipo y carpeta, aislamiento entre empresas, SoD en la
aprobación de versiones, eventos para el índice (F2), auditoría, la migración de los documentos
existentes y el contrato «la lista y la ficha dicen lo mismo».
"""
from __future__ import annotations

import importlib.util
import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from tests.conftest import auth

RAIZ = pathlib.Path(__file__).resolve().parents[1]
API = "/api/v1/documents"


def _codigo(res):
    try:
        return res.json().get("code")
    except Exception:
        return None


def _carpeta(client, token, nombre, padre=None, **extra) -> str:
    r = client.post(f"{API}/carpetas", json={"nombre": nombre, "padre_id": padre, **extra}, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["data"]["id"]


def _subir(client, token, titulo, carpeta=None, **form) -> str:
    datos = {"title": titulo, **form}
    if carpeta:
        datos["carpeta_id"] = carpeta
    r = client.post(f"{API}/upload", files={"file": ("a.txt", b"hola mundo", "text/plain")}, data=datos,
                    headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _conceder(client, token, carpeta, **sujeto):
    cuerpo = {"access_level": "viewer", **sujeto}
    r = client.post(f"{API}/carpetas/{carpeta}/permisos", json=cuerpo, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["data"]["id"]


def _ve(client, token, doc_id) -> bool:
    return client.get(f"{API}/{doc_id}", headers=auth(token)).status_code == 200


def _lista(client, token, **params) -> set:
    r = client.get(API, params={"page_size": 200, **params}, headers=auth(token))
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    filas = cuerpo.get("items") or (cuerpo.get("data") or {}).get("items") or cuerpo.get("data") or []
    return {f["id"] for f in filas}


# ── Herencia de permisos ─────────────────────────────────────────────────────

def test_EL_HALLAZGO_la_concesion_de_una_carpeta_vale_para_toda_su_rama(client, admin_token, dev_token, pm_token):
    a = _carpeta(client, admin_token, "Calidad")
    b = _carpeta(client, admin_token, "Procedimientos", padre=a)
    doc = _subir(client, admin_token, "PR-01", carpeta=b)
    assert not _ve(client, dev_token, doc)          # antes de conceder, nada
    _conceder(client, admin_token, a, user_id="dev-test-id")
    assert _ve(client, dev_token, doc)              # heredado de la carpeta de arriba
    assert doc in _lista(client, dev_token, carpeta_id=b)
    assert not _ve(client, pm_token, doc)           # a otro no le llega


def test_una_excepcion_deniega_en_la_subcarpeta_y_no_en_la_de_arriba(client, admin_token, dev_token):
    a = _carpeta(client, admin_token, "Comercial")
    b = _carpeta(client, admin_token, "Contratos", padre=a)
    arriba = _subir(client, admin_token, "Tarifas", carpeta=a)
    abajo = _subir(client, admin_token, "Contrato X", carpeta=b)
    _conceder(client, admin_token, a, role="employee")
    _conceder(client, admin_token, b, user_id="dev-test-id", denegar=True)
    assert _ve(client, dev_token, arriba)
    assert not _ve(client, dev_token, abajo)
    assert abajo not in _lista(client, dev_token)


def test_cortar_la_herencia_deja_solo_lo_de_la_carpeta(client, admin_token, dev_token):
    a = _carpeta(client, admin_token, "RRHH")
    b = _carpeta(client, admin_token, "Nóminas", padre=a, hereda_permisos=False)
    doc = _subir(client, admin_token, "Nómina 11", carpeta=b)
    _conceder(client, admin_token, a, user_id="dev-test-id")
    assert not _ve(client, dev_token, doc)
    _conceder(client, admin_token, b, user_id="dev-test-id")
    assert _ve(client, dev_token, doc)


def test_quien_corta_la_herencia_sigue_administrando_su_carpeta(client, admin_token, pm_token, dev_token):
    suya = _carpeta(client, pm_token, "Reservado", hereda_permisos=False)
    doc = _subir(client, pm_token, "Plan reservado", carpeta=suya)
    assert not _ve(client, dev_token, doc)
    _conceder(client, pm_token, suya, user_id="dev-test-id")
    assert _ve(client, dev_token, doc)
    # Lo mismo al cortarla después, con el acceso que llegaba de arriba.
    arriba = _carpeta(client, admin_token, "Proyectos X")
    _conceder(client, admin_token, arriba, user_id="pm-test-id", access_level="admin")
    abajo = _carpeta(client, pm_token, "Interno", padre=arriba)
    r = client.patch(f"{API}/carpetas/{abajo}", json={"hereda_permisos": False}, headers=auth(pm_token))
    assert r.status_code == 200, r.text
    _conceder(client, pm_token, abajo, user_id="dev-test-id")


def test_la_concesion_del_documento_gana_a_la_denegacion_heredada(client, admin_token, dev_token):
    a = _carpeta(client, admin_token, "Legal")
    doc = _subir(client, admin_token, "NDA", carpeta=a)
    _conceder(client, admin_token, a, user_id="dev-test-id", denegar=True)
    assert not _ve(client, dev_token, doc)
    r = client.post(f"{API}/{doc}/permissions", json={"user_id": "dev-test-id", "access_level": "viewer"},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert _ve(client, dev_token, doc)


def test_la_denegacion_del_documento_gana_a_la_direccion(client, admin_token, pm_token):
    doc = _subir(client, pm_token, "Plan de PM")
    assert _ve(client, admin_token, doc)                       # dirección: acceso implícito
    r = client.post(f"{API}/{doc}/permissions", json={"role": "admin", "access_level": "viewer", "denegar": True},
                    headers=auth(pm_token))
    assert r.status_code == 200, r.text
    assert not _ve(client, admin_token, doc)
    assert _ve(client, pm_token, doc)                          # el autor, siempre


def test_el_equipo_es_un_sujeto(client, db, admin_token, dev_token):
    from app.models.user import User
    db.get(User, "dev-test-id").team = "Plataforma"
    db.commit()
    a = _carpeta(client, admin_token, "Arquitectura")
    doc = _subir(client, admin_token, "ADR-1", carpeta=a)
    _conceder(client, admin_token, a, team="plataforma")       # sin distinguir mayúsculas
    assert _ve(client, dev_token, doc)


def test_editar_en_una_carpeta_pide_nivel_de_editor(client, admin_token, dev_token):
    a = _carpeta(client, admin_token, "Ingeniería")
    _conceder(client, admin_token, a, user_id="dev-test-id")   # lector
    r = client.post(f"{API}/carpetas", json={"nombre": "Sub", "padre_id": a}, headers=auth(dev_token))
    assert r.status_code == 403 and _codigo(r) == "carpeta_acceso_insuficiente"
    r = client.post(f"{API}/upload", files={"file": ("a.txt", b"x", "text/plain")},
                    data={"title": "t", "carpeta_id": a}, headers=auth(dev_token))
    assert r.status_code == 403
    _conceder(client, admin_token, a, role="employee", access_level="editor")
    assert client.post(f"{API}/carpetas", json={"nombre": "Sub", "padre_id": a}, headers=auth(dev_token)).status_code == 200


def test_la_lista_y_la_ficha_dicen_lo_mismo(client, admin_token, pm_token, dev_token):
    """Contrato de `legibles` (la que usará el índice de F2): documento a documento coincide con
    la decisión de la ficha para cada persona."""
    a = _carpeta(client, admin_token, "Contrato A")
    b = _carpeta(client, admin_token, "Contrato B", padre=a)
    c = _carpeta(client, admin_token, "Contrato C", padre=a, hereda_permisos=False)
    docs = [_subir(client, admin_token, f"d{i}", carpeta=x) for i, x in enumerate((a, b, c, a, b))]
    # Para subir a una carpeta hay que poder editarla (docs/DOCUMENTOS.md §3, regla 6): se le concede al PM.
    _conceder(client, admin_token, b, user_id="pm-test-id", access_level="editor")
    docs.append(_subir(client, pm_token, "del pm", carpeta=b))
    _conceder(client, admin_token, a, role="employee")
    _conceder(client, admin_token, b, user_id="dev-test-id", denegar=True)
    client.post(f"{API}/{docs[1]}/permissions", json={"user_id": "dev-test-id", "access_level": "viewer"},
                headers=auth(admin_token))
    client.put(f"{API}/{docs[3]}/clasificacion", json={"clasificacion": "restringido"}, headers=auth(admin_token))
    for token in (admin_token, pm_token, dev_token):
        en_lista = _lista(client, token)
        for d in docs:
            assert (d in en_lista) == _ve(client, token, d), (token[:8], d)


# ── Clasificación (D6) ───────────────────────────────────────────────────────

def test_restringido_quita_los_accesos_implicitos(client, admin_token, pm_token):
    a = _carpeta(client, admin_token, "Despidos", clasificacion="restringido")
    doc = _subir(client, pm_token, "Caso 1")
    assert _ve(client, admin_token, doc)              # interno: la dirección lo ve sin más
    r = client.post(f"{API}/{doc}/mover", json={"carpeta_id": a}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert _ve(client, pm_token, doc)                 # la autora, siempre
    assert not _ve(client, admin_token, doc)          # restringido: ser dirección ya no basta
    _conceder(client, admin_token, a, user_id="admin-test-id")
    assert _ve(client, admin_token, doc)              # con concesión expresa, sí


def test_la_clasificacion_efectiva_es_la_mas_alta_y_frena_a_la_ia_externa(client, admin_token):
    r = client.post(f"{API}/tipos", json={"clave": "oferta_tecnica", "clasificacion_minima": "confidencial",
                                          "nombres": {"es": "Oferta técnica", "en": "Technical offer", "zh": "技术报价"}},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    tipo = r.json()["data"]["id"]
    doc = _subir(client, admin_token, "Oferta", tipo_id=tipo, clasificacion="publico")
    acceso = client.get(f"{API}/{doc}/acceso", headers=auth(admin_token)).json()["data"]
    assert acceso["clasificacion"] == "publico" and acceso["clasificacion_efectiva"] == "confidencial"
    assert acceso["ia_externa_permitida"] is False
    r = client.post(f"{API}/{doc}/ai-summary", headers=auth(admin_token))
    assert r.status_code == 409 and _codigo(r) == "documento_clasificacion_impide_ia"


def test_clasificacion_no_valida(client, admin_token):
    doc = _subir(client, admin_token, "X")
    r = client.put(f"{API}/{doc}/clasificacion", json={"clasificacion": "secreto"}, headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documento_clasificacion_no_valida"


# ── Tipos y metadatos ────────────────────────────────────────────────────────

def test_tipos_con_metadatos_por_empresa_y_textos_en_tres_idiomas(client, admin_token, dev_token):
    sin_zh = {"clave": "factura_prov", "nombres": {"es": "Factura", "en": "Invoice"}}
    r = client.post(f"{API}/tipos", json=sin_zh, headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documentos_textos_es_en_zh"
    campos = [{"clave": "proveedor", "tipo": "texto", "obligatorio": True,
               "etiquetas": {"es": "Proveedor", "en": "Supplier", "zh": "供应商"}},
              {"clave": "estado", "tipo": "lista", "opciones": ["abierta", "pagada"],
               "etiquetas": {"es": "Estado", "en": "Status", "zh": "状态"}}]
    r = client.post(f"{API}/tipos", json={**sin_zh, "nombres": {"es": "Factura", "en": "Invoice", "zh": "发票"},
                                          "campos": campos}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    tipo = r.json()["data"]["id"]
    assert client.post(f"{API}/tipos", json={**sin_zh, "nombres": {"es": "a", "en": "b", "zh": "c"}},
                       headers=auth(dev_token)).status_code == 403     # gestionar: dirección y PM
    doc = _subir(client, admin_token, "F-1")
    r = client.put(f"{API}/{doc}/metadatos", json={"tipo_id": tipo, "metadatos": {"estado": "abierta"}},
                   headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documento_metadato_obligatorio"
    r = client.put(f"{API}/{doc}/metadatos", json={"tipo_id": tipo, "metadatos": {"proveedor": "ACME", "estado": "otra"}},
                   headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documento_metadato_no_valido"
    r = client.put(f"{API}/{doc}/metadatos", json={"tipo_id": tipo, "metadatos": {"proveedor": "ACME", "x": 1}},
                   headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documento_metadato_desconocido"
    r = client.put(f"{API}/{doc}/metadatos", json={"tipo_id": tipo, "metadatos": {"proveedor": "ACME", "estado": "pagada"}},
                   headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["metadatos"] == {"proveedor": "ACME", "estado": "pagada"}


def test_los_tipos_de_siempre_se_siembran_con_la_categoria(client, admin_token):
    doc = _subir(client, admin_token, "Contrato", category="contract")
    tipos = client.get(f"{API}/tipos", headers=auth(admin_token)).json()["data"]["items"]
    claves = {t["clave"] for t in tipos}
    assert {"contract", "deliverable", "proposal", "sop", "requirements", "meeting_notes", "legal", "other"} <= claves
    contrato = next(t for t in tipos if t["clave"] == "contract")
    assert set(contrato["nombres"]) == {"es", "en", "zh"}
    assert client.get(f"{API}/{doc}", headers=auth(admin_token)).json()["data"]["tipo_id"] == contrato["id"]


# ── Papelera, retención y bloqueo legal ─────────────────────────────────────

def test_papelera_tirar_y_restaurar(client, admin_token):
    a = _carpeta(client, admin_token, "Temporal")
    doc = _subir(client, admin_token, "Borrable", carpeta=a)
    assert client.post(f"{API}/{doc}/papelera", headers=auth(admin_token)).status_code == 200
    assert doc not in _lista(client, admin_token)
    assert client.get(f"{API}/{doc}", headers=auth(admin_token)).status_code == 404
    ids = {x["id"] for x in client.get(f"{API}/papelera", headers=auth(admin_token)).json()["data"]["items"]}
    assert doc in ids
    assert client.post(f"{API}/{doc}/restaurar", headers=auth(admin_token)).status_code == 200
    assert _ve(client, admin_token, doc)


def test_una_carpeta_se_tira_y_se_restaura_con_su_contenido(client, admin_token):
    a = _carpeta(client, admin_token, "Proyecto viejo")
    b = _carpeta(client, admin_token, "Entregas", padre=a)
    doc = _subir(client, admin_token, "Entrega 1", carpeta=b)
    r = client.post(f"{API}/carpetas/{a}/papelera", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["documentos"] == 1
    assert client.get(f"{API}/carpetas/{b}", headers=auth(admin_token)).status_code == 404
    assert client.post(f"{API}/carpetas/{a}/restaurar", headers=auth(admin_token)).status_code == 200
    assert _ve(client, admin_token, doc)


def test_la_raiz_y_las_carpetas_de_ficha_no_se_tiran(client, admin_token):
    doc = _subir(client, admin_token, "Suelto")
    raiz = client.get(f"{API}/{doc}", headers=auth(admin_token)).json()["data"]["carpeta_id"]
    r = client.post(f"{API}/carpetas/{raiz}/papelera", headers=auth(admin_token))
    assert r.status_code == 409 and _codigo(r) == "carpeta_protegida"


def _bloqueo(db, campo, valor):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.governance import LegalHold
    with con_empresa(db, "1"):
        h = LegalHold(organization_id="1", case_reference="CASO-1", reason="litigio", entity="documents",
                      field=campo, value=valor, is_active=True, created_by="admin-test-id")
        db.add(h)
        db.commit()
    return h


def test_EL_HALLAZGO_el_bloqueo_legal_cubre_la_papelera_y_la_rama_de_la_carpeta(client, db, admin_token):
    a = _carpeta(client, admin_token, "Litigio")
    b = _carpeta(client, admin_token, "Correos", padre=a)
    doc = _subir(client, admin_token, "Correo clave", carpeta=b)
    hold = _bloqueo(db, "carpeta_id", a)               # bloqueo por la carpeta de ARRIBA
    assert client.post(f"{API}/{doc}/papelera", headers=auth(admin_token)).status_code == 200
    r = client.post(f"{API}/papelera/{doc}/purgar", headers=auth(admin_token))
    assert r.status_code == 409 and _codigo(r) == "documento_bajo_bloqueo_legal"
    ids = {x["id"] for x in client.get(f"{API}/papelera/empresa", headers=auth(admin_token)).json()["data"]["items"]}
    assert doc in ids                                  # sigue en la papelera
    from app.db.contexto_de_tenant import con_empresa
    with con_empresa(db, "1"):
        hold.is_active = False
        db.commit()
    r = client.post(f"{API}/papelera/{doc}/purgar", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["purgados"] == 1


def test_el_borrado_venga_de_donde_venga_respeta_el_bloqueo_por_rama(client, db, admin_token):
    from app.db.bloqueo_legal import BloqueoLegalActivo
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    a = _carpeta(client, admin_token, "Auditoría fiscal")
    b = _carpeta(client, admin_token, "2025", padre=a)
    doc = _subir(client, admin_token, "Libro", carpeta=b)
    _bloqueo(db, "carpeta_id", a)
    with con_empresa(db, "1"):
        db.delete(db.get(Document, doc))
        with pytest.raises(BloqueoLegalActivo):
            db.flush()
        db.rollback()


def test_la_purga_diaria_respeta_los_dias_y_el_bloqueo(client, db, admin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    from app.services.documentos.papelera import purgar_vencidos
    viejo = _subir(client, admin_token, "Viejo")
    reciente = _subir(client, admin_token, "Reciente")
    retenido = _subir(client, admin_token, "Retenido")
    for d in (viejo, reciente, retenido):
        client.post(f"{API}/{d}/papelera", headers=auth(admin_token))
    hace = datetime.now(timezone.utc) - timedelta(days=90)
    with con_empresa(db, "1"):
        for d in (viejo, retenido):
            db.get(Document, d).eliminado_en = hace
        db.commit()
    _bloqueo(db, "id", retenido)
    with con_empresa(db, "1"):
        informe = purgar_vencidos(db, "1")
        assert informe["purgados"] == 1 and informe["retenidos_por_bloqueo"] == 1
        assert db.get(Document, viejo) is None
        assert db.get(Document, reciente) is not None and db.get(Document, retenido) is not None


def test_retencion_por_tipo_y_carpeta_dispone_al_vencer(client, db, admin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    from app.services.documentos.trabajos import disposicion
    tipo = client.post(f"{API}/tipos", json={"clave": "acta_breve", "retencion_dias": 10,
                                             "nombres": {"es": "Acta", "en": "Minutes", "zh": "纪要"}},
                       headers=auth(admin_token)).json()["data"]["id"]
    aprobar = client.post(f"{API}/tipos", json={"clave": "contrato_marco", "retencion_dias": 10, "disposicion": "aprobar",
                                                "nombres": {"es": "Marco", "en": "Framework", "zh": "框架"}},
                          headers=auth(admin_token)).json()["data"]["id"]
    larga = _carpeta(client, admin_token, "Larga", retencion_dias=3650)
    a_papelera = _subir(client, admin_token, "Acta vieja", tipo_id=tipo)
    en_larga = _subir(client, admin_token, "Acta en larga", tipo_id=tipo, carpeta=larga)
    pendiente = _subir(client, admin_token, "Marco viejo", tipo_id=aprobar)
    hace = datetime.now(timezone.utc) - timedelta(days=20)
    with con_empresa(db, "1"):
        for d in (a_papelera, en_larga, pendiente):
            fila = db.get(Document, d)
            fila.created_at = fila.updated_at = hace
        db.commit()
        informe = disposicion(db, "1")
        assert informe["a_papelera"] == 1 and informe["pendientes"] == 1
        assert db.get(Document, a_papelera).eliminado_en is not None
        assert db.get(Document, en_larga).eliminado_en is None      # manda la retención MAYOR
        assert db.get(Document, pendiente).disposicion_pendiente_desde is not None
    r = client.post(f"{API}/{pendiente}/disposicion", json={"decision": "conservar", "dias_extra": 365},
                    headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["conservar_hasta"]


# ── Aislamiento entre empresas ───────────────────────────────────────────────

def test_aislamiento_entre_empresas(client, db, admin_token, dev_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.mfa import Organization
    from app.services.documentos import carpetas
    db.add(Organization(id="org-doc-b", name="Empresa B", slug="empresa-doc-b", is_active=True))
    db.commit()
    with con_empresa(db, "org-doc-b"):
        raiz_b = carpetas.raiz(db, "org-doc-b")
        db.commit()
        ajena = raiz_b.id
    assert client.get(f"{API}/carpetas/{ajena}", headers=auth(admin_token)).status_code == 404
    r = client.post(f"{API}/carpetas/{ajena}/permisos", json={"user_id": "dev-test-id"}, headers=auth(admin_token))
    assert r.status_code == 404
    r = client.post(f"{API}/carpetas", json={"nombre": "Intrusa", "padre_id": ajena}, headers=auth(admin_token))
    assert r.status_code == 404
    arbol = client.get(f"{API}/carpetas", headers=auth(admin_token)).json()["data"]["items"]
    assert ajena not in {c["id"] for c in arbol}
    doc = _subir(client, admin_token, "Mío")
    r = client.post(f"{API}/{doc}/mover", json={"carpeta_id": ajena}, headers=auth(admin_token))
    assert r.status_code == 404


# ── Versiones y SoD ──────────────────────────────────────────────────────────

def test_SoD_quien_sube_la_version_no_la_aprueba_y_aprobar_publica(client, admin_token, pm_token):
    tipo = client.post(f"{API}/tipos", json={"clave": "politica", "requiere_aprobacion": True, "revision_meses": 12,
                                             "nombres": {"es": "Política", "en": "Policy", "zh": "政策"}},
                       headers=auth(admin_token)).json()["data"]["id"]
    doc = _subir(client, pm_token, "Política de accesos", tipo_id=tipo)
    ficha = client.get(f"{API}/{doc}", headers=auth(pm_token)).json()["data"]
    v1 = ficha["versions"][0]
    assert v1["estado"] == "borrador" and ficha["version_vigente"] is None
    r = client.post(f"{API}/{doc}/versiones/{v1['id']}/enviar", headers=auth(pm_token))
    assert r.status_code == 200 and r.json()["data"]["estado"] == "en_aprobacion"
    r = client.post(f"{API}/{doc}/versiones/{v1['id']}/decidir", json={"decision": "approved"}, headers=auth(pm_token))
    assert r.status_code == 403 and _codigo(r) == "sod_no_puedes_aprobar_lo_tuyo"
    r = client.post(f"{API}/{doc}/versiones/{v1['id']}/decidir", json={"decision": "approved"}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["estado"] == "vigente"
    ficha = client.get(f"{API}/{doc}", headers=auth(pm_token)).json()["data"]
    assert ficha["version_vigente"] == 1 and ficha["proxima_revision"]
    # v2: borrador → aprobación → vigente; la v1 queda obsoleta.
    r = client.post(f"{API}/{doc}/versions", files={"file": ("b.txt", b"segunda", "text/plain")}, headers=auth(pm_token))
    assert r.status_code == 200 and r.json()["estado"] == "borrador"
    v2 = r.json()["id"]
    client.post(f"{API}/{doc}/versiones/{v2}/enviar", headers=auth(pm_token))
    client.post(f"{API}/{doc}/versiones/{v2}/decidir", json={"decision": "approved"}, headers=auth(admin_token))
    estados = {v["version_num"]: v["estado"] for v in client.get(f"{API}/{doc}", headers=auth(pm_token)).json()["data"]["versions"]}
    assert estados == {1: "obsoleto", 2: "vigente"}


def test_sin_aprobacion_la_version_nueva_es_vigente_y_la_anterior_obsoleta(client, admin_token):
    doc = _subir(client, admin_token, "Guía")
    client.post(f"{API}/{doc}/versions", files={"file": ("b.txt", b"dos", "text/plain")}, headers=auth(admin_token))
    estados = {v["version_num"]: v["estado"] for v in client.get(f"{API}/{doc}", headers=auth(admin_token)).json()["data"]["versions"]}
    assert estados == {1: "obsoleto", 2: "vigente"}
    v = client.get(f"{API}/{doc}", headers=auth(admin_token)).json()["data"]["versions"][0]
    assert v["huella"] and len(v["huella"]) == 64


# ── Capacidades, enlaces, eventos y auditoría ───────────────────────────────

def test_capacidades_del_gestor(client, sub_token, pm_token, dev_token, admin_token):
    assert client.get(f"{API}/carpetas", headers=auth(sub_token)).status_code == 403
    assert client.get(f"{API}/carpetas", headers=auth(dev_token)).status_code == 200
    assert client.get(f"{API}/papelera/empresa", headers=auth(pm_token)).status_code == 403
    assert client.get(f"{API}/papelera/empresa", headers=auth(admin_token)).status_code == 200


def test_D13_las_fichas_se_reflejan_en_enlaces(client, db, admin_token):
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(id="prj-doc-f1", organization_id="1", code="PRJ-DF1", name="Proyecto docs",
                   project_type=ProjectType.consulting, status=ProjectStatus.active, created_by="admin-test-id"))
    db.commit()
    doc = _subir(client, admin_token, "Del proyecto", project_id="prj-doc-f1")
    enlaces = client.get(f"{API}/{doc}/enlaces", headers=auth(admin_token)).json()["data"]["items"]
    assert {(e["entidad"], e["entidad_id"]) for e in enlaces} == {("project", "prj-doc-f1")}
    # Va a la carpeta del proyecto (dentro de «Proyectos»).
    carpeta = client.get(f"{API}/{doc}", headers=auth(admin_token)).json()["data"]["carpeta_id"]
    detalle = client.get(f"{API}/carpetas/{carpeta}", headers=auth(admin_token)).json()["data"]
    assert detalle["entidad"] == "project" and detalle["entidad_id"] == "prj-doc-f1"
    r = client.post(f"{API}/{doc}/enlaces", json={"entidad": "nave", "entidad_id": "x"}, headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documentos_entidad_no_valida"


def test_los_eventos_para_el_indice_salen_al_confirmar(client, admin_token):
    from app.services.documentos import eventos
    vistos = []
    eventos.suscribir(vistos.append)
    try:
        doc = _subir(client, admin_token, "Indexable")
    finally:
        eventos.anular(vistos.append)
    tipos = {(e.tipo, e.documento_id) for e in vistos}
    assert ("version_alta", doc) in tipos and ("version_estado", doc) in tipos


def test_cada_accion_queda_en_la_auditoria(client, db, admin_token):
    from app.models.enterprise import AuditLog
    a = _carpeta(client, admin_token, "Auditada")
    _conceder(client, admin_token, a, user_id="dev-test-id")
    doc = _subir(client, admin_token, "Doc auditado", carpeta=a)
    client.put(f"{API}/{doc}/clasificacion", json={"clasificacion": "confidencial"}, headers=auth(admin_token))
    client.post(f"{API}/{doc}/papelera", headers=auth(admin_token))
    acciones = {(x.resource, x.action) for x in db.query(AuditLog).filter(AuditLog.resource_id.in_([a, doc]))}
    assert {("documentos_carpetas", "CREATE"), ("documentos_carpetas", "GRANT"), ("documents", "CREATE"),
            ("documents", "CLASSIFY"), ("documents", "TRASH")} <= acciones


def test_el_informe_de_cumplimiento_lleva_los_controles_documentales(client, db, admin_token):
    from app.services import informe_de_cumplimiento as informe
    _subir(client, admin_token, "Para el informe")
    ids = {c["id"]: c for c in informe.generar(db, "1")["controls"]}
    assert {"document_control", "information_classification", "document_retention_holds"} <= set(ids)
    assert ids["document_control"]["status"] == "pass"
    assert all(ids[i]["source"] for i in ("document_control", "information_classification"))


# ── Migración de los documentos existentes ───────────────────────────────────

def _migracion():
    ruta = RAIZ / "alembic" / "versions" / "222_gestor_documental.py"
    spec = importlib.util.spec_from_file_location("m222", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_la_migracion_encadena_y_tiene_vuelta_atras():
    mod = _migracion()
    assert mod.revision == "222_gestor_documental"
    assert mod.down_revision == "221_informes_y_programas_unicos"
    fuente = (RAIZ / "alembic" / "versions" / "222_gestor_documental.py").read_text(encoding="utf-8")
    assert "def downgrade" in fuente and "drop_table" in fuente


def test_EL_HALLAZGO_la_migracion_pone_los_documentos_en_el_arbol_sin_perder_nada(tmp_path):
    """Sobre una base propia (SQLite), con el esquema de los modelos: documentos antiguos sin
    carpeta ni tipo, con versiones sin estado y un permiso directo. Dos pasadas (idempotente)."""
    import sqlalchemy as sa
    from sqlalchemy.orm import Session
    from app.db.base import Base
    import app.models  # noqa: F401  (todas las tablas)
    from app.models.documents import Document, DocumentAccessLevel, DocumentCategory, DocumentPermission, DocumentVersion
    from app.models.mfa import Organization
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.user import User, UserRole, UserStatus
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm222.db'}")
    Base.metadata.create_all(motor)
    # F4 (migración 226): `documents` ya no tiene `category` ni las 5 FK de ficha en el modelo; la
    # 222 corre sobre el esquema de entonces, así que se le devuelven aquí.
    with motor.begin() as c:
        for col in ("project_id", "client_id", "milestone_id", "task_id", "ticket_id"):
            c.execute(sa.text(f"ALTER TABLE documents ADD COLUMN {col} VARCHAR(36)"))
        c.execute(sa.text("ALTER TABLE documents ADD COLUMN category VARCHAR(20)"))
    ahora = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with Session(motor) as s:
        s.add(Organization(id="o1", name="Uno", slug="uno", locale="en", is_active=True))
        s.add(User(id="u1", username="u1", email="u1@x.com", full_name="U", role=UserRole.admin,
                   status=UserStatus.active, is_active=True, organization_id="o1", hashed_password="x"))
        s.add(Project(id="p1", organization_id="o1", code="P1", name="Proyecto Uno", project_type=ProjectType.consulting,
                      status=ProjectStatus.active, created_by="u1"))
        s.flush()
        s.add(Document(id="d1", organization_id="o1", title="d1", created_by="u1", created_at=ahora))
        s.add(Document(id="d2", organization_id="o1", title="d2", created_by="u1", created_at=ahora))
        s.flush()
        s.execute(sa.text("UPDATE documents SET category = :c, project_id = :p WHERE id = 'd1'"),
                  {"c": DocumentCategory.contract.value, "p": "p1"})
        s.execute(sa.text("UPDATE documents SET category = :c WHERE id = 'd2'"), {"c": DocumentCategory.legal.value})
        for n in (1, 2):
            s.add(DocumentVersion(id=f"v{n}", organization_id="o1", document_id="d1", version_num=n, file_key=f"k{n}",
                                  file_name="a.txt", created_by="u1", created_at=ahora + timedelta(days=n)))
        s.add(DocumentPermission(id="perm1", organization_id="o1", document_id="d2", user_id="u1",
                                 access_level=DocumentAccessLevel.editor))
        s.commit()
    mod = _migracion()
    for _ in range(2):
        with motor.begin() as c:
            mod._migrar_documentos(c)
    with motor.connect() as c:
        filas = dict(c.execute(sa.text("SELECT id, carpeta_id FROM documents")).all())
        carpetas = {r[0]: r for r in c.execute(sa.text(
            "SELECT id, nombre, entidad, entidad_id, padre_id FROM documentos_carpetas")).all()}
        assert len(carpetas) == 3                                     # raíz, «Projects» y la del proyecto
        raiz = next(r for r in carpetas.values() if r[2] == "organizacion")
        assert raiz[1] == "Documents"                                 # en el idioma de la empresa
        assert carpetas[filas["d1"]][2] == "project" and carpetas[filas["d1"]][3] == "p1"
        assert filas["d2"] == raiz[0]
        tipos = c.execute(sa.text("SELECT COUNT(*) FROM documentos_tipos WHERE organization_id = 'o1'")).scalar()
        assert tipos == 8
        estados = dict(c.execute(sa.text("SELECT version_num, estado FROM document_versions")).all())
        assert estados == {1: "obsoleto", 2: "vigente"}
        enlaces = c.execute(sa.text("SELECT entidad, entidad_id FROM documentos_enlaces")).all()
        assert enlaces == [("project", "p1")]
        assert c.execute(sa.text("SELECT COUNT(*) FROM document_permissions")).scalar() == 1
        assert c.execute(sa.text("SELECT COUNT(*) FROM documentos_permisos")).scalar() == 0  # nadie ve más


# ── Estructurales ────────────────────────────────────────────────────────────

def test_ESTRUCTURAL_un_solo_predicado_de_lectura():
    """La lista no tiene su propia regla: usa `documentos.permisos.legibles` (la de F2 también)."""
    servicio = (RAIZ / "app" / "services" / "documents_service.py").read_text(encoding="utf-8")
    assert "legibles(db, current_user, m)" in servicio   # `m`: el mapa del listado (PENDIENTE 60)
    assert "Document.permissions.any(DocumentPermission.user_id" not in servicio


def test_ESTRUCTURAL_el_router_del_gestor_va_antes_que_el_de_documentos():
    # PENDIENTE 32 (D-33): el orden vive en el router único de `/documents`.
    texto = (RAIZ / "app" / "api" / "v1" / "endpoints" / "documentos_rutas.py").read_text(encoding="utf-8")
    assert texto.index("documentos_gestor.router") < texto.index("router.include_router(documents.router")
