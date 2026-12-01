"""Paridad del paso 2 de FLUJOS_EN_BPM (D-01): cada editor da el MISMO resultado antes y después.

Cada motor evaluaba sus condiciones con su propio código; ahora las lee un adaptador y las evalúa
el lenguaje común (`app.services.flujos_comunes.condiciones`). Aquí se copia, tal cual estaba el
30-11-2026, el evaluador de cada motor («antes») y se compara con el de ahora sobre una tabla de
casos. Las diferencias deliberadas (casos de borde, a favor del lenguaje común) están en
`DIFERENCIAS` y en FLUJOS_EN_BPM.md §6.2: un caso que cambie y no esté ahí hace fallar el test.

También: recuento de quórum (CAB ITIL, demanda) y cuentas del CAB de proyecto antes/después.
"""
from __future__ import annotations

import operator
import re

import pytest


# ═════════════════════════════════════════════════════════════════════════════
# «Antes»: copias literales de los evaluadores retirados
# ═════════════════════════════════════════════════════════════════════════════

# M1 · bpmn_engine.cumple
_COMP = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*(==|!=|>=|<=|>|<)\s*(.+?)\s*$")


def _valor_m1(texto):
    t = texto.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
        return t[1:-1]
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    try:
        return float(t)
    except ValueError:
        return None


def _condicion_m1(texto):
    t = texto.strip()
    if t.startswith("${") and t.endswith("}"):
        t = t[2:-1]
    t = t.replace("&&", " and ").replace("||", " or ")
    grupos = []
    for parte_or in re.split(r"\s+or\s+", t):
        ands = []
        for parte in re.split(r"\s+and\s+", parte_or):
            m = _COMP.match(parte)
            if not m or _valor_m1(m.group(3)) is None:
                return None
            ands.append((m.group(1), m.group(2), _valor_m1(m.group(3))))
        grupos.append(ands)
    return grupos


def antes_m1(texto, variables):
    grupos = _condicion_m1(texto or "")
    if grupos is None:
        return False

    def una(var, op, esperado):
        if var not in variables:
            return False
        actual = variables[var]
        if isinstance(esperado, bool):
            actual = str(actual).lower() in ("true", "1", "yes", "si", "sí") if not isinstance(actual, bool) else actual
        elif isinstance(esperado, float):
            try:
                actual = float(actual)
            except (TypeError, ValueError):
                return False
        else:
            actual = str(actual)
        try:
            return {"==": actual == esperado, "!=": actual != esperado, ">": actual > esperado,
                    "<": actual < esperado, ">=": actual >= esperado, "<=": actual <= esperado}[op]
        except TypeError:
            return False

    return any(all(una(*c) for c in ands) for ands in grupos)


# M3 · automations_service.catalogo.check_conditions
def antes_m3(conditions, context):
    if not conditions:
        return True
    if "conditions" in conditions or "match" in conditions:
        hijas = conditions.get("conditions")
        if not isinstance(hijas, list) or not hijas:
            return False
        resultados = (antes_m3(h, context) if isinstance(h, dict) and h else False for h in hijas)
        match = conditions.get("match", "all")
        if match == "all":
            return all(resultados)
        if match == "any":
            return any(resultados)
        return False
    field = conditions.get("field")
    op = conditions.get("operator", "equals")
    value = conditions.get("value")
    ctx_value = context.get(field)
    if ctx_value is None:
        return False
    if op == "equals":
        return str(ctx_value) == str(value)
    if op == "not_equals":
        return str(ctx_value) != str(value)
    if op in ("greater_than", "less_than"):
        try:
            a, b = float(ctx_value), float(value)
        except (TypeError, ValueError):
            return False
        return a > b if op == "greater_than" else a < b
    if op == "contains":
        return str(value).lower() in str(ctx_value).lower()
    return False


# M4 · bookings_service.cola_de_flujos._evaluar_condicion
_OPS_M4 = {
    "equals": lambda a, b: str(a) == str(b),
    "not_equals": lambda a, b: str(a) != str(b),
    "greater_than": lambda a, b: float(a or 0) > float(b or 0),
    "less_than": lambda a, b: float(a or 0) < float(b or 0),
}


def antes_m4(config, context):
    comparar = _OPS_M4.get(config.get("operator", "equals"))
    if comparar is None:
        return False
    return bool(comparar(context.get(config.get("field")), config.get("value")))


# M5 · service_desk.workflow_engine.evaluate_expression
_EXPR = re.compile(r"""^\s*(?P<lhs>[A-Za-z_][\w.]*)\s*(?P<op>==|!=|<=|>=|<|>|in|contains|startswith)\s*(?P<rhs>.+?)\s*$""",
                   re.IGNORECASE)


def _resolve(ctx, path):
    cur = ctx
    for part in path.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else getattr(cur, part, None)
        if cur is None:
            return None
    return cur


def _split(s):
    out, buf, ins, sc = [], [], False, ""
    for c in s:
        if ins:
            buf.append(c)
            if c == sc:
                ins = False
        elif c in "'\"":
            ins, sc = True, c
            buf.append(c)
        elif c == ",":
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(c)
    if buf:
        out.append("".join(buf).strip())
    return out


def _lit(s):
    s = s.strip()
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
        inner = s[1:-1]
        return [_lit(p) for p in _split(inner)] if inner else []
    if (s.startswith("'") and s.endswith("'")) or (s.startswith('"') and s.endswith('"')):
        return s[1:-1]
    try:
        return float(s) if "." in s else int(s)
    except ValueError:
        pass
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none"):
        return None
    return s


_OPS_M5 = {
    "==": lambda l, r: l == r, "!=": lambda l, r: l != r,
    "<": lambda l, r: l is not None and l < r, "<=": lambda l, r: l is not None and l <= r,
    ">": lambda l, r: l is not None and l > r, ">=": lambda l, r: l is not None and l >= r,
    "in": lambda l, r: l in (r or []), "contains": lambda l, r: l is not None and r in l,
    "startswith": lambda l, r: isinstance(l, str) and l.startswith(str(r)),
}


def antes_m5(expr, ctx):
    if not expr or not expr.strip():
        return True
    m = _EXPR.match(expr)
    if not m:
        return bool(_resolve(ctx, expr.strip()))
    op = _OPS_M5.get(m.group("op").lower())
    if op is None:
        return False
    try:
        return op(_resolve(ctx, m.group("lhs")), _lit(m.group("rhs")))
    except Exception:
        return False


# M6 · demanda.definicion.cumple
def _vacio(v):
    return v is None or (isinstance(v, str) and not v.strip()) or v == []


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def antes_m6(cond, datos):
    actual = (datos or {}).get(cond.get("field"))
    op = cond.get("op") or "eq"
    esperado = cond.get("value")
    if op == "empty":
        return _vacio(actual)
    if op == "not_empty":
        return not _vacio(actual)
    if op in ("true", "false"):
        verdad = actual in (True, "true", "1", 1, "si", "sí", "yes")
        return verdad if op == "true" else not verdad
    if op == "in":
        opciones = esperado if isinstance(esperado, list) else [x.strip() for x in str(esperado or "").split(",")]
        return str(actual) in [str(x) for x in opciones]
    if op in ("gt", "gte", "lt", "lte"):
        a, b = _num(actual), _num(esperado)
        if a is None or b is None:
            return False
        return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[op]
    if op == "ne":
        return str(actual) != str(esperado)
    return str(actual) == str(esperado)


# M2 · approval_engine (disparo de flujo y reglas/paso)
def antes_m2_disparo(conditions, context):
    if not conditions:
        return True
    category, department, amount = context.get("category"), context.get("department"), context.get("amount")
    if conditions.get("category") and category != conditions.get("category"):
        return False
    if conditions.get("department") and department != conditions.get("department"):
        return False
    if conditions.get("policy_exceeded") is not None and bool(context.get("policy_exceeded")) != bool(conditions["policy_exceeded"]):
        return False
    if conditions.get("project_id") and context.get("project_id") != conditions.get("project_id"):
        return False
    try:
        if conditions.get("amount_gt") is not None and float(amount or 0) <= float(conditions["amount_gt"]):
            return False
        if conditions.get("amount_gte") is not None and float(amount or 0) < float(conditions["amount_gte"]):
            return False
        if conditions.get("amount_lt") is not None and float(amount or 0) >= float(conditions["amount_lt"]):
            return False
        if conditions.get("amount_lte") is not None and float(amount or 0) > float(conditions["amount_lte"]):
            return False
    except Exception:
        return False
    return True


def antes_m2_regla(conds, ctx, si_no):
    cumple = True
    for clave, comparar in (("amount_lt", operator.lt), ("amount_gt", operator.gt)):
        if clave not in conds:
            continue
        try:
            if not comparar(float(ctx["amount"]), float(conds[clave])):
                cumple = False
        except Exception:
            if not si_no:
                cumple = False
    for clave in ("department", "category"):
        if clave in conds and ctx.get(clave) != conds[clave]:
            cumple = False
    return cumple


# ═════════════════════════════════════════════════════════════════════════════
# Casos
# ═════════════════════════════════════════════════════════════════════════════

CTX = [
    {}, {"x": 5}, {"x": "5"}, {"x": 5.5}, {"x": "abc"}, {"x": None}, {"x": True}, {"x": False},
    {"x": "true"}, {"x": "Alta"}, {"x": "alta"}, {"x": ""}, {"x": 0}, {"x": -3},
    {"x": "urgent: caído"}, {"x": ["a", "b"]}, {"x": 10, "y": "a"}, {"x": 1, "y": "b"},
]

CASOS_M1 = ["x == 5", "x != 5", "x > 3", "x >= 5", "x < 5.5", "x <= 0", "x == 'Alta'", "x != 'Alta'",
            "x == true", "x == false", "x == 5 and y == 'a'", "x > 3 or y == 'b'", "${x > 3}",
            "x > 3 && y == 'a'", "x == 5 || x == 1", "x ==", "", "x > 'b'"]

CASOS_M3 = [
    None, {}, {"field": "x", "operator": "equals", "value": 5}, {"field": "x", "operator": "equals", "value": "Alta"},
    {"field": "x", "operator": "not_equals", "value": "Alta"}, {"field": "x", "operator": "greater_than", "value": "3"},
    {"field": "x", "operator": "less_than", "value": 5.5}, {"field": "x", "operator": "contains", "value": "URGENT"},
    {"field": "x", "operator": "inventado", "value": 1}, {"field": "x", "operator": "greater_than", "value": "a"},
    {"match": "all", "conditions": [{"field": "x", "operator": "greater_than", "value": 3},
                                    {"field": "y", "operator": "equals", "value": "a"}]},
    {"match": "any", "conditions": [{"field": "x", "operator": "equals", "value": 1},
                                    {"field": "y", "operator": "equals", "value": "a"}]},
    {"match": "any", "conditions": []}, {"match": "otro", "conditions": [{"field": "x"}]},
    {"match": "all", "conditions": [{}]},
]

CASOS_M4 = [{"field": "x", "operator": "equals", "value": 5}, {"field": "x", "operator": "not_equals", "value": 5},
            {"field": "x", "operator": "greater_than", "value": 3}, {"field": "x", "operator": "less_than", "value": 6},
            {"field": "x", "operator": "otro", "value": 1}, {"field": "x", "operator": "equals", "value": "Alta"}]

CASOS_M5 = ["", "x", "x == 5", "x != 5", "x > 3", "x <= 5", "x == 'Alta'", "x in ('alta','Alta')", "x in [1, 5]",
            "x contains 'urgent'", "x startswith 'urg'", "x == null", "x != null", "y == 'a'"]

CASOS_M6 = [{"field": "x", "op": "eq", "value": "5"}, {"field": "x", "op": "ne", "value": "5"},
            {"field": "x", "op": "in", "value": "alta, Alta"}, {"field": "x", "op": "in", "value": ["5", "1"]},
            {"field": "x", "op": "gt", "value": 3}, {"field": "x", "op": "lte", "value": "0"},
            {"field": "x", "op": "empty"}, {"field": "x", "op": "not_empty"},
            {"field": "x", "op": "true"}, {"field": "x", "op": "false"}, {"field": "x"}]

CASOS_M2_DISPARO = [{}, {"category": "IT"}, {"amount_gt": 3}, {"amount_lte": 5}, {"policy_exceeded": True},
                    {"policy_exceeded": False}, {"project_id": "p1"}, {"amount_gt": "x"},
                    {"amount_gt": 1, "category": "IT"}]
CTX_M2 = [{}, {"amount": 5}, {"amount": "5"}, {"amount": "abc"}, {"amount": None}, {"category": "IT", "amount": 10},
          {"category": "it"}, {"policy_exceeded": True}, {"policy_exceeded": "no"}, {"project_id": "p1"},
          {"department": "IT", "category": "IT", "amount": 0}]
CASOS_M2_REGLA = [{}, {"amount_lt": 10}, {"amount_gt": 10}, {"amount_lt": "x"}, {"department": "IT"},
                  {"amount_gt": 1, "department": "IT"}, {"category": None}]


def _texto_no_numerico(v) -> bool:
    if isinstance(v, (list, dict)):
        return True
    if not isinstance(v, str):
        return False
    try:
        float(v)
        return False
    except ValueError:
        return True


def _numero_como_texto(v) -> bool:
    return isinstance(v, str) and not _texto_no_numerico(v)


#: Diferencias deliberadas: (motor, caso) → (¿a qué contexto afecta?, motivo). FLUJOS_EN_BPM.md §6.2.
#: Fuera de estas, cada caso da EXACTAMENTE lo mismo que antes.
DIFERENCIAS = {
    # BPMN: «x != 5» con un x que no es número. Antes no se cumplía (la conversión fallaba y toda
    # comparación daba falso); ahora sí: algo que no es un número es distinto de 5.
    ("M1", "x != 5"): (lambda c: "x" in c and c["x"] is not None and _texto_no_numerico(c["x"]),
                       "lo que no es un número es distinto de un número"),
    # BPMN: una variable PRESENTE pero sin valor (None) ya no se convierte en el texto «None»
    # (`str(None)`): como una que falta, no cumple nada.
    ("M1", "x == false"): (lambda c: "x" in c and c["x"] is None, "una variable sin valor no cumple nada"),
    ("M1", "x != 'Alta'"): (lambda c: "x" in c and c["x"] is None, "una variable sin valor no cumple nada"),
    # Diseñador: un número que llega como texto se compara como número (antes `"5" == 5` era falso
    # y `"5" > 3` daba TypeError, que no se cumplía).
    ("M5", "x == 5"): (lambda c: _numero_como_texto(c.get("x")), "número como texto: se compara como número"),
    ("M5", "x != 5"): (lambda c: _numero_como_texto(c.get("x")), "número como texto: se compara como número"),
    ("M5", "x > 3"): (lambda c: _numero_como_texto(c.get("x")), "número como texto: se compara como número"),
    ("M5", "x <= 5"): (lambda c: _numero_como_texto(c.get("x")), "número como texto: se compara como número"),
    ("M5", "x in [1, 5]"): (lambda c: _numero_como_texto(c.get("x")), "número como texto: pertenencia numérica"),
}


def _quitar_ok(motor, caso, ctx, antes, ahora):
    if antes == ahora:
        return True
    regla = DIFERENCIAS.get((motor, str(caso)))
    return bool(regla and regla[0](ctx))


@pytest.mark.parametrize("texto", CASOS_M1)
def test_m1_bpmn_igual_que_antes(texto):
    from app.services.bpmn_engine import cumple
    for ctx in CTX:
        assert _quitar_ok("M1", texto, ctx, antes_m1(texto, ctx), cumple(texto, ctx)), (texto, ctx)


@pytest.mark.parametrize("cond", CASOS_M3, ids=str)
def test_m3_reglas_igual_que_antes(cond):
    from app.services.automations_service import check_conditions
    for ctx in CTX:
        assert _quitar_ok("M3", cond, ctx, antes_m3(cond, ctx), check_conditions(cond, ctx)), (cond, ctx)


@pytest.mark.parametrize("cond", CASOS_M4, ids=str)
def test_m4_flujos_igual_que_antes(cond):
    """Igual salvo (FLUJOS_EN_BPM.md §6.2): el campo que falta o vale "" / False ya no cuenta como
    0 en `less_than` (antes «0 < 6» se cumplía con el campo vacío), y lo que no es número en una
    comparación de orden ya no rompe el paso (antes ValueError sin capturar): no se cumple."""
    from app.services.bookings_service.cola_de_flujos import _evaluar_condicion
    for ctx in CTX:
        x = ctx.get("x")
        orden = cond["operator"] in ("greater_than", "less_than")
        if orden and _texto_no_numerico(x):
            assert _evaluar_condicion(cond, ctx) is False, (cond, ctx)
            continue
        antes, ahora = antes_m4(cond, ctx), _evaluar_condicion(cond, ctx)
        if orden and (x is None or x == ""):
            assert ahora is False, (cond, ctx)
            continue
        assert antes == ahora, (cond, ctx, antes, ahora)


@pytest.mark.parametrize("expr", CASOS_M5)
def test_m5_disenador_igual_que_antes(expr):
    from app.services.service_desk.workflow_engine import evaluate_expression
    for ctx in CTX:
        assert _quitar_ok("M5", expr, ctx, antes_m5(expr, ctx), evaluate_expression(expr, ctx)), (expr, ctx)


@pytest.mark.parametrize("cond", CASOS_M6, ids=str)
def test_m6_demanda_igual_que_antes(cond):
    from app.services.demanda.definicion import cumple
    for ctx in CTX:
        assert antes_m6(cond, ctx) == cumple(cond, ctx), (cond, ctx)


@pytest.mark.parametrize("cond", CASOS_M2_DISPARO, ids=str)
def test_m2_disparo_igual_que_antes(cond):
    from app.services.approval_engine._base import _matches_conditions
    for ctx in CTX_M2:
        assert antes_m2_disparo(cond, ctx) == _matches_conditions(cond, ctx), (cond, ctx)


@pytest.mark.parametrize("cond", CASOS_M2_REGLA, ids=str)
@pytest.mark.parametrize("si_no", (True, False))
def test_m2_reglas_y_pasos_igual_que_antes(cond, si_no):
    from app.services.approval_engine.requests import _condiciones_cumplidas
    for ctx in CTX_M2:
        assert antes_m2_regla(cond, ctx, si_no) == _condiciones_cumplidas(
            cond, ctx, si_no_se_puede_evaluar=si_no, donde="paridad"), (cond, ctx, si_no)


def test_las_diferencias_documentadas_son_pocas_y_con_motivo():
    assert len(DIFERENCIAS) <= 10
    assert all(len(motivo) >= 10 for _, motivo in DIFERENCIAS.values())


# ═════════════════════════════════════════════════════════════════════════════
# Quórum: CAB ITIL, demanda y CAB de proyecto
# ═════════════════════════════════════════════════════════════════════════════

def _antes_itil(decisiones, quorum):
    a_favor = decisiones.count("approved")
    en_contra = decisiones.count("rejected")
    q = quorum or (len(decisiones) // 2 + 1)
    if a_favor >= q:
        return "approved"
    if len(decisiones) - en_contra < q:
        return "rejected"
    return "pending"


def _antes_demanda(votos, quorum, n):
    necesarias = 1 if quorum == "any" else (n if quorum == "all" else n // 2 + 1)
    a_favor = votos.count("approve")
    en_contra = votos.count("reject")
    if a_favor < necesarias and en_contra <= n - necesarias:
        return "pending"
    return "approved" if a_favor >= necesarias else "rejected"


@pytest.mark.parametrize("decisiones", [
    ["pending", "pending", "pending"], ["approved", "pending", "pending"], ["approved", "approved", "pending"],
    ["rejected", "rejected", "pending"], ["rejected", "pending", "pending"], ["approved", "rejected", "pending"],
    ["approved"], ["rejected"], ["approved", "rejected", "rejected", "approved"],
])
@pytest.mark.parametrize("quorum", [None, 1, 2, 3])
def test_cab_itil_mismo_recuento(decisiones, quorum):
    from app.services.flujos_comunes import aprobaciones as A
    if quorum and quorum > len(decisiones):
        return
    c = A.recuento(decisiones, miembros=len(decisiones),
                   necesarias=quorum or A.necesarias("majority", len(decisiones)))
    assert c.estado == _antes_itil(decisiones, quorum)


@pytest.mark.parametrize("votos", [[], ["approve"], ["reject"], ["approve", "reject"], ["approve", "approve"],
                                   ["reject", "reject"], ["approve", "reject", "reject"]])
@pytest.mark.parametrize("quorum", ["any", "all", "majority"])
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_demanda_mismo_recuento(votos, quorum, n):
    from app.services.flujos_comunes import aprobaciones as A
    if len(votos) > n:
        return
    nec = A.necesarias(quorum, n)
    c = A.recuento(votos, necesarias=nec, miembros=n)
    assert c.estado == _antes_demanda(votos, quorum, n)


@pytest.mark.parametrize("a,b,esperado", [(2, 1, "approved"), (1, 2, "rejected"), (1, 1, None), (0, 0, None)])
def test_cab_proyecto_misma_mayoria(a, b, esperado):
    from app.services.flujos_comunes import aprobaciones as A
    antes = "approved" if a > b else "rejected" if b > a else None
    assert A.mayoria(a, b) == antes == esperado
