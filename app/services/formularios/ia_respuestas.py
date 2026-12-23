"""IA que PROPONE respuestas de un formulario del motor común (PENDIENTE 49, 09-12-2026; docs/AUDITORIAS.md §16.5).

Solo en dos sitios, por decisión del usuario: la **revisión posterior a la implantación (PIR)** y la **ejecución de
una auditoría**. Nunca en evaluaciones de desempeño, actas ni formularios públicos: `exigir_uso` lo bloquea aquí,
en el único punto por el que se puede pedir una propuesta, y `tests/test_ia_propone_respuestas_2026_12_09.py` vigila
que ningún módulo de esos usos importe este servicio ni tenga rutas de IA.

Cómo funciona (la persona siempre decide):

1. `proponer`: el módulo da la definición del formulario, sus respuestas y un contexto en texto (ya filtrado por RGPD
   y sin nombres de personas). Se proponen valores SOLO para preguntas visibles de los tipos que se pueden proponer
   y aún sin responder. Cada propuesta se valida con la misma calificación del motor (`evaluar._calificar`): lo que
   no vale se descarta, no se arregla a ciegas. **No se guarda nada**: vuelve a la pantalla con un `token` firmado.
2. La cadena de auditoría (`IA_PROPUESTA`, en el recurso del módulo) guarda qué propuso: por pregunta, el valor si es
   de respuesta cerrada (opciones, sí/no, número, escala, fecha) y siempre su huella SHA-256 (el texto libre, solo la
   huella: puede llevar datos personales), con la clasificación, el proveedor y si fue local.
3. La persona acepta (tal cual o editando) y guarda por la ruta de siempre, mandando el `token` y las preguntas que
   tomó de la propuesta. `registrar_decision` deja `IA_DECISION` en la cadena: cuáles se **aceptaron** tal cual y
   cuáles se **editaron** (su huella guardada). Lo que no se tomó no se guarda: queda solo como propuesto.

Gobernanza: todo pasa por `call_ai` (tope de gasto de la empresa, `AIUsageLog`, guardarraíles, proveedor y modelo de la
función en el Hub); la regla D6 es `conocimiento.proveedores.para_clasificacion`: por encima del tope de la empresa
para IA externa, solo un proveedor local y, si no lo hay, no se manda nada (409 `frm_ia_confidencial`). Ningún
proveedor ni modelo fijo aquí.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.services.conocimiento import proveedores
from app.services.formularios.evaluar import _calificar, evaluar

logger = logging.getLogger(__name__)

#: Usos del motor común en los que la IA puede proponer respuestas (decisión del usuario, PENDIENTE 49).
USOS_CON_IA = ("auditoria", "pir")
#: Nunca: evaluaciones de desempeño, actas y formularios públicos (decisión del usuario, PENDIENTE 49). Explícitos
#: para que el bloqueo no dependa de que alguien olvide añadirlos a `USOS_CON_IA`.
USOS_SIN_IA = ("desempeno", "acta", "publico")
#: Tipos cuyo valor puede proponerse (los demás —fotos, adjuntos, firmas, ubicación, códigos leídos, personas,
#: muestreos— son hechos del sitio o de una persona: no los inventa la IA).
TIPOS_PROPONIBLES = ("ok_nok_na", "si_no_na", "escala", "opcion_unica", "opcion_multiple", "numero", "texto_corto",
                     "texto_largo", "fecha")
#: De respuesta cerrada: su valor va a la cadena tal cual (el texto libre, solo su huella).
TIPOS_CERRADOS = ("ok_nok_na", "si_no_na", "escala", "opcion_unica", "opcion_multiple", "numero", "fecha")
ACCION_PROPUESTA = "IA_PROPUESTA"
ACCION_DECISION = "IA_DECISION"
_MAX_PEDIDO = 20000
_MAX_TEXTO = 4000
_MAX_COMENTARIO = 2000


# ── Bloqueo por uso ──────────────────────────────────────────────────────────

def exigir_uso(uso: Optional[str]) -> None:
    """403 si en ese uso la IA no puede proponer respuestas (desempeño, actas, públicos y cualquier otro)."""
    if uso in USOS_SIN_IA or uso not in USOS_CON_IA:
        raise error(403, "frm_ia_prohibida")


# ── Utilidades ───────────────────────────────────────────────────────────────

def huella(valor: Any, comentario: Optional[str] = None) -> str:
    """SHA-256 de (valor, comentario) en JSON canónico: igual en la propuesta y en lo guardado."""
    datos = {"valor": valor, "comentario": (comentario or None)}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _texto(textos: Any, idioma: str) -> str:
    if isinstance(textos, dict):
        return str(textos.get(idioma) or textos.get(IDIOMA_DE_RESPALDO) or next(iter(textos.values()), "") or "")
    return str(textos or "")


def _vacia(r: Any) -> bool:
    if not isinstance(r, dict):
        r = {"valor": r}
    v = r.get("valor")
    return not r.get("na") and (v is None or v == "" or v == [])


def candidatas(definicion: dict, respuestas: dict, *, todas: bool = False, nivel_lpa: Optional[int] = None) -> list:
    """Preguntas visibles, de un tipo que se puede proponer y (salvo `todas`) aún sin responder."""
    ev = evaluar(definicion, respuestas or {}, {"nivel_lpa": nivel_lpa} if nivel_lpa is not None else None)
    salida = []
    for s in definicion.get("secciones") or []:
        for p in s.get("preguntas") or []:
            e = (ev.get("preguntas") or {}).get(p.get("clave")) or {}
            if p.get("tipo") not in TIPOS_PROPONIBLES or not e.get("visible", True):
                continue
            if not todas and not _vacia((respuestas or {}).get(p["clave"])):
                continue
            salida.append((s, p))
    return salida


def _describir(s: dict, p: dict, idioma: str) -> str:
    partes = [f"- [{p['clave']}] ({p['tipo']}) {_texto(p.get('textos'), idioma)}"]
    if p.get("ayudas"):
        partes.append(f"  ayuda: {_texto(p.get('ayudas'), idioma)}")
    if p.get("tipo") in ("opcion_unica", "opcion_multiple"):
        ops = [f"{o.get('clave')}={_texto(o.get('textos'), idioma)}" for o in p.get("opciones") or [] if isinstance(o, dict)]
        partes.append("  opciones: " + "; ".join(ops))
    elif p.get("tipo") == "ok_nok_na":
        partes.append("  valores: ok | nok | na")
    elif p.get("tipo") == "si_no_na":
        partes.append("  valores: si | no | na")
    elif p.get("tipo") == "escala":
        esc = p.get("escala") if isinstance(p.get("escala"), dict) else {}
        partes.append(f"  escala: {esc.get('min', 1)}..{esc.get('max', 5)}")
    elif p.get("tipo") == "numero" and p.get("unidad"):
        partes.append(f"  unidad: {p.get('unidad')}")
    elif p.get("tipo") == "fecha":
        partes.append("  formato: AAAA-MM-DD")
    return "\n".join(partes)


def _json(texto: str):
    t = (texto or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    for abre, cierra in (("{", "}"), ("[", "]")):
        i, j = t.find(abre), t.rfind(cierra)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                continue
    raise error(502, "frm_ia_respuesta_no_valida")


def _valida(p: dict, item: dict) -> Optional[dict]:
    """La propuesta limpia o None si no vale para la pregunta (misma calificación que el motor)."""
    tipo = p.get("tipo")
    v = item.get("valor")
    if tipo in ("ok_nok_na", "si_no_na") and v == "na":
        if p.get("permite_na") is False:
            return None
    else:
        if tipo in ("texto_corto", "texto_largo") and isinstance(v, str):
            v = v.strip()[:_MAX_TEXTO]
        if tipo in ("numero", "escala") and isinstance(v, str):
            try:
                v = float(v.replace(",", "."))
            except ValueError:
                return None
        if v is None or v == "" or "error" in _calificar(p, v):
            return None
    comentario = item.get("comentario")
    comentario = str(comentario).strip()[:_MAX_COMENTARIO] if comentario not in (None, "") else None
    motivo = str(item.get("motivo") or "").strip()[:_MAX_COMENTARIO] or None
    return {"pregunta": p["clave"], "valor": v, "comentario": comentario, "motivo": motivo}


# ── Token firmado (lo que se propuso, para comparar al guardar) ──────────────

def _clave_de_firma() -> bytes:
    from app.core.config import settings
    return hashlib.sha256(("frm_ia_respuestas:" + settings.SECRET_KEY).encode("utf-8")).digest()


def _firmar(datos: dict) -> str:
    cuerpo = base64.urlsafe_b64encode(json.dumps(datos, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    firma = hmac.new(_clave_de_firma(), cuerpo, hashlib.sha256).hexdigest()
    return cuerpo.decode("ascii") + "." + firma


def _leer(token: str) -> Optional[dict]:
    try:
        cuerpo, firma = str(token).rsplit(".", 1)
        esperada = hmac.new(_clave_de_firma(), cuerpo.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(firma, esperada):
            return None
        datos = json.loads(base64.urlsafe_b64decode(cuerpo.encode("ascii")))
        return datos if isinstance(datos, dict) else None
    except (ValueError, TypeError, UnicodeError):
        return None


# ── Proponer ─────────────────────────────────────────────────────────────────

def proponer(db: Session, usuario, *, uso: str, org: str, definicion: dict, respuestas: dict, contexto: str,
             clasificacion: str, idioma: str, modulo_ia: str, recurso: str, ident: str, nombre: Optional[str],
             todas: bool = False, nivel_lpa: Optional[int] = None,
             secciones_con_comentario: Optional[set] = None) -> dict:
    """{propuestas: [{pregunta, valor, comentario, motivo}], descartadas, token, propuesta: True}. No guarda nada
    del formulario; deja la propuesta en la cadena (`IA_PROPUESTA`)."""
    exigir_uso(uso)
    lista = candidatas(definicion, respuestas, todas=todas, nivel_lpa=nivel_lpa)
    if not lista:
        return {"propuestas": [], "descartadas": 0, "token": None, "propuesta": True}
    from app.services.ai_provider_service import call_ai
    eleccion = proveedores.para_clasificacion(db, org, clasificacion)
    if not eleccion.permitido:
        raise error(409, "frm_ia_confidencial", nivel=clasificacion)
    sistema = (
        "Ayudas a una persona a rellenar un formulario. Con los DATOS que se te dan, propones la respuesta de cada "
        "pregunta de la lista. Respondes SOLO con JSON: un objeto {\"<clave>\": {\"valor\": ..., \"comentario\": "
        "texto o null, \"motivo\": por qué, citando el dato}}. Usa exactamente los valores permitidos de cada "
        "pregunta (las opciones por su valor, números como número, fechas AAAA-MM-DD). Si los datos no bastan para "
        "una pregunta, NO la incluyas: no inventes. Sin nombres de personas ni identificadores internos. "
        f"Idioma de los textos: «{idioma}».")
    pedido = (f"# DATOS\n{contexto}\n\n# PREGUNTAS\n" + "\n".join(_describir(s, p, idioma) for s, p in lista))
    texto = call_ai(db, [{"role": "user", "content": pedido[:_MAX_PEDIDO]}], system=sistema, module=modulo_ia,
                    user_id=getattr(usuario, "id", None), organization_id=org,
                    provider_id=getattr(eleccion.proveedor, "id", None), model=eleccion.modelo,
                    respaldo=not eleccion.local)
    crudo = _json(texto)
    if isinstance(crudo, list):     # algunos modelos devuelven una lista de {clave|pregunta, valor, ...}
        crudo = {str(x.get("clave") or x.get("pregunta")): x for x in crudo if isinstance(x, dict)}
    if not isinstance(crudo, dict):
        raise error(502, "frm_ia_respuesta_no_valida")
    propuestas, descartadas = [], 0
    for s, p in lista:
        item = crudo.get(p["clave"])
        if item is None:
            continue
        limpia = _valida(p, item if isinstance(item, dict) else {"valor": item})
        if limpia is None:
            descartadas += 1
            continue
        if secciones_con_comentario is not None and s.get("clave") not in secciones_con_comentario:
            limpia["comentario"] = None
        propuestas.append(limpia)
    descartadas += sum(1 for k in crudo if k not in {p["clave"] for _, p in lista})
    propuesta_id = str(uuid.uuid4())
    huellas = {x["pregunta"]: huella(x["valor"], x["comentario"]) for x in propuestas}
    tipos = {p["clave"]: p["tipo"] for _, p in lista}
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, ACCION_PROPUESTA, recurso, ident, (nombre or ident or "")[:255], metadata={
        "propuesta_id": propuesta_id, "uso": uso, "clasificacion": clasificacion, "local": bool(eleccion.local),
        "proveedor": proveedores.nombre(eleccion.proveedor) if eleccion.proveedor is not None else None,
        "huella_pedido": hashlib.sha256(pedido.encode("utf-8")).hexdigest(), "descartadas": descartadas,
        "preguntas": {x["pregunta"]: {"huella": huellas[x["pregunta"]],
                                      **({"valor": x["valor"]} if tipos[x["pregunta"]] in TIPOS_CERRADOS else {})}
                      for x in propuestas}},
        organization_id=org)
    db.commit()
    token = _firmar({"p": propuesta_id, "o": str(org), "r": recurso, "i": str(ident),
                     "u": str(getattr(usuario, "id", "")), "h": huellas}) if propuestas else None
    return {"propuestas": propuestas, "descartadas": descartadas, "token": token, "propuesta": True}


# ── Decisión de la persona (al guardar por la ruta de siempre) ──────────────

def registrar_decision(db: Session, usuario, ia: Optional[dict], *, org: str, recurso: str, ident: str,
                       nombre: Optional[str], guardadas: dict) -> Optional[dict]:
    """Deja en la cadena (`IA_DECISION`) qué preguntas tomadas de la propuesta se aceptaron tal cual y cuáles se
    editaron. `ia = {"token", "preguntas": [claves tomadas de la propuesta]}`; `guardadas = {clave: {valor,
    comentario}}` lo que se acaba de guardar. Un token de otra ficha, empresa o persona, o alterado: 422. No confirma
    la transacción (lo hace quien guarda)."""
    if not ia or not isinstance(ia, dict) or not ia.get("token"):
        return None
    datos = _leer(ia["token"])
    if (datos is None or datos.get("o") != str(org) or datos.get("r") != recurso or datos.get("i") != str(ident)
            or datos.get("u") != str(getattr(usuario, "id", ""))):
        raise error(422, "frm_ia_propuesta_no_valida")
    tomadas = [str(c) for c in (ia.get("preguntas") or []) if isinstance(c, str)]
    propuestas = datos.get("h") or {}
    aceptadas, editadas, huellas = [], [], {}
    for clave in tomadas:
        if clave not in propuestas or clave not in guardadas:
            continue
        g = guardadas[clave] if isinstance(guardadas[clave], dict) else {"valor": guardadas[clave]}
        h = huella(g.get("valor"), g.get("comentario"))
        (aceptadas if h == propuestas[clave] else editadas).append(clave)
        if h != propuestas[clave]:
            huellas[clave] = h
    if not aceptadas and not editadas:
        return None
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    meta = {"propuesta_id": datos.get("p"), "aceptadas": aceptadas, "editadas": editadas, "huellas_editadas": huellas}
    audit_log(db, usuario, ACCION_DECISION, recurso, ident, (nombre or ident or "")[:255], metadata=meta,
              organization_id=org)
    return meta
