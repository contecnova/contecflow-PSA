"""Certificaciones: evaluación de proveedores críticos de la cadena de suministro (NIS2 art. 21.2.d, §3.8).

Es una evaluación sobre la ficha única de tercero (D-19, 01-12-2026, migración 255:
`subcontractor_id` obligatorio; antes un `nombre` copiado y un enlace opcional): la
ficha, contratos, documentos y la evaluación de riesgo de Proveedores están en el
tercero; aquí queda la evaluación para el programa (criticidad, resultado, próxima
revisión) y su evidencia. Sin `subcontractor_id`, el tercero de la empresa con ese
`nombre` o uno nuevo con el rol `proveedor` (no se repite la ficha).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.certificaciones import CertPrograma, CertProveedor
from app.services.certificaciones.comun import auditar, elegir, fecha, hoy, iso, nombre_de, org_de, propio

CRITICIDADES = ("alta", "media", "baja")
RESULTADOS = ("pendiente", "aceptable", "con_condiciones", "no_aceptable")


def serializar(db: Session, x: CertProveedor) -> dict:
    vencida = x.proxima_evaluacion is not None and x.proxima_evaluacion < hoy()
    return {"id": x.id, "programa_id": x.programa_id, "subcontractor_id": x.subcontractor_id, "nombre": x.nombre,
            "criticidad": x.criticidad, "servicios": x.servicios, "resultado": x.resultado, "riesgo": x.riesgo,
            "evaluado_por": nombre_de(db, x.evaluado_por), "evaluado_en": iso(x.evaluado_en),
            "proxima_evaluacion": iso(x.proxima_evaluacion), "vencida": vencida, "notas": x.notas}


def listar(db: Session, usuario, programa_id: Optional[str] = None) -> list[dict]:
    org = org_de(usuario)
    from app.models.enterprise import Subcontractor
    q = (db.query(CertProveedor).join(Subcontractor, Subcontractor.id == CertProveedor.subcontractor_id)
         .filter(CertProveedor.organization_id == org))
    if programa_id:
        q = q.filter(CertProveedor.programa_id == programa_id)
    return [serializar(db, x) for x in q.order_by(Subcontractor.name).all()]


def _enlazar_tercero(db: Session, usuario, org: str, x: CertProveedor, datos: dict) -> None:
    """El tercero de la ficha única: el indicado, el de ese nombre (o uno nuevo); o renombra el que tiene."""
    from app.services.proveedores import terceros
    if datos.get("subcontractor_id"):
        from app.models.enterprise import Subcontractor
        s = db.get(Subcontractor, datos["subcontractor_id"])
        if s is None or s.organization_id != org:
            raise error(422, "cert_campo_no_valido", campo="subcontractor_id")
        x.subcontractor_id = s.id
        x.tercero = s
    elif not x.subcontractor_id:
        nombre = (datos.get("nombre") or "").strip()
        if not nombre:
            raise error(422, "cert_campo_no_valido", campo="nombre")
        s = terceros.buscar_por_nombre(db, nombre) or terceros.alta(db, nombre=nombre, rol="proveedor",
                                                                     actor=usuario)
        x.subcontractor_id = s.id
        x.tercero = s
    elif (datos.get("nombre") or "").strip() and (datos["nombre"].strip() != x.nombre):
        # El nombre es el de la ficha del tercero: cambiarlo aquí lo cambia allí (con su auditoría).
        terceros.actualizar(db, x.tercero, {"name": datos["nombre"]}, usuario, ("name",))


def _evaluacion(usuario, x: CertProveedor, datos: dict) -> None:
    """Criticidad y resultado; un resultado que no es «pendiente» deja quién y cuándo evaluó."""
    if "criticidad" in datos and datos["criticidad"]:
        x.criticidad = elegir(datos["criticidad"], CRITICIDADES, "criticidad")
    if "resultado" in datos and datos["resultado"]:
        x.resultado = elegir(datos["resultado"], RESULTADOS, "resultado")
        if x.resultado != "pendiente":
            x.evaluado_por = usuario.id
            x.evaluado_en = hoy()


def guardar(db: Session, usuario, datos: dict, proveedor_id: Optional[str] = None) -> dict:
    org = org_de(usuario)
    x = propio(db, CertProveedor, proveedor_id, usuario, "proveedor_critico") if proveedor_id \
        else CertProveedor(organization_id=org)
    _enlazar_tercero(db, usuario, org, x, datos)
    if "programa_id" in datos:
        x.programa_id = propio(db, CertPrograma, datos["programa_id"], usuario, "programa_de_certificacion").id \
            if datos["programa_id"] else None
    _evaluacion(usuario, x, datos)
    if "proxima_evaluacion" in datos:
        x.proxima_evaluacion = fecha(datos["proxima_evaluacion"], "proxima_evaluacion")
    for k in ("servicios", "riesgo", "notas"):
        if k in datos:
            setattr(x, k, datos[k])
    if not proveedor_id:
        db.add(x)
    db.flush()
    auditar(db, usuario, "UPDATE" if proveedor_id else "CREATE", "proveedor_critico", x.id, x.nombre,
            despues={"criticidad": x.criticidad, "resultado": x.resultado})
    db.commit()
    return serializar(db, x)
