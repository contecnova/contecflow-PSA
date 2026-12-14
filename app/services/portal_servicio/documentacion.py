"""Documentación viva compartida (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.1).

Reutiliza lo que ya ve el cliente y no copia ficheros:

- **documentos del portal** de sus proyectos (`client_portal_service.documentos`, visibles para el cliente), con su
  categoría (acta, arquitectura, manual, runbook…) y, si están en el gestor con versiones, sus versiones;
- **actas de reuniones** de su empresa (`ai_meetings.minutes_document_id`: documento del gestor con versiones);
- **búsqueda semántica** de la documentación que ya ve (`conocimiento.buscar` con el alcance del portal:
  KB publicada, wiki del portal y documentos del portal);
- **comentarios** de cliente y equipo sobre cada documento (`portal_doc_comentarios`, dato personal con retención
  `PORTAL_COMENTARIOS_RETENCION_DIAS` y bloqueo legal `portal_doc_comentarios`).
"""
from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy import func

from app.core.codigos_de_error import error
from app.core.errores import ErrorDeDominio
from app.models.portal_autoservicio import ComentarioDeDocumento
from app.services.portal_servicio import comun


def _visibles(db, cliente) -> dict:
    """`{doc_id: ficha}` de lo que el cliente puede ver: documentos del portal y actas de su empresa."""
    from app.models.ai_chat import AIMeeting
    from app.models.documents import Document
    from app.services.client_portal_service.documentos import documentos_de_proyectos
    salida: dict[str, dict] = {}
    for d in documentos_de_proyectos(db, list(cliente.get_project_ids() or [])):
        if d.is_visible_to_client is True:
            salida[d.id] = {"clave": d.id, "titulo": d.title, "descripcion": d.description,
                            "categoria": d.category or "general", "fichero": d.file_name, "enlace": d.file_url,
                            "fecha": None}
    try:
        client_id = comun.cliente_de(db, cliente)
    except ErrorDeDominio:  # 403 portal_sin_cliente: sin empresa cliente, solo lo de sus proyectos
        client_id = None
    if client_id:
        from app.services.portal_servicio.agenda import _reuniones_q
        actas = [m.minutes_document_id for m in _reuniones_q(db, cliente.organization_id, client_id).filter(
            AIMeeting.minutes_document_id.isnot(None)).limit(300)]
        for doc in db.query(Document).filter(Document.organization_id == cliente.organization_id,
                                             Document.id.in_(actas or [""])):
            salida[doc.id] = {"clave": doc.id, "titulo": doc.title, "descripcion": doc.description,
                              "categoria": "acta", "fichero": None, "enlace": None, "fecha": None}
    return salida


def listar(db, cliente) -> list[dict]:
    from app.models.documents import Document, DocumentVersion
    vis = _visibles(db, cliente)
    ids = list(vis)
    if not ids:
        return []
    versiones = dict(db.query(DocumentVersion.document_id, func.count(DocumentVersion.id)).filter(
        DocumentVersion.document_id.in_(ids)).group_by(DocumentVersion.document_id).all())
    comentarios = dict(db.query(ComentarioDeDocumento.document_id, func.count(ComentarioDeDocumento.id)).filter(
        ComentarioDeDocumento.organization_id == cliente.organization_id,
        ComentarioDeDocumento.document_id.in_(ids)).group_by(ComentarioDeDocumento.document_id).all())
    fechas = dict(db.query(Document.id, func.coalesce(Document.updated_at, Document.created_at)).filter(
        Document.id.in_(ids)).all())
    salida = []
    for i, d in vis.items():
        salida.append({**d, "versiones": max(1, versiones.get(i, 0)), "comentarios": comentarios.get(i, 0),
                       "fecha": comun.iso(fechas.get(i))})
    return sorted(salida, key=lambda d: d["fecha"] or "", reverse=True)


def _exigir(db, cliente, doc_id: str) -> dict:
    vis = _visibles(db, cliente)
    if doc_id not in vis:
        raise error(404, "no_encontrado", que="documento")
    return vis[doc_id]


def detalle(db, cliente, doc_id: str) -> dict:
    from app.models.documents import DocumentVersion
    from app.models.user import User
    ficha = _exigir(db, cliente, doc_id)
    versiones = db.query(DocumentVersion).filter(DocumentVersion.document_id == doc_id).order_by(
        DocumentVersion.version_num.desc()).limit(50).all()
    ultima = versiones[0] if versiones else None
    url = None
    if ultima is not None and getattr(ultima, "almacen", "documentos") == "documentos":
        url = comun.url_firmada(ultima.file_key, cliente.organization_id)
    autores = {u.id: u.full_name for u in db.query(User).filter(
        User.id.in_({c.user_id for c in _comentarios_q(db, cliente.organization_id, doc_id)} or {""}))}
    return {**ficha, "url": url or ficha.get("enlace"),
            "versiones": [{"numero": v.version_num, "fecha": comun.iso(v.created_at), "fichero": v.file_name,
                           "nota": v.change_note} for v in versiones],
            "comentarios": [_comentario(c, autores, cliente.id) for c in _comentarios_q(db, cliente.organization_id,
                                                                                         doc_id)]}


def _comentarios_q(db, org: str, doc_id: str) -> list:
    return db.query(ComentarioDeDocumento).filter(ComentarioDeDocumento.organization_id == org,
                                                  ComentarioDeDocumento.document_id == doc_id).order_by(
        ComentarioDeDocumento.created_at).limit(500).all()


def _comentario(c: ComentarioDeDocumento, autores: dict, yo: Optional[str] = None, personas: Optional[dict] = None
                ) -> dict:
    if c.user_id:
        autor, del_equipo = autores.get(c.user_id), True
    else:
        autor, del_equipo = (personas or {}).get(c.client_user_id), False
    return {"clave": c.id, "texto": c.texto, "fecha": comun.iso(c.created_at), "autor": autor,
            "del_equipo": del_equipo, "mio": bool(yo) and c.client_user_id == yo}


def comentar(db, cliente, doc_id: str, texto: str) -> dict:
    _exigir(db, cliente, doc_id)
    texto = (texto or "").strip()
    if not texto:
        raise error(422, "valor_no_valido", valor="texto")
    c = ComentarioDeDocumento(organization_id=cliente.organization_id, document_id=doc_id,
                              client_id=comun.cliente_de(db, cliente), client_user_id=cliente.id, texto=texto[:4000])
    db.add(c)
    db.flush()
    comun.auditar_cliente(db, cliente, "comment", "document", doc_id, None, {"comentario": c.id})
    db.commit()
    return detalle(db, cliente, doc_id)


def buscar(db, cliente, consulta: str) -> dict:
    """Búsqueda semántica (híbrida si hay vectores) sobre lo que el cliente ya puede leer."""
    from app.services.conocimiento import buscar as _buscar
    from app.services.conocimiento.portal import FUENTES_DEL_PORTAL, _para_el_cliente, alcance_de
    texto = (consulta or "").strip()[:500]
    if not texto:
        return {"resultados": [], "modo": None}
    b = _buscar.buscar(db, None, texto, limite=10, org=cliente.organization_id, fuentes_solo=FUENTES_DEL_PORTAL,
                       alcance=alcance_de(cliente), idioma=getattr(cliente, "language", None))
    comun.auditar_cliente(db, cliente, "search", "portal_documentacion", None, None,
                          {"resultados": len(b.resultados), "modo": b.modo})
    db.commit()
    return {"resultados": [_para_el_cliente(r.cita(i + 1, 300)) for i, r in enumerate(b.resultados)],
            "modo": b.modo}


# ── Equipo (back) ──────────────────────────────────────────────────────────────────────────────────────────────────

def comentarios_recientes(db, org: str) -> list[dict]:
    from app.models.client_portal import ClientUser
    from app.models.documents import Document
    from app.models.user import User
    filas = db.query(ComentarioDeDocumento).filter(ComentarioDeDocumento.organization_id == org).order_by(
        ComentarioDeDocumento.created_at.desc()).limit(200).all()
    docs = {d.id: d.title for d in db.query(Document).filter(Document.id.in_({c.document_id for c in filas} or {""}))}
    autores = {u.id: u.full_name for u in db.query(User).filter(User.id.in_({c.user_id for c in filas} or {""}))}
    personas = {u.id: u.full_name for u in db.query(ClientUser).filter(
        ClientUser.id.in_({c.client_user_id for c in filas} or {""}))}
    refs = comun.refs_clientes(db, org, {c.client_id for c in filas})
    return [{**_comentario(c, autores, None, personas), "documento": docs.get(c.document_id),
             "documento_clave": c.document_id, "cliente": refs.get(c.client_id)} for c in filas]


def responder(db, user, doc_id: str, texto: str) -> dict:
    from app.models.client_portal import ClientUser
    previo = db.query(ComentarioDeDocumento).filter(ComentarioDeDocumento.organization_id == user.organization_id,
                                                    ComentarioDeDocumento.document_id == doc_id).first()
    if previo is None:
        raise error(404, "no_encontrado", que="documento")
    c = ComentarioDeDocumento(organization_id=user.organization_id, document_id=doc_id, client_id=previo.client_id,
                              user_id=user.id, texto=(texto or "").strip()[:4000] or "-")
    db.add(c)
    db.flush()
    comun.auditar(db, user, "comment", "document", doc_id, None, {"comentario": c.id})
    for cu in db.query(ClientUser).filter(ClientUser.id.in_({x.client_user_id for x in _comentarios_q(
            db, user.organization_id, doc_id) if x.client_user_id} or {""})):
        comun.avisar_usuario(db, user.organization_id, cu, "ps.aviso.comentario", "documentacion")
    db.commit()
    return {"clave": c.id}


def purgar_comentarios(db, org: str) -> int:
    from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
    dias = int(comun.ajustes(db, org).PORTAL_COMENTARIOS_RETENCION_DIAS or 0)
    if dias <= 0:
        return 0
    return int(db.query(ComentarioDeDocumento).filter(
        ComentarioDeDocumento.organization_id == org,
        ComentarioDeDocumento.created_at < comun.ahora() - timedelta(days=dias),
        ~_condicion_bloqueada("portal_doc_comentarios", ComentarioDeDocumento, bloqueos_activos(db, org)))
        .delete(synchronize_session=False) or 0)
