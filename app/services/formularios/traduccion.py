"""Traducción de los textos de un formulario a los idiomas de la versión (F1, docs/AUDITORIAS.md §10.8).

Rellena, en el BORRADOR, los textos que faltan en cada idioma de destino a partir del castellano
(el idioma de origen de los formularios): títulos y descripciones de sección, textos y ayudas de
pregunta, textos de opción, y nombres y descripciones de la plantilla. Lo que ya tiene texto no se
toca salvo que se pida `sobrescribir`. Siempre queda en borrador: lo revisa una persona antes de
publicar (la validación de publicar exige los textos de cada idioma de la versión).

Dos fuentes, en este orden:

1. **Catálogo local** de Certificaciones (`certificaciones/traduccion.py`, el mismo que traduce la
   biblioteca de controles): sin salir de la aplicación. Es lo que se usa para los formularios
   generados desde una norma.
2. **Servicio de traducción de la empresa** (`app/services/traduccion/servicio.py`), solo si se
   pide (`usar_servicio`) y la empresa lo tiene activado para el canal `editor`. Ese servicio es el
   único camino a un proveedor (el Hub de IA o el que haya elegido la empresa), con su glosario,
   su caché, su tope de gasto y su registro de uso; si está apagado, nada sale de la aplicación.
   Las plantillas son configuración de la empresa (no datos personales); aun así es opcional.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.formularios import FrmPlantilla, FrmVersion
from app.services.auditorias.comun import auditar, propio
from app.services.formularios import esquema
import copy
import hashlib
import json
from app.services.certificaciones import traduccion as catalogo

#: Canal del servicio de traducción (los formularios se editan como contenido del editor).
CANAL = "editor"
ORIGEN = "es"


def _huecos(datos: dict, plantilla: FrmPlantilla) -> list[tuple]:
    """(objeto con textos, campo) de todo lo traducible; el objeto se reemplaza al escribir."""
    salida = [("plantilla", None, "nombres"), ("plantilla", None, "descripciones")]
    for i, s in enumerate(datos["secciones"]):
        salida.append(("seccion", i, "titulos"))
        salida.append(("seccion", i, "descripciones"))
        for j, p in enumerate(s.get("preguntas") or []):
            salida.append(("pregunta", (i, j), "textos"))
            salida.append(("pregunta", (i, j), "ayudas"))
            for k, _o in enumerate(p.get("opciones") or []):
                salida.append(("opcion", (i, j, k), "textos"))
    return salida


def _leer(datos: dict, plantilla: FrmPlantilla, hueco: tuple) -> Optional[dict]:
    tipo, donde, campo = hueco
    if tipo == "plantilla":
        return getattr(plantilla, campo)
    if tipo == "seccion":
        return datos["secciones"][donde].get(campo)
    if tipo == "pregunta":
        i, j = donde
        return datos["secciones"][i]["preguntas"][j].get(campo)
    i, j, k = donde
    return datos["secciones"][i]["preguntas"][j]["opciones"][k].get(campo)


def _escribir(datos: dict, plantilla: FrmPlantilla, hueco: tuple, textos: dict) -> None:
    tipo, donde, campo = hueco
    if tipo == "plantilla":
        setattr(plantilla, campo, dict(textos))
    elif tipo == "seccion":
        datos["secciones"][donde][campo] = dict(textos)
    elif tipo == "pregunta":
        i, j = donde
        datos["secciones"][i]["preguntas"][j][campo] = dict(textos)
    else:
        i, j, k = donde
        datos["secciones"][i]["preguntas"][j]["opciones"][k][campo] = dict(textos)


def _traducir_por_catalogo(datos: dict, p: FrmPlantilla, huecos: list, idioma: str, sobrescribir: bool,
                           cuenta: dict) -> list[tuple]:
    """Rellena desde el catálogo local lo que falta en `idioma`; devuelve los huecos que quedan pendientes."""
    pendientes: list[tuple] = []
    for h in huecos:
        textos = dict(_leer(datos, p, h) or {})
        origen = textos.get(ORIGEN)
        if not origen or (textos.get(idioma) and not sobrescribir):
            continue
        local = catalogo.texto(origen, idioma)
        if local and local != origen:
            textos[idioma] = local
            _escribir(datos, p, h, textos)
            cuenta["catalogo"] += 1
        else:
            pendientes.append(h)
    return pendientes


def _traducir_por_servicio(db: Session, usuario, v: FrmVersion, datos: dict, p: FrmPlantilla, pendientes: list,
                           idioma: str, cuenta: dict, informe: dict) -> list[tuple]:
    """Pide al servicio de traducción de la empresa los pendientes; devuelve los que siguen sin traducir."""
    # import tardío: los tests sustituyen `traducir`
    from app.services.traduccion.servicio import TRADUCIDO, traducir as traducir_servicio
    fuentes = [(_leer(datos, p, h) or {})[ORIGEN] for h in pendientes]
    resultados = traducir_servicio(db, v.organization_id, fuentes, idioma, canal=CANAL, origen=ORIGEN,
                                   user_id=usuario.id)
    quedan = []
    for h, r in zip(pendientes, resultados, strict=False):
        if r.estado == TRADUCIDO and r.texto:
            textos = dict(_leer(datos, p, h) or {})
            textos[idioma] = r.texto
            _escribir(datos, p, h, textos)
            cuenta["servicio"] += 1
        else:
            quedan.append(h)
            informe["servicio"] = r.motivo or r.estado
    return quedan


def traducir(db: Session, usuario, version_id: str, *, destinos: Optional[list] = None, usar_servicio: bool = False,
             sobrescribir: bool = False) -> dict:
    """Rellena los textos que faltan del borrador. Devuelve cuántos se rellenaron por idioma y fuente."""
    v = propio(db, FrmVersion, version_id, usuario, "version")
    esquema.exigir_editable(v)
    p = db.get(FrmPlantilla, v.plantilla_id)
    idiomas = [i for i in (destinos or v.idiomas or esquema.IDIOMAS) if i != ORIGEN]
    if any(i not in (v.idiomas or esquema.IDIOMAS) for i in idiomas):
        raise error(422, "frm_idioma_no_de_la_version")
    datos = {"secciones": esquema.contenido(db, v)["secciones"]}
    huecos = _huecos(datos, p)
    informe: dict = {"idiomas": {}, "servicio": None}
    for idioma in idiomas:
        cuenta = {"catalogo": 0, "servicio": 0, "pendientes": 0}
        pendientes = _traducir_por_catalogo(datos, p, huecos, idioma, sobrescribir, cuenta)
        if pendientes and usar_servicio:
            pendientes = _traducir_por_servicio(db, usuario, v, datos, p, pendientes, idioma, cuenta, informe)
        cuenta["pendientes"] = len(pendientes)
        informe["idiomas"][idioma] = cuenta
    hechos = sum(c["catalogo"] + c["servicio"] for c in informe["idiomas"].values())
    if hechos:
        esquema.guardar(db, v, esquema.normalizar(datos))
        if p.sembrada:
            p.editada = True
    auditar(db, usuario, "TRANSLATE", "version", v.id, f"{p.clave} v{v.numero}",
            despues={"idiomas": informe["idiomas"], "servicio": bool(usar_servicio)}, meta={"plantilla_id": p.id})
    db.commit()
    return informe


# ── Cierre de F7 (01-12-2026, docs/AUDITORIAS.md §16.8): traducir el cuestionario de un módulo ─────────

def _huecos_de_definicion(datos: dict) -> list[tuple]:
    """(objeto, campo) de todo lo traducible de una definición (secciones, preguntas y opciones)."""
    salida = []
    for s in datos.get("secciones") or []:
        if not isinstance(s, dict):
            continue
        salida.append((s, "titulos"))
        salida.append((s, "descripciones"))
        for p in s.get("preguntas") or []:
            if not isinstance(p, dict):
                continue
            salida.append((p, "textos"))
            salida.append((p, "ayudas"))
            for o in p.get("opciones") or []:
                if isinstance(o, dict):
                    salida.append((o, "textos"))
    return salida


def traducir_definicion(db: Session, usuario, datos: dict, *, origen: str, destinos: Optional[list] = None,
                        usar_servicio: bool = False, sobrescribir: bool = False, org: Optional[str] = None,
                        que: str = "formulario", ident: Optional[str] = None) -> dict:
    """PROPUESTA de traducción de la definición de un cuestionario de módulo (PIR, ciclo de evaluación,
    formulario público): rellena los textos que faltan en cada idioma de destino a partir del idioma en que se
    escribieron (`origen`, el de la empresa). No guarda nada: el constructor común la enseña y la persona la
    guarda por la ruta de su módulo, con su capacidad y su auditoría.

    Mismas fuentes que `traducir`: el catálogo local (solo cuando el origen es el castellano, que es su idioma de
    partida) y, si se pide, el servicio de traducción de la empresa (canal `editor`, con su glosario, caché, tope
    de gasto y registro de uso; si está apagado, nada sale). Queda en la auditoría encadenada con la huella del
    contenido, nunca el texto. Devuelve `{definicion, informe}`.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if not isinstance(datos, dict) or not isinstance(datos.get("secciones"), list):
        raise error(422, "frm_contenido_no_valido", motivo="contenido", donde="")
    origen = (origen or ORIGEN)[:5]
    org = org if org is not None else getattr(usuario, "organization_id", None)
    copia = copy.deepcopy(datos)
    huecos = _huecos_de_definicion(copia)
    idiomas = [i for i in (destinos or esquema.IDIOMAS) if isinstance(i, str) and i != origen]
    if len(idiomas) > esquema.LIMITES["idiomas"]:
        raise error(422, "frm_contenido_no_valido", motivo="idiomas", donde="")
    informe: dict = {"idiomas": {}, "servicio": None, "origen": origen}
    for idioma in idiomas:
        cuenta = {"catalogo": 0, "servicio": 0, "pendientes": 0}
        pendientes: list[tuple] = []
        for obj, campo in huecos:
            textos = obj.get(campo) if isinstance(obj.get(campo), dict) else {}
            fuente = textos.get(origen)
            if not fuente or (textos.get(idioma) and not sobrescribir):
                continue
            local = catalogo.texto(fuente, idioma) if origen == ORIGEN else None
            if local and local != fuente:
                obj[campo] = {**textos, idioma: local}
                cuenta["catalogo"] += 1
            else:
                pendientes.append((obj, campo))
        if pendientes and usar_servicio:
            # import tardío: los tests sustituyen `traducir`
            from app.services.traduccion.servicio import TRADUCIDO, traducir as traducir_servicio
            fuentes = [obj[campo][origen] for obj, campo in pendientes]
            resultados = traducir_servicio(db, org, fuentes, idioma, canal=CANAL, origen=origen,
                                           user_id=getattr(usuario, "id", None))
            quedan = []
            for (obj, campo), r in zip(pendientes, resultados, strict=False):
                if r.estado == TRADUCIDO and r.texto:
                    obj[campo] = {**(obj.get(campo) or {}), idioma: r.texto}
                    cuenta["servicio"] += 1
                else:
                    quedan.append((obj, campo))
                    informe["servicio"] = r.motivo or r.estado
            pendientes = quedan
        cuenta["pendientes"] = len(pendientes)
        informe["idiomas"][idioma] = cuenta
    huella = hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
    audit_log(db, usuario, "TRANSLATE", que, ident, None,
              metadata={"idiomas": informe["idiomas"], "origen": origen, "servicio": bool(usar_servicio),
                        "huella": huella, "propuesta": True})
    db.commit()
    return {"definicion": copia, "informe": informe}
