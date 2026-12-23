"""Certificaciones: auditores y empresas colaboradoras (§3.6) y acceso temporal del auditor.

- Empresas: entidades certificadoras, proveedores de auditoría de ENX,
  consultoras, auditores SOX, laboratorios 62443… Cada una ES un tercero de la
  ficha única de **Proveedores** (`subcontractor_id` obligatorio, rol
  `certificacion`; D-19, migración 255): contratos, NDA y GRC en la misma ficha.
- Personas: cualificación, independencia, conflictos de interés, NDA y periodo
  de actuación (dato personal: `rgpd.py`).
- Acceso temporal de solo lectura (decisión 2 de la propuesta): un enlace del
  portal (`/auditor/<token>`) limitado a UN programa y a un periodo (como mucho
  `acceso_auditor_max_dias`). Solo se guarda la huella SHA-256 del token; se
  revoca en cualquier momento; cada consulta queda en el registro de auditoría
  encadenado, marcada como registro de acceso (D-15, migración 242: antes además en
  `cert_accesos_registro`/`aud_accesos_registro`, retirada). Exige NDA firmado, independencia declarada y que
  el periodo caiga dentro del periodo de actuación de la persona.

Migración 225 (30-11-2026, D2/D6, docs/AUDITORIAS.md §3): los accesos y su registro
viven en `aud_accesos` y `aud_accesos_registro` (mismos ids; `origen =
'certificacion'`, `modo = 'lectura'`). `CertAcceso`/`CertAccesoRegistro` son las
subclases que solo ven los de Certificaciones: un token del módulo Auditorías no
abre `/auditor/<token>` y al revés. Auditores y empresas siguen aquí (`cert_*`).
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.certificaciones import (
    CertAcceso, CertAuditor, CertEntidad, CertPrograma,
)
from app.services.certificaciones.comun import (
    ahora, auditar, aware, config, dump, elegir, fecha, iso, json_de, nombre_de, org_de, propio,
)
from app.core.constantes import MAX_LISTA_COMPLETA
from app.db.session import publicar_empresa
from app.models.documents import Document
from app.models.enterprise import Subcontractor
from app.services.audit import metadatos, registros_de_acceso
from app.services.ip_de_accesos_externos import ips_de, registrar
from app.services.proveedores import terceros

TIPOS_DE_ENTIDAD = ("certificadora", "proveedor_enx", "consultora", "auditor_sox", "laboratorio_62443",
                    "autoridad", "otra")


def huella_de_token(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


# ── Empresas colaboradoras ───────────────────────────────────────────────────

def serializar_entidad(e: CertEntidad) -> dict:
    """Misma forma de siempre; nombre, correo y web son los de la ficha única de tercero (D-19)."""
    return {"id": e.id, "nombre": e.nombre, "tipo": e.tipo, "acreditaciones": json_de(e.acreditaciones, []),
            "subcontractor_id": e.subcontractor_id, "contacto_email": e.contacto_email, "web": e.web,
            "notas": e.notas, "activo": e.activo}


def entidades(db: Session, usuario) -> list[dict]:
    org = org_de(usuario)
    return [serializar_entidad(e) for e in db.query(CertEntidad)
            .join(Subcontractor, Subcontractor.id == CertEntidad.subcontractor_id)
            .filter(CertEntidad.organization_id == org).order_by(Subcontractor.name, CertEntidad.tipo).all()]


def _tercero_de_la_entidad(db: Session, usuario, org: str, e: CertEntidad, datos: dict,
                           entidad_id: Optional[str]):
    """El tercero de la ficha única: el indicado, el de ese nombre (o uno nuevo) o el que ya tenía."""
    if datos.get("subcontractor_id"):
        s = terceros.exigir(db, datos["subcontractor_id"])
        if s.organization_id != org:
            raise error(422, "cert_campo_no_valido", campo="subcontractor_id")
        return s
    if entidad_id:
        return e.tercero
    nombre = (datos.get("nombre") or "").strip()
    if not nombre:
        raise error(422, "cert_campo_no_valido", campo="nombre")
    return terceros.de_nombre_o_alta(db, nombre, "certificacion", usuario)


def _ficha_del_tercero(datos: dict) -> dict:
    """`nombre`, `contacto_email` y `web` en los campos de la ficha del tercero."""
    ficha = {}
    if (datos.get("nombre") or "").strip():
        ficha["name"] = datos["nombre"]
    for clave, campo in (("contacto_email", "email"), ("web", "website")):
        if clave in datos and datos[clave] is not None:
            ficha[campo] = datos[clave]
    return ficha


def _datos_de_la_entidad(e: CertEntidad, datos: dict) -> None:
    if "acreditaciones" in datos and datos["acreditaciones"] is not None:
        e.acreditaciones = dump([str(x) for x in datos["acreditaciones"]])
    for k in ("notas", "activo"):
        if k in datos and datos[k] is not None:
            setattr(e, k, datos[k])


def guardar_entidad(db: Session, usuario, datos: dict, entidad_id: Optional[str] = None) -> dict:
    """D-19 (01-12-2026, migración 255): la empresa colaboradora es un tercero de la ficha única
    (rol `certificacion`). Con `subcontractor_id`, ese tercero; sin él, el de la empresa con ese
    `nombre` o uno nuevo. `nombre`, `contacto_email` y `web` se escriben en la ficha del tercero."""
    org = org_de(usuario)
    e = propio(db, CertEntidad, entidad_id, usuario, "entidad") if entidad_id else CertEntidad(organization_id=org)
    if "nombre" in datos and not (datos.get("nombre") or "").strip() and not datos.get("subcontractor_id"):
        raise error(422, "cert_campo_no_valido", campo="nombre")
    s = _tercero_de_la_entidad(db, usuario, org, e, datos, entidad_id)
    if terceros.anadir_rol(s, "certificacion"):
        auditar(db, usuario, "UPDATE", "subcontractors", s.id, s.name, despues={"roles": terceros.roles_de(s)})
    terceros.actualizar(db, s, _ficha_del_tercero(datos), usuario, ("name", "email", "website"))
    if "tipo" in datos or not entidad_id:
        e.tipo = elegir(datos.get("tipo") or e.tipo or "otra", TIPOS_DE_ENTIDAD, "tipo")
    repetida = db.query(CertEntidad.id).filter(CertEntidad.organization_id == org,
                                               CertEntidad.subcontractor_id == s.id, CertEntidad.tipo == e.tipo,
                                               CertEntidad.id != (e.id or "")).first()
    if repetida:
        raise error(409, "cert_entidad_repetida")
    e.subcontractor_id = s.id
    e.tercero = s
    _datos_de_la_entidad(e, datos)
    if not entidad_id:
        db.add(e)
    db.flush()
    auditar(db, usuario, "UPDATE" if entidad_id else "CREATE", "entidad", e.id, e.nombre,
            despues=serializar_entidad(e))
    db.commit()
    return serializar_entidad(e)


# ── Auditores (personas) ─────────────────────────────────────────────────────

def serializar_auditor(db: Session, a: CertAuditor) -> dict:
    entidad = db.get(CertEntidad, a.entidad_id) if a.entidad_id else None
    return {"id": a.id, "entidad_id": a.entidad_id, "entidad": entidad.nombre if entidad else None,
            "nombre": a.nombre, "email": a.email, "cualificaciones": json_de(a.cualificaciones, []),
            "independencia_declarada": a.independencia_declarada, "conflictos_interes": a.conflictos_interes,
            "nda_firmado_el": iso(a.nda_firmado_el), "nda_document_id": a.nda_document_id,
            "desde": iso(a.desde), "hasta": iso(a.hasta), "activo": a.activo, "suprimido": a.suprimido_en is not None}


def auditores(db: Session, usuario) -> list[dict]:
    org = org_de(usuario)
    return [serializar_auditor(db, a) for a in db.query(CertAuditor).filter(CertAuditor.organization_id == org)
            .order_by(CertAuditor.nombre).all()]


def _datos_del_auditor(db: Session, usuario, org: str, a: CertAuditor, datos: dict) -> None:
    """Entidad, cualificaciones, fechas, NDA (documento de la empresa) y el resto de campos del auditor."""
    if "entidad_id" in datos:
        a.entidad_id = propio(db, CertEntidad, datos["entidad_id"], usuario, "entidad").id if datos["entidad_id"] \
            else None
    if "cualificaciones" in datos and datos["cualificaciones"] is not None:
        a.cualificaciones = dump([str(x) for x in datos["cualificaciones"]])
    for k in ("nda_firmado_el", "desde", "hasta"):
        if k in datos:
            setattr(a, k, fecha(datos[k], k))
    if "nda_document_id" in datos:
        a.nda_document_id = _documento_de_nda(db, org, datos["nda_document_id"])
    for k in ("email", "independencia_declarada", "conflictos_interes", "activo"):
        if k in datos and datos[k] is not None:
            setattr(a, k, datos[k])


def _documento_de_nda(db: Session, org: str, document_id: Optional[str]) -> Optional[str]:
    if document_id:
        d = db.get(Document, document_id)
        if d is None or d.organization_id != org:
            raise error(422, "cert_campo_no_valido", campo="nda_document_id")
    return document_id or None


def guardar_auditor(db: Session, usuario, datos: dict, auditor_id: Optional[str] = None) -> dict:
    org = org_de(usuario)
    a = propio(db, CertAuditor, auditor_id, usuario, "auditor") if auditor_id else CertAuditor(organization_id=org)
    if a.suprimido_en is not None:
        raise error(409, "cert_auditor_suprimido")
    if "nombre" in datos or not auditor_id:
        nombre = (datos.get("nombre") or "").strip()
        if not nombre:
            raise error(422, "cert_campo_no_valido", campo="nombre")
        a.nombre = nombre[:200]
    _datos_del_auditor(db, usuario, org, a, datos)
    if a.desde and a.hasta and a.hasta < a.desde:
        raise error(422, "cert_campo_no_valido", campo="hasta")
    if not auditor_id:
        db.add(a)
    db.flush()
    # Sin el correo ni los conflictos en claro en el registro (dato personal): solo qué cambió.
    auditar(db, usuario, "UPDATE" if auditor_id else "CREATE", "auditor", a.id, a.id,
            despues={"campos": sorted(k for k in datos if datos[k] is not None)})
    db.commit()
    return serializar_auditor(db, a)


# ── Acceso temporal de solo lectura ──────────────────────────────────────────

def serializar_acceso(db: Session, x: CertAcceso) -> dict:
    a = db.get(CertAuditor, x.auditor_id)
    p = db.get(CertPrograma, x.programa_id)
    momento = ahora()
    vigente = x.revocado_en is None and aware(x.desde) <= momento <= aware(x.hasta)
    return {"id": x.id, "auditor_id": x.auditor_id, "auditor": a.nombre if a else None,
            "programa_id": x.programa_id, "programa": p.codigo if p else None, "desde": iso(x.desde),
            "hasta": iso(x.hasta), "revocado_en": iso(x.revocado_en), "revocado_por": nombre_de(db, x.revocado_por),
            "creado_por": nombre_de(db, x.creado_por), "ultimo_uso_en": iso(x.ultimo_uso_en), "usos": x.usos,
            "vigente": vigente}


def accesos(db: Session, usuario, programa_id: Optional[str] = None) -> list[dict]:
    org = org_de(usuario)
    q = db.query(CertAcceso).filter(CertAcceso.organization_id == org)
    if programa_id:
        q = q.filter(CertAcceso.programa_id == programa_id)
    return [serializar_acceso(db, x) for x in q.order_by(CertAcceso.created_at.desc()).all()]


def conceder(db: Session, usuario, datos: dict) -> dict:
    """Crea el acceso y devuelve el token UNA vez (solo se guarda su huella)."""
    org = org_de(usuario)
    a = propio(db, CertAuditor, datos.get("auditor_id"), usuario, "auditor")
    p = propio(db, CertPrograma, datos.get("programa_id"), usuario, "programa_de_certificacion")
    if not a.activo or a.suprimido_en is not None:
        raise error(409, "cert_auditor_inactivo")
    if not a.nda_firmado_el:
        raise error(409, "cert_auditor_sin_nda")
    if not a.independencia_declarada:
        raise error(409, "cert_auditor_sin_independencia")
    maximo = int(config(db, org).acceso_auditor_max_dias or 30)
    dias = int(datos.get("dias") or min(7, maximo))
    if dias < 1 or dias > maximo:
        raise error(422, "cert_acceso_demasiado_largo", maximo=maximo)
    desde = ahora()
    hasta = desde + timedelta(days=dias)
    if (a.hasta and hasta.date() > a.hasta) or (a.desde and desde.date() < a.desde):
        raise error(409, "cert_acceso_fuera_de_periodo")
    token = secrets.token_urlsafe(32)
    x = CertAcceso(organization_id=org, auditor_id=a.id, programa_id=p.id, token_hash=huella_de_token(token),
                   desde=desde, hasta=hasta, creado_por=usuario.id, usos=0)
    db.add(x)
    db.flush()
    auditar(db, usuario, "GRANT", "acceso", x.id, p.codigo, despues={"auditor_id": a.id, "dias": dias,
                                                                      "hasta": iso(hasta)})
    db.commit()
    return {**serializar_acceso(db, x), "token": token, "url": f"/auditor/{token}"}


def revocar(db: Session, usuario, acceso_id: str) -> dict:
    x = propio(db, CertAcceso, acceso_id, usuario, "acceso")
    if x.revocado_en is None:
        x.revocado_en = ahora()
        x.revocado_por = usuario.id
        auditar(db, usuario, "REVOKE", "acceso", x.id)
        db.commit()
    return serializar_acceso(db, x)


def registro(db: Session, usuario, acceso_id: str) -> list[dict]:
    x = propio(db, CertAcceso, acceso_id, usuario, "acceso")
    return consultas_del_acceso(db, x)


def consultas_del_acceso(db: Session, x) -> list[dict]:
    """Lo que consultó el auditor con su acceso (D-15: entradas marcadas de la auditoría común)."""
    filas = registros_de_acceso(db, resources=("certificaciones",), resource_id=x.id, actions=("AUDITOR_READ",),
                                organization_id=x.organization_id).limit(MAX_LISTA_COMPLETA).all()
    metas = [metadatos(r) for r in filas]
    # 01-12-2026 (migración 260): la IP sale de su tabla (o de la propia entrada si es anterior a la 260).
    return [{"recurso": meta.get("recurso"), "detalle": meta.get("detalle"), "ip": ip, "en": iso(r.created_at)}
            for r, meta, ip in zip(filas, metas, ips_de(db, filas, metas), strict=True)]


def resolver_token(db: Session, token: str) -> CertAcceso:
    """El acceso vigente del token (la sesión viene en contexto de sistema; publica la empresa al resolverlo)."""
    if not token or len(token) < 20:
        raise error(401, "cert_acceso_no_valido")
    x = db.query(CertAcceso).filter(CertAcceso.token_hash == huella_de_token(token)).first()
    momento = ahora()
    if x is None or x.revocado_en is not None or not (aware(x.desde) <= momento <= aware(x.hasta)):
        raise error(401, "cert_acceso_no_valido")
    a = db.get(CertAuditor, x.auditor_id)
    # PENDIENTE 106 (22-12-2026): el auditor tiene que ser de la empresa del acceso (como en Auditorías F5).
    if a is None or a.organization_id != x.organization_id or not a.activo or a.suprimido_en is not None:
        raise error(401, "cert_acceso_no_valido")
    publicar_empresa(db, x.organization_id)
    return x


def apuntar(db: Session, x: CertAcceso, recurso: str, detalle: Optional[str], ip: Optional[str]) -> None:
    """Lo que consulta el auditor: en su registro y en el de auditoría (sin usuario: el actor es el acceso)."""
    x.usos = (x.usos or 0) + 1
    x.ultimo_uso_en = ahora()
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import MARCA_DE_ACCESO, audit_log
    # 01-12-2026 (migración 260): la IP va a su tabla (plazo y supresión); la cadena lleva referencia y huella.
    ref_ip = registrar(db, org=x.organization_id, ip=ip, origen="certificaciones", acceso_id=x.id,
                       externo=f"auditor:{x.auditor_id}" if x.auditor_id else None)
    audit_log(db, None, "AUDITOR_READ", "certificaciones", x.id, f"acceso:{recurso}"[:255],
              metadata={"entidad": "acceso", "auditor_id": x.auditor_id, "programa_id": x.programa_id,
                        "organization_id": x.organization_id, "recurso": recurso[:60],
                        "detalle": (detalle or "")[:300] or None, MARCA_DE_ACCESO: True, **ref_ip},
              organization_id=x.organization_id)
    db.commit()

