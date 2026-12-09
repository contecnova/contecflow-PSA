"""IA en auditorías (F7, decisión D11; docs/AUDITORIAS.md §16.4): siempre PROPUESTA que confirma una persona.

Tres ayudas, opcionales por empresa (`aud_configuracion.ia_activada`, apagada por defecto):

- `proponer_preguntas`: preguntas para el constructor a partir de una norma de la biblioteca (sus
  controles activos) o de un texto pegado. Devuelve preguntas con la forma del motor, ya limpias
  (`esquema.normalizar`); NO las guarda: la persona las añade al borrador y lo publica como siempre.
- `resumir`: resumen de una auditoría (respuestas, fallos, comentarios y hallazgos) para la revisión.
  No se guarda: la persona lo copia a la conclusión si quiere.
- `proponer_hallazgos`: al revisar, hallazgos con su clasificación, causa raíz (5 porqués) y acción
  propuesta, solo sobre preguntas que fallaron. No crea nada: la persona los crea por las rutas de
  siempre (hallazgo a mano, destino, acción), con su SoD.

Gobernanza (la del Hub de IA, sin atajos): todo pasa por `call_ai` con la función `auditorias`
(proveedor y modelo por función del Hub, guardarraíles de entrada y salida, redacción de datos
personales, presupuesto diario de la empresa, uso y coste en `ai_usage_logs`). **Clasificación**: el
contenido de una auditoría cuenta como `interno` y, si lleva evidencias en Documentos, como la más
alta de ellas; si eso está por encima del tope de la empresa para IA externa
(`CONOCIMIENTO_MAX_CLASIF_EXTERNA`, el mismo del gestor documental), solo se usa un proveedor LOCAL
(`conocimiento.proveedores.proveedor_local`, sin respaldo a otro) y, si no hay, no se manda nada
(409 `aud_ia_confidencial`). Cada propuesta queda en la auditoría encadenada con su huella (no el
texto), la clasificación, el proveedor elegido y si fue local.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.services.auditorias.comun import auditar, org_de
from app.services.auditorias.nucleo import cargar

logger = logging.getLogger(__name__)

MODULO_IA = "auditorias"
BASE = "interno"
_MAX_TEXTO = 20000
_MAX_PREGUNTAS = 60


# ── Gobierno ─────────────────────────────────────────────────────────────────

def exigir_activada(db: Session, org: str) -> None:
    from app.services.auditorias.datos import config
    if not bool(getattr(config(db, org), "ia_activada", False)):
        raise error(409, "aud_ia_desactivada")


def clasificacion_de_auditoria(db: Session, a) -> str:
    """`interno` o la más alta de sus evidencias en Documentos (la efectiva, con herencia de carpeta)."""
    from app.models.auditorias import AudEvidencia
    from app.models.documents import Document
    from app.services.documentos.comun import maxima
    from app.services.documentos.servicio import clasificacion_efectiva
    niveles = [BASE]
    ids = [d for (d,) in db.query(AudEvidencia.document_id).filter(
        AudEvidencia.organization_id == a.organization_id, AudEvidencia.auditoria_id == a.id,
        AudEvidencia.document_id.isnot(None))]
    for doc in db.query(Document).filter(Document.id.in_(ids)).all() if ids else []:
        try:
            niveles.append(clasificacion_efectiva(db, doc))
        except Exception:  # noqa: BLE001 - si no se puede leer, cuenta como restringido (falla cerrado)
            logger.debug("ia auditorías: clasificación no legible", exc_info=True)
            niveles.append("restringido")
    return maxima(niveles) or BASE


def _proveedor(db: Session, org: str, nivel: str) -> tuple[Optional[str], bool]:
    """(provider_id forzado o None, si es local). 409 si lo confidencial no tiene proveedor local."""
    from app.services.conocimiento import ajustes, proveedores
    from app.services.documentos.comun import CLASIFICACIONES, por_encima
    tope = ajustes.texto(db, "CONOCIMIENTO_MAX_CLASIF_EXTERNA", org) or BASE
    if tope not in CLASIFICACIONES or not por_encima(nivel, tope):
        return None, False
    local = proveedores.proveedor_local(db, org)
    if local is None:
        raise error(409, "aud_ia_confidencial", nivel=nivel)
    return local.id, True


def _llamar(db: Session, usuario, org: str, *, sistema: str, pedido: str, nivel: str, que: str,
            ident: Optional[str]) -> str:
    from app.services.ai_provider_service import call_ai
    provider_id, local = _proveedor(db, org, nivel)
    texto = call_ai(db, [{"role": "user", "content": pedido[:_MAX_TEXTO]}], system=sistema, module=MODULO_IA,
                    user_id=getattr(usuario, "id", None), organization_id=org, provider_id=provider_id,
                    respaldo=not local)
    auditar(db, usuario, "IA", que, ident, meta={
        "huella_pedido": hashlib.sha256(pedido.encode("utf-8")).hexdigest(),
        "huella_respuesta": hashlib.sha256((texto or "").encode("utf-8")).hexdigest(),
        "clasificacion": nivel, "local": local, "propuesta": True})
    db.commit()
    return texto or ""


def _json(texto: str):
    """El primer bloque JSON de la respuesta (los modelos a veces lo envuelven en ```)."""
    t = (texto or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    for abre, cierra in (("[", "]"), ("{", "}")):
        i, j = t.find(abre), t.rfind(cierra)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                continue
    raise error(502, "aud_ia_respuesta_no_valida")


def _idioma(db: Session, usuario, idioma: Optional[str]) -> str:
    if idioma:
        return idioma[:5]
    from app.services.formato_regional import idioma_de_salida
    return idioma_de_salida(db, user_id=getattr(usuario, "id", None), org_id=getattr(usuario, "organization_id", None))


# ── Proponer preguntas ───────────────────────────────────────────────────────

_TIPOS_PROPONIBLES = ("ok_nok_na", "si_no_na", "escala", "opcion_unica", "numero", "texto_corto", "texto_largo", "foto")


def _texto_de_norma(db: Session, org: str, clave: str) -> str:
    from app.models.certificaciones import CertMarco
    from app.services.formularios.desde_norma import contenido
    marco = db.query(CertMarco).filter(CertMarco.organization_id == org, CertMarco.clave == clave).first()
    if marco is None:
        raise error(404, "no_encontrado", que="aud_norma")
    datos = contenido(db, org, marco)
    lineas = []
    for s in datos.get("secciones") or []:
        for p in s.get("preguntas") or []:
            textos = p.get("textos") or {}
            lineas.append(f"- {p.get('control_clave_comun') or p.get('clave')}: {textos.get('es') or next(iter(textos.values()), '')}")
    return "\n".join(lineas)


def proponer_preguntas(db: Session, usuario, datos: dict) -> dict:
    """{preguntas: [...], descartadas: n}: preguntas del motor propuestas (no se guardan)."""
    from app.services.formularios import esquema
    org = org_de(usuario)
    exigir_activada(db, org)
    idioma = _idioma(db, usuario, datos.get("idioma"))
    fuente = (datos.get("texto") or "").strip()
    if datos.get("norma"):
        fuente = _texto_de_norma(db, org, str(datos["norma"])) + ("\n\n" + fuente if fuente else "")
    if not fuente:
        raise error(422, "campos_obligatorios", campos="texto, norma")
    sistema = (
        "Eres un auditor experto. A partir del texto de una norma o procedimiento, propones preguntas de "
        "auditoría verificables. Respondes SOLO con JSON: una lista de objetos {\"clave\": snake_case sin "
        "acentos, \"tipo\": uno de " + ", ".join(_TIPOS_PROPONIBLES) + ", \"texto\": la pregunta, "
        "\"ayuda\": cómo comprobarlo, \"critica\": true|false, \"evidencia\": \"ninguna\"|\"foto\"|\"comentario\"}. "
        f"Escribe los textos en el idioma «{idioma}». No reproduzcas la norma literalmente; máximo "
        f"{_MAX_PREGUNTAS} preguntas.")
    crudo = _json(_llamar(db, usuario, org, sistema=sistema, pedido=fuente, nivel=BASE, que="ia_preguntas",
                          ident=None))
    if not isinstance(crudo, list):
        raise error(502, "aud_ia_respuesta_no_valida")
    usadas: set = set()
    preguntas, descartadas = [], 0
    for x in crudo[:_MAX_PREGUNTAS]:
        if not isinstance(x, dict):
            descartadas += 1
            continue
        from app.services.formularios.adaptadores import clave_segura
        tipo = x.get("tipo") if x.get("tipo") in _TIPOS_PROPONIBLES else "ok_nok_na"
        p = {"clave": clave_segura(x.get("clave") or x.get("texto"), usadas), "tipo": tipo,
             "textos": {idioma: str(x.get("texto") or "")[:4000]},
             "ayudas": {idioma: str(x.get("ayuda"))[:4000]} if x.get("ayuda") else None,
             "critica": x.get("critica") is True and tipo in ("ok_nok_na", "si_no_na"),
             "evidencia": x.get("evidencia") if x.get("evidencia") in ("ninguna", "foto", "comentario") else "ninguna"}
        if tipo == "opcion_unica":
            p["tipo"] = "si_no_na"
        if tipo == "escala":
            p["escala"] = {"min": 1, "max": 5, "paso": 1}
        try:
            limpia = esquema.normalizar({"secciones": [{"clave": "ia", "titulos": {idioma: "IA"}, "preguntas": [p]}]})
            preguntas.append(limpia["secciones"][0]["preguntas"][0])
        except Exception:  # noqa: BLE001 - una propuesta que no vale se descarta, no se arregla a ciegas
            logger.debug("proponer_preguntas: excepcion ignorada", exc_info=True)
            descartadas += 1
    return {"preguntas": preguntas, "descartadas": descartadas, "propuesta": True}


# ── Resumir y proponer hallazgos ─────────────────────────────────────────────

def _contexto_de_auditoria(db: Session, a, idioma: str) -> str:
    from app.models.auditorias import AudHallazgo
    from app.services.auditorias import ejecucion
    defi = ejecucion.definicion(db, a)
    respuestas, _ = ejecucion.respuestas_de(db, a)
    ev = ejecucion.evaluacion(db, a, defi)
    lineas = [f"Nota: {ev.get('nota')} · Semáforo: {ev.get('semaforo')} · Completa: {ev.get('completa')}"]
    for s in defi["secciones"]:
        lineas.append(f"## {ejecucion.texto(s.get('titulos'), idioma) or s.get('clave')}")
        for p in s.get("preguntas") or []:
            r = respuestas.get(p["clave"]) or {}
            e = (ev.get("preguntas") or {}).get(p["clave"]) or {}
            if not e.get("visible", True):
                continue
            lineas.append(f"- [{p['clave']}] {ejecucion.texto(p.get('textos'), idioma)}: "
                          f"{'N/A' if r.get('na') else json.dumps(r.get('valor'), ensure_ascii=False)}"
                          f"{' (FALLA)' if e.get('falla') else ''}"
                          f"{' — ' + str(r.get('comentario')) if r.get('comentario') else ''}")
    hallazgos = db.query(AudHallazgo).filter(AudHallazgo.organization_id == a.organization_id,
                                             AudHallazgo.auditoria_id == a.id).all()
    for h in hallazgos:
        lineas.append(f"* Hallazgo {getattr(h, 'clasificacion', '')}: {getattr(h, 'titulo', '')}")
    return "\n".join(lineas)


def resumir(db: Session, usuario, auditoria_id: str, idioma: Optional[str] = None) -> dict:
    a = cargar(db, usuario, auditoria_id)
    exigir_activada(db, a.organization_id)
    lengua = _idioma(db, usuario, idioma)
    sistema = ("Eres un auditor jefe. Resume la auditoría para la persona que la revisa: resultado, puntos "
               "fuertes, fallos importantes y riesgos, en 5-10 frases, sin inventar nada que no esté en los "
               f"datos. Idioma: «{lengua}». Texto plano, sin identificadores internos.")
    texto = _llamar(db, usuario, a.organization_id, sistema=sistema, pedido=_contexto_de_auditoria(db, a, lengua),
                    nivel=clasificacion_de_auditoria(db, a), que="ia_resumen", ident=a.id)
    return {"resumen": texto.strip(), "propuesta": True}


_CLASIF = ("nc_mayor", "nc_menor", "observacion", "oportunidad")


def proponer_hallazgos(db: Session, usuario, auditoria_id: str, idioma: Optional[str] = None) -> dict:
    """Hallazgos propuestos con causa raíz (5 porqués) y acción, solo para preguntas que fallaron."""
    from app.services.auditorias import ejecucion
    a = cargar(db, usuario, auditoria_id)
    exigir_activada(db, a.organization_id)
    lengua = _idioma(db, usuario, idioma)
    defi = ejecucion.definicion(db, a)
    ev = ejecucion.evaluacion(db, a, defi)
    falladas = {h["pregunta"] for h in ev.get("hallazgos_propuestos") or []}
    if not falladas:
        return {"hallazgos": [], "propuesta": True}
    sistema = (
        "Eres un auditor jefe. Para cada pregunta marcada (FALLA) propones un hallazgo. Respondes SOLO con JSON: "
        "lista de {\"pregunta\": la clave entre corchetes, \"clasificacion\": " + "|".join(_CLASIF) + ", "
        "\"titulo\", \"descripcion\", \"causa_raiz\": {\"porques\": [hasta 5 frases]}, \"accion\": la acción "
        f"correctiva propuesta}}. Idioma: «{lengua}». No inventes datos que no estén en la auditoría.")
    crudo = _json(_llamar(db, usuario, a.organization_id, sistema=sistema, pedido=_contexto_de_auditoria(db, a, lengua),
                          nivel=clasificacion_de_auditoria(db, a), que="ia_hallazgos", ident=a.id))
    if not isinstance(crudo, list):
        raise error(502, "aud_ia_respuesta_no_valida")
    salida = []
    for x in crudo:
        if not isinstance(x, dict) or x.get("pregunta") not in falladas:
            continue   # solo sobre lo que falló de verdad (lo dice la evaluación común, no la IA)
        porques = (x.get("causa_raiz") or {}).get("porques") if isinstance(x.get("causa_raiz"), dict) else None
        salida.append({
            "pregunta": x["pregunta"],
            "clasificacion": x.get("clasificacion") if x.get("clasificacion") in _CLASIF else "nc_menor",
            "titulo": str(x.get("titulo") or "")[:300], "descripcion": str(x.get("descripcion") or "")[:4000],
            "causa_raiz": {"metodo": "cinco_porques",
                           "porques": [str(p)[:500] for p in (porques or [])[:5] if isinstance(p, (str, int, float))]},
            "accion": str(x.get("accion") or "")[:4000]})
    return {"hallazgos": salida, "propuesta": True}


# ── Proponer respuestas (PENDIENTE 49) ──────────────────────────────────────

def _uso_de(db: Session, a) -> str:
    """El uso de la plantilla de la auditoría (`auditoria` salvo que venga de otro uso del motor)."""
    from app.models.formularios import FrmPlantilla, FrmVersion
    v = db.get(FrmVersion, a.version_id) if a.version_id else None
    fp = db.get(FrmPlantilla, v.plantilla_id) if v is not None and getattr(v, "plantilla_id", None) else None
    return getattr(fp, "uso", None) or "auditoria"


def proponer_respuestas(db: Session, usuario, auditoria_id: str, idioma: Optional[str] = None,
                        todas: bool = False) -> dict:
    """Respuestas propuestas para las preguntas sin responder (no guarda nada; servicio común
    `formularios.ia_respuestas`). Solo el auditor que la ejecuta, en curso. Si la persona auditada está fuera de la
    finalidad IA (limitación o sin consentimiento, `rgpd_tratamiento`), no se manda nada (409 `frm_ia_rgpd`)."""
    from app.services import rgpd_tratamiento
    from app.services.auditorias import ejecucion
    from app.services.formularios import ia_respuestas
    a = cargar(db, usuario, auditoria_id)
    if a.bloqueada_por != usuario.id:
        raise error(403, "aud_no_eres_el_auditor")
    if a.estado != "en_curso":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    exigir_activada(db, a.organization_id)
    ia_respuestas.exigir_uso(_uso_de(db, a))
    if rgpd_tratamiento.bloqueado(db, a.organization_id, rgpd_tratamiento.IA, "auditorias.ia_respuestas", usuario,
                                  user_id=a.auditado_id):
        db.commit()
        raise error(409, "frm_ia_rgpd")
    lengua = _idioma(db, usuario, idioma)
    respuestas, _ = ejecucion.respuestas_de(db, a)
    return ia_respuestas.proponer(
        db, usuario, uso=_uso_de(db, a), org=a.organization_id, definicion=ejecucion.definicion(db, a),
        respuestas=respuestas, contexto=_contexto_de_auditoria(db, a, lengua),
        clasificacion=clasificacion_de_auditoria(db, a), idioma=lengua, modulo_ia=MODULO_IA, recurso="auditorias",
        ident=a.id, nombre=f"auditoria:{a.codigo or a.id}", todas=todas,
        nivel_lpa=getattr(a, "nivel_lpa", None))


# ── Configuración (auditorias.administrar) ───────────────────────────────────

def ver_configuracion(db: Session, usuario) -> dict:
    from app.services.auditorias.datos import config
    from app.services.conocimiento import ajustes, proveedores
    org = org_de(usuario)
    return {"ia_activada": bool(config(db, org).ia_activada),
            "tope_ia_externa": ajustes.texto(db, "CONOCIMIENTO_MAX_CLASIF_EXTERNA", org) or BASE,
            "hay_proveedor_local": proveedores.proveedor_local(db, org) is not None}


def guardar_configuracion(db: Session, usuario, datos: dict) -> dict:
    from app.services.auditorias.datos import config_para_guardar
    c = config_para_guardar(db, org_de(usuario))
    antes = {"ia_activada": bool(c.ia_activada)}
    if datos.get("ia_activada") is not None:
        c.ia_activada = bool(datos["ia_activada"])
    c.updated_por = usuario.id
    auditar(db, usuario, "UPDATE", "configuracion", c.id, "ia", antes=antes, despues={"ia_activada": bool(c.ia_activada)})
    db.commit()
    return ver_configuracion(db, usuario)
