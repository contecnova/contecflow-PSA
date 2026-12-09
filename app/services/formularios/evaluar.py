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
import operator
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


def _igual_listas(a: list, b: list) -> bool:
    if len(a) != len(b):
        return False
    return all(igual(x, y) for x, y in zip(a, b, strict=True))


def _igual_dicts(a: dict, b: dict) -> bool:
    if sorted(a.keys()) != sorted(b.keys()):
        return False
    return all(igual(a[k], b[k]) for k in a)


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
        return _igual_listas(a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        return _igual_dicts(a, b)
    return False


def vacio(v: Any) -> bool:
    if v is None:
        return True
    if isinstance(v, str):
        return v.strip() == ""
    if isinstance(v, list):
        return len(v) == 0
    return False


# ── Combinadores y operadores de una condición ───────────────────────────────

def _todas(lista: Any, valor_de) -> bool:
    if not isinstance(lista, list):
        return False
    return all(cumple(c, valor_de) for c in lista)


def _alguna(lista: Any, valor_de) -> bool:
    if not isinstance(lista, list):
        return False
    return any(cumple(c, valor_de) for c in lista)


def _ninguna(cond: Any, valor_de) -> bool:
    return not cumple(cond, valor_de)


#: Combinador → cómo se evalúa (se buscan en el orden de `COMBINADORES`).
_COMBINAR = {"all": _todas, "any": _alguna, "not": _ninguna}


def _dentro(v: Any, x: Any) -> bool:
    return any(igual(v, y) for y in x)


def _op_not_equals(v: Any, x: Any) -> bool:
    return not igual(v, x)


def _op_in(v: Any, x: Any) -> bool:
    return isinstance(x, list) and _dentro(v, x)


def _op_not_in(v: Any, x: Any) -> bool:
    return isinstance(x, list) and not _dentro(v, x)


def _numerico(comparar):
    """Operador numérico: falso si alguno de los dos lados no es un número."""
    def regla(v: Any, x: Any) -> bool:
        return es_numero(v) and es_numero(x) and comparar(v, x)
    return regla


def _op_answered(v: Any, x: Any) -> bool:
    return isinstance(x, bool) and (not vacio(v)) == x


def _op_contains(v: Any, x: Any) -> bool:
    return isinstance(v, list) and any(igual(y, x) for y in v)


#: Operador → regla `(valor, referencia) -> bool` (se buscan en el orden de `OPERADORES`).
_REGLAS = {
    "equals": igual,
    "not_equals": _op_not_equals,
    "in": _op_in,
    "not_in": _op_not_in,
    "gt": _numerico(operator.gt),
    "gte": _numerico(operator.ge),
    "lt": _numerico(operator.lt),
    "lte": _numerico(operator.le),
    "answered": _op_answered,
    "contains": _op_contains,
}


def _cumple_regla(cond: dict, valor_de) -> bool:
    """Una regla `{"field": clave, operador: valor}`: manda el primer operador presente."""
    campo = cond.get("field")
    if not isinstance(campo, str):
        return False
    v = valor_de(campo)
    for op in OPERADORES:
        if op in cond:
            return _REGLAS[op](v, cond[op])
    return False


def cumple(cond: Any, valor_de) -> bool:
    """¿Se cumple la condición? `valor_de(clave)` da el valor visible de una pregunta (o None)."""
    if cond is None:
        return True
    if not isinstance(cond, dict):
        return False
    if len(cond) == 0:
        return True
    for comb in COMBINADORES:
        if comb in cond:
            return _COMBINAR[comb](cond[comb], valor_de)
    return _cumple_regla(cond, valor_de)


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


#: Calificación de un tipo sin puntos: el valor vale y no puntúa.
_SIN_PUNTOS = {"puntos": None, "posibles": None, "falla": False}


def _error(codigo: str) -> dict:
    return {"error": codigo}


def _sin_puntos() -> dict:
    return dict(_SIN_PUNTOS)


def _calificar_binaria(p: dict, v: Any, pm: float) -> dict:
    """`ok_nok_na` / `si_no_na` (la N/A ya viene apartada)."""
    bueno, malo = ("ok", "nok") if p.get("tipo") == "ok_nok_na" else ("si", "no")
    if v == bueno:
        return {"puntos": pm, "posibles": pm, "falla": False}
    if v == malo:
        return {"puntos": 0, "posibles": pm, "falla": True}
    return _error("valor_no_valido")


def _calificar_escala(p: dict, v: Any, pm: float) -> dict:
    if not es_numero(v):
        return _error("valor_no_valido")
    escala = p.get("escala") if isinstance(p.get("escala"), dict) else {}
    mn, mx = _num(escala.get("min"), 1), _num(escala.get("max"), 5)
    if v < mn or v > mx:
        return _error("fuera_de_rango")
    puntos = pm if mx <= mn else pm * (v - mn) / (mx - mn)
    return {"puntos": puntos, "posibles": pm, "falla": _fuera_de_tolerancia(p, v)}


def _calificar_opcion_unica(p: dict, v: Any, pm: float) -> dict:
    if not isinstance(v, str):
        return _error("valor_no_valido")
    o = _opcion(p, v)
    if o is None:
        return _error("opcion_desconocida")
    return {"puntos": _num(o.get("puntos"), 0), "posibles": pm, "falla": o.get("falla") is True}


def _calificar_opcion_multiple(p: dict, v: Any, pm: float) -> dict:
    if not isinstance(v, list):
        return _error("valor_no_valido")
    vistas: list = []
    puntos = 0
    falla = False
    for x in v:
        if not isinstance(x, str) or x in vistas:
            return _error("valor_no_valido")
        vistas.append(x)
        o = _opcion(p, x)
        if o is None:
            return _error("opcion_desconocida")
        puntos = puntos + _num(o.get("puntos"), 0)
        if o.get("falla") is True:
            falla = True
    if puntos > pm:
        puntos = pm
    if puntos < 0:
        puntos = 0
    return {"puntos": puntos, "posibles": pm, "falla": falla}


def _calificar_numero(p: dict, v: Any, pm: float) -> dict:
    if not es_numero(v):
        return _error("valor_no_valido")
    falla = _fuera_de_tolerancia(p, v)
    if es_numero(p.get("tolerancia_min")) or es_numero(p.get("tolerancia_max")):
        return {"puntos": 0 if falla else pm, "posibles": pm, "falla": falla}
    return _sin_puntos()


def _contar_muestras(v: list) -> Optional[tuple]:
    """(ok, nok, índices fallados) de un muestreo; None si alguna muestra no es ok/nok/na."""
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
            return None
    return ok, nok, falladas


def _calificar_muestreo(p: dict, v: Any, pm: float) -> dict:
    n = p.get("muestras")
    n = n if es_numero(n) and n >= 1 else 1
    if not isinstance(v, list):
        return _error("valor_no_valido")
    if len(v) != n:
        return _error("muestras_incompletas")
    cuenta = _contar_muestras(v)
    if cuenta is None:
        return _error("valor_no_valido")
    ok, nok, falladas = cuenta
    if ok + nok == 0:
        return {"puntos": None, "posibles": None, "falla": False, "na": True, "muestras_falladas": []}
    return {"puntos": pm * ok / (ok + nok), "posibles": pm, "falla": nok > 0, "muestras_falladas": falladas}


def _calificar_texto(p: dict, v: Any, pm: float) -> dict:
    return _sin_puntos() if isinstance(v, str) else _error("valor_no_valido")


def _calificar_fecha(p: dict, v: Any, pm: float) -> dict:
    if not isinstance(v, str) or not _FECHA.match(v):
        return _error("valor_no_valido")
    return _sin_puntos()


def _calificar_archivos(p: dict, v: Any, pm: float) -> dict:
    """`foto` / `adjunto` / `firma`: una referencia o una lista de referencias (texto)."""
    if isinstance(v, str):
        return _sin_puntos()
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        return _sin_puntos()
    return _error("valor_no_valido")


def _calificar_ubicacion(p: dict, v: Any, pm: float) -> dict:
    if (isinstance(v, dict) and es_numero(v.get("lat")) and es_numero(v.get("lon"))
            and -90 <= v["lat"] <= 90 and -180 <= v["lon"] <= 180):
        return _sin_puntos()
    return _error("valor_no_valido")


#: Tipo de pregunta → cómo se califica un valor respondido.
_CALIFICADORES = {
    "ok_nok_na": _calificar_binaria, "si_no_na": _calificar_binaria,
    "escala": _calificar_escala,
    "opcion_unica": _calificar_opcion_unica,
    "opcion_multiple": _calificar_opcion_multiple,
    "numero": _calificar_numero,
    "muestreo": _calificar_muestreo,
    "texto_corto": _calificar_texto, "texto_largo": _calificar_texto, "codigo": _calificar_texto,
    "usuario": _calificar_texto,
    "fecha": _calificar_fecha,
    "foto": _calificar_archivos, "adjunto": _calificar_archivos, "firma": _calificar_archivos,
    "ubicacion": _calificar_ubicacion,
}


def _calificar(p: dict, v: Any) -> dict:
    """Puntos, posibles y falla de un valor respondido (no N/A). `error` si el valor no vale."""
    tipo = p.get("tipo")
    pm = _puntos_max(p)
    calificador = _CALIFICADORES.get(tipo) if isinstance(tipo, str) else None
    if calificador is None:
        return _error("tipo_desconocido")
    return calificador(p, v, pm)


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


def _fuera_de_nivel(p: dict, nivel: Any) -> bool:
    """¿La pregunta se oculta en este nivel LPA? (solo si hay nivel y la pregunta lista los suyos)."""
    if not es_numero(nivel):
        return False
    niveles = p.get("niveles_lpa")
    return isinstance(niveles, list) and len(niveles) > 0 and nivel not in niveles


def _evidencia_falta(p: dict, r: dict, falla: bool) -> bool:
    """¿Falta la evidencia que la pregunta exige (siempre, o solo si falla)?"""
    evidencia = p.get("evidencia") or "ninguna"
    if evidencia == "ninguna" or not (p.get("evidencia_solo_si_falla") is False or falla):
        return False
    if evidencia == "comentario":
        return vacio(r.get("comentario")) or not isinstance(r.get("comentario"), str)
    return not (es_numero(r.get("evidencias")) and r["evidencias"] >= 1)


def _hallazgo(p: dict, s: dict, clave: Any, muestras: list) -> dict:
    """Hallazgo propuesto por una respuesta que falla (crítica → `nc_mayor` si no se clasificó)."""
    critica = p.get("critica") is True
    clasif = p.get("clasificacion_hallazgo")
    if not isinstance(clasif, str) or clasif == "":
        clasif = "nc_mayor" if critica else "nc_menor"
    return {"pregunta": clave, "seccion": s.get("clave"), "clasificacion": clasif,
            "critica": critica, "muestras": muestras}


class _Evaluacion:
    """Estado de una evaluación: la visibilidad (con memoria y corte de ciclos) y los totales."""

    def __init__(self, secciones: list, respuestas: dict, opciones: dict):
        self.respuestas = respuestas
        self.nivel = opciones.get("nivel_lpa")
        self.contexto = opciones.get("contexto") if isinstance(opciones.get("contexto"), dict) else {}
        self.preguntas: dict = {}      # clave -> pregunta
        self.seccion_de: dict = {}     # clave de pregunta -> sección
        for s in secciones:
            for p in (s.get("preguntas") or []):
                self.preguntas[p.get("clave")] = p
                self.seccion_de[p.get("clave")] = s
        self.vis_pregunta: dict = {}
        self.vis_seccion: dict = {}
        self.en_curso: set = set()
        self.salida_preguntas: dict = {}
        self.salida_secciones: dict = {}
        self.hallazgos: list = []
        self.critica_fallada = False
        self.errores_total = 0
        self.respondidas, self.total = 0, 0
        self.obtenidos_t, self.posibles_t = 0.0, 0.0

    # ── Visibilidad ──────────────────────────────────────────────────────────
    def valor_visible(self, clave: str) -> Any:
        if clave not in self.preguntas:
            return self.contexto.get(clave)
        if not self.visible(clave):
            return None
        return _bruto(self.respuestas, clave)

    def seccion_visible(self, s: dict) -> bool:
        k = "s:" + str(s.get("clave"))
        if k in self.vis_seccion:
            return self.vis_seccion[k]
        if k in self.en_curso:
            return False
        self.en_curso.add(k)
        r = cumple(s.get("visible_si"), self.valor_visible)
        self.en_curso.discard(k)
        self.vis_seccion[k] = r
        return r

    def visible(self, clave: str) -> bool:
        if clave in self.vis_pregunta:
            return self.vis_pregunta[clave]
        k = "p:" + clave
        if k in self.en_curso:
            return False
        self.en_curso.add(k)
        p = self.preguntas[clave]
        r = self.seccion_visible(self.seccion_de[clave])
        if r and _fuera_de_nivel(p, self.nivel):
            r = False
        if r:
            r = cumple(p.get("visible_si"), self.valor_visible)
        self.en_curso.discard(k)
        self.vis_pregunta[clave] = r
        return r

    # ── Preguntas y secciones ────────────────────────────────────────────────
    def _calificada(self, p: dict, s: dict, clave: Any, r: dict, v: Any, e: dict) -> Optional[tuple]:
        """Califica un valor respondido (no N/A) sobre `e`; da (obtenidos, posibles) ya pesados si puntúa."""
        c = _calificar(p, v)
        if "error" in c:
            e["errores"].append(c["error"])
            return None
        if c.get("na") is True:
            e["na"] = True
            return None
        e["falla"] = c["falla"]
        e["muestras_falladas"] = c.get("muestras_falladas") or []
        puntuado = None
        if c["posibles"] is not None and c["posibles"] > 0:
            peso = _num(p.get("peso"), 1)
            e["puntos"] = c["puntos"]
            e["puntos_max"] = c["posibles"]
            puntuado = (c["puntos"] * peso, c["posibles"] * peso)
        if _evidencia_falta(p, r, e["falla"]):
            e["errores"].append("evidencia_falta")
        if e["falla"]:
            hallazgo = _hallazgo(p, s, clave, e["muestras_falladas"])
            if hallazgo["critica"]:
                self.critica_fallada = True
            self.hallazgos.append(hallazgo)
        return puntuado

    def pregunta(self, p: dict, s: dict) -> Optional[tuple]:
        """Evalúa una pregunta y la deja en la salida; da (obtenidos, posibles) pesados si puntúa."""
        clave = p.get("clave")
        tipo = p.get("tipo")
        vis = self.visible(clave)
        e = {"visible": vis, "obligatoria": False, "respondida": False, "na": False, "puntos": None,
             "puntos_max": None, "falla": False, "errores": [], "muestras_falladas": []}
        self.salida_preguntas[clave] = e
        if not vis or tipo == "instruccion":
            return None
        self.total = self.total + 1
        r = _respuesta(self.respuestas, clave) or {}
        v = r.get("valor")
        na = r.get("na") is True or (tipo in ("ok_nok_na", "si_no_na") and v == "na")
        respondida = na or not vacio(v)
        obligatoria = p.get("obligatoria") is not False or cumple_si(p.get("obligatoria_si"), self.valor_visible)
        e["obligatoria"] = obligatoria
        e["respondida"] = respondida
        e["na"] = na
        if respondida:
            self.respondidas = self.respondidas + 1
        if na and p.get("permite_na") is False:
            e["errores"].append("na_no_permitida")
        puntuado = None
        if not respondida:
            if obligatoria:
                e["errores"].append("falta")
        elif not na:
            puntuado = self._calificada(p, s, clave, r, v, e)
        self.errores_total = self.errores_total + len(e["errores"])
        return puntuado

    def seccion(self, s: dict) -> None:
        sv = self.seccion_visible(s)
        obt_s, pos_s = 0.0, 0.0
        for p in (s.get("preguntas") or []):
            puntuado = self.pregunta(p, s)
            if puntuado is not None:
                obt_s = obt_s + puntuado[0]
                pos_s = pos_s + puntuado[1]
        peso_s = _num(s.get("peso"), 1)
        if sv:
            self.obtenidos_t = self.obtenidos_t + obt_s * peso_s
            self.posibles_t = self.posibles_t + pos_s * peso_s
        self.salida_secciones[s.get("clave")] = {
            "visible": sv, "obtenidos": redondear(obt_s), "posibles": redondear(pos_s),
            "nota": redondear(100 * obt_s / pos_s) if pos_s > 0 else None}

    def resultado(self, opciones: dict) -> dict:
        nota = redondear(100 * self.obtenidos_t / self.posibles_t) if self.posibles_t > 0 else None
        return {
            "preguntas": self.salida_preguntas,
            "secciones": self.salida_secciones,
            "nota": nota,
            "obtenidos": redondear(self.obtenidos_t),
            "posibles": redondear(self.posibles_t),
            "critica_fallada": self.critica_fallada,
            "semaforo": _semaforo(nota, self.critica_fallada, opciones),
            "errores": self.errores_total,
            "completa": self.errores_total == 0,
            "progreso": {"respondidas": self.respondidas, "total": self.total},
            "hallazgos_propuestos": self.hallazgos,
        }


def evaluar(definicion: dict, respuestas: Optional[dict] = None, opciones: Optional[dict] = None) -> dict:
    """Evalúa el formulario con estas respuestas (ver el docstring del módulo)."""
    respuestas = respuestas if isinstance(respuestas, dict) else {}
    opciones = opciones if isinstance(opciones, dict) else {}
    secciones = definicion.get("secciones") if isinstance(definicion, dict) else None
    secciones = secciones if isinstance(secciones, list) else []
    ev = _Evaluacion(secciones, respuestas, opciones)
    for s in secciones:
        ev.seccion(s)
    return ev.resultado(opciones)


def cumple_si(cond: Any, valor_de) -> bool:
    """`obligatoria_si`: sin condición no obliga (a diferencia de `visible_si`, que sin condición muestra)."""
    if cond is None:
        return False
    if isinstance(cond, dict) and len(cond) == 0:
        return False
    return cumple(cond, valor_de)
