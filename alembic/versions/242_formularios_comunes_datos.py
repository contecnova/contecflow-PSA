"""Auditorías F7, parte 2: los otros cinco formularios pasan al motor común, con sus datos (30-11-2026).

Docs: docs/AUDITORIAS.md §16 (y docs/PIR.md, docs/EVALUACIONES.md, docs/ALM.md, docs/SERVICE_DESK.md y
docs/FORMULARIOS_PUBLICOS.md). Patrón de la 225: copiar con los mismos ids donde se puede,
comprobar fila a fila, y SOLO si todo cuadra retirar el origen; si no cuadra, para con el detalle
(`MigracionNoCuadra`) sin borrar nada. Vuelta atrás real.

Qué pasa de cada módulo (definición → plantilla y versión del motor; respuestas → `frm_envios`):

1. Evaluaciones de desempeño: cada ciclo es una plantilla (`uso = desempeno`, MISMO id que el ciclo)
   con una versión (borrador si el ciclo lo está; publicada y congelada si no) y sus preguntas con
   los MISMOS ids de `review_questions`. `performance_reviews.answers_json` → envío con el MISMO id
   que la evaluación. Se retiran `review_questions` y `performance_reviews.answers_json`.
2. PIR: cada plantilla de PIR es una plantilla del motor (`uso = pir`, MISMO id) con su versión;
   cada PIR apunta a la versión con su propio cuestionario (el de su plantilla si coincide; si no,
   otra versión de esa plantilla o de la de fábrica `pir_fabrica_<ámbito>` de la empresa) y sus
   respuestas son el envío con el MISMO id que la PIR. Se retiran `criterios` y `preguntas` de
   `pir_revisiones` y `pir_plantillas`.
3. Actas de ALM: la plantilla `acta_alm` de la empresa, una versión por cada lista distinta de
   elementos; el checklist de cada acta → envío con el MISMO id que el acta. Se retira
   `alm_actas.checklist`.
4. Formularios públicos: `fields_config` (si tiene campos) → plantilla con el MISMO id que el
   formulario (`uso = publico`); `extra_fields` de cada envío → envío con el MISMO id. Se retiran
   `public_forms.fields_config` y `public_form_submissions.extra_fields`.
5. Campos dinámicos del Service Desk: los `fields` de `sd_dynamic_form_rules.regla_json` → plantilla
   con el MISMO id que la fila (`uso = service_desk`); en `regla_json` quedan las pistas de enrutado
   y las opciones (no son un formulario: se evalúan con el mismo dialecto). Los valores de cada
   ticket (`app_settings` `sd.ticket.dynamic_fields.<ticket>`) → envío con el MISMO id que el ticket,
   y se borran esas filas de ajustes. El historial (`sd_dynamic_form_rule_history`) se queda como está:
   es la foto de la configuración entera en cada cambio. Las reglas globales del portal (sin empresa,
   en `app_settings`) se quedan donde están: el motor exige empresa.

Comprobación: lo que da de vuelta el adaptador desde el motor es IGUAL a lo guardado en el origen
(comparando con los valores por defecto de cada módulo: un «comentario» ausente es vacío). Un envío
que ya existía (lo escribió la aplicación nueva antes de esta migración) es más reciente que el
origen: se conserva, no se compara y se cuenta en el registro.

Los textos de los módulos (de un solo idioma) van con la clave `es` (texto de partida); el adaptador
de la aplicación los devuelve tal cual. Las funciones de conversión están CONGELADAS aquí (copia de
`app/services/formularios/adaptadores.py` al escribir esta migración; `tests/test_formularios_f7.py`
comprueba que dan lo mismo). Autónoma: no importa `app`.

Deshacer: recrea las columnas y la tabla retiradas, copia de vuelta desde el motor (mismos ids),
comprueba, devuelve los campos a `regla_json` y los valores de los tickets a `app_settings`, y borra
los envíos y las plantillas de los cinco usos. Lo escrito después en el motor vuelve igual (la
aplicación escribe con la misma forma).

Destructiva (columnas y tabla retiradas tras comprobar): alembic/NAMING_CONVENTION.md y
docs/DESPLIEGUE.md B.2. Compatible con SQLite (batch) y PostgreSQL. Idempotente.

Revision ID: 242_formularios_comunes_datos
Revises: 241_formularios_comunes
"""
import hashlib
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

import sqlalchemy as sa
from alembic import op

revision = "242_formularios_comunes_datos"
down_revision = "241_formularios_comunes"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.242")


# ═════ Conversión CONGELADA (copia de app/services/formularios/adaptadores.py, 30-11-2026) ═════

CLAVE = re.compile(r"^[a-z][a-z0-9_]{0,79}$")

#: Textos de las opciones fijas de cada módulo (los valores que guarda el módulo no cambian).
OPCIONES_PIR = (
    {"clave": "si", "textos": {"es": "Sí", "en": "Yes", "zh": "是"}, "puntos": 1},
    {"clave": "parcial", "textos": {"es": "Parcial", "en": "Partly", "zh": "部分"}, "puntos": 0.5},
    {"clave": "no", "textos": {"es": "No", "en": "No", "zh": "否"}, "puntos": 0, "falla": True},
)
SECCIONES = {
    "pir_criterios": {"es": "Criterios", "en": "Criteria", "zh": "标准"},
    "pir_preguntas": {"es": "Preguntas", "en": "Questions", "zh": "问题"},
    "desempeno": {"es": "Cuestionario", "en": "Questionnaire", "zh": "问卷"},
    "acta": {"es": "Comprobaciones", "en": "Checks", "zh": "检查项"},
    "publico": {"es": "Campos adicionales", "en": "Additional fields", "zh": "附加字段"},
    "service_desk": {"es": "Campos dinámicos", "en": "Dynamic fields", "zh": "动态字段"},
}
NOMBRES = {
    "acta": {"es": "Comprobaciones del acta de ALM", "en": "ALM handover checks", "zh": "资产交接检查项"},
    "service_desk": {"es": "Campos dinámicos del ticket", "en": "Ticket dynamic fields", "zh": "工单动态字段"},
    "pir_change": {"es": "PIR de cambios (de fábrica)", "en": "Change PIR (default)", "zh": "变更 PIR（默认）"},
    "pir_project": {"es": "PIR de proyectos (de fábrica)", "en": "Project PIR (default)", "zh": "项目 PIR（默认）"},
}

#: Desempeño: clase del módulo → (tipo del motor, escala por defecto).
CLASES_DESEMPENO = {
    "rating_5": ("escala", 1, 5),
    "rating_10": ("escala", 1, 10),
    "scale_likert": ("escala", 1, 5),
    "yes_no": ("si_no_na", None, None),
    "text_short": ("texto_corto", None, None),
    "text_long": ("texto_largo", None, None),
}
#: Service Desk: tipo del campo → tipo del motor (lo demás, `texto_corto` con su tipo en `extra`).
TIPOS_SD = {"select": "opcion_unica", "textarea": "texto_largo", "date": "fecha", "text": "texto_corto"}
#: Formularios públicos: tipo del campo → tipo del motor (mismo criterio que el Service Desk).
TIPOS_PUBLICOS = {"select": "opcion_unica", "textarea": "texto_largo", "date": "fecha", "text": "texto_corto",
                  "number": "numero", "checkbox": "si_no_na", "email": "texto_corto"}


# ── Comunes ──────────────────────────────────────────────────────────────────

def clave_segura(original: Any, usadas: set, prefijo: str = "") -> str:
    """Una clave válida del motor, única en `usadas` (que se actualiza)."""
    base = f"{prefijo}{original if original is not None else ''}".strip().lower()
    base = re.sub(r"[^a-z0-9_]+", "_", base).strip("_")
    if not base or not base[0].isalpha():
        base = f"k_{base}" if base else "k"
    base = base[:72]
    clave, n = base, 2
    while clave in usadas:
        clave = f"{base}_{n}"
        n += 1
    usadas.add(clave)
    return clave


def texto_unico(textos: Any, idioma: Optional[str] = None) -> str:
    """El texto del módulo: el del idioma pedido, el único que haya, el castellano o el primero."""
    if isinstance(textos, str):
        return textos
    if not isinstance(textos, dict) or not textos:
        return ""
    if idioma and textos.get(idioma):
        return textos[idioma]
    if len(textos) == 1:
        return next(iter(textos.values())) or ""
    return textos.get("es") or next((v for v in textos.values() if v), "")


def _textos(texto: Any, idioma: str) -> dict:
    t = "" if texto is None else str(texto)
    return {idioma or "es": t} if t else {}


def preguntas_de(definicion: dict) -> list:
    """Todas las preguntas de una definición, en orden."""
    salida = []
    for s in (definicion or {}).get("secciones") or []:
        salida.extend(s.get("preguntas") or [])
    return salida


def clave_de_origen(p: dict) -> str:
    extra = p.get("extra") if isinstance(p.get("extra"), dict) else {}
    return extra.get("clave") if extra.get("clave") is not None else p.get("clave")


def mapa_de_claves(definicion: dict) -> dict:
    """{clave del módulo: clave del motor}."""
    return {clave_de_origen(p): p.get("clave") for p in preguntas_de(definicion)}


def _r(valor: Any, original: Any = None, *, convertido: bool = False, **resto) -> dict:
    r = {"valor": valor}
    if convertido:
        r["origen"] = original
    r.update({k: v for k, v in resto.items() if v is not None})
    return r


def _valor(r: Any) -> Any:
    return r.get("valor") if isinstance(r, dict) else r


def resumen(evaluacion: dict) -> dict:
    """Lo que se guarda de `evaluar` con el envío (y lo que devuelven las rutas de los módulos)."""
    faltan = [k for k, e in (evaluacion.get("preguntas") or {}).items() if "falta" in (e.get("errores") or [])]
    errores = {k: e.get("errores") for k, e in (evaluacion.get("preguntas") or {}).items() if e.get("errores")}
    return {"nota": evaluacion.get("nota"), "semaforo": evaluacion.get("semaforo"),
            "completa": bool(evaluacion.get("completa")), "errores": evaluacion.get("errores", 0),
            "critica_fallada": bool(evaluacion.get("critica_fallada")),
            "progreso": evaluacion.get("progreso"), "faltan": faltan, "errores_por_pregunta": errores,
            "visibles": [k for k, e in (evaluacion.get("preguntas") or {}).items() if e.get("visible")]}


# ── PIR: criterios {clave, texto[, resultado, comentario]} y preguntas {clave, texto[, respuesta]} ──

def pir_definicion(criterios: Iterable, preguntas: Iterable, idioma: str = "es") -> dict:
    usadas: set = set()
    crit, preg = [], []
    for i, c in enumerate(criterios or []):
        if not isinstance(c, dict):
            continue
        clave = clave_segura(c.get("clave"), usadas, "c_")
        crit.append({"clave": clave, "orden": i, "tipo": "opcion_unica", "textos": _textos(c.get("texto"), idioma),
                     "opciones": [dict(o) for o in OPCIONES_PIR], "obligatoria": True, "permite_na": False,
                     "extra": {"modulo": "pir", "parte": "criterio", "clave": c.get("clave")}})
    for i, p in enumerate(preguntas or []):
        if not isinstance(p, dict):
            continue
        clave = clave_segura(p.get("clave"), usadas, "p_")
        preg.append({"clave": clave, "orden": i, "tipo": "texto_largo", "textos": _textos(p.get("texto"), idioma),
                     "obligatoria": False, "extra": {"modulo": "pir", "parte": "pregunta", "clave": p.get("clave")}})
    return {"secciones": [
        {"clave": "criterios", "orden": 0, "titulos": dict(SECCIONES["pir_criterios"]), "preguntas": crit},
        {"clave": "preguntas", "orden": 1, "titulos": dict(SECCIONES["pir_preguntas"]), "preguntas": preg}]}


def pir_respuestas(definicion: dict, criterios: Iterable, preguntas: Iterable) -> dict:
    mapa = {}
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        mapa[(extra.get("parte"), clave_de_origen(p))] = p["clave"]
    salida = {}
    for c in criterios or []:
        if isinstance(c, dict) and ("criterio", c.get("clave")) in mapa:
            salida[mapa[("criterio", c.get("clave"))]] = _r(c.get("resultado") or None,
                                                            comentario=c.get("comentario") or "")
    for p in preguntas or []:
        if isinstance(p, dict) and ("pregunta", p.get("clave")) in mapa:
            salida[mapa[("pregunta", p.get("clave"))]] = _r(p.get("respuesta") or "")
    return salida


def pir_desde_motor(definicion: dict, respuestas: Optional[dict] = None, idioma: Optional[str] = None,
                    *, con_respuestas: bool = True) -> tuple[list, list]:
    """(criterios, preguntas) en la forma del módulo. Sin respuestas: la de la plantilla ({clave, texto})."""
    respuestas = respuestas or {}
    criterios, preguntas = [], []
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        base = {"clave": clave_de_origen(p), "texto": texto_unico(p.get("textos"), idioma)}
        r = respuestas.get(p["clave"]) if isinstance(respuestas.get(p["clave"]), dict) else {}
        if extra.get("parte") == "pregunta" or (not extra and p.get("tipo") != "opcion_unica"):
            if con_respuestas:
                base["respuesta"] = r.get("valor") or ""
            preguntas.append(base)
        else:
            if con_respuestas:
                base["resultado"] = r.get("valor") or None
                base["comentario"] = r.get("comentario") or ""
            criterios.append(base)
    return criterios, preguntas


# ── Desempeño: preguntas del ciclo (review_questions) y answers_json ─────────

def desempeno_pregunta(q: dict, usadas: set, idioma: str = "es") -> dict:
    """Una pregunta del ciclo `{id, key, label, hint, kind, order, required, scale_min, scale_max}`."""
    kind = q.get("kind") or "rating_5"
    tipo, mn, mx = CLASES_DESEMPENO.get(kind, ("texto_corto", None, None))
    clave = q.get("key") if isinstance(q.get("key"), str) and CLAVE.match(q.get("key")) \
        and q.get("key") not in usadas else None
    if clave:
        usadas.add(clave)
    else:
        clave = clave_segura(q.get("key"), usadas)
    p = {"clave": clave, "orden": q.get("order") or 0, "tipo": tipo, "textos": _textos(q.get("label"), idioma),
         "ayudas": _textos(q.get("hint"), idioma) or None, "obligatoria": bool(q.get("required")),
         "permite_na": False,
         "extra": {"modulo": "desempeno", "kind": kind, "clave": q.get("key"),
                   "scale_min": q.get("scale_min"), "scale_max": q.get("scale_max")}}
    if q.get("id"):
        p["id"] = q["id"]
    if tipo == "escala":
        p["escala"] = {"min": q.get("scale_min") if q.get("scale_min") is not None else mn,
                       "max": q.get("scale_max") if q.get("scale_max") is not None else mx, "paso": 1}
    return p


def desempeno_definicion(preguntas: Iterable, idioma: str = "es") -> dict:
    usadas: set = set()
    filas = sorted([q for q in preguntas or [] if isinstance(q, dict)],
                   key=lambda q: (q.get("order") or 0, q.get("label") or ""))
    return {"secciones": [{"clave": "cuestionario", "orden": 0, "titulos": dict(SECCIONES["desempeno"]),
                           "preguntas": [desempeno_pregunta(q, usadas, idioma) for q in filas]}]}


def desempeno_desde_pregunta(p: dict, idioma: Optional[str] = None) -> dict:
    """La pregunta del motor en la forma del módulo (`serialize_question` sin `cycle_id`)."""
    extra = p.get("extra") or {}
    kind = extra.get("kind")
    if kind is None:
        kind = {"escala": "rating_5", "si_no_na": "yes_no", "texto_largo": "text_long"}.get(p.get("tipo"),
                                                                                          "text_short")
    escala = p.get("escala") or {}
    return {"id": p.get("id"), "key": clave_de_origen(p), "label": texto_unico(p.get("textos"), idioma),
            "hint": texto_unico(p.get("ayudas"), idioma) or None, "kind": kind, "order": p.get("orden") or 0,
            "required": bool(p.get("obligatoria")),
            "scale_min": extra["scale_min"] if "scale_min" in extra else escala.get("min"),
            "scale_max": extra["scale_max"] if "scale_max" in extra else escala.get("max")}


def _numero_o_none(v: Any) -> Any:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            f = float(v.strip().replace(",", "."))
            return int(f) if f.is_integer() else f
        except ValueError:
            return None
    return None


def desempeno_respuestas(definicion: dict, answers: Optional[dict]) -> dict:
    """`answers_json` {key: valor} → respuestas del motor. Las claves sin pregunta se guardan tal cual."""
    por_clave = {clave_de_origen(p): p for p in preguntas_de(definicion)}
    salida = {}
    for k, v in (answers or {}).items():
        p = por_clave.get(k)
        if p is None:
            salida[str(k)] = {"valor": v, "fuera": True}
            continue
        tipo = p.get("tipo")
        if tipo == "si_no_na":
            m = {"yes": "si", "no": "no", True: "si", False: "no"}.get(v) if isinstance(v, (str, bool)) else None
            salida[p["clave"]] = _r(m, v, convertido=(m is None or v not in ("yes", "no")))
        elif tipo == "escala":
            n = _numero_o_none(v)
            salida[p["clave"]] = _r(n, v, convertido=(n is None and v is not None) or isinstance(v, str))
        else:
            salida[p["clave"]] = _r(v if isinstance(v, str) or v is None else str(v), v,
                                    convertido=not (isinstance(v, str) or v is None))
    return salida


def desempeno_desde_respuestas(definicion: dict, respuestas: Optional[dict]) -> dict:
    """Respuestas del motor → `answers` {key: valor} del módulo."""
    por_clave = {p.get("clave"): p for p in preguntas_de(definicion)}
    salida = {}
    for k, r in (respuestas or {}).items():
        if not isinstance(r, dict):
            r = {"valor": r}
        if r.get("fuera"):
            salida[k] = r.get("valor")
            continue
        p = por_clave.get(k)
        clave = clave_de_origen(p) if p else k
        if "origen" in r:
            salida[clave] = r["origen"]
        elif p is not None and p.get("tipo") == "si_no_na":
            salida[clave] = {"si": "yes", "no": "no"}.get(r.get("valor"), r.get("valor"))
        else:
            salida[clave] = r.get("valor")
    return salida


# ── Actas de ALM: checklist [{item, ok, note}] ───────────────────────────────

def acta_definicion(items: Iterable, idioma: str = "es") -> dict:
    """Las preguntas de un acta: un `ok_nok_na` (sin N/A) por elemento del checklist."""
    usadas: set = set()
    preguntas = []
    for i, it in enumerate(items or []):
        item = it.get("item") if isinstance(it, dict) else it
        if item is None:
            continue
        preguntas.append({"clave": clave_segura(item, usadas, "i_"), "orden": i, "tipo": "ok_nok_na",
                          "textos": _textos(item, idioma), "obligatoria": False, "permite_na": False,
                          "extra": {"modulo": "acta", "item": item}})
    return {"secciones": [{"clave": "comprobaciones", "orden": 0, "titulos": dict(SECCIONES["acta"]),
                           "preguntas": preguntas}]}


def acta_respuestas(definicion: dict, checklist: Iterable) -> dict:
    por_item = {(p.get("extra") or {}).get("item"): p["clave"] for p in preguntas_de(definicion)}
    salida = {}
    for fila in checklist or []:
        if not isinstance(fila, dict) or fila.get("item") not in por_item:
            continue
        ok = fila.get("ok")
        valor = "ok" if ok is True else "nok"
        salida[por_item[fila["item"]]] = _r(valor, ok, convertido=not isinstance(ok, bool),
                                            comentario=fila.get("note") if fila.get("note") is not None else "")
    return salida


def acta_desde_motor(definicion: dict, respuestas: Optional[dict]) -> list:
    respuestas = respuestas or {}
    salida = []
    for p in preguntas_de(definicion):
        r = respuestas.get(p["clave"])
        r = r if isinstance(r, dict) else {}
        ok = r["origen"] if "origen" in r else r.get("valor") == "ok"
        salida.append({"item": (p.get("extra") or {}).get("item", texto_unico(p.get("textos"))), "ok": ok,
                       "note": r.get("comentario") if r.get("comentario") is not None else ""})
    return salida


# ── Campos de definición libre (Service Desk y formularios públicos) ─────────

def _opciones_libres(opciones: Any, idioma: str) -> tuple[list, dict]:
    usadas: set = set()
    salida, mapa = [], {}
    for o in opciones or []:
        valor = o.get("value", o.get("clave")) if isinstance(o, dict) else o
        etiqueta = o.get("label", valor) if isinstance(o, dict) else o
        clave = valor if isinstance(valor, str) and CLAVE.match(valor) and valor not in usadas else None
        if clave:
            usadas.add(clave)
        else:
            clave = clave_segura(valor, usadas, "o_")
            mapa[clave] = valor
        salida.append({"clave": clave, "textos": _textos(etiqueta, idioma) or {idioma or "es": str(valor)}})
    return salida, mapa


def _remapear(cond: Any, ids: dict) -> Any:
    """Cambia en una condición las referencias a campos cuya clave del motor es otra."""
    if isinstance(cond, list):
        return [_remapear(c, ids) for c in cond]
    if not isinstance(cond, dict):
        return cond
    salida = {}
    for k, v in cond.items():
        if k == "field" and isinstance(v, str) and v in ids:
            salida[k] = ids[v]
        else:
            salida[k] = _remapear(v, ids) if isinstance(v, (dict, list)) else v
    return salida


def campos_definicion(campos: Iterable, modulo: str, idioma: str = "es") -> dict:
    """Campos `[{id, label, type, required, options, visible_when, ...}]` → una sección del motor."""
    tipos = TIPOS_SD if modulo == "service_desk" else TIPOS_PUBLICOS
    usadas: set = set()
    filas = [c for c in campos or [] if isinstance(c, dict)]
    ids = {}
    claves = []
    for c in filas:
        original = c.get("id", c.get("key", c.get("name")))
        if isinstance(original, str) and CLAVE.match(original) and original not in usadas:
            usadas.add(original)
            claves.append(original)
        else:
            k = clave_segura(original, usadas, "f_")
            claves.append(k)
            if isinstance(original, str):
                ids[original] = k
    preguntas = []
    for i, c in enumerate(filas):
        tipo_mod = c.get("type") or "text"
        tipo = tipos.get(tipo_mod, "texto_corto")
        extra = {"modulo": modulo, "id": c.get("id", c.get("key", c.get("name"))), "tipo": tipo_mod,
                 "resto": {k: v for k, v in c.items()
                           if k not in ("id", "label", "type", "required", "options", "visible_when")}}
        p = {"clave": claves[i], "orden": i, "tipo": tipo,
             "textos": _textos(c.get("label"), idioma) or _textos(extra["id"], idioma),
             "obligatoria": bool(c.get("required")), "permite_na": False,
             "visible_si": _remapear(c.get("visible_when"), ids) if c.get("visible_when") else None,
             "extra": extra}
        if "label" not in c:
            extra["sin_etiqueta"] = True
        if tipo == "opcion_unica":
            p["opciones"], mapa = _opciones_libres(c.get("options"), idioma)
            extra["opciones"] = c.get("options")
            if mapa:
                extra["valores"] = mapa
        elif c.get("options") is not None:
            extra["opciones"] = c.get("options")
        if ids:
            extra["ids"] = ids
        preguntas.append(p)
    return {"secciones": [{"clave": "campos", "orden": 0, "titulos": dict(SECCIONES[modulo]),
                           "preguntas": preguntas}]}


def campos_desde_motor(definicion: dict, idioma: Optional[str] = None) -> list:
    """La lista de campos del módulo (la que guardaba el Service Desk o el formulario público)."""
    salida = []
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        tipo = extra.get("tipo")
        if tipo is None:
            tipo = {v: k for k, v in TIPOS_SD.items()}.get(p.get("tipo"), "text")
        campo = {"id": extra.get("id", p.get("clave"))}
        if not extra.get("sin_etiqueta"):
            campo["label"] = texto_unico(p.get("textos"), idioma)
        campo["type"] = tipo
        campo["required"] = bool(p.get("obligatoria"))
        if "opciones" in extra:
            campo["options"] = extra["opciones"]
        elif p.get("tipo") == "opcion_unica":
            campo["options"] = [o.get("clave") for o in p.get("opciones") or []]
        if p.get("visible_si"):
            inverso = {v: k for k, v in (extra.get("ids") or {}).items()}
            campo["visible_when"] = _remapear(p["visible_si"], inverso) if inverso else p["visible_si"]
        campo.update(extra.get("resto") or {})
        salida.append(campo)
    return salida


def campos_respuestas(definicion: dict, valores: Optional[dict]) -> dict:
    """Valores {id del campo: valor} → respuestas del motor (lo que no es campo, tal cual y marcado)."""
    por_id = {}
    for p in preguntas_de(definicion):
        extra = p.get("extra") or {}
        por_id[extra.get("id", p.get("clave"))] = p
    salida = {}
    for k, v in (valores or {}).items():
        p = por_id.get(k)
        if p is None:
            salida[str(k)] = {"valor": v, "fuera": True}
            continue
        mapa = {orig: clave for clave, orig in ((p.get("extra") or {}).get("valores") or {}).items()}
        if p.get("tipo") == "opcion_unica" and v in mapa:
            salida[p["clave"]] = _r(mapa[v], v, convertido=True)
        elif p.get("tipo") == "si_no_na" and isinstance(v, bool):
            salida[p["clave"]] = _r("si" if v else "no", v, convertido=True)
        elif p.get("tipo") == "numero" and not (isinstance(v, (int, float)) and not isinstance(v, bool)):
            n = _numero_o_none(v)
            salida[p["clave"]] = _r(n, v, convertido=True)
        else:
            salida[p["clave"]] = _r(v)
    return salida


def campos_desde_respuestas(definicion: dict, respuestas: Optional[dict]) -> dict:
    por_clave = {p.get("clave"): p for p in preguntas_de(definicion)}
    salida = {}
    for k, r in (respuestas or {}).items():
        if not isinstance(r, dict):
            r = {"valor": r}
        if r.get("fuera"):
            salida[k] = r.get("valor")
            continue
        p = por_clave.get(k)
        clave = (p.get("extra") or {}).get("id", k) if p else k
        if "origen" in r:
            salida[clave] = r["origen"]
        else:
            v = r.get("valor")
            valores = ((p or {}).get("extra") or {}).get("valores") or {}
            salida[clave] = valores.get(v, v) if isinstance(v, str) else v
    return salida


# ═════ Migración ═════

class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: se para sin borrar nada."""


CAMPOS_PREGUNTA = (
    "clave", "orden", "tipo", "textos", "ayudas", "imagen_document_id", "opciones", "escala", "unidad",
    "tolerancia_min", "tolerancia_max", "obligatoria", "critica", "peso", "puntos_max", "permite_na", "evidencia",
    "evidencia_solo_si_falla", "visible_si", "obligatoria_si", "clasificacion_hallazgo", "control_clave_comun",
    "niveles_lpa", "etiquetas_riesgo", "muestras", "extra",
)
CAMPOS_SECCION = ("clave", "orden", "titulos", "descripciones", "peso", "visible_si")
JSONS = {"textos", "ayudas", "opciones", "escala", "visible_si", "obligatoria_si", "niveles_lpa", "etiquetas_riesgo",
         "extra", "titulos", "descripciones", "nombres", "respuestas", "resultado", "idiomas"}
USOS_F7 = ("pir", "desempeno", "acta", "publico", "service_desk")
PREFIJO_SD = "sd.ticket.dynamic_fields."


def _ahora():
    return datetime.now(timezone.utc)


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)} if tabla in _tablas(bind) else set()


def _j(v):
    """JSON leído por SQL (SQLite lo da como texto; PostgreSQL ya decodificado)."""
    if isinstance(v, (bytes, bytearray)):
        v = v.decode("utf-8")
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _cargar(texto, defecto):
    v = _j(texto) if texto not in (None, "") else None
    return defecto if v is None else v


def _dump(v):
    return None if v is None else json.dumps(v, ensure_ascii=False)


def _huella(datos) -> str:
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _filas(bind, sql, **params):
    return list(bind.execute(sa.text(sql), params).mappings())


# ── Escritura en el motor ────────────────────────────────────────────────────

def _plantilla(bind, org, pid, clave, uso, nombres) -> str:
    """La plantilla (id `pid` o, sin él, la de esa clave); la crea si falta. Devuelve su id."""
    if pid:
        f = bind.execute(sa.text("SELECT id FROM frm_plantillas WHERE id = :i"), {"i": pid}).first()
        if f is not None:
            return pid
    f = bind.execute(sa.text("SELECT id FROM frm_plantillas WHERE organization_id = :o AND clave = :c"),
                     {"o": org, "c": clave}).first()
    if f is not None:
        return f[0]
    pid = pid or str(uuid.uuid4())
    bind.execute(sa.text(
        "INSERT INTO frm_plantillas (id, organization_id, clave, nombres, uso, estado, version_vigente, sembrada, "
        "editada, created_at) VALUES (:i, :o, :c, :n, :u, 'borrador', NULL, :f, :t, :a)"),
        {"i": pid, "o": org, "c": clave[:80], "n": _dump(nombres), "u": uso, "f": False, "t": True, "a": _ahora()})
    return pid


def definicion_de(bind, version_id) -> dict:
    """El contenido de una versión como `esquema.contenido` (para la huella y los adaptadores)."""
    secciones = _filas(bind, "SELECT * FROM frm_secciones WHERE version_id = :v ORDER BY orden, clave", v=version_id)
    preguntas = _filas(bind, "SELECT * FROM frm_preguntas WHERE version_id = :v ORDER BY orden, clave", v=version_id)
    por_seccion: dict = {}
    for p in preguntas:
        d = {}
        for k in CAMPOS_PREGUNTA:
            v = p.get(k)
            if k == "extra" and v is None:
                continue
            d[k] = _j(v) if k in JSONS else v
            if k in ("obligatoria", "critica", "permite_na", "evidencia_solo_si_falla") and d[k] is not None:
                d[k] = bool(d[k])
        d["id"] = p["id"]
        por_seccion.setdefault(p["seccion_id"], []).append(d)
    out = []
    for s in secciones:
        d = {k: (_j(s.get(k)) if k in JSONS else s.get(k)) for k in CAMPOS_SECCION}
        d["preguntas"] = por_seccion.get(s["id"], [])
        out.append(d)
    return {"secciones": out, "sin_seccion": por_seccion.get(None, [])}


def _contenido_para_huella(d: dict) -> dict:
    return {"secciones": [{**{k: v for k, v in s.items() if k != "preguntas"},
                           "preguntas": [{k: v for k, v in p.items() if k != "id"} for p in s["preguntas"]]}
                          for s in d["secciones"]], "sin_seccion": d.get("sin_seccion") or []}


def _firma(definicion: dict) -> str:
    """Huella de una definición de adaptador (para no repetir versiones con el mismo contenido)."""
    return _huella([[s.get("clave"), [{k: p.get(k) for k in CAMPOS_PREGUNTA if k != "orden"}
                                      for p in s.get("preguntas") or []]] for s in definicion.get("secciones") or []])


def _version(bind, org, plantilla_id, definicion: dict, *, publicar: bool = True, vigente: bool = True) -> str:
    """Crea la versión siguiente con `definicion` (preguntas con su `id` si lo traen). Devuelve su id."""
    numero = (bind.execute(sa.text("SELECT MAX(numero) FROM frm_versiones WHERE plantilla_id = :p"),
                           {"p": plantilla_id}).scalar() or 0) + 1
    vid = str(uuid.uuid4())
    ahora = _ahora()
    bind.execute(sa.text(
        "INSERT INTO frm_versiones (id, organization_id, plantilla_id, numero, estado, idiomas, created_at) "
        "VALUES (:i, :o, :p, :n, 'borrador', NULL, :a)"), {"i": vid, "o": org, "p": plantilla_id, "n": numero, "a": ahora})
    for i, s in enumerate(definicion.get("secciones") or []):
        sid = str(uuid.uuid4())
        bind.execute(sa.text(
            "INSERT INTO frm_secciones (id, organization_id, version_id, clave, orden, titulos, descripciones, peso, "
            "visible_si) VALUES (:i, :o, :v, :c, :n, :t, NULL, :w, NULL)"),
            {"i": sid, "o": org, "v": vid, "c": s["clave"], "n": i, "t": _dump(s.get("titulos") or {}), "w": 1.0})
        for j, p in enumerate(s.get("preguntas") or []):
            bind.execute(sa.text(
                "INSERT INTO frm_preguntas (id, organization_id, version_id, seccion_id, clave, orden, tipo, textos, "
                "ayudas, opciones, escala, obligatoria, critica, peso, permite_na, evidencia, evidencia_solo_si_falla, "
                "visible_si, extra) VALUES (:i, :o, :v, :s, :c, :n, :tp, :tx, :ay, :op, :es, :ob, :cr, :pe, :na, "
                "'ninguna', :ef, :vs, :ex)"),
                {"i": p.get("id") or str(uuid.uuid4()), "o": org, "v": vid, "s": sid, "c": p["clave"],
                 "n": int(p.get("orden") if p.get("orden") is not None else j), "tp": p["tipo"],
                 "tx": _dump(p.get("textos") or {}), "ay": _dump(p.get("ayudas") or None),
                 "op": _dump(p.get("opciones")), "es": _dump(p.get("escala")), "ob": bool(p.get("obligatoria")),
                 "cr": False, "pe": 1.0, "na": p.get("permite_na") is not False, "ef": True,
                 "vs": _dump(p.get("visible_si")), "ex": _dump(p.get("extra"))})
    if publicar:
        h = _huella(_contenido_para_huella(definicion_de(bind, vid)))
        bind.execute(sa.text("UPDATE frm_versiones SET estado = 'publicada', huella = :h, publicada_en = :a WHERE id = :i"),
                     {"h": h, "a": ahora, "i": vid})
        if vigente:
            bind.execute(sa.text("UPDATE frm_plantillas SET estado = 'publicada', version_vigente = :n WHERE id = :p"),
                         {"n": numero, "p": plantilla_id})
        else:
            bind.execute(sa.text("UPDATE frm_plantillas SET estado = 'publicada', version_vigente = COALESCE("
                                 "version_vigente, :n) WHERE id = :p"), {"n": numero, "p": plantilla_id})
    return vid


def _envio(bind, org, uso, origen_tipo, origen_id, plantilla_id, version_id, respuestas, estado="abierto",
           respondido_por=None) -> bool:
    """Crea el envío (MISMO id que el origen si está libre). False si ya existía (no se toca)."""
    if bind.execute(sa.text("SELECT 1 FROM frm_envios WHERE organization_id = :o AND origen_tipo = :t AND "
                            "origen_id = :i"), {"o": org, "t": origen_tipo, "i": origen_id}).first() is not None:
        return False
    eid = origen_id
    if bind.execute(sa.text("SELECT 1 FROM frm_envios WHERE id = :i"), {"i": eid}).first() is not None:
        eid = str(uuid.uuid4())
    bind.execute(sa.text(
        "INSERT INTO frm_envios (id, organization_id, plantilla_id, version_id, uso, origen_tipo, origen_id, "
        "respuestas, resultado, estado, respondido_por, created_at) VALUES (:i, :o, :p, :v, :u, :t, :oi, :r, NULL, "
        ":e, :rp, :a)"),
        {"i": eid, "o": org, "p": plantilla_id, "v": version_id, "u": uso, "t": origen_tipo, "oi": origen_id,
         "r": _dump(respuestas or {}), "e": estado, "rp": respondido_por, "a": _ahora()})
    return True


def _envio_de(bind, org, origen_tipo, origen_id):
    f = bind.execute(sa.text("SELECT version_id, respuestas FROM frm_envios WHERE organization_id = :o AND "
                             "origen_tipo = :t AND origen_id = :i"), {"o": org, "t": origen_tipo, "i": origen_id}).first()
    if f is None:
        return None, None
    return f[0], _j(f[1]) or {}


class _Versiones:
    """Versiones por (plantilla, contenido) para no crear dos iguales."""

    def __init__(self, bind):
        self.bind = bind
        self.hechas: dict = {}

    def de(self, org, plantilla_id, definicion, *, vigente: bool) -> str:
        k = (plantilla_id, _firma(definicion))
        if k not in self.hechas:
            self.hechas[k] = _version(self.bind, org, plantilla_id, definicion, vigente=vigente)
        return self.hechas[k]


# ── Comparaciones (forma canónica de cada módulo) ────────────────────────────

def _canon_pir(crit, preg, con_respuestas=True):
    c = [{"clave": x.get("clave"), "texto": x.get("texto") or "",
          **({"resultado": x.get("resultado") or None, "comentario": x.get("comentario") or ""} if con_respuestas else {})}
         for x in crit or [] if isinstance(x, dict)]
    p = [{"clave": x.get("clave"), "texto": x.get("texto") or "", **({"respuesta": x.get("respuesta") or ""}
                                                                     if con_respuestas else {})}
         for x in preg or [] if isinstance(x, dict)]
    return c, p


def _canon_acta(lista):
    return [{"item": x.get("item"), "ok": x.get("ok"), "note": x.get("note") if x.get("note") is not None else ""}
            for x in lista or [] if isinstance(x, dict) and x.get("item") is not None]


def _canon_campos(lista):
    salida = []
    for c in lista or []:
        if not isinstance(c, dict):
            continue
        d = {**c, "id": c.get("id", c.get("key", c.get("name"))), "type": c.get("type") or "text",
             "required": bool(c.get("required"))}
        salida.append({k: v for k, v in d.items() if v is not None and not (k == "visible_when" and not v)})
    return salida


def _canon_pregunta_desempeno(q):
    kind = q.get("kind")
    kind = getattr(kind, "value", kind)
    return {"id": q.get("id"), "key": q.get("key"), "label": q.get("label") or "", "hint": q.get("hint") or None,
            "kind": kind, "order": q.get("order") or 0, "required": bool(q.get("required")),
            "scale_min": q.get("scale_min"), "scale_max": q.get("scale_max")}


def _anotar(fallos: list, que: str, ident, esperado, obtenido) -> None:
    if esperado != obtenido:
        fallos.append(f"{que} {ident}: esperado {str(esperado)[:200]} / obtenido {str(obtenido)[:200]}")


# ── 1. Desempeño ─────────────────────────────────────────────────────────────

def migrar_desempeno(bind, informe: dict, fallos: list) -> None:
    if "review_cycles" not in _tablas(bind):
        return
    hay_preguntas = "review_questions" in _tablas(bind)
    hay_respuestas = "answers_json" in _columnas(bind, "performance_reviews")
    if not hay_preguntas and not hay_respuestas:
        return
    preguntas = _filas(bind, "SELECT * FROM review_questions") if hay_preguntas else []
    por_ciclo: dict = {}
    for q in preguntas:
        por_ciclo.setdefault(q["cycle_id"], []).append(dict(q))
    evals = _filas(bind, "SELECT id, organization_id, cycle_id, status, answers_json, reviewer_id FROM "
                         "performance_reviews") if hay_respuestas else []
    con_respuestas = {e["cycle_id"] for e in evals if _cargar(e["answers_json"], {})}
    ciclos = _filas(bind, "SELECT id, organization_id, name, status FROM review_cycles")
    versiones: dict = {}
    copiadas = {"plantillas": 0, "envios": 0, "ya_estaban": 0}
    for c in ciclos:
        if c["id"] not in por_ciclo and c["id"] not in con_respuestas:
            continue
        existia = bind.execute(sa.text("SELECT 1 FROM frm_plantillas WHERE id = :i"), {"i": c["id"]}).first()
        pid = _plantilla(bind, c["organization_id"], c["id"], f"desempeno_{c['id'].replace('-', '_').lower()}",
                         "desempeno", {"es": c["name"]})
        if existia is None:
            filas = sorted(por_ciclo.get(c["id"], []), key=lambda q: (q.get("order") or 0, q.get("label") or ""))
            usadas: set = set()
            pregs = [desempeno_pregunta({**_canon_pregunta_desempeno(q)}, usadas) for q in filas]
            definicion = {"secciones": [{"clave": "cuestionario", "titulos": dict(SECCIONES["desempeno"]),
                                         "preguntas": pregs}]}
            borrador = str(getattr(c["status"], "value", c["status"]) or "draft") == "draft"
            versiones[c["id"]] = _version(bind, c["organization_id"], pid, definicion, publicar=not borrador)
            copiadas["plantillas"] += 1
        else:
            v = bind.execute(sa.text("SELECT id FROM frm_versiones WHERE plantilla_id = :p ORDER BY numero DESC"),
                             {"p": pid}).first()
            versiones[c["id"]] = v[0] if v else None
    # Comprobación de las preguntas: de vuelta desde el motor, iguales.
    for cid, filas in por_ciclo.items():
        vid = versiones.get(cid)
        if vid is None:
            continue
        d = definicion_de(bind, vid)
        vuelta = {p["id"]: _canon_pregunta_desempeno(desempeno_desde_pregunta(p)) for p in preguntas_de(d)}
        for q in filas:
            _anotar(fallos, "review_questions", q["id"], _canon_pregunta_desempeno(q), vuelta.get(q["id"]))
    for e in evals:
        answers = _cargar(e["answers_json"], {})
        if not answers:
            continue
        vid = versiones.get(e["cycle_id"])
        d = definicion_de(bind, vid) if vid else {"secciones": []}
        estado = "enviado" if str(getattr(e["status"], "value", e["status"])) == "submitted" else "abierto"
        if not _envio(bind, e["organization_id"], "desempeno", "evaluacion_desempeno", e["id"],
                      e["cycle_id"] if vid else None, vid, desempeno_respuestas(d, answers), estado):
            copiadas["ya_estaban"] += 1
            continue
        copiadas["envios"] += 1
        _, resp = _envio_de(bind, e["organization_id"], "evaluacion_desempeno", e["id"])
        _anotar(fallos, "performance_reviews.answers_json", e["id"], answers, desempeno_desde_respuestas(d, resp))
    informe["desempeno"] = copiadas


# ── 2. PIR ───────────────────────────────────────────────────────────────────

def migrar_pir(bind, informe: dict, fallos: list) -> None:
    if "criterios" not in _columnas(bind, "pir_revisiones") and "criterios" not in _columnas(bind, "pir_plantillas"):
        return
    vers = _Versiones(bind)
    copiadas = {"plantillas": 0, "envios": 0, "ya_estaban": 0}
    vigentes: dict = {}
    firmas: dict = {}
    if "criterios" in _columnas(bind, "pir_plantillas"):
        for p in _filas(bind, "SELECT id, organization_id, nombre, ambito, criterios, preguntas FROM pir_plantillas"):
            crit = [{"clave": x.get("clave"), "texto": x.get("texto")} for x in _cargar(p["criterios"], []) if isinstance(x, dict)]
            preg = [{"clave": x.get("clave"), "texto": x.get("texto")} for x in _cargar(p["preguntas"], []) if isinstance(x, dict)]
            existia = bind.execute(sa.text("SELECT 1 FROM frm_plantillas WHERE id = :i"), {"i": p["id"]}).first()
            pid = _plantilla(bind, p["organization_id"], p["id"], f"pir_{p['id'].replace('-', '_').lower()}", "pir",
                             {"es": p["nombre"]})
            if existia is None:
                firmas[p["id"]] = _firma(pir_definicion(crit, preg))
                vid = vers.de(p["organization_id"], pid, pir_definicion(crit, preg), vigente=True)
                copiadas["plantillas"] += 1
            else:
                f = bind.execute(sa.text("SELECT v.id FROM frm_versiones v JOIN frm_plantillas p ON p.id = v.plantilla_id "
                                         "AND p.version_vigente = v.numero WHERE p.id = :p"), {"p": pid}).first()
                vid = f[0] if f else None
            vigentes[p["id"]] = vid
            if vid:
                c2, p2 = pir_desde_motor(definicion_de(bind, vid), con_respuestas=False)
                if existia is None:
                    _anotar(fallos, "pir_plantillas", p["id"], _canon_pir(crit, preg, False), _canon_pir(c2, p2, False))
    if "criterios" in _columnas(bind, "pir_revisiones"):
        for r in _filas(bind, "SELECT id, organization_id, origen_tipo, plantilla_id, estado, responsable_id, criterios, "
                              "preguntas FROM pir_revisiones"):
            crit = [x for x in _cargar(r["criterios"], []) if isinstance(x, dict)]
            preg = [x for x in _cargar(r["preguntas"], []) if isinstance(x, dict)]
            if not crit and not preg:
                continue
            definicion = pir_definicion([{"clave": x.get("clave"), "texto": x.get("texto")} for x in crit],
                                        [{"clave": x.get("clave"), "texto": x.get("texto")} for x in preg])
            plantilla_pir = r["plantilla_id"] if r["plantilla_id"] in vigentes else None
            if plantilla_pir:
                pid = plantilla_pir
            else:
                ambito = r["origen_tipo"] if r["origen_tipo"] in ("change", "project") else "change"
                pid = _plantilla(bind, r["organization_id"], None, f"pir_fabrica_{ambito}", "pir",
                                 dict(NOMBRES[f"pir_{ambito}"]))
            vid = vigentes.get(plantilla_pir) if plantilla_pir else None
            if not vid or firmas.get(plantilla_pir) != _firma(definicion):
                vid = vers.de(r["organization_id"], pid, definicion, vigente=False)
            d = definicion_de(bind, vid)
            estado = "enviado" if r["estado"] in ("enviado", "aprobado", "cerrado") else "abierto"
            if not _envio(bind, r["organization_id"], "pir", "pir_revision", r["id"], pid, vid,
                          pir_respuestas(d, crit, preg), estado):
                copiadas["ya_estaban"] += 1
                continue
            copiadas["envios"] += 1
            _, resp = _envio_de(bind, r["organization_id"], "pir_revision", r["id"])
            _anotar(fallos, "pir_revisiones", r["id"], _canon_pir(crit, preg), _canon_pir(*pir_desde_motor(d, resp)))
    informe["pir"] = copiadas


def _sin_ids(d: dict) -> dict:
    return {"secciones": [{**s, "preguntas": [{k: v for k, v in p.items() if k != "id"} for p in s["preguntas"]]}
                          for s in d.get("secciones") or []]}


# ── 3. Actas de ALM ──────────────────────────────────────────────────────────

def migrar_actas(bind, informe: dict, fallos: list) -> None:
    if "checklist" not in _columnas(bind, "alm_actas"):
        return
    vers = _Versiones(bind)
    copiadas = {"envios": 0, "ya_estaban": 0}
    for a in _filas(bind, "SELECT id, organization_id, status, checklist FROM alm_actas"):
        lista = [x for x in _cargar(a["checklist"], []) if isinstance(x, dict)]
        if not lista:
            continue
        if not a["organization_id"]:
            fallos.append(f"alm_actas {a['id']}: sin empresa")
            continue
        pid = _plantilla(bind, a["organization_id"], None, "acta_alm", "acta", dict(NOMBRES["acta"]))
        definicion = acta_definicion(lista)
        vid = vers.de(a["organization_id"], pid, definicion, vigente=True)
        d = definicion_de(bind, vid)
        if not _envio(bind, a["organization_id"], "acta", "acta_alm", a["id"], pid, vid, acta_respuestas(d, lista),
                      "enviado"):
            copiadas["ya_estaban"] += 1
            continue
        copiadas["envios"] += 1
        _, resp = _envio_de(bind, a["organization_id"], "acta_alm", a["id"])
        _anotar(fallos, "alm_actas.checklist", a["id"], _canon_acta(lista), _canon_acta(acta_desde_motor(d, resp)))
    informe["actas"] = copiadas


# ── 4. Formularios públicos ──────────────────────────────────────────────────

def migrar_publicos(bind, informe: dict, fallos: list) -> None:
    hay_def = "fields_config" in _columnas(bind, "public_forms")
    hay_resp = "extra_fields" in _columnas(bind, "public_form_submissions")
    if not hay_def and not hay_resp:
        return
    copiadas = {"plantillas": 0, "envios": 0, "ya_estaban": 0}
    versiones: dict = {}
    for f in _filas(bind, "SELECT id, organization_id, name, fields_config FROM public_forms") if hay_def else []:
        campos = [c for c in _cargar(f["fields_config"], []) if isinstance(c, dict)] \
            if isinstance(_cargar(f["fields_config"], []), list) else []
        if not campos:
            continue
        if not f["organization_id"]:
            fallos.append(f"public_forms {f['id']}: sin empresa")
            continue
        existia = bind.execute(sa.text("SELECT 1 FROM frm_plantillas WHERE id = :i"), {"i": f["id"]}).first()
        pid = _plantilla(bind, f["organization_id"], f["id"], f"publico_{f['id'].replace('-', '_').lower()}", "publico",
                         {"es": f["name"]})
        if existia is None:
            versiones[f["id"]] = _version(bind, f["organization_id"], pid, campos_definicion(campos, "publico"))
            copiadas["plantillas"] += 1
            _anotar(fallos, "public_forms.fields_config", f["id"], _canon_campos(campos),
                    _canon_campos(campos_desde_motor(definicion_de(bind, versiones[f["id"]]))))
        else:
            v = bind.execute(sa.text("SELECT id FROM frm_versiones WHERE plantilla_id = :p ORDER BY numero DESC"),
                             {"p": pid}).first()
            versiones[f["id"]] = v[0] if v else None
    for s in _filas(bind, "SELECT id, organization_id, form_id, extra_fields FROM public_form_submissions") if hay_resp else []:
        extra = _cargar(s["extra_fields"], {})
        if not isinstance(extra, dict) or not extra:
            continue
        if not s["organization_id"]:
            fallos.append(f"public_form_submissions {s['id']}: sin empresa")
            continue
        vid = versiones.get(s["form_id"])
        d = definicion_de(bind, vid) if vid else {"secciones": []}
        if not _envio(bind, s["organization_id"], "publico", "envio_publico", s["id"], s["form_id"] if vid else None,
                      vid, campos_respuestas(d, extra), "enviado"):
            copiadas["ya_estaban"] += 1
            continue
        copiadas["envios"] += 1
        _, resp = _envio_de(bind, s["organization_id"], "envio_publico", s["id"])
        _anotar(fallos, "public_form_submissions.extra_fields", s["id"], extra, campos_desde_respuestas(d, resp))
    informe["publicos"] = copiadas


# ── 5. Service Desk ──────────────────────────────────────────────────────────

def migrar_service_desk(bind, informe: dict, fallos: list) -> list:
    """Devuelve las filas de `app_settings` copiadas (se borran después de comprobar todo)."""
    copiadas = {"plantillas": 0, "envios": 0, "ya_estaban": 0, "sin_empresa": 0}
    versiones: dict = {}
    reescribir: list = []
    if "sd_dynamic_form_rules" in _tablas(bind):
        for f in _filas(bind, "SELECT id, organization_id, regla_json FROM sd_dynamic_form_rules"):
            regla = _cargar(f["regla_json"], {})
            if not isinstance(regla, dict):
                continue
            pid = _plantilla(bind, f["organization_id"], f["id"], f"service_desk_{f['id'].replace('-', '_').lower()}",
                             "service_desk", dict(NOMBRES["service_desk"]))
            if "fields" in regla:
                campos = [c for c in regla.get("fields") or [] if isinstance(c, dict)]
                vid = _version(bind, f["organization_id"], pid, campos_definicion(campos, "service_desk"))
                copiadas["plantillas"] += 1
                _anotar(fallos, "sd_dynamic_form_rules.fields", f["id"], _canon_campos(campos),
                        _canon_campos(campos_desde_motor(definicion_de(bind, vid))))
                reescribir.append((f["id"], {k: v for k, v in regla.items() if k != "fields"}))
            else:
                v = bind.execute(sa.text("SELECT id FROM frm_versiones WHERE plantilla_id = :p ORDER BY numero DESC"),
                                 {"p": pid}).first()
                vid = v[0] if v else None
            versiones[f["organization_id"]] = (pid, vid)
    borrar: list = []
    if "app_settings" in _tablas(bind) and "sd_tickets" in _tablas(bind):
        filas = _filas(bind, "SELECT id, key, organization_id, value FROM app_settings WHERE key LIKE :k",
                       k=PREFIJO_SD + "%")
        for a in filas:
            ticket_id = a["key"][len(PREFIJO_SD):]
            t = bind.execute(sa.text("SELECT organization_id FROM sd_tickets WHERE id = :i"), {"i": ticket_id}).first()
            org = a["organization_id"] or (t[0] if t else None)
            if t is None or not org:
                copiadas["sin_empresa"] += 1
                continue
            valores = _cargar(a["value"], {})
            if not isinstance(valores, dict):
                valores = {}
            pid, vid = versiones.get(org, (None, None))
            d = definicion_de(bind, vid) if vid else {"secciones": []}
            if _envio(bind, org, "service_desk", "ticket", ticket_id, pid if vid else None, vid,
                      campos_respuestas(d, valores), "enviado"):
                copiadas["envios"] += 1
                _, resp = _envio_de(bind, org, "ticket", ticket_id)
                _anotar(fallos, "app_settings." + PREFIJO_SD, ticket_id, valores, campos_desde_respuestas(d, resp))
            else:
                copiadas["ya_estaban"] += 1
            borrar.append(a["id"])
    informe["service_desk"] = copiadas
    return [("regla", reescribir), ("ajustes", borrar)]


# ── Retirar el origen (solo si TODO cuadró) ──────────────────────────────────

def _quitar_columnas(tabla: str, columnas: tuple) -> None:
    bind = op.get_bind()
    presentes = [c for c in columnas if c in _columnas(bind, tabla)]
    if not presentes:
        return
    with op.batch_alter_table(tabla) as b:
        for c in presentes:
            b.drop_column(c)   # destructiva: ver alembic/NAMING_CONVENTION.md


def migrar(bind) -> tuple[dict, list]:
    informe: dict = {}
    fallos: list = []
    if "frm_envios" not in _tablas(bind):
        return {"sin_motor": True}, []
    migrar_desempeno(bind, informe, fallos)
    migrar_pir(bind, informe, fallos)
    migrar_actas(bind, informe, fallos)
    migrar_publicos(bind, informe, fallos)
    pendiente = migrar_service_desk(bind, informe, fallos)
    if fallos:
        raise MigracionNoCuadra("242: la copia no cuadra; no se ha borrado nada. " + " | ".join(fallos[:20])
                                + (f" … y {len(fallos) - 20} más" if len(fallos) > 20 else ""))
    return informe, pendiente


def upgrade() -> None:
    bind = op.get_bind()
    informe, pendiente = migrar(bind)
    # Todo cuadró: ahora sí se retira el origen.
    for que, datos in pendiente:
        if que == "regla":
            for rid, regla in datos:
                bind.execute(sa.text("UPDATE sd_dynamic_form_rules SET regla_json = :r WHERE id = :i"),
                             {"r": json.dumps(regla, ensure_ascii=False), "i": rid})
        elif que == "ajustes":
            for aid in datos:
                bind.execute(sa.text("DELETE FROM app_settings WHERE id = :i"), {"i": aid})
    if "review_questions" in _tablas(bind):
        op.drop_table("review_questions")   # destructiva: ver alembic/NAMING_CONVENTION.md
    _quitar_columnas("performance_reviews", ("answers_json",))
    _quitar_columnas("pir_revisiones", ("criterios", "preguntas"))
    _quitar_columnas("pir_plantillas", ("criterios", "preguntas"))
    _quitar_columnas("alm_actas", ("checklist",))
    _quitar_columnas("public_forms", ("fields_config",))
    _quitar_columnas("public_form_submissions", ("extra_fields",))
    logger.info("242: formularios de los cinco módulos en el motor común: %s", informe)


# ── Deshacer ─────────────────────────────────────────────────────────────────

def _poner_columna(tabla: str, columna: sa.Column) -> None:
    bind = op.get_bind()
    if tabla in _tablas(bind) and columna.name not in _columnas(bind, tabla):
        op.add_column(tabla, columna)


def _envios(bind, origen_tipo):
    return _filas(bind, "SELECT * FROM frm_envios WHERE origen_tipo = :t", t=origen_tipo)


def downgrade() -> None:
    bind = op.get_bind()
    if "frm_envios" not in _tablas(bind):
        return
    fallos: list = []
    # Columnas y tabla de vuelta.
    _poner_columna("performance_reviews", sa.Column("answers_json", sa.JSON(), nullable=True))
    _poner_columna("pir_revisiones", sa.Column("criterios", sa.Text(), nullable=True))
    _poner_columna("pir_revisiones", sa.Column("preguntas", sa.Text(), nullable=True))
    _poner_columna("pir_plantillas", sa.Column("criterios", sa.Text(), nullable=True))
    _poner_columna("pir_plantillas", sa.Column("preguntas", sa.Text(), nullable=True))
    _poner_columna("alm_actas", sa.Column("checklist", sa.Text(), nullable=True))
    _poner_columna("public_forms", sa.Column("fields_config", sa.Text(), nullable=True))
    _poner_columna("public_form_submissions", sa.Column("extra_fields", sa.Text(), nullable=True))
    if "review_questions" not in _tablas(bind) and "review_cycles" in _tablas(bind):
        op.create_table(
            "review_questions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("cycle_id", sa.String(36), sa.ForeignKey("review_cycles.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("key", sa.String(80), nullable=False),
            sa.Column("label", sa.String(300), nullable=False),
            sa.Column("hint", sa.String(500), nullable=True),
            sa.Column("kind", sa.String(20), nullable=False),   # el modelo antiguo lo lee igual (valor de texto)
            sa.Column("order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("required", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("scale_min", sa.Integer(), nullable=True),
            sa.Column("scale_max", sa.Integer(), nullable=True),
        )
    # Desempeño: preguntas (mismos ids) y respuestas.
    for p in _filas(bind, "SELECT id, organization_id FROM frm_plantillas WHERE uso = 'desempeno'"):
        if bind.execute(sa.text("SELECT 1 FROM review_cycles WHERE id = :i"), {"i": p["id"]}).first() is None:
            continue
        v = bind.execute(sa.text("SELECT id FROM frm_versiones WHERE plantilla_id = :p ORDER BY numero DESC"),
                         {"p": p["id"]}).first()
        if v is None:
            continue
        for q in preguntas_de(definicion_de(bind, v[0])):
            d = desempeno_desde_pregunta(q)
            if bind.execute(sa.text("SELECT 1 FROM review_questions WHERE id = :i"), {"i": d["id"]}).first():
                continue
            bind.execute(sa.text(
                'INSERT INTO review_questions (id, organization_id, cycle_id, key, label, hint, kind, "order", required, '
                "scale_min, scale_max) VALUES (:i, :o, :c, :k, :l, :h, :kd, :n, :r, :mn, :mx)"),
                {"i": d["id"], "o": p["organization_id"], "c": p["id"], "k": d["key"], "l": (d["label"] or d["key"])[:300],
                 "h": d["hint"], "kd": d["kind"], "n": d["order"], "r": d["required"], "mn": d["scale_min"],
                 "mx": d["scale_max"]})
    for e in _envios(bind, "evaluacion_desempeno"):
        d = definicion_de(bind, e["version_id"]) if e["version_id"] else {"secciones": []}
        answers = desempeno_desde_respuestas(d, _j(e["respuestas"]) or {})
        bind.execute(sa.text("UPDATE performance_reviews SET answers_json = :a WHERE id = :i"),
                     {"a": json.dumps(answers, ensure_ascii=False), "i": e["origen_id"]})
    bind.execute(sa.text("UPDATE performance_reviews SET answers_json = '{}' WHERE answers_json IS NULL"))
    # PIR.
    for p in _filas(bind, "SELECT id FROM pir_plantillas") if "pir_plantillas" in _tablas(bind) else []:
        f = bind.execute(sa.text("SELECT v.id FROM frm_versiones v JOIN frm_plantillas p ON p.id = v.plantilla_id "
                                 "AND p.version_vigente = v.numero WHERE p.id = :p"), {"p": p["id"]}).first()
        if f is None:
            continue
        crit, preg = pir_desde_motor(definicion_de(bind, f[0]), con_respuestas=False)
        bind.execute(sa.text("UPDATE pir_plantillas SET criterios = :c, preguntas = :p WHERE id = :i"),
                     {"c": json.dumps(crit, ensure_ascii=False), "p": json.dumps(preg, ensure_ascii=False), "i": p["id"]})
    for e in _envios(bind, "pir_revision"):
        d = definicion_de(bind, e["version_id"]) if e["version_id"] else {"secciones": []}
        crit, preg = pir_desde_motor(d, _j(e["respuestas"]) or {})
        bind.execute(sa.text("UPDATE pir_revisiones SET criterios = :c, preguntas = :p WHERE id = :i"),
                     {"c": json.dumps(crit, ensure_ascii=False), "p": json.dumps(preg, ensure_ascii=False),
                      "i": e["origen_id"]})
    # Actas.
    for e in _envios(bind, "acta_alm"):
        d = definicion_de(bind, e["version_id"]) if e["version_id"] else {"secciones": []}
        bind.execute(sa.text("UPDATE alm_actas SET checklist = :c WHERE id = :i"),
                     {"c": json.dumps(acta_desde_motor(d, _j(e["respuestas"]) or {}), ensure_ascii=False),
                      "i": e["origen_id"]})
    # Públicos.
    for p in _filas(bind, "SELECT id FROM frm_plantillas WHERE uso = 'publico'"):
        v = bind.execute(sa.text("SELECT id FROM frm_versiones WHERE plantilla_id = :p ORDER BY numero DESC"),
                         {"p": p["id"]}).first()
        campos = campos_desde_motor(definicion_de(bind, v[0])) if v else []
        bind.execute(sa.text("UPDATE public_forms SET fields_config = :c WHERE id = :i"),
                     {"c": json.dumps(campos, ensure_ascii=False), "i": p["id"]})
    for e in _envios(bind, "envio_publico"):
        d = definicion_de(bind, e["version_id"]) if e["version_id"] else {"secciones": []}
        bind.execute(sa.text("UPDATE public_form_submissions SET extra_fields = :c WHERE id = :i"),
                     {"c": json.dumps(campos_desde_respuestas(d, _j(e["respuestas"]) or {}), ensure_ascii=False),
                      "i": e["origen_id"]})
    # Service Desk: los campos vuelven a `regla_json` y los valores a `app_settings`.
    for p in _filas(bind, "SELECT id FROM frm_plantillas WHERE uso = 'service_desk'"):
        fila = bind.execute(sa.text("SELECT regla_json FROM sd_dynamic_form_rules WHERE id = :i"), {"i": p["id"]}).first()
        v = bind.execute(sa.text("SELECT id FROM frm_versiones WHERE plantilla_id = :p ORDER BY numero DESC"),
                         {"p": p["id"]}).first()
        if fila is None or v is None:
            continue
        regla = _cargar(fila[0], {}) or {}
        regla["fields"] = campos_desde_motor(definicion_de(bind, v[0]))
        bind.execute(sa.text("UPDATE sd_dynamic_form_rules SET regla_json = :r WHERE id = :i"),
                     {"r": json.dumps(regla, ensure_ascii=False), "i": p["id"]})
    for e in _envios(bind, "ticket"):
        d = definicion_de(bind, e["version_id"]) if e["version_id"] else {"secciones": []}
        clave = PREFIJO_SD + e["origen_id"]
        valor = json.dumps(campos_desde_respuestas(d, _j(e["respuestas"]) or {}), ensure_ascii=False)
        if bind.execute(sa.text("SELECT 1 FROM app_settings WHERE key = :k AND organization_id = :o"),
                        {"k": clave, "o": e["organization_id"]}).first():
            bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE key = :k AND organization_id = :o"),
                         {"v": valor, "k": clave, "o": e["organization_id"]})
        else:
            cols = _columnas(bind, "app_settings")
            datos = {"key": clave, "organization_id": e["organization_id"], "value": valor,
                     "description": "Service Desk dynamic fields for ticket"}
            if "id" in cols:
                datos["id"] = str(uuid.uuid4())
            datos = {k: v for k, v in datos.items() if k in cols}
            bind.execute(sa.text(f"INSERT INTO app_settings ({', '.join(datos)}) VALUES "  # noqa: S608
                                 f"({', '.join(':' + k for k in datos)})"), datos)
    if fallos:
        raise MigracionNoCuadra("242 (deshacer): " + " | ".join(fallos[:20]))
    # El motor deja de tener estos cinco formularios.
    bind.execute(sa.text("DELETE FROM frm_envios"))
    for p in _filas(bind, "SELECT id FROM frm_plantillas WHERE uso IN ('pir', 'desempeno', 'acta', 'publico', "
                          "'service_desk')"):
        for v in _filas(bind, "SELECT id FROM frm_versiones WHERE plantilla_id = :p", p=p["id"]):
            bind.execute(sa.text("DELETE FROM frm_preguntas WHERE version_id = :v"), {"v": v["id"]})
            bind.execute(sa.text("DELETE FROM frm_secciones WHERE version_id = :v"), {"v": v["id"]})
        bind.execute(sa.text("DELETE FROM frm_versiones WHERE plantilla_id = :p"), {"p": p["id"]})
        bind.execute(sa.text("DELETE FROM frm_plantillas WHERE id = :p"), {"p": p["id"]})
    logger.info("242: deshecho; los cinco formularios vuelven a sus módulos")
