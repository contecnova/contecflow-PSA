"""«Generar desde norma» (F1, docs/AUDITORIAS.md §10.7): borrador de formulario desde los controles de una
norma del catálogo de Certificaciones.

Reutiliza la biblioteca única de controles (`cert_marcos`, `cert_controles`,
`cert_correspondencias`) de la empresa —sembrada y PROPIA: desde el 30-11-2026 la Biblioteca es
editable y aquí entran los marcos y controles que cree la empresa; los desactivados no—, sin copiarla: una pregunta por control común con
correspondencia en la norma (o solo los aplicables de un programa, según su declaración de
aplicabilidad), agrupadas en secciones por dominio. Cada pregunta lleva su control común
(`control_clave_comun`), así que el hallazgo que salga de ella se puede enlazar con el control.

Textos: el título del control (redacción propia de contecflow, nunca el texto de la norma) en
castellano, con el identificador del control delante; inglés y chino desde el catálogo de
traducción de Certificaciones (`certificaciones/traduccion.py`) cuando el control sigue como la
semilla. Lo que no esté se deja vacío para traducirlo después (`formularios/traduccion.py`).
NADA sale de la aplicación: no se llama a ninguna IA ni servicio externo.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import yaml
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.certificaciones import CertAplicabilidad, CertControl, CertCorrespondencia, CertMarco, CertPrograma
from app.services.auditorias.comun import auditar, org_de
from app.services.formularios import esquema

DOMINIOS = Path(__file__).resolve().parents[2] / "data" / "formularios" / "dominios_de_norma.yaml"
#: Tipos de pregunta que se pueden pedir para los controles.
TIPOS = ("ok_nok_na", "si_no_na", "escala")


def titulos_de_dominio() -> dict:
    with DOMINIOS.open(encoding="utf8") as f:
        return yaml.safe_load(f) or {}


def _clave(texto: str, usadas: set, prefijo: str = "c") -> str:
    base = re.sub(r"[^a-z0-9_]", "_", (texto or "").lower()).strip("_")[:70] or prefijo
    if not base[0].isalpha():
        base = f"{prefijo}_{base}"[:70]
    clave, n = base, 2
    while clave in usadas:
        clave, n = f"{base}_{n}", n + 1
    usadas.add(clave)
    return clave


def normas(db: Session, usuario) -> list[dict]:
    """Normas de la biblioteca de la empresa con cuántos controles ACTIVOS tienen (para elegir).

    30-11-2026 (Biblioteca editable, docs/CERTIFICACIONES.md §3.1.1): salen también los marcos
    propios de la empresa (`sembrado = False`, `propio = True`) y nunca los desactivados."""
    from app.services.certificaciones import catalogo
    return [{"clave": m["clave"], "nombre": m["nombre"], "version": m["version"],
             "controles": m.get("controles_activos", m["controles"]), "propio": not m.get("sembrado", True)}
            for m in catalogo.marcos(db, usuario) if m.get("activo", True)]


def _textos(texto: Optional[str], ident: Optional[str]) -> dict:
    from app.services.certificaciones import traduccion
    salida = {}
    for idioma in esquema.IDIOMAS:
        t = texto if idioma == "es" else traduccion.texto(texto, idioma)
        if t and (idioma == "es" or t != texto):
            salida[idioma] = f"{ident} · {t}" if ident else t
    return salida


def contenido(db: Session, org: str, marco: CertMarco, *, programa_id: Optional[str] = None,
              tipo: str = "ok_nok_na", evidencia: str = "ninguna") -> dict:
    """Secciones (por dominio) y preguntas (por control) del formulario, sin guardar nada."""
    corr = (db.query(CertCorrespondencia).filter(CertCorrespondencia.organization_id == org,
                                                 CertCorrespondencia.marco_id == marco.id)
            .order_by(CertCorrespondencia.id_control).all())
    ident: dict[str, str] = {}
    for r in corr:
        ident.setdefault(r.control_id, r.id_control)
    ids = set(ident)
    if programa_id:
        aplica = {c for (c,) in db.query(CertAplicabilidad.control_id).filter(
            CertAplicabilidad.organization_id == org, CertAplicabilidad.programa_id == programa_id,
            CertAplicabilidad.aplica.is_(True))}
        ids &= aplica
    controles = [c for c in db.query(CertControl).filter(CertControl.organization_id == org,
                                                         CertControl.activo.is_(True)).all() if c.id in ids]
    if not controles:
        raise error(422, "frm_norma_sin_controles", norma=marco.clave)
    controles.sort(key=lambda c: (c.dominio or "", ident.get(c.id) or "", c.clave_comun))
    titulos = titulos_de_dominio()
    secciones: dict[str, dict] = {}
    usadas_s: set = set()
    usadas_p: set = set()
    for c in controles:
        dominio = c.dominio or "general"
        if dominio not in secciones:
            secciones[dominio] = {"clave": _clave(dominio, usadas_s, "s"),
                                  "titulos": dict(titulos.get(dominio) or {"es": dominio}), "preguntas": []}
        pregunta = {"clave": _clave(c.clave_comun, usadas_p), "tipo": tipo,
                    "textos": _textos(c.titulo, ident.get(c.id)), "control_clave_comun": c.clave_comun,
                    "clasificacion_hallazgo": "nc_menor", "evidencia": evidencia}
        ayudas = _textos(c.descripcion, None) if c.descripcion else None
        if ayudas:
            pregunta["ayudas"] = ayudas
        if tipo == "escala":
            pregunta["escala"] = {"min": 1, "max": 5, "paso": 1}
        secciones[dominio]["preguntas"].append(pregunta)
    return esquema.normalizar({"secciones": list(secciones.values())})


def generar(db: Session, usuario, datos: dict) -> dict:
    """Plantilla nueva en borrador desde la norma `datos["norma"]` (opcional: `programa_id`, `tipo`, `evidencia`)."""
    from app.models.formularios import EVIDENCIAS
    from app.services.certificaciones import catalogo
    from app.services.formularios import plantillas
    org = org_de(usuario)
    catalogo.asegurar_sembrado(db, org)
    marco = db.query(CertMarco).filter(CertMarco.organization_id == org, CertMarco.clave == datos.get("norma"),
                                       CertMarco.activo.is_(True)).first()
    if marco is None:  # tampoco un marco desactivado en la Biblioteca (30-11-2026)
        raise error(404, "no_encontrado", que="aud_norma")
    programa_id = datos.get("programa_id") or None
    if programa_id:
        p = db.get(CertPrograma, programa_id)
        if p is None or p.organization_id != org:
            raise error(404, "no_encontrado", que="aud_programa_cert")
    tipo = datos.get("tipo") or "ok_nok_na"
    evidencia = datos.get("evidencia") or "ninguna"
    if tipo not in TIPOS or evidencia not in EVIDENCIAS:
        raise error(422, "frm_contenido_no_valido", motivo="tipo", donde="norma")
    clave = plantillas._clave_libre(db, org, datos.get("clave"))
    uso, familia = plantillas._uso_y_familia({"uso": "auditoria", "familia": datos.get("familia") or "sistema"})
    nombres = datos.get("nombres") or {i: marco.nombre for i in esquema.IDIOMAS}
    cont = contenido(db, org, marco, programa_id=programa_id, tipo=tipo, evidencia=evidencia)
    p, _v = plantillas._nueva_plantilla(db, usuario, org, clave=clave, nombres=plantillas._nombres(nombres),
                                        descripciones=None, uso=uso, familia=familia, idiomas=list(esquema.IDIOMAS),
                                        contenido=cont)
    auditar(db, usuario, "CREATE", "plantilla", p.id, p.clave,
            despues={"desde_norma": marco.clave, "programa_id": programa_id, **plantillas._resumen(cont)})
    db.commit()
    return plantillas.detalle(db, usuario, p.id)
