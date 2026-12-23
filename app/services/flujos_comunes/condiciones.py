"""UN lenguaje de condiciones para todos los flujos (FLUJOS_EN_BPM.md, fase P2; decisión D4).

**La forma común es el árbol del motor de políticas** (`politicas/condiciones.py`), el único
con traza explicable, tipos, tablas de referencia y lógica de tres valores (verdadero, falso,
«no se pudo evaluar»):

    grupo      = {"tipo": "grupo", "op": "and" | "or", "negar": bool, "hijos": [nodo, …]}
    condición  = {"tipo": "condicion", "campo": clave, "operador": op, "valor": v, "valor2": v,
                  "referencia": ref,
                  # opcionales, para contextos SIN dominio tipado (flujos, reglas, diseñador):
                  "como": "numero" | "texto" | "booleano" | "fecha" | "nulo",   # tipo del valor
                  "modo": "normalizado" | "exacto" | "minusculas",            # cómo se compara un texto
                  "si_falta": True | False | "indeterminado",                 # resultado si el campo no tiene valor
                  "ruta": True}                                               # `a.b.c` es una ruta, no una clave
    constante  = {"tipo": "constante", "valor": True | False}

Con un dominio de políticas registrado (gastos, ausencias…) se evalúa EXACTAMENTE como hasta
ahora (`politicas.condiciones.Evaluador`, sin tocar). Sin dominio (el contexto de una regla, de
un flujo o de un nodo del diseñador) el tipo sale de `como` o, si no está, del valor esperado
(número → número, sí/no → booleano, lista → pertenencia, nada → nulo, lo demás → texto).

Operadores del lenguaje: los de políticas (`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `between`, `in`,
`not_in`, `contains`, `not_contains`, `empty`, `not_empty`, `pct_over`, `weekday_in`,
`weekday_not_in`, `overlaps`, `not_overlaps`) más los que traían los motores y políticas no tenía:
`starts_with` (diseñador del SD), `truthy`/`falsy` («sí»: true, 1, yes, si, sí; BPMN y demanda) y
`tiene_valor`/`no_tiene_valor` (verdad de Python: el «¿tiene valor este campo?» del diseñador y el
`policy_exceeded` de aprobaciones).

**Formas antiguas (decisión D4: se leen, no se reescriben).** Los editores siguen guardando su
forma; cada motor la pasa por su adaptador (`desde_*`) y evalúa con este módulo. Los adaptadores
conservan la semántica de cada motor (texto exacto donde se comparaba `str(a) == str(b)`, «falta
el campo → no se cumple» donde era así…). Las pocas diferencias de borde que quedan, a favor del
lenguaje común, están en FLUJOS_EN_BPM.md §6.2 y en `tests/test_flujos_comunes_paridad.py`.

Nunca se evalúa código: los textos (BPMN, expresiones del diseñador) se leen con expresiones
regulares a una lista cerrada de operadores.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from app.services.politicas.condiciones import Evaluador, Indeterminado, _fecha, _norm_texto

#: Valores que cuentan como «sí» (`truthy`/`falsy`). Los textos se comparan en minúsculas y sin espacios.
VERDADES = frozenset({"true", "1", "yes", "si", "sí"})

#: `si_falta` que deja la condición sin decidir (la decide quien llama, p. ej. «pide la firma»).
INDETERMINADO = "indeterminado"

#: Operadores que añade el lenguaje común a los de políticas.
OPERADORES_COMUNES = ("starts_with", "truthy", "falsy", "tiene_valor", "no_tiene_valor")

#: Todos los operadores que entiende una condición sin dominio.
OPERADORES = ("eq", "ne", "gt", "gte", "lt", "lte", "between", "in", "not_in", "contains", "not_contains",
              "empty", "not_empty") + OPERADORES_COMUNES

#: Operadores que se cumplen cuando el campo NO tiene valor (regla por defecto sin `si_falta`).
_SE_CUMPLEN_SIN_VALOR = frozenset({"ne", "not_in", "not_contains"})

_ORDEN = {"gt": lambda a, b: a > b, "gte": lambda a, b: a >= b, "lt": lambda a, b: a < b,
          "lte": lambda a, b: a <= b, "eq": lambda a, b: a == b, "ne": lambda a, b: a != b}


# ── Ayudas de valor ──────────────────────────────────────────────────────────

def es_verdad(v: Any) -> bool:
    """¿Es «sí»? `True`, 1 o un texto de `VERDADES` (sin mayúsculas ni espacios)."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v == 1
    if isinstance(v, str):
        return v.strip().lower() in VERDADES
    return False


def vacio(v: Any) -> bool:
    """Sin valor: nada, texto en blanco o lista vacía (la regla de la demanda y de políticas)."""
    return v is None or (isinstance(v, str) and not v.strip()) or v == []


def _es_numero(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _numero(v: Any) -> float:
    # Un sí/no vale 1 o 0, como en `float(True)` (lo que hacían las reglas, los flujos y BPMN).
    try:
        n = float(v)
    except (TypeError, ValueError):
        raise Indeterminado(f"«{v}» no es un número") from None
    if math.isnan(n):
        raise Indeterminado("no es un número")
    return n


def _texto(v: Any, modo: str) -> str:
    if modo == "exacto":
        return str(v)
    if modo == "minusculas":
        return str(v).lower()
    return _norm_texto(v)


def resolver(ctx: dict, clave: str, ruta: bool = False) -> Any:
    """El valor de `clave` en el contexto; con `ruta`, `a.b.c` recorre diccionarios u objetos."""
    if not ruta:
        return (ctx or {}).get(clave)
    actual: Any = ctx
    for parte in str(clave).split("."):
        actual = actual.get(parte) if isinstance(actual, dict) else getattr(actual, parte, None)
        if actual is None:
            return None
    return actual


def tipo_de(valor: Any, como: Optional[str] = None) -> str:
    """El tipo con el que se compara: `como` si lo dice la condición; si no, el del valor esperado."""
    if como:
        return como
    if isinstance(valor, bool):
        return "booleano"
    if _es_numero(valor):
        return "numero"
    if isinstance(valor, (list, tuple, set)):
        return "lista"
    if valor is None:
        return "nulo"
    return "texto"


# ── Comparación sin dominio ──────────────────────────────────────────────────

#: Operadores que solo miran el valor real (sin valor de comparación).
_UNARIOS = ("empty", "not_empty", "truthy", "falsy", "tiene_valor", "no_tiene_valor")


def _comparar_unario(op: str, real: Any) -> bool:
    if op in ("empty", "not_empty"):
        r = vacio(real)
        return r if op == "empty" else not r
    if op in ("truthy", "falsy"):
        r = es_verdad(real)
        return r if op == "truthy" else not r
    r = bool(real)
    return r if op == "tiene_valor" else not r


def _comparar_con_nulo(op: str, real: Any) -> bool:
    if op == "eq":
        return real is None
    if op == "ne":
        return real is not None
    raise Indeterminado(f"el operador {op} necesita un valor")


def _comparar_pertenencia(op: str, real: Any, valor: Any, como: Optional[str], modo: str) -> bool:
    if op not in ("in", "not_in", "eq", "ne"):
        raise Indeterminado(f"el operador {op} no vale para una lista")
    opciones = list(valor) if isinstance(valor, (list, tuple, set)) else [valor]
    dentro = _pertenece(real, opciones, como, modo)
    return dentro if op in ("in", "eq") else not dentro


def _comparar_numeros(op: str, real: Any, valor: Any, valor2: Any) -> bool:
    b = _numero(valor)
    try:
        a = _numero(real)
    except Indeterminado:
        # Lo que no es un número no es IGUAL a un número: «distinto» se cumple, el resto no se decide.
        if op == "eq":
            return False
        if op == "ne":
            return True
        raise
    if op == "between":
        return b <= a <= _numero(valor2)
    if op not in _ORDEN:
        raise Indeterminado(f"el operador {op} no vale para un número")
    return _ORDEN[op](a, b)


def _comparar_booleanos(op: str, real: Any, valor: Any) -> bool:
    a = es_verdad(real)
    b = valor if isinstance(valor, bool) else es_verdad(valor)
    if op not in _ORDEN:
        raise Indeterminado(f"el operador {op} no vale para un sí/no")
    return _ORDEN[op](int(a), int(b))


def _comparar_fechas(op: str, real: Any, valor: Any, valor2: Any) -> bool:
    a, b = _fecha(real), _fecha(valor)
    if a is None or b is None:
        raise Indeterminado("fecha sin valor")
    if op == "between":
        c = _fecha(valor2)
        if c is None:
            raise Indeterminado("fecha sin valor")
        return b <= a <= c
    if op not in _ORDEN:
        raise Indeterminado(f"el operador {op} no vale para una fecha")
    return _ORDEN[op](a, b)


def _comparar_varios_textos(op: str, real: Any, valor: Any, modo: str) -> bool:
    # Un campo con varios valores: «es» / «contiene» = alguno coincide; «no es» = ninguno.
    reales = {_texto(x, modo) for x in real}
    hay = _texto(valor, modo) in reales
    if op in ("eq", "contains"):
        return hay
    if op in ("ne", "not_contains"):
        return not hay
    raise Indeterminado(f"el operador {op} no vale para una lista")


def _comparar_textos(op: str, real: Any, valor: Any, valor2: Any, modo: str) -> bool:
    # Texto (y cualquier otro valor, comparado como texto).
    if isinstance(real, (list, tuple, set)):
        return _comparar_varios_textos(op, real, valor, modo)
    a, b = _texto(real, modo), _texto(valor, modo)
    if op == "contains":
        return b in a
    if op == "not_contains":
        return b not in a
    if op == "starts_with":
        return a.startswith(b)
    if op == "between":
        return b <= a <= _texto(valor2, modo)
    if op not in _ORDEN:
        raise Indeterminado(f"operador desconocido: {op}")
    return _ORDEN[op](a, b)


def comparar_libre(op: str, real: Any, valor: Any = None, valor2: Any = None, *,
                   como: Optional[str] = None, modo: str = "normalizado") -> bool:
    """Una comparación de un contexto sin dominio. Lanza `Indeterminado` si no se puede decidir."""
    if op in _UNARIOS:
        return _comparar_unario(op, real)
    tipo = tipo_de(valor, como)
    if tipo == "nulo":
        return _comparar_con_nulo(op, real)
    if op in ("in", "not_in") or tipo == "lista":
        return _comparar_pertenencia(op, real, valor, como, modo)
    if tipo == "numero":
        return _comparar_numeros(op, real, valor, valor2)
    if tipo == "booleano":
        return _comparar_booleanos(op, real, valor)
    if tipo == "fecha":
        return _comparar_fechas(op, real, valor, valor2)
    return _comparar_textos(op, real, valor, valor2, modo)


def _pertenece(real: Any, opciones: list, como: Optional[str], modo: str) -> bool:
    reales = list(real) if isinstance(real, (list, tuple, set)) else [real]
    numericas = como == "numero" or (como is None and opciones and all(_es_numero(x) for x in opciones))
    if numericas:
        objetivo = set()
        for x in opciones:
            try:
                objetivo.add(_numero(x))
            except Indeterminado:
                continue
        for r in reales:
            try:
                if _numero(r) in objetivo:
                    return True
            except Indeterminado:
                continue
        return False
    objetivo_t = {_texto(x, modo) for x in opciones}
    return any(_texto(r, modo) in objetivo_t for r in reales if r is not None)


# ── Evaluador común ──────────────────────────────────────────────────────────

@dataclass(frozen=True)
class _CampoLibre:
    clave: str
    etiqueta: str
    tipo: str = "libre"
    ops: tuple = OPERADORES
    categoria_de_tabla: bool = False
    opciones: tuple = ()


@dataclass
class DominioLibre:
    """El «dominio» de un contexto sin catálogo: cualquier clave es un campo."""
    clave: str = "libre"
    campos: list = field(default_factory=list)

    def campo(self, clave: str) -> _CampoLibre:
        return _CampoLibre(clave=clave, etiqueta=clave)


_ATRIBUTOS_LIBRES = ("como", "modo", "si_falta", "ruta")


class EvaluadorComun(Evaluador):
    """El evaluador de políticas, extendido a contextos sin dominio y a las constantes."""

    def __init__(self, db=None, dominio=None, tablas: Optional[dict] = None):
        super().__init__(db, dominio if dominio is not None else DominioLibre(), tablas)

    def _condicion(self, c: dict, ctx: dict, traza: list) -> Optional[bool]:
        if c.get("tipo") == "constante":
            r = bool(c.get("valor"))
            traza.append({"campo": None, "etiqueta": None, "operador": "constante", "esperado": r,
                          "esperado2": None, "real": None, "cumple": r, "nota": c.get("nota")})
            return r
        libre = isinstance(self.dominio, DominioLibre) or any(k in c for k in _ATRIBUTOS_LIBRES)
        if not libre:
            # Un dominio de políticas: su evaluador, sin cambiar nada.
            return super()._condicion(c, ctx, traza)
        return self._condicion_libre(c, ctx, traza)

    def _condicion_libre(self, c: dict, ctx: dict, traza: list) -> Optional[bool]:
        clave = c.get("campo") or ""
        op = c.get("operador") or "eq"
        paso = {"campo": clave, "etiqueta": clave, "operador": op, "esperado": c.get("valor"),
                "esperado2": c.get("valor2"), "real": None, "cumple": None, "nota": None}
        traza.append(paso)
        real = resolver(ctx, clave, bool(c.get("ruta")))
        paso["real"] = real if isinstance(real, (str, int, float, bool, list, dict)) or real is None else str(real)
        sin_valor_importa = op in ("empty", "not_empty", "truthy", "falsy", "tiene_valor", "no_tiene_valor") \
            or tipo_de(c.get("valor"), c.get("como")) == "nulo"
        if real is None and not sin_valor_importa:
            if "si_falta" in c:
                r: Optional[bool] = None if c["si_falta"] == INDETERMINADO else bool(c["si_falta"])
            else:
                r = op in _SE_CUMPLEN_SIN_VALOR
            paso["nota"] = "sin valor"
            paso["cumple"] = r
            return r
        try:
            r = comparar_libre(op, real, c.get("valor"), c.get("valor2"), como=c.get("como"),
                               modo=c.get("modo") or "normalizado")
        except Indeterminado as exc:
            paso["nota"] = str(exc)
            r = None
        except (TypeError, ValueError) as exc:
            paso["nota"] = f"no comparable: {exc}"
            r = None
        paso["cumple"] = r
        return r


def evaluar(arbol: Optional[dict], ctx: dict, *, dominio=None, db=None,
            tablas: Optional[dict] = None) -> tuple[Optional[bool], list]:
    """(resultado de tres valores, traza) de un árbol común. Sin árbol: verdadero."""
    traza: list = []
    r = EvaluadorComun(db, dominio, tablas).evaluar(arbol, ctx or {}, traza)
    return r, traza


def cumple(arbol: Optional[dict], ctx: dict, **kw) -> bool:
    """¿Se cumple? Lo indeterminado NO se cumple (los motores lo trataban así salvo aprobaciones)."""
    return evaluar(arbol, ctx, **kw)[0] is True


# ── Constructores ────────────────────────────────────────────────────────────

def grupo(op: str, hijos: list, negar: bool = False) -> dict:
    return {"tipo": "grupo", "op": op, "negar": negar, "hijos": hijos}


def constante(valor: bool, nota: Optional[str] = None) -> dict:
    nodo = {"tipo": "constante", "valor": bool(valor)}
    if nota:
        nodo["nota"] = nota
    return nodo


def condicion(campo: str, operador: str, valor: Any = None, **extra) -> dict:
    nodo = {"tipo": "condicion", "campo": campo, "operador": operador, "valor": valor}
    nodo.update({k: v for k, v in extra.items() if v is not None})
    return nodo


# ── Adaptadores de las formas antiguas (se leen, no se reescriben) ───────────

# M1 · BPMN: texto `variable op valor` con and/or (y `${…}`, `&&`, `||`).
_COMPARACION_BPMN = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*(==|!=|>=|<=|>|<)\s*(.+?)\s*$")
_OP_BPMN = {"==": "eq", "!=": "ne", ">": "gt", "<": "lt", ">=": "gte", "<=": "lte"}


def valor_bpmn(texto: str):
    """Literal de una condición BPMN: texto entre comillas, true/false o número (None si no se lee)."""
    t = texto.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
        return t[1:-1]
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    try:
        return float(t)
    except ValueError:
        return None


def leer_texto_bpmn(texto: str) -> Optional[list]:
    """[[(variable, op, valor)]] (O de Y) o None si no se puede leer."""
    t = (texto or "").strip()
    if t.startswith("${") and t.endswith("}"):
        t = t[2:-1]
    t = t.replace("&&", " and ").replace("||", " or ")
    grupos = []
    for parte_or in re.split(r"\s+or\s+", t):
        ands = []
        for parte in re.split(r"\s+and\s+", parte_or):
            m = _COMPARACION_BPMN.match(parte)
            if not m or valor_bpmn(m.group(3)) is None:
                return None
            ands.append((m.group(1), m.group(2), valor_bpmn(m.group(3))))
        grupos.append(ands)
    return grupos


def desde_texto_bpmn(texto: Optional[str]) -> dict:
    """M1. La variable que falta no cumple nada (tampoco `!=`); el tipo lo da el literal."""
    grupos = leer_texto_bpmn(texto or "")
    if grupos is None:
        return constante(False, "condición BPMN ilegible")
    ors = []
    for ands in grupos:
        hijos = []
        for var, op, esperado in ands:
            como = "booleano" if isinstance(esperado, bool) else "numero" if isinstance(esperado, float) else "texto"
            hijos.append(condicion(var, _OP_BPMN[op], esperado, como=como, modo="exacto", si_falta=False))
        ors.append(grupo("and", hijos))
    return grupo("or", ors)


# M3 · reglas de automatización: {field, operator, value} o {match, conditions: […]}.
_OP_REGLA = {"equals": ("eq", "texto", "exacto"), "not_equals": ("ne", "texto", "exacto"),
             "greater_than": ("gt", "numero", None), "less_than": ("lt", "numero", None),
             "contains": ("contains", "texto", "minusculas")}


def desde_automatizacion(cond: Optional[dict]) -> Optional[dict]:
    """M3 (y la rama condicional). Sin condición: None (se cumple). Lo mal formado no se cumple."""
    if not cond:
        return None
    if "conditions" in cond or "match" in cond:
        hijas = cond.get("conditions")
        if not isinstance(hijas, list) or not hijas:
            return constante(False, "grupo vacío")
        match = cond.get("match", "all")
        if match not in ("all", "any"):
            return constante(False, f"match desconocido: {match}")
        hijos = [desde_automatizacion(h) if isinstance(h, dict) and h else constante(False, "condición vacía")
                 for h in hijas]
        return grupo("and" if match == "all" else "or", [h if h is not None else constante(True) for h in hijos])
    op, como, modo = _OP_REGLA.get(cond.get("operator", "equals"), (None, None, None))
    if op is None:
        return constante(False, f"operador desconocido: {cond.get('operator')}")
    return condicion(cond.get("field") or "", op, cond.get("value"), como=como, modo=modo, si_falta=False)


# M4 · paso `condition` de un flujo de automatización: {field, operator, value}.
_OP_PASO = {"equals": ("eq", "texto"), "not_equals": ("ne", "texto"),
            "greater_than": ("gt", "numero"), "less_than": ("lt", "numero")}


def desde_paso_de_flujo(config: dict) -> dict:
    """M4. Mismos operadores que las reglas, sin `contains`; el valor que falta en un número es 0."""
    op, como = _OP_PASO.get((config or {}).get("operator", "equals"), (None, None))
    if op is None:
        return constante(False, f"operador desconocido: {(config or {}).get('operator')}")
    valor = config.get("value")
    if como == "numero":
        valor = valor or 0
    return condicion(config.get("field") or "", op, valor, como=como, modo="exacto")


# M5 · diseñador del Service Desk: texto `campo OP valor` (nueve operadores) o `campo` solo.
_EXPR_SD = re.compile(
    r"""^\s*
        (?P<lhs>[A-Za-z_][\w.]*)\s*
        (?P<op>==|!=|<=|>=|<|>|in|contains|startswith)\s*
        (?P<rhs>.+?)\s*$""",
    re.VERBOSE | re.IGNORECASE,
)
_OP_SD = {"==": "eq", "!=": "ne", "<": "lt", "<=": "lte", ">": "gt", ">=": "gte", "in": "in",
          "contains": "contains", "startswith": "starts_with"}


def _partir_csv(s: str) -> list[str]:
    """Separa por comas respetando las comillas."""
    out, buf, en_texto, comilla = [], [], False, ""
    for ch in s:
        if en_texto:
            buf.append(ch)
            if ch == comilla:
                en_texto = False
        elif ch in "'\"":
            en_texto, comilla = True, ch
            buf.append(ch)
        elif ch == ",":
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        out.append("".join(buf).strip())
    return out


def literal_sd(s: str):
    """Literal del diseñador: lista `[..]`/`(..)`, texto entre comillas, número, true/false/null o texto libre."""
    s = s.strip()
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
        dentro = s[1:-1]
        return [literal_sd(p) for p in _partir_csv(dentro)] if dentro else []
    if (s.startswith("'") and s.endswith("'")) or (s.startswith('"') and s.endswith('"')):
        return s[1:-1]
    try:
        return float(s) if "." in s else int(s)
    except ValueError:  # motivo: valor no valido: se ignora
        pass
    bajo = s.lower()
    if bajo == "true":
        return True
    if bajo == "false":
        return False
    if bajo in ("null", "none"):
        return None
    return s


def desde_expresion_sd(expr: Optional[str]) -> Optional[dict]:
    """M5. Vacía: None (se cumple). Sin operador: «¿tiene valor este campo?». Operador raro: no se cumple."""
    if not expr or not expr.strip():
        return None
    m = _EXPR_SD.match(expr)
    if not m:
        return condicion(expr.strip(), "tiene_valor", ruta=True)
    op = _OP_SD.get(m.group("op").lower())
    if op is None:
        return constante(False, f"operador desconocido: {m.group('op')}")
    valor = literal_sd(m.group("rhs"))
    como = None
    if op in ("contains", "starts_with"):
        como = "texto"
    elif op == "in":
        como = None
    # Sin valor en el contexto: `!=` se cumple y lo demás no (la regla por defecto, como `lhs is not None`).
    return condicion(m.group("lhs"), op, valor, como=como, modo="exacto", ruta=True)


# M6 · demanda: {field, op, value} y la puerta {match: any|all, conditions: […]}.
def desde_demanda(cond: dict) -> dict:
    """M6. `eq`/`ne`/`in` comparan texto exacto; `gt`… números; `true`/`false` y `empty`/`not_empty`."""
    op = cond.get("op") or "eq"
    campo = cond.get("field") or ""
    esperado = cond.get("value")
    if op in ("empty", "not_empty"):
        return condicion(campo, op)
    if op in ("true", "false"):
        return condicion(campo, "truthy" if op == "true" else "falsy")
    if op == "in":
        opciones = esperado if isinstance(esperado, list) else [x.strip() for x in str(esperado or "").split(",")]
        return condicion(campo, "in", opciones, como="texto", modo="exacto")
    if op in ("gt", "gte", "lt", "lte"):
        return condicion(campo, op, esperado, como="numero", si_falta=False)
    if esperado is None:
        # Sin valor esperado se comparaba con «None»: se cumple si el campo NO tiene valor (`eq`).
        return condicion(campo, "ne" if op == "ne" else "eq", None)
    # `str(actual) == str(esperado)`: texto exacto.
    return condicion(campo, "ne" if op == "ne" else "eq", esperado, como="texto", modo="exacto")


def desde_puerta_demanda(puerta: dict) -> Optional[dict]:
    """La puerta de una fase: None si no tiene condiciones (la demanda la da por no cumplida)."""
    conds = [c for c in ((puerta or {}).get("conditions") or []) if isinstance(c, dict) and c.get("field")]
    if not conds:
        return None
    return grupo("and" if (puerta.get("match") or "any") == "all" else "or", [desde_demanda(c) for c in conds])


# M2 · aprobaciones: {"amount_gt": …, "department": …} (disparo de flujo y reglas/pasos).
#: Claves que entiende la auto-aprobación y la condición de paso (las que declara
#: `schemas.approvals.AutoApprovalRuleConditions`; lo vigila `tests/test_auto_approval.py`).
CLAVES_DE_REGLA_DE_APROBACION = ("amount_lt", "amount_gt", "department", "category")

def _hijos_de_disparo(conds: dict) -> list:
    """Elección de flujo: categoría, departamento, política superada, proyecto y cotas del importe."""
    hijos: list = []
    for clave in ("category", "department"):
        if conds.get(clave):
            hijos.append(condicion(clave, "eq", conds[clave], como="texto", modo="exacto", si_falta=False))
    if conds.get("policy_exceeded") is not None:
        hijos.append(condicion("policy_exceeded",
                               "tiene_valor" if bool(conds["policy_exceeded"]) else "no_tiene_valor"))
    if conds.get("project_id"):
        hijos.append(condicion("project_id", "eq", conds["project_id"], como="texto", modo="exacto",
                               si_falta=False))
    for clave, op in (("amount_gt", "gt"), ("amount_gte", "gte"), ("amount_lt", "lt"), ("amount_lte", "lte")):
        if conds.get(clave) is not None:
            hijos.append(condicion("amount", op, conds[clave], como="numero"))
    return hijos


def _hijos_de_paso(conds: dict) -> list:
    """Auto-aprobación y condición de paso: el importe que falta queda INDETERMINADO."""
    hijos: list = []
    for clave, op in (("amount_lt", "lt"), ("amount_gt", "gt")):
        if clave in conds:
            hijos.append(condicion("amount", op, conds[clave], como="numero", si_falta=INDETERMINADO))
    for clave in ("department", "category"):
        if clave in conds:
            hijos.append(condicion(clave, "eq", conds[clave], como="texto", modo="exacto",
                                   si_falta=conds[clave] is None))
    return hijos


def desde_aprobacion(conds: Optional[dict], *, disparo: bool) -> Optional[dict]:
    """M2. `disparo=True`: la elección de flujo (`_matches_conditions`, con más claves y el importe
    que falta como 0, lo pone quien llama). `disparo=False`: auto-aprobación y condición de paso
    (`amount_lt`/`amount_gt` y las igualdades; el importe que falta queda INDETERMINADO y quien llama
    decide hacia dónde falla)."""
    if not conds or not isinstance(conds, dict):
        return None
    hijos = _hijos_de_disparo(conds) if disparo else _hijos_de_paso(conds)
    return grupo("and", hijos) if hijos else None


# M7 · Certificaciones: `aplica_si` de las plantillas (Auditorías F7, 30-11-2026; docs/CERTIFICACIONES.md).
# `<parametro> <op> <literal>` unidas con `and`/`or` sin paréntesis (`and` antes que `or`); operadores
# `==`, `!=`, `>`, `>=`, `<`, `<=`, `in`; literales `true`, `false`, enteros, `'texto'` y listas.
# Era el séptimo lenguaje de condiciones (`certificaciones/expresiones.py`, que ahora solo adapta).

_COMPARACION_CERT = re.compile(
    r"^\s*(?P<p>[A-Za-z_][A-Za-z0-9_]*)\s*(?P<op>==|!=|>=|<=|>|<|\bin\b)\s*(?P<lit>.+?)\s*$")
_OP_CERT = {"==": "eq", "!=": "ne", ">": "gt", ">=": "gte", "<": "lt", "<=": "lte", "in": "in"}


class ExpresionNoValida(ValueError):
    """Una expresión `aplica_si` que no se puede leer."""


def _literal_cert(texto: str) -> Any:
    t = texto.strip()
    if t == "true":
        return True
    if t == "false":
        return False
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
        return t[1:-1]
    if t.startswith("[") and t.endswith("]"):
        dentro = t[1:-1].strip()
        return [_literal_cert(x) for x in _partir_lista_cert(dentro)] if dentro else []
    raise ExpresionNoValida(f"literal no válido: {texto}")


def _partir_lista_cert(texto: str) -> list:
    partes, actual, comilla = [], "", None
    for ch in texto:
        if comilla:
            actual += ch
            if ch == comilla:
                comilla = None
        elif ch in "'\"":
            comilla = ch
            actual += ch
        elif ch == ",":
            partes.append(actual)
            actual = ""
        else:
            actual += ch
    partes.append(actual)
    return [x for x in (y.strip() for y in partes) if x]


def _partir_cert(texto: str, palabra: str) -> list:
    """Parte por `and`/`or` fuera de comillas y corchetes."""
    partes, actual, comilla, nivel, i = [], "", None, 0, 0
    patron = f" {palabra} "
    while i < len(texto):
        ch = texto[i]
        if comilla:
            if ch == comilla:
                comilla = None
        elif ch in "'\"":
            comilla = ch
        elif ch == "[":
            nivel += 1
        elif ch == "]":
            nivel -= 1
        elif nivel == 0 and texto.startswith(patron, i):
            partes.append(actual)
            actual = ""
            i += len(patron)
            continue
        actual += ch
        i += 1
    partes.append(actual)
    return partes


def leer_aplica_si(expr: str) -> list:
    """Forma normal disyuntiva `[[(parametro, op, literal), …and…], …or…]`; `ExpresionNoValida` si no se lee."""
    if not isinstance(expr, str) or not expr.strip():
        raise ExpresionNoValida("expresión vacía")
    salida = []
    for disyuncion in _partir_cert(f" {expr.strip()} ", "or"):
        conj = []
        for parte in _partir_cert(f" {disyuncion.strip()} ", "and"):
            m = _COMPARACION_CERT.match(parte)
            if not m:
                raise ExpresionNoValida(f"comparación no válida: {parte.strip()}")
            op = m.group("op").strip()
            if op not in _OP_CERT:
                raise ExpresionNoValida(f"operador no válido: {op}")
            lit = _literal_cert(m.group("lit"))
            if op == "in" and not isinstance(lit, list):
                raise ExpresionNoValida("`in` necesita una lista")
            conj.append((m.group("p"), op, lit))
        salida.append(conj)
    return salida


def _como_cert(lit: Any) -> Optional[str]:
    if isinstance(lit, bool):
        return "booleano"
    if isinstance(lit, int):
        return "numero"
    if isinstance(lit, str):
        return "texto"
    return None


def desde_aplica_si(expr: Optional[str]) -> Optional[dict]:
    """M7. Vacía: None (aplica). Texto exacto; un parámetro que falta no cumple salvo `!=` (como antes).
    `ExpresionNoValida` si no se lee (las plantillas se validan al cargarlas)."""
    if expr is None or (isinstance(expr, str) and not expr.strip()):
        return None
    ramas = []
    for conj in leer_aplica_si(expr):
        hijos = [condicion(p, _OP_CERT[op], lit, como=_como_cert(lit), modo="exacto") for p, op, lit in conj]
        ramas.append(grupo("and", hijos))
    return ramas[0] if len(ramas) == 1 else grupo("or", ramas)


#: Las formas de condición que el núcleo sabe leer, por motor (lo pinta el BPM y lo cuenta el vigilante).
ADAPTADORES = {
    "bpmn": desde_texto_bpmn,
    "automatizacion_regla": desde_automatizacion,
    "automatizacion_flujo": desde_paso_de_flujo,
    "disenador_sd": desde_expresion_sd,
    "demanda": desde_puerta_demanda,
    "aprobacion": desde_aprobacion,
    "certificaciones_aplica_si": desde_aplica_si,
    # Políticas: el árbol común tal cual (con su dominio).
}
