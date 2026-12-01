"""Biblioteca editable de Certificaciones (30-11-2026, docs/CERTIFICACIONES.md §3.1.1).

La pestaña «Biblioteca» era de solo lectura. Lo crítico ahora:
- marcos PROPIOS: crear (clave no reservada ni repetida), editar, desactivar, reactivar y borrar
  solo si nunca se usaron (programa, auditoría o certificado);
- marcos SEMBRADOS: editables y desactivables, nunca borrables; lo editado queda `editado` y la
  siembra ya no lo pisa;
- controles propios y correspondencias control ↔ marco/nivel con la validación de `cargar()`;
  quitar una correspondencia sembrada marca el control `editado` y la siembra no la recrea;
- «generar desde norma» ve lo propio y no lo desactivado; las declaraciones nuevas tampoco;
- auditoría encadenada con antes/después, aislamiento por empresa y guardas de la API.

Usa el contenido mínimo de `tests/test_certificaciones.py` (fixture `contenido`).
"""
from __future__ import annotations

import textwrap

import pytest

from tests.conftest import auth
from tests.test_certificaciones import (  # noqa: F401 (fixture)
    MARCOS, _otra_empresa, _programa, _usuario, contenido,
)

BASE = "/api/v1/certificaciones"


def _codigo(e) -> str:
    return e.value.code


def _auditorias(db, accion: str, entidad: str) -> list:
    from app.models.enterprise import AuditLog
    return [a for a in db.query(AuditLog).filter(AuditLog.resource == "certificaciones", AuditLog.action == accion).all()
            if (a.resource_name or "").startswith(f"{entidad}:")]


# ── Marcos ───────────────────────────────────────────────────────────────────

def test_marco_propio_crear_editar_desactivar_reactivar_y_borrar(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.certificaciones import CertMarco
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    m = catalogo.crear_marco(db, admin, {"clave": "norma-interna", "nombre": "Norma interna", "version": "1",
                                         "niveles": ["basico", "avanzado"]})
    assert m["sembrado"] is False and m["activo"] is True and m["en_uso"] is False and m["niveles"] == ["basico", "avanzado"]
    assert _auditorias(db, "CREATE", "marco")
    # Claves: ni las de la plataforma ni repetidas ni con caracteres raros.
    for clave, codigo in (("iso27001", "cert_marco_clave_reservada"), ("soc2", "cert_marco_clave_reservada"),
                          ("norma-interna", "cert_marco_repetido"), ("Con Espacios", "cert_campo_no_valido")):
        with pytest.raises(ErrorDeDominio) as e:
            catalogo.crear_marco(db, admin, {"clave": clave, "nombre": "X"})
        assert _codigo(e) == codigo, clave
    # Editar un marco propio no lo marca `editado` (no hay semilla que pisar) y guarda la versión anterior.
    m2 = catalogo.editar_marco(db, admin, m["id"], {"nombre": "Norma interna v2", "version": "2"})
    assert m2["nombre"] == "Norma interna v2" and m2["version_anterior"] == "1" and m2["editado"] is False
    antes_despues = _auditorias(db, "UPDATE", "marco")[-1]
    # El registro guarda los valores como JSON (texto), como toda entrada de `audit_logs`.
    import json
    antes, despues = json.loads(antes_despues.old_values), json.loads(antes_despues.new_values)
    assert antes["nombre"] == "Norma interna" and despues["nombre"] == "Norma interna v2"
    # Desactivar y reactivar quedan como tales en la auditoría.
    assert catalogo.editar_marco(db, admin, m["id"], {"activo": False})["activo"] is False
    assert _auditorias(db, "DEACTIVATE", "marco")
    assert catalogo.editar_marco(db, admin, m["id"], {"activo": True})["activo"] is True
    assert _auditorias(db, "REACTIVATE", "marco")
    # Sin usar: se borra (con sus correspondencias).
    assert catalogo.borrar_marco(db, admin, m["id"])["ok"] is True
    assert db.get(CertMarco, m["id"]) is None
    assert _auditorias(db, "DELETE", "marco")


def test_marco_propio_usado_en_un_programa_no_se_borra(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    m = catalogo.crear_marco(db, admin, {"clave": "propio-usado", "nombre": "Propio usado"})
    _programa(db, admin, marcos=("propio-usado",))
    assert next(x for x in catalogo.marcos(db, admin) if x["clave"] == "propio-usado")["en_uso"] is True
    with pytest.raises(ErrorDeDominio) as e:
        catalogo.borrar_marco(db, admin, m["id"])
    assert e.value.status_code == 409 and _codigo(e) == "cert_marco_en_uso"


def test_marco_sembrado_se_edita_y_desactiva_pero_no_se_borra_y_la_semilla_no_lo_pisa(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.certificaciones import CertMarco
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    catalogo.sembrar(db, "1")
    db.commit()
    tisax = db.query(CertMarco).filter(CertMarco.organization_id == "1", CertMarco.clave == "tisax").one()
    r = catalogo.editar_marco(db, admin, tisax.id, {"nombre": "TISAX (nuestra versión)"})
    assert r["sembrado"] is True and r["editado"] is True
    # Un nivel que usan sus correspondencias no se puede quitar.
    with pytest.raises(ErrorDeDominio) as e:
        catalogo.editar_marco(db, admin, tisax.id, {"niveles": ["AL2", "AL3"]})
    assert _codigo(e) == "cert_marco_nivel_en_uso"
    # La semilla cambia el nombre y la versión: el marco editado no se toca.
    (contenido / "marcos.yaml").write_text(
        textwrap.dedent(MARCOS).replace("nombre: TISAX", "nombre: TISAX nuevo").replace("version: ISA 6", "version: ISA 7"),
        encoding="utf8")
    catalogo._CACHE.update(firma=None, datos=None)
    catalogo.sembrar(db, "1")
    db.commit()
    db.refresh(tisax)
    assert tisax.nombre == "TISAX (nuestra versión)" and tisax.version == "ISA 6"
    # Nunca se borra; se desactiva.
    with pytest.raises(ErrorDeDominio) as e:
        catalogo.borrar_marco(db, admin, tisax.id)
    assert _codigo(e) == "cert_marco_sembrado_no_se_borra"
    assert catalogo.editar_marco(db, admin, tisax.id, {"activo": False})["activo"] is False


# ── Controles y correspondencias ─────────────────────────────────────────────

def test_control_propio_con_correspondencias_validadas_como_la_carga(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    catalogo.crear_marco(db, admin, {"clave": "interna", "nombre": "Interna", "niveles": ["n1", "n2"]})
    c = catalogo.crear_control(db, admin, {"clave_comun": "revision-semanal", "titulo": "Revisión semanal",
                                           "dominio": "gobierno", "evidencia_sugerida": ["Acta"],
                                           "correspondencias": [{"marco": "interna", "id_control": "R-1", "nivel": "n1"}]})
    assert c["sembrado"] is False and [(r["marco"], r["id_control"], r["nivel"]) for r in c["correspondencias"]] == \
        [("interna", "R-1", "n1")]
    with pytest.raises(ErrorDeDominio) as e:
        catalogo.crear_control(db, admin, {"clave_comun": "politica-control-acceso", "titulo": "X"})
    assert _codigo(e) == "cert_control_clave_reservada"
    with pytest.raises(ErrorDeDominio) as e:
        catalogo.crear_control(db, admin, {"clave_comun": "revision-semanal", "titulo": "X"})
    assert _codigo(e) == "cert_control_repetido"
    malas = (({"marco": "no-existe", "id_control": "1"}, "cert_correspondencia_marco_desconocido"),
             ({"marco": "interna", "id_control": " "}, "cert_correspondencia_sin_id"),
             ({"marco": "interna", "id_control": "R-2", "nivel": "n9"}, "cert_correspondencia_nivel_no_valido"),
             ({"marco": "interna", "id_control": "R-1"}, "cert_correspondencia_repetida"))
    for datos, codigo in malas:
        with pytest.raises(ErrorDeDominio) as e:
            catalogo.anadir_correspondencia(db, admin, c["id"], datos)
        assert _codigo(e) == codigo, datos
    # Un marco sin niveles admite cualquier nivel (como en la carga); uno desactivado, ninguna correspondencia.
    r = catalogo.anadir_correspondencia(db, admin, c["id"], {"marco": "nis2", "id_control": "21.2.a",
                                                             "nivel": "medidas"})
    assert {x["marco"] for x in r["correspondencias"]} == {"interna", "nis2"}
    m = next(x for x in catalogo.marcos(db, admin) if x["clave"] == "interna")
    catalogo.editar_marco(db, admin, m["id"], {"activo": False})
    with pytest.raises(ErrorDeDominio) as e:
        catalogo.anadir_correspondencia(db, admin, c["id"], {"marco": "interna", "id_control": "R-3"})
    assert _codigo(e) == "cert_marco_inactivo"
    catalogo.editar_marco(db, admin, m["id"], {"activo": True})
    # Editar y quitar.
    rid = next(x["id"] for x in r["correspondencias"] if x["marco"] == "interna")
    r = catalogo.editar_correspondencia(db, admin, rid, {"nivel": "n2"})
    assert next(x for x in r["correspondencias"] if x["id"] == rid)["nivel"] == "n2"
    r = catalogo.quitar_correspondencia(db, admin, rid)
    assert rid not in {x["id"] for x in r["correspondencias"]}
    assert _auditorias(db, "DELETE", "correspondencia") and _auditorias(db, "UPDATE", "correspondencia")


def test_quitar_una_correspondencia_sembrada_marca_el_control_y_la_semilla_no_la_recrea(db, contenido):  # noqa: F811
    from app.models.certificaciones import CertControl, CertCorrespondencia
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    catalogo.sembrar(db, "1")
    db.commit()
    c = db.query(CertControl).filter(CertControl.organization_id == "1",
                                     CertControl.clave_comun == "politica-control-acceso").one()
    tisax = next(r for r in db.query(CertCorrespondencia).filter(CertCorrespondencia.control_id == c.id)
                 if r.id_control == "4.1.1")
    catalogo.quitar_correspondencia(db, admin, tisax.id)
    db.refresh(c)
    assert c.editado is True
    catalogo.sembrar(db, "1")
    db.commit()
    assert "4.1.1" not in {r.id_control for r in db.query(CertCorrespondencia).filter(CertCorrespondencia.control_id == c.id)}


def test_desactivar_un_control_no_marca_editado_y_activo_si_lo_dice_la_auditoria(db, contenido):  # noqa: F811
    from app.models.certificaciones import CertControl
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    catalogo.sembrar(db, "1")
    db.commit()
    c = db.query(CertControl).filter(CertControl.organization_id == "1", CertControl.clave_comun == "zona-prototipos").one()
    r = catalogo.editar_control(db, admin, c.id, {"activo": False})
    assert r["activo"] is False and r["editado"] is False
    assert _auditorias(db, "DEACTIVATE", "control")
    r = catalogo.editar_control(db, admin, c.id, {"titulo": "Zona de prototipos (propia)", "activo": True})
    assert r["editado"] is True and r["activo"] is True


# ── Uso: generar desde norma y declaraciones ─────────────────────────────────

def test_generar_desde_norma_ve_lo_propio_y_no_lo_desactivado(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.certificaciones import CertMarco
    from app.services.certificaciones import catalogo
    from app.services.formularios import desde_norma
    admin = _usuario(db, "admin-test-id")
    m = catalogo.crear_marco(db, admin, {"clave": "propia", "nombre": "Norma propia"})
    c = catalogo.crear_control(db, admin, {"clave_comun": "control-propio", "titulo": "Control propio",
                                           "dominio": "gobierno",
                                           "correspondencias": [{"marco": "propia", "id_control": "P-1"}]})
    normas = {n["clave"]: n for n in desde_norma.normas(db, admin)}
    assert normas["propia"]["controles"] == 1 and normas["propia"]["propio"] is True
    marco = db.get(CertMarco, m["id"])
    cont = desde_norma.contenido(db, "1", marco)
    assert [q["control_clave_comun"] for s in cont["secciones"] for q in s["preguntas"]] == ["control-propio"]
    # Control desactivado: la norma se queda sin controles.
    catalogo.editar_control(db, admin, c["id"], {"activo": False})
    assert {n["clave"]: n for n in desde_norma.normas(db, admin)}["propia"]["controles"] == 0
    with pytest.raises(ErrorDeDominio) as e:
        desde_norma.contenido(db, "1", marco)
    assert _codigo(e) == "frm_norma_sin_controles"
    # Marco desactivado: ni se lista ni se genera.
    catalogo.editar_control(db, admin, c["id"], {"activo": True})
    catalogo.editar_marco(db, admin, m["id"], {"activo": False})
    assert "propia" not in {n["clave"] for n in desde_norma.normas(db, admin)}
    with pytest.raises(ErrorDeDominio) as e:
        desde_norma.generar(db, admin, {"norma": "propia", "clave": "frm_propia"})
    assert e.value.status_code == 404


def test_declaraciones_nuevas_sin_controles_ni_marcos_desactivados(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.models.certificaciones import CertAplicabilidad, CertControl, CertMarco
    from app.services.certificaciones import catalogo
    admin = _usuario(db, "admin-test-id")
    catalogo.sembrar(db, "1")
    db.commit()
    c = db.query(CertControl).filter(CertControl.organization_id == "1",
                                     CertControl.clave_comun == "autenticacion-segura").one()
    catalogo.editar_control(db, admin, c.id, {"activo": False})
    p = _programa(db, admin)
    assert c.id not in {f.control_id for f in db.query(CertAplicabilidad).filter(CertAplicabilidad.programa_id == p.id)}
    nis2 = db.query(CertMarco).filter(CertMarco.organization_id == "1", CertMarco.clave == "nis2").one()
    catalogo.editar_marco(db, admin, nis2.id, {"activo": False})
    with pytest.raises(ErrorDeDominio):
        _programa(db, admin, marcos=("nis2",))


# ── Aislamiento y API ────────────────────────────────────────────────────────

def test_otra_empresa_no_ve_ni_toca_la_biblioteca_ajena(db, contenido):  # noqa: F811
    from app.core.errores import ErrorDeDominio
    from app.services.certificaciones import catalogo
    admin, otra = _usuario(db, "admin-test-id"), _otra_empresa(db)
    m = catalogo.crear_marco(db, admin, {"clave": "solo-mia", "nombre": "Solo mía"})
    c = catalogo.crear_control(db, admin, {"clave_comun": "control-mio", "titulo": "Mío",
                                           "correspondencias": [{"marco": "solo-mia", "id_control": "1"}]})
    assert "solo-mia" not in {x["clave"] for x in catalogo.marcos(db, otra)}
    for llamada in (lambda: catalogo.editar_marco(db, otra, m["id"], {"nombre": "X"}),
                    lambda: catalogo.borrar_marco(db, otra, m["id"]),
                    lambda: catalogo.editar_control(db, otra, c["id"], {"titulo": "X"}),
                    lambda: catalogo.anadir_correspondencia(db, otra, c["id"], {"marco": "solo-mia", "id_control": "2"}),
                    lambda: catalogo.quitar_correspondencia(db, otra, c["correspondencias"][0]["id"])):
        with pytest.raises(ErrorDeDominio) as e:
            llamada()
        assert e.value.status_code == 404
    # La otra empresa puede usar la misma clave para su propio marco.
    assert catalogo.crear_marco(db, otra, {"clave": "solo-mia", "nombre": "Suya"})["clave"] == "solo-mia"


def test_guardas_de_la_biblioteca_editable(client, db, contenido, admin_token, pm_token):  # noqa: F811
    _usuario(db, "admin-test-id")
    nuevo = {"clave": "api-marco", "nombre": "Marco por la API", "niveles": ["a"]}
    assert client.get(f"{BASE}/catalogo/marcos", headers=auth(pm_token)).status_code == 200
    assert client.post(f"{BASE}/catalogo/marcos", headers=auth(pm_token), json=nuevo).status_code == 403
    r = client.post(f"{BASE}/catalogo/marcos", headers=auth(admin_token), json=nuevo)
    assert r.status_code == 201, r.text
    mid = r.json()["data"]["id"]
    assert client.patch(f"{BASE}/catalogo/marcos/{mid}", headers=auth(pm_token), json={"activo": False}).status_code == 403
    assert client.patch(f"{BASE}/catalogo/marcos/{mid}", headers=auth(admin_token), json={"activo": False}).status_code == 200
    r = client.post(f"{BASE}/catalogo/controles", headers=auth(admin_token),
                    json={"clave_comun": "api-control", "titulo": "Control por la API"})
    assert r.status_code == 201, r.text
    cid = r.json()["data"]["id"]
    assert client.post(f"{BASE}/catalogo/controles/{cid}/correspondencias", headers=auth(pm_token),
                       json={"marco": "api-marco", "id_control": "1"}).status_code == 403
    r = client.post(f"{BASE}/catalogo/controles/{cid}/correspondencias", headers=auth(admin_token),
                    json={"marco": "api-marco", "id_control": "1"})
    assert r.status_code == 422 and r.json().get("code") == "cert_marco_inactivo"
    client.patch(f"{BASE}/catalogo/marcos/{mid}", headers=auth(admin_token), json={"activo": True})
    r = client.post(f"{BASE}/catalogo/controles/{cid}/correspondencias", headers=auth(admin_token),
                    json={"marco": "api-marco", "id_control": "1", "nivel": "a"})
    assert r.status_code == 201, r.text
    rid = r.json()["data"]["correspondencias"][0]["id"]
    assert client.patch(f"{BASE}/catalogo/correspondencias/{rid}", headers=auth(admin_token),
                        json={"id_control": "1.1"}).status_code == 200
    assert client.delete(f"{BASE}/catalogo/correspondencias/{rid}", headers=auth(pm_token)).status_code == 403
    assert client.delete(f"{BASE}/catalogo/correspondencias/{rid}", headers=auth(admin_token)).status_code == 200
    assert client.delete(f"{BASE}/catalogo/marcos/{mid}", headers=auth(pm_token)).status_code == 403
    assert client.delete(f"{BASE}/catalogo/marcos/{mid}", headers=auth(admin_token)).status_code == 200
