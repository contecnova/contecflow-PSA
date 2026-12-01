"""Evaluación de un formulario (F1, docs/AUDITORIAS.md §10): UNA lógica con su gemela en TypeScript.

La gemela es `frontend/src/lib/formularios/evaluar.ts`: misma estructura, mismos nombres y
mismo orden de operaciones (también el de las sumas, para que la coma flotante dé lo mismo).
Los dos lados pasan los MISMOS casos, leídos de un fichero común
(`app/data/formularios/casos_de_paridad.json`): `tests/test_formularios_f1.py` y
`frontend/src/lib/formularios/evaluar.test.ts`. Quien cambie una cosa aquí la cambia allí y
añade el caso al fichero común.

Entradas:

- `definicion`: el contenido de una versión tal como lo da `esquema.contenido()`
  (`{"secciones": [{clave, peso, visible_si, preguntas: [{clave, tipo, ...}]}]}`).
- `respuestas`: `{clave_pregunta: {"valor": …, "na": bool, "comentario": str, "evidencias": int}}`.
  Un valor que no sea un objeto se toma como `{"valor": valor}`.
- `opciones`: `{"umbral_verde": 85, "umbral_ambar": 70, "nivel_lpa": n, "contexto": {campo: valor}}`
  (todas opcionales). `contexto` (F7, 30-11-2026): valores de FUERA del formulario a los que pueden
  referirse las condiciones (p. ej. el tipo y el impacto del ticket en los campos dinámicos del
  Service Desk). Una clave que es pregunta usa siempre la respuesta; si no, la del contexto.

Lógica (dialecto único, la misma forma que `visible_when` del Service Desk):
`{"field": clave, "equals" | "not_equals" | "in" | "not_in" | "gt" | "gte" | "lt" | "lte" |
"answered" | "contains": valor}`, combinadas con `{"all": [...]}`, `{"any": [...]}` y
`{"not": {...}}`. Una pregunta oculta (por su condición, la de su sección o el nivel LPA) no
cuenta: ni es obligatoria, ni puntúa, y su valor es «sin responder» para las demás.

Nota = Σ(puntos × peso) / Σ(puntos posibles × peso) × 100 de lo aplicable (N/A fuera), por
sección y total (cada sección pesa su `peso`). Una pregunta crítica que falla pone el semáforo
en rojo aunque la nota sea alta. Cada respuesta que falla propone un hallazgo.
"""
from __future__ import annotations

import math
import re
from typing import Any, Optional

#: Operadores de una regla, en el orden en que se buscan en el objeto.
OPERADORES = ("equals", "not_equals", "in", "not_in", "gt", "gte", "lt", "lte", "answered", "contains")
#: Combinadores, en el orden en que se buscan.
COMBINADORES = ("all", "any", "not")
#: Tipos que se puntúan (con los demás solo se valida el valor).
PUNTUABLES = ("ok_nok_na", "si_no_na", "escala", "opcion_unica", "opcion_multiple", "numero", "muestreo")
UMBRAL_VERDE = 85.0
UMBRAL_AMBAR = 70.0
_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def redondear(x: float) -> float:
    """Dos decimales, igual en Python y en TypeScript (`Math.floor(x * 100 + 0.5) / 100`)."""
    return math.floor(x * 100 + 0.5) / 100


def es_numero(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def igual(a: Any, b: Any) -> bool:
    """Igualdad estricta de valores JSON (un booleano no es un número, como en TypeScript)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if es_numero(a) and es_numero(b):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        for i in range(len(a)):
            if not igual(a[i], b[i]):
                return False
        return True
    if isinstance(a, dict) and isinstance(b, dict):
        if sorted(a.keys()) != sorted(b.keys()):
            return False
        for k in a:
            if not igual(a[k], b[k]):
                return False
        return True
    return False


def vacio(v: Any) -> bool:
    if v is None:
        return True
    if isinstance(v, str):
        return v.strip() == ""
    if isinstance(v, list):
        return len(v) == 0
    return False


def cumple(cond: Any, valor_de) -> bool:
    """¿Se cumple la condición? `valor_de(clave)` da el valor visible de una pregunta (o None)."""
    if cond is None:
        return True
    if not isinstance(cond, dict):
        return False
    if len(cond) == 0:
        return True
    if "all" in cond:
        lista = cond["all"]
        if not isinstance(lista, list):
            return False
        for c in lista:
            if not cumple(c, valor_de):
                return False
        return True
    if "any" in cond:
        lista = cond["any"]
        if not isinstance(lista, list):
            return False
        for c in lista:
            if cumple(c, valor_de):
                return True
        return False
    if "not" in cond:
        return not cumple(cond["not"], valor_de)
    campo = cond.get("field")
    if not isinstance(campo, str):
        return False
    v = valor_de(campo)
    for op in OPERADORES:
        if op not in cond:
            continue
        x = cond[op]
        if op == "equals":
            return igual(v, x)
        if op == "not_equals":
            return not igual(v, x)
        if op == "in" or op == "not_in":
            if not isinstance(x, list):
                return False
            dentro = False
            for y in x:
                if igual(v, y):
                    dentro = True
                    break
            return dentro if op == "in" else not dentro
        if op in ("gt", "gte", "lt", "lte"):
            if not es_numero(v) or not es_numero(x):
                return False
            if op == "gt":
                return v > x
            if op == "gte":
                return v >= x
            if op == "lt":
                return v < x
            return v <= x
        if op == "answered":
            if not isinstance(x, bool):
                return False
            return (not vacio(v)) == x
        if op == "contains":
            if not isinstance(v, list):
                return False
            for y in v:
                if igual(y, x):
                    return True
            return False
    return False


def _respuesta(respuestas: dict, clave: str) -> Optional[dict]:
    r = respuestas.get(clave) if isinstance(respuestas, dict) else None
    if r is None:
        return None
    if isinstance(r, dict):
        return r
    return {"valor": r}


def _bruto(respuestas: dict, clave: str) -> Any:
    """Valor de la respuesta tal cual (N/A = "na"; sin responder = None)."""
    r = _respuesta(respuestas, clave)
    if r is None:
        return None
    if r.get("na") is True:
        return "na"
    v = r.get("valor")
    return v


def _num(v: Any, defecto: float) -> float:
    return v if es_numero(v) else defecto


def _opciones(p: dict) -> list:
    o = p.get("opciones")
    return o if isinstance(o, list) else []


def _opcion(p: dict, clave: Any) -> Optional[dict]:
    for o in _opciones(p):
        if isinstance(o, dict) and o.get("clave") == clave:
            return o
    return None


def _puntos_max(p: dict) -> float:
    """Puntos posibles de una pregunta (sin el peso)."""
    pm = p.get("puntos_max")
    if es_numero(pm):
        return pm
    tipo = p.get("tipo")
    if tipo == "opcion_unica":
        mejor = 0
        for o in _opciones(p):
            if isinstance(o, dict) and es_numero(o.get("puntos")) and o["puntos"] > mejor:
                mejor = o["puntos"]
        return mejor
    if tipo == "opcion_multiple":
        total = 0
        for o in _opciones(p):
            if isinstance(o, dict) and es_numero(o.get("puntos")) and o["puntos"] > 0:
                total = total + o["puntos"]
        return total
    return 1


def _fuera_de_tolerancia(p: dict, v: float) -> bool:
    tmin, tmax = p.get("tolerancia_min"), p.get("tolerancia_max")
    if es_numero(tmin) and v < tmin:
        return True
    if es_numero(tmax) and v > tmax:
        return True
    return False


def _calificar(p: dict, v: Any) -> dict:
    """Puntos, posibles y falla de un valor respondido (no N/A). `error` si el valor no vale."""
    tipo = p.get("tipo")
    pm = _puntos_max(p)
    if tipo == "ok_nok_na" or tipo == "si_no_na":
        bueno, malo = ("ok", "nok") if tipo == "ok_nok_na" else ("si", "no")
        if v == bueno:
            return {"puntos": pm, "posibles": pm, "falla": False}
        if v == malo:
            return {"puntos": 0, "posibles": pm, "falla": True}
        return {"error": "valor_no_valido"}
    if tipo == "escala":
        if not es_numero(v):
            return {"error": "valor_no_valido"}
        escala = p.get("escala") if isinstance(p.get("escala"), dict) else {}
        mn, mx = _num(escala.get("min"), 1), _num(escala.get("max"), 5)
        if v < mn or v > mx:
            return {"error": "fuera_de_rango"}
        puntos = pm if mx <= mn else pm * (v - mn) / (mx - mn)
        return {"puntos": puntos, "posibles": pm, "falla": _fuera_de_tolerancia(p, v)}
    if tipo == "opcion_unica":
        if not isinstance(v, str):
            return {"error": "valor_no_valido"}
        o = _opcion(p, v)
        if o is None:
            return {"error": "opcion_desconocida"}
        return {"puntos": _num(o.get("puntos"), 0), "posibles": pm, "falla": o.get("falla") is True}
    if tipo == "opcion_multiple":
        if not isinstance(v, list):
            return {"error": "valor_no_valido"}
        vistas: list = []
        puntos = 0
        falla = False
        for x in v:
            if not isinstance(x, str) or x in vistas:
                return {"error": "valor_no_valido"}
            vistas.append(x)
            o = _opcion(p, x)
            if o is None:
                return {"error": "opcion_desconocida"}
            puntos = puntos + _num(o.get("puntos"), 0)
            if o.get("falla") is True:
                falla = True
        if puntos > pm:
            puntos = pm
        if puntos < 0:
            puntos = 0
        return {"puntos": puntos, "posibles": pm, "falla": falla}
    if tipo == "numero":
        if not es_numero(v):
            return {"error": "valor_no_valido"}
        falla = _fuera_de_tolerancia(p, v)
        if es_numero(p.get("tolerancia_min")) or es_numero(p.get("tolerancia_max")):
            return {"puntos": 0 if falla else pm, "posibles": pm, "falla": falla}
        return {"puntos": None, "posibles": None, "falla": False}
    if tipo == "muestreo":
        n = p.get("muestras")
        n = n if es_numero(n) and n >= 1 else 1
        if not isinstance(v, list):
            return {"error": "valor_no_valido"}
        if len(v) != n:
            return {"error": "muestras_incompletas"}
        ok, nok = 0, 0
        falladas: list = []
        for i in range(len(v)):
            m = v[i]
            if m == "ok":
                ok = ok + 1
            elif m == "nok":
                nok = nok + 1
                falladas.append(i)
            elif m != "na":
                return {"error": "valor_no_valido"}
        if ok + nok == 0:
            return {"puntos": None, "posibles": None, "falla": False, "na": True, "muestras_falladas": []}
        return {"puntos": pm * ok / (ok + nok), "posibles": pm, "falla": nok > 0, "muestras_falladas": falladas}
    if tipo in ("texto_corto", "texto_largo", "codigo", "usuario"):
        if not isinstance(v, str):
            return {"error": "valor_no_valido"}
        return {"puntos": None, "posibles": None, "falla": False}
    if tipo == "fecha":
        if not isinstance(v, str) or not _FECHA.match(v):
            return {"error": "valor_no_valido"}
        return {"puntos": None, "posibles": None, "falla": False}
    if tipo in ("foto", "adjunto", "firma"):
        if isinstance(v, str):
            return {"puntos": None, "posibles": None, "falla": False}
        if isinstance(v, list):
            for x in v:
                if not isinstance(x, str):
                    return {"error": "valor_no_valido"}
            return {"puntos": None, "posibles": None, "falla": False}
        return {"error": "valor_no_valido"}
    if tipo == "ubicacion":
        if (isinstance(v, dict) and es_numero(v.get("lat")) and es_numero(v.get("lon"))
                and -90 <= v["lat"] <= 90 and -180 <= v["lon"] <= 180):
            return {"puntos": None, "posibles": None, "falla": False}
        return {"error": "valor_no_valido"}
    return {"error": "tipo_desconocido"}


def _semaforo(nota: Optional[float], critica: bool, opciones: dict) -> Optional[str]:
    if critica:
        return "rojo"
    if nota is None:
        return None
    verde = _num(opciones.get("umbral_verde"), UMBRAL_VERDE)
    ambar = _num(opciones.get("umbral_ambar"), UMBRAL_AMBAR)
    if nota >= verde:
        return "verde"
    if nota >= ambar:
        return "ambar"
    return "rojo"


def evaluar(definicion: dict, respuestas: Optional[dict] = None, opciones: Optional[dict] = None) -> dict:
    """Evalúa el formulario con estas respuestas (ver el docstring del módulo)."""
    respuestas = respuestas if isinstance(respuestas, dict) else {}
    opciones = opciones if isinstance(opciones, dict) else {}
    secciones = definicion.get("secciones") if isinstance(definicion, dict) else None
    secciones = secciones if isinstance(secciones, list) else []
    nivel = opciones.get("nivel_lpa")
    contexto = opciones.get("contexto") if isinstance(opciones.get("contexto"), dict) else {}

    preguntas: dict = {}      # clave -> pregunta
    seccion_de: dict = {}     # clave de pregunta -> sección
    for s in secciones:
        for p in (s.get("preguntas") or []):
            preguntas[p.get("clave")] = p
            seccion_de[p.get("clave")] = s

    vis_pregunta: dict = {}
    vis_seccion: dict = {}
    en_curso: set = set()

    def valor_visible(clave: str) -> Any:
        if clave not in preguntas:
            return contexto.get(clave)
        if not visible(clave):
            return None
        return _bruto(respuestas, clave)

    def seccion_visible(s: dict) -> bool:
        k = "s:" + str(s.get("clave"))
        if k in vis_seccion:
            return vis_seccion[k]
        if k in en_curso:
            return False
        en_curso.add(k)
        r = cumple(s.get("visible_si"), valor_visible)
        en_curso.discard(k)
        vis_seccion[k] = r
        return r

    def visible(clave: str) -> bool:
        if clave in vis_pregunta:
            return vis_pregunta[clave]
        k = "p:" + clave
        if k in en_curso:
            return False
        en_curso.add(k)
        p = preguntas[clave]
        r = seccion_visible(seccion_de[clave])
        if r and es_numero(nivel):
            niveles = p.get("niveles_lpa")
            if isinstance(niveles, list) and len(niveles) > 0 and nivel not in niveles:
                r = False
        if r:
            r = cumple(p.get("visible_si"), valor_visible)
        en_curso.discard(k)
        vis_pregunta[clave] = r
        return r

    salida_preguntas: dict = {}
    salida_secciones: dict = {}
    hallazgos: list = []
    critica_fallada = False
    errores_total = 0
    respondidas, total = 0, 0
    obtenidos_t, posibles_t = 0.0, 0.0

    for s in secciones:
        sv = seccion_visible(s)
        obt_s, pos_s = 0.0, 0.0
        for p in (s.get("preguntas") or []):
            clave = p.get("clave")
            tipo = p.get("tipo")
            vis = visible(clave)
            e = {"visible": vis, "obligatoria": False, "respondida": False, "na": False, "puntos": None,
                 "puntos_max": None, "falla": False, "errores": [], "muestras_falladas": []}
            salida_preguntas[clave] = e
            if not vis or tipo == "instruccion":
                continue
            total = total + 1
            r = _respuesta(respuestas, clave) or {}
            v = r.get("valor")
            na = r.get("na") is True or (tipo in ("ok_nok_na", "si_no_na") and v == "na")
            respondida = na or not vacio(v)
            obligatoria = p.get("obligatoria") is not False or cumple_si(p.get("obligatoria_si"), valor_visible)
            e["obligatoria"] = obligatoria
            e["respondida"] = respondida
            e["na"] = na
            if respondida:
                respondidas = respondidas + 1
            if na and p.get("permite_na") is False:
                e["errores"].append("na_no_permitida")
            if not respondida:
                if obligatoria:
                    e["errores"].append("falta")
            elif not na:
                c = _calificar(p, v)
                if "error" in c:
                    e["errores"].append(c["error"])
                elif c.get("na") is True:
                    e["na"] = True
                else:
                    e["falla"] = c["falla"]
                    e["muestras_falladas"] = c.get("muestras_falladas") or []
                    if c["posibles"] is not None and c["posibles"] > 0:
                        peso = _num(p.get("peso"), 1)
                        e["puntos"] = c["puntos"]
                        e["puntos_max"] = c["posibles"]
                        obt_s = obt_s + c["puntos"] * peso
                        pos_s = pos_s + c["posibles"] * peso
                    evidencia = p.get("evidencia") or "ninguna"
                    if evidencia != "ninguna" and (p.get("evidencia_solo_si_falla") is False or e["falla"]):
                        if evidencia == "comentario":
                            if vacio(r.get("comentario")) or not isinstance(r.get("comentario"), str):
                                e["errores"].append("evidencia_falta")
                        elif not (es_numero(r.get("evidencias")) and r["evidencias"] >= 1):
                            e["errores"].append("evidencia_falta")
                    if e["falla"]:
                        critica = p.get("critica") is True
                        if critica:
                            critica_fallada = True
                        clasif = p.get("clasificacion_hallazgo")
                        if not isinstance(clasif, str) or clasif == "":
                            clasif = "nc_mayor" if critica else "nc_menor"
                        hallazgos.append({"pregunta": clave, "seccion": s.get("clave"), "clasificacion": clasif,
                                          "critica": critica, "muestras": e["muestras_falladas"]})
            errores_total = errores_total + len(e["errores"])
        peso_s = _num(s.get("peso"), 1)
        if sv:
            obtenidos_t = obtenidos_t + obt_s * peso_s
            posibles_t = posibles_t + pos_s * peso_s
        salida_secciones[s.get("clave")] = {
            "visible": sv, "obtenidos": redondear(obt_s), "posibles": redondear(pos_s),
            "nota": redondear(100 * obt_s / pos_s) if pos_s > 0 else None}

    nota = redondear(100 * obtenidos_t / posibles_t) if posibles_t > 0 else None
    return {
        "preguntas": salida_preguntas,
        "secciones": salida_secciones,
        "nota": nota,
        "obtenidos": redondear(obtenidos_t),
        "posibles": redondear(posibles_t),
        "critica_fallada": critica_fallada,
        "semaforo": _semaforo(nota, critica_fallada, opciones),
        "errores": errores_total,
        "completa": errores_total == 0,
        "progreso": {"respondidas": respondidas, "total": total},
        "hallazgos_propuestos": hallazgos,
    }


def cumple_si(cond: Any, valor_de) -> bool:
    """`obligatoria_si`: sin condición no obliga (a diferencia de `visible_si`, que sin condición muestra)."""
    if cond is None:
        return False
    if isinstance(cond, dict) and len(cond) == 0:
        return False
    return cumple(cond, valor_de)
