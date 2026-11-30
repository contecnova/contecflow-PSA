"""Concesiones sobre carpetas: dar, quitar y listar (las del documento siguen en `documents_service`).

Pide administrar la carpeta (nivel admin por herencia) o `documentos.administrar`. Cada cambio
queda en la auditoría encadenada (`GRANT` / `REVOKE`) y emite el evento `permisos` (F2 recalcula
la ruta de permisos de los fragmentos).
"""
from __future__ import annotations

from app.core.codigos_de_error import error
from app.services.documentos import eventos
from app.services.documentos.comun import RECURSO_CARPETA, auditar, tiene_capacidad, valor

TIPOS_DE_SUJETO = ("user_id", "role", "department", "team")


def _exigir_admin(db, usuario, carpeta) -> None:
    from app.services.documentos.permisos import exigir_carpeta
    if not tiene_capacidad(db, usuario, "documentos.administrar"):
        exigir_carpeta(db, usuario, carpeta.id, "admin")


def validar_sujeto(db, datos: dict) -> dict:
    """Exactamente un sujeto: persona (de la empresa), rol real, departamento o equipo."""
    from app.models.user import User, UserRole
    sujetos = {k: (datos.get(k) or None) for k in TIPOS_DE_SUJETO}
    if sum(1 for v in sujetos.values() if v) != 1:
        raise error(400, "documento_acceso_un_destino", detail="Provide exactly one of user_id, role, department or team")
    if sujetos["user_id"] and db.query(User.id).filter(User.id == sujetos["user_id"]).first() is None:
        raise error(404, "no_encontrado", detail="User not found", que="usuario")
    if sujetos["role"] and sujetos["role"] not in {r.value for r in UserRole}:
        raise error(400, "valor_no_valido", detail=f"Invalid role: {sujetos['role']}", valor=sujetos["role"])
    for campo in ("department", "team"):
        if sujetos[campo]:
            sujetos[campo] = sujetos[campo].strip()[:100]
    return sujetos


def listar(db, usuario, carpeta) -> list[dict]:
    from app.models.documents import DocumentoPermisoCarpeta
    _exigir_admin(db, usuario, carpeta)
    filas = db.query(DocumentoPermisoCarpeta).filter(DocumentoPermisoCarpeta.carpeta_id == carpeta.id).all()
    return [a_dict(p) for p in filas]


def a_dict(p) -> dict:
    return {"id": p.id, "carpeta_id": p.carpeta_id, "user_id": p.user_id,
            "user_name": p.user.full_name if getattr(p, "user", None) else None,
            "role": p.role, "department": p.department, "team": p.team,
            "access_level": valor(p.access_level), "denegar": bool(p.denegar),
            "granted_at": p.granted_at.isoformat() if p.granted_at else None,
            "expires_at": p.expires_at.isoformat() if p.expires_at else None}


def conceder(db, usuario, carpeta, datos: dict) -> dict:
    from app.models.documents import DocumentAccessLevel, DocumentoPermisoCarpeta
    _exigir_admin(db, usuario, carpeta)
    sujetos = validar_sujeto(db, datos)
    nivel = datos.get("access_level") or "viewer"
    if valor(nivel) not in {n.value for n in DocumentAccessLevel}:
        raise error(422, "valor_no_valido", valor=str(nivel))
    q = db.query(DocumentoPermisoCarpeta).filter(DocumentoPermisoCarpeta.carpeta_id == carpeta.id)
    for k, v in sujetos.items():
        q = q.filter(getattr(DocumentoPermisoCarpeta, k) == v) if v else q.filter(getattr(DocumentoPermisoCarpeta, k).is_(None))
    if q.first() is not None:
        raise error(409, "documento_acceso_ya_existe", detail="A grant already exists for this subject")
    p = DocumentoPermisoCarpeta(organization_id=carpeta.organization_id, carpeta_id=carpeta.id,
                                access_level=DocumentAccessLevel(valor(nivel)), denegar=bool(datos.get("denegar")),
                                granted_by=usuario.id, expires_at=datos.get("expires_at"), **sujetos)
    db.add(p)
    db.flush()
    auditar(db, usuario, "GRANT", RECURSO_CARPETA, carpeta.id, carpeta.nombre,
            despues={**sujetos, "access_level": valor(nivel), "denegar": bool(p.denegar),
                     "expires_at": datos.get("expires_at")})
    eventos.emitir(db, "permisos", carpeta.organization_id, carpeta_id=carpeta.id)
    db.commit()
    db.refresh(p)
    return a_dict(p)


def quitar(db, usuario, carpeta, permiso_id: str) -> None:
    from app.models.documents import DocumentoPermisoCarpeta
    _exigir_admin(db, usuario, carpeta)
    p = db.query(DocumentoPermisoCarpeta).filter(DocumentoPermisoCarpeta.id == permiso_id,
                                                 DocumentoPermisoCarpeta.carpeta_id == carpeta.id).first()
    if p is None:
        raise error(404, "no_encontrado", detail="Permission not found", que="permiso")
    auditar(db, usuario, "REVOKE", RECURSO_CARPETA, carpeta.id, carpeta.nombre,
            antes={k: getattr(p, k) for k in TIPOS_DE_SUJETO} | {"access_level": valor(p.access_level),
                                                                  "denegar": bool(p.denegar)})
    db.delete(p)
    eventos.emitir(db, "permisos", carpeta.organization_id, carpeta_id=carpeta.id)
    db.commit()
