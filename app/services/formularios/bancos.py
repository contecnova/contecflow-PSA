"""Bancos de preguntas (`frm_bancos`, F1; docs/AUDITORIAS.md §10.6).

Un banco es un conjunto de preguntas de la empresa sin versión (LPA: «n preguntas al azar del banco
X»; el planificador de F3 las copia a la auditoría al generarla, así que cambiar el banco no altera
auditorías ya hechas). Las preguntas tienen la misma forma y la misma validación que las de un
formulario, salvo la lógica (`visible_si`/`obligatoria_si`), que en un banco no tiene sentido: las
preguntas salen sueltas y al azar.

Un banco sembrado (`app/data/auditorias/plantillas/*.yaml`) no se borra (volvería en la siguiente
siembra): se desactiva.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.formularios import FrmBanco, FrmPregunta
from app.services.auditorias.comun import auditar, org_de, propio
from app.services.formularios import biblioteca, esquema
from app.services.formato_regional import IDIOMA_DE_RESPALDO


def _claves_sembradas() -> set:
    return {b.get("clave") for p in biblioteca.cargar()["plantillas"].values() for b in p.get("bancos") or []}


def _preguntas(db: Session, banco: FrmBanco) -> list[FrmPregunta]:
    return (db.query(FrmPregunta).filter(FrmPregunta.organization_id == banco.organization_id,
                                         FrmPregunta.banco_id == banco.id)
            .order_by(FrmPregunta.orden, FrmPregunta.clave).all())


def ser(banco: FrmBanco, preguntas: Optional[list] = None, n: Optional[int] = None) -> dict:
    d = {"id": banco.id, "clave": banco.clave, "nombres": banco.nombres, "descripciones": banco.descripciones,
         "activo": banco.activo, "sembrado": banco.clave in _claves_sembradas()}
    if preguntas is not None:
        d["preguntas"] = [{k: getattr(p, k) for k in esquema.CAMPOS_PREGUNTA if k != "orden"} for p in preguntas]
        d["problemas"] = validar(d["preguntas"])
    else:
        d["n_preguntas"] = n or 0
    return d


def validar(preguntas: list[dict]) -> list[dict]:
    """La validación de un formulario sobre una sección ficticia, sin lógica y sin exigir traducciones
    distintas del castellano (el banco se traduce como un formulario más)."""
    sin_logica = [{**p, "visible_si": None, "obligatoria_si": None} for p in preguntas]
    problemas = esquema.validar({"secciones": [{"clave": "banco", "titulos": {"es": "-"}, "preguntas": sin_logica}]},
                                [IDIOMA_DE_RESPALDO])
    return [p for p in problemas if p["codigo"] not in ("sin_puntuables",)]


def listar(db: Session, usuario) -> list[dict]:
    from sqlalchemy import func
    org = org_de(usuario)
    cuentas = dict(db.query(FrmPregunta.banco_id, func.count(FrmPregunta.id))
                   .filter(FrmPregunta.organization_id == org, FrmPregunta.banco_id.isnot(None))
                   .group_by(FrmPregunta.banco_id).all())
    return [ser(b, n=cuentas.get(b.id, 0))
            for b in db.query(FrmBanco).filter(FrmBanco.organization_id == org).order_by(FrmBanco.clave).all()]


def detalle(db: Session, usuario, banco_id: str) -> dict:
    b = propio(db, FrmBanco, banco_id, usuario, "banco")
    return ser(b, _preguntas(db, b))


def _guardar_preguntas(db: Session, banco: FrmBanco, preguntas: list) -> None:
    normal = esquema.normalizar({"secciones": [{"clave": "banco", "titulos": {}, "preguntas": preguntas}]})
    nuevas = normal["secciones"][0]["preguntas"] if normal["secciones"] else []
    hay = {p.clave: p for p in _preguntas(db, banco)}
    vistas = set()
    for j, p in enumerate(nuevas):
        fila = hay.get(p["clave"])
        if fila is None:
            fila = FrmPregunta(organization_id=banco.organization_id, banco_id=banco.id, clave=p["clave"])
            db.add(fila)
        fila.orden = j
        for k in esquema.CAMPOS_PREGUNTA:
            if k in ("clave", "orden"):
                continue
            valor = p.get(k)
            if k in ("visible_si", "obligatoria_si"):
                valor = None
            setattr(fila, k, valor)
        vistas.add(p["clave"])
    for clave, fila in hay.items():
        if clave not in vistas:
            db.delete(fila)
    db.flush()


def crear(db: Session, usuario, datos: dict) -> dict:
    from app.services.formularios.plantillas import _nombres
    org = org_de(usuario)
    clave = datos.get("clave")
    if not isinstance(clave, str) or not esquema.CLAVE.match(clave):
        raise error(422, "frm_contenido_no_valido", motivo="clave", donde="banco")
    if db.query(FrmBanco.id).filter(FrmBanco.organization_id == org, FrmBanco.clave == clave).first():
        raise error(409, "frm_clave_repetida", clave=clave)
    b = FrmBanco(organization_id=org, clave=clave, nombres=_nombres(datos.get("nombres")),
                 descripciones=esquema._textos(datos.get("descripciones"), "descripciones", opcional=True),
                 activo=True, created_by=usuario.id)
    db.add(b)
    db.flush()
    _guardar_preguntas(db, b, datos.get("preguntas") or [])
    auditar(db, usuario, "CREATE", "banco", b.id, b.clave, despues={"preguntas": len(datos.get("preguntas") or [])})
    db.commit()
    return detalle(db, usuario, b.id)


def guardar(db: Session, usuario, banco_id: str, datos: dict) -> dict:
    from app.services.formularios.plantillas import _nombres
    b = propio(db, FrmBanco, banco_id, usuario, "banco")
    antes = {"nombres": b.nombres, "activo": b.activo, "preguntas": len(_preguntas(db, b))}
    if datos.get("nombres") is not None:
        b.nombres = _nombres(datos["nombres"])
    if "descripciones" in datos:
        b.descripciones = esquema._textos(datos["descripciones"], "descripciones", opcional=True)
    if datos.get("activo") is not None:
        b.activo = bool(datos["activo"])
    if datos.get("preguntas") is not None:
        _guardar_preguntas(db, b, datos["preguntas"])
    auditar(db, usuario, "UPDATE", "banco", b.id, b.clave, antes=antes,
            despues={"nombres": b.nombres, "activo": b.activo, "preguntas": len(_preguntas(db, b))})
    db.commit()
    return detalle(db, usuario, b.id)


def borrar(db: Session, usuario, banco_id: str) -> None:
    b = propio(db, FrmBanco, banco_id, usuario, "banco")
    if b.clave in _claves_sembradas():
        raise error(409, "frm_banco_sembrado")
    for p in _preguntas(db, b):
        db.delete(p)
    db.flush()
    auditar(db, usuario, "DELETE", "banco", b.id, b.clave, antes={"nombres": b.nombres})
    db.delete(b)
    db.commit()
