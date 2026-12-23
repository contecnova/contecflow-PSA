"""Dinero exacto de punta a punta (PENDIENTE 105, 22-12-2026; docs/FACTURACION_COBROS.md §Dinero exacto).

1. Casos de céntimos de la utilidad común (`app/core/dinero.py`): 0,1 + 0,2, IVA del 21 % de 10,005, la suma de muchas
   líneas, la mitad hacia arriba (no al par), divisas y unidades menores de la pasarela.
2. Las facturas y sus líneas leen `Decimal` (`MoneyExact`) y la API sigue devolviendo número.
3. Vigilante: en los servicios del dinero que sale a clientes no hay `float(` sobre un importe ni `round(float(`; en el
   resto de `app/` el recuento no puede crecer (cuota medida el 22-12-2026; solo baja).

Las excepciones van con su motivo, por fichero y fragmento de código (no por número de línea, que se mueve).
"""
from __future__ import annotations

import ast
import re
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

# ── 1. Utilidad común ────────────────────────────────────────────────────────


def test_cero_coma_uno_mas_cero_coma_dos():
    from app.core import dinero
    assert 0.1 + 0.2 != 0.3                                   # el problema
    assert dinero.sumar([0.1, 0.2]) == Decimal("0.30")       # la solución
    assert dinero.a_float(dinero.sumar([0.1, 0.2])) == 0.3   # y a JSON, el número de siempre


def test_mitad_hacia_arriba_y_no_al_par():
    from app.core import dinero
    assert round(2.675, 2) == 2.67                           # float: 2,67499999…
    assert dinero.redondear(2.675) == Decimal("2.68")
    assert round(0.125, 2) == 0.12                           # float exacto, pero `round` va al par
    assert dinero.redondear("0.125") == Decimal("0.13")
    assert dinero.redondear(10.005) == Decimal("10.01")
    assert dinero.redondear(-0.125) == Decimal("-0.13")      # simétrico: rectificativas en negativo


def test_iva_de_una_mitad_exacta():
    """El caso real de antes: base 12,50 € al 21 % = 2,625 → `round` daba 2,62 (al par); el comercial, 2,63."""
    from app.core import dinero
    assert round(12.5 * 21 / 100, 2) == 2.62
    assert dinero.totales([12.5], 21) == (Decimal("12.50"), Decimal("2.63"), Decimal("15.13"))


def test_iva_del_21_de_10_005():
    from app.core import dinero
    assert dinero.porcentaje(Decimal("10.005"), 21) == Decimal("2.10")      # 2,10105
    base = dinero.redondear("10.005")
    sub, iva, total = dinero.totales([base], 21)
    assert (sub, iva, total) == (Decimal("10.01"), Decimal("2.10"), Decimal("12.11"))
    assert total == sub + iva                                               # total = base + cuota, siempre


def test_suma_de_muchas_lineas_sin_error_acumulado():
    from app.core import dinero
    lineas = [0.1] * 1000
    acumulado = 0.0
    for x in lineas:                       # como se sumaba línea a línea (`sum` de 3.12 compensa, un bucle no)
        acumulado += x
    assert acumulado != 100.0                                               # 99.9999999999986
    assert dinero.totales(lineas, 21) == (Decimal("100.00"), Decimal("21.00"), Decimal("121.00"))
    tercios = [33.33, 33.33, 33.34]
    assert dinero.totales(tercios, 21) == (Decimal("100.00"), Decimal("21.00"), Decimal("121.00"))


def test_importe_de_linea_un_solo_redondeo():
    from app.core import dinero
    assert dinero.importe_de_linea(3, "33.333") == Decimal("100.00")          # 99,999
    assert dinero.importe_de_linea(7.5, 12.34, 10) == Decimal("83.30")        # 83,295 → 83,30
    assert dinero.importe_de_linea(-2, 50) == Decimal("-100.00")              # rectificativa


def test_divisa_y_proporcion():
    from app.core import dinero
    assert dinero.convertir(100, 1.123456) == Decimal("112.35")
    assert dinero.convertir(100, 0.85, inverso=True) == Decimal("117.65")    # 117,647…
    assert dinero.proporcion(1000, 250, 1210) == Decimal("206.61")
    assert dinero.proporcion(1000, 1, 0) == Decimal(0)
    with pytest.raises(ValueError):
        dinero.convertir(1, 0, inverso=True)


def test_unidades_menores_de_la_pasarela():
    from app.core import dinero
    from app.services.stripe_service import to_minor_units
    assert int(round(float(1.005) * 100)) == 100                             # lo de antes: un céntimo de menos
    assert to_minor_units(1.005, "eur") == 101
    assert to_minor_units(Decimal("1234.5"), "JPY") == 1235                  # antes round(1234.5) = 1234 (al par)
    assert to_minor_units(Decimal("0.29"), "eur") == 29                      # 0.29 * 100 = 28.999999999999996
    assert dinero.a_unidades_menores("12.345", 3) == 12345


@pytest.mark.parametrize("malo", [float("nan"), float("inf"), "abc", "1,5", object()])
def test_lo_que_no_es_un_importe_se_rechaza(malo):
    from app.core import dinero
    with pytest.raises(ValueError):
        dinero.a_decimal(malo)


def test_vacios_valen_cero():
    from app.core import dinero
    assert dinero.a_decimal(None) == dinero.a_decimal("") == Decimal(0)


# ── 2. Facturas en Decimal, API en número ───────────────────────────────────


def test_facturas_y_lineas_leen_decimal():
    from app.models.billing_reports import Invoice, InvoiceLine
    for col in ("subtotal", "tax_amount", "total", "importe_cobrado", "importe_rectificado"):
        assert Invoice.__table__.c[col].type.asdecimal is True, col
    for col in ("unit_price", "amount"):
        assert InvoiceLine.__table__.c[col].type.asdecimal is True, col


def test_factura_de_centimos_por_la_api(client, db, admin_token):
    from tests.conftest import auth
    from app.models.billing_reports import Invoice
    cuerpo = {"client_name": "Cliente céntimos", "issue_date": "2026-12-01", "tax_rate": 21, "currency": "EUR",
              "lines": [{"description": "a", "quantity": 1, "unit_price": 0.1},
                        {"description": "b", "quantity": 1, "unit_price": 0.2},
                        {"description": "c", "quantity": 3, "unit_price": 33.333}]}
    r = client.post("/api/v1/invoices", headers=auth(admin_token), json=cuerpo)
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    # 0,10 + 0,20 + 100,00 = 100,30; IVA 21,063 → 21,06; total 121,36. Números JSON, no texto.
    assert (d["subtotal"], d["tax_amount"], d["total"]) == (100.3, 21.06, 121.36)
    assert [ln["amount"] for ln in d["lines"]] == [0.1, 0.2, 100.0]
    inv = db.query(Invoice).filter(Invoice.id == d["id"]).one()
    assert isinstance(inv.total, Decimal) and inv.total == Decimal("121.36")
    assert inv.total == inv.subtotal + inv.tax_amount


def test_linea_con_importe_que_no_es_numero_da_422(client, admin_token):
    from tests.conftest import auth
    cuerpo = {"client_name": "X", "issue_date": "2026-12-01", "tax_rate": 21,
              "lines": [{"description": "a", "quantity": 1, "unit_price": "abc"}]}
    r = client.post("/api/v1/invoices", headers=auth(admin_token), json=cuerpo)
    assert r.status_code == 422, r.text


# ── 3. Vigilante ────────────────────────────────────────────────────────────

#: Nombres de dinero en el argumento de `float(`.
_DINERO = re.compile(r"(importe|total|subtotal|amount|price|precio|coste|\bcost|_cost|tarifa|saldo|cobrado|pagado|"
                     r"budget|presupuesto|revenue|ingreso)", re.I)

#: Servicios del dinero que sale a clientes (facturas, IVA, cobros, rectificativas, pasarelas): cero `float(` sobre
#: un importe y cero `round(float(`. A la frontera JSON se pasa con `dinero.a_float`.
ALCANCE_EXACTO = (
    "app/core/dinero.py",
    "app/services/billing_reports_service/facturas.py",
    "app/services/cobros_service.py",
    "app/services/rectificativas_service.py",
    "app/services/stripe_service.py",
    "app/services/payments_service.py",
    "app/services/portal_valor/facturas.py",
    "app/services/portal_valor/pasarelas.py",
    "app/services/milestone_service.py",
    "app/services/bookings_service/facturacion_recurrente.py",
    "app/services/psa_flows.py",
    "app/services/accounting_hub_service.py",
    "app/services/client_portal_service/facturas.py",
)

#: `fichero` → {fragmento de código: motivo}. No se añade una sin motivo.
EXCEPCIONES: dict[str, dict[str, str]] = {}

#: Recuento en todo `app/` el 22-12-2026 tras este cambio (antes 315 y 83 con estos mismos patrones). Solo puede bajar.
CUOTA_FLOAT_DE_DINERO = 272
CUOTA_ROUND_FLOAT = 81


def _hallazgos(rel: str, src: str):
    """(tipo, fragmento) de cada `float(<importe>)` y `round(float(...))` del fichero."""
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args):
            continue
        if n.func.id == "float" and _DINERO.search(ast.get_source_segment(src, n.args[0]) or ""):
            yield "float", ast.get_source_segment(src, n)
        primero = n.args[0]
        if (n.func.id == "round" and isinstance(primero, ast.Call) and isinstance(primero.func, ast.Name)
                and primero.func.id == "float"):
            yield "round_float", ast.get_source_segment(src, n)


def _todo_app():
    for p in sorted((RAIZ / "app").rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        yield rel, p.read_text(encoding="utf-8")


def _excepcion(rel: str, fragmento: str) -> bool:
    return any(clave in fragmento for clave in EXCEPCIONES.get(rel, {}))


def test_servicios_del_dinero_sin_float():
    malos = []
    for rel in ALCANCE_EXACTO:
        src = (RAIZ / rel).read_text(encoding="utf-8")
        malos += [f"{rel}: {frag}" for _, frag in _hallazgos(rel, src) if not _excepcion(rel, frag)]
    assert not malos, ("dinero en float en un servicio de facturación/cobro: calcula con app/core/dinero.py y pasa a "
                       "JSON con dinero.a_float:\n" + "\n".join(malos))


def test_el_resto_de_app_no_empeora():
    cuenta = {"float": 0, "round_float": 0}
    for rel, src in _todo_app():
        for tipo, frag in _hallazgos(rel, src):
            if not _excepcion(rel, frag):
                cuenta[tipo] += 1
    assert cuenta["float"] <= CUOTA_FLOAT_DE_DINERO, (
        f"float( sobre importes: {cuenta['float']} > cuota {CUOTA_FLOAT_DE_DINERO}; usa app/core/dinero.py")
    assert cuenta["round_float"] <= CUOTA_ROUND_FLOAT, (
        f"round(float(: {cuenta['round_float']} > cuota {CUOTA_ROUND_FLOAT}; usa dinero.redondear")


def test_las_excepciones_siguen_existiendo():
    """Una excepción que ya no corresponde a nada se borra (la lista solo encoge)."""
    for rel, fragmentos in EXCEPCIONES.items():
        assert rel in ALCANCE_EXACTO, rel
        src = (RAIZ / rel).read_text(encoding="utf-8")
        for fragmento, motivo in fragmentos.items():
            assert motivo and fragmento in src, f"{rel}: {fragmento}"
