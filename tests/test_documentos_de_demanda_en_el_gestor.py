"""PENDIENTE 27 (06-12-2026, migración 268): los documentos del expediente de demanda, en el gestor documental.

Subir, listar y descargar con los nombres de siempre; el documento es del módulo `demanda` (no sale en el gestor);
retención `demand_documents` con bloqueo legal; supresión de su nombre en `metadatos`.
"""
import json

import pytest

ORG = "1"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture
def expediente_y_actor(db):
    from app.models.billing_reports import ApprovalGroup
    from app.models.user import User
    from app.services.demanda import expediente, plantillas
    from app.services.demanda.acceso import de_usuario
    plantillas.sembrar_plantilla_piloto(db, ORG, "admin-test-id")
    db.commit()
    g = db.query(ApprovalGroup).filter(ApprovalGroup.organization_id == ORG,
                                       ApprovalGroup.name == "Triaje de solicitudes").first()
    g.member_ids = json.dumps(["pm-test-id"])
    db.commit()
    actor = de_usuario(db.query(User).filter(User.id == "admin-test-id").first())
    req = expediente.crear(db, actor, "operator", {
        "type_key": "new_feature", "title": "Documentos 27", "submit": False,
        "data": {"descripcion_funcional": "x", "justificacion": "y", "retorno_esperado": "z", "roi_estimado": 1}},
        org_id=ORG)
    return req, actor


def test_subir_listar_y_descargar_desde_el_gestor(db, expediente_y_actor):
    from app.models.documents import Document
    from app.services.demanda import documentos
    req, actor = expediente_y_actor
    doc = documentos.subir(db, actor, req, nombre="acta.pdf", content_type="application/pdf", contenido=PDF,
                           datos_personales=True)
    fila = db.query(Document).filter(Document.id == doc.id).one()
    assert fila.modulo == "demanda" and fila.metadatos["datos_personales"] is True
    lista = documentos.del_expediente(db, req)
    assert [(d.id, d.file_name, d.internal, d.request_id, d.uploaded_by_user_id) for d in lista] == [
        (doc.id, "acta.pdf", True, req.id, "admin-test-id")]
    assert lista[0].size == len(PDF) and lista[0].mime == "application/pdf"
    contenido, nombre, mime = documentos.descargar(db, actor, req, doc.id)
    assert nombre == "acta.pdf" and mime == "application/pdf" and contenido.startswith(b"%PDF")


def test_retencion_con_bloqueo_legal_y_supresion_del_nombre(db, expediente_y_actor):
    from app.db.bloqueo_legal import BloqueoLegalActivo
    from app.models.documents import Document
    from app.models.governance import LegalHold
    from app.services.demanda import documentos
    req, actor = expediente_y_actor
    doc = documentos.subir(db, actor, req, nombre="b.pdf", content_type="application/pdf", contenido=PDF)
    fila = db.query(Document).filter(Document.id == doc.id).one()
    nombre = fila.metadatos["subido_por"]
    assert nombre
    assert documentos.suprimir(db, {ORG}, {nombre: "[ERASED]"}) == 1
    db.commit()
    db.refresh(fila)
    assert fila.metadatos["subido_por"] == "[ERASED]"

    db.add(LegalHold(organization_id=ORG, case_reference="CASO-DEM-27", entity="demand_documents", field="id",
                     value=doc.id, is_active=True, created_by="admin-test-id"))
    db.commit()
    db.delete(fila)
    with pytest.raises(BloqueoLegalActivo):
        db.flush()
    db.rollback()
