"""Dinero en los esquemas: decimal exacto en la frontera, nunca coma flotante sin control (PENDIENTE 69, 10-12-2026).

Una sola definición, con la precisión de las columnas (`Money` = NUMERIC(18, 2), `Rate` = NUMERIC(18, 6) de
`app/models/money.py`; no se repiten números aquí):

- **`Dinero`**: importes, costes, presupuestos, precios y totales (escala de `Money`).
- **`Tarifa`**: tarifas por hora, precios unitarios con más decimales, tipos de cambio e IVA guardados en `Rate`.

Al validar, el valor se lee como `Decimal` (un JSON `0.1` es exactamente 0,1; un texto «12.50» también vale), se
rechaza NaN/infinito (`allow_inf_nan` es falso en `Decimal`), se redondea a la escala de su columna (mitad hacia
arriba, como el redondeo comercial; antes lo hacía PostgreSQL en silencio y SQLite no lo hacía) y se rechaza (422) lo
que no cabe en la columna, en vez de un 500 de la base. Lo que recibe el servicio es un `float` con ese valor ya
redondeado: la capa Python sigue en `float` como `Money(asdecimal=False)`, así que ningún servicio mezcla `float` y
`Decimal` (`TypeError`) y la base guarda el importe exacto en NUMERIC. Un `float` representa sin error todo importe
de hasta 15 cifras significativas (hasta 9,9 billones con céntimos), muy por encima de cualquier importe real.

Al serializar sale **número** JSON (no texto): la API no cambia de forma y el frontend no se toca. Un `Decimal` de
las columnas `MoneyExact` (facturas y sus líneas) también sale como número.

PENDIENTE 105 (22-12-2026): los servicios calculan con `app/core/dinero.py`, que lee ese `float` por su forma más corta
(`str(0.1)` = «0.1»), así que el importe ya redondeado aquí llega exacto al cálculo en `Decimal`.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Callable

from pydantic import AfterValidator, PlainSerializer

from app.models.money import Money, Rate


def _a_la_escala(precision: int, escala: int) -> Callable[[Decimal], float]:
    paso = Decimal(1).scaleb(-escala)
    tope = Decimal(10) ** (precision - escala)

    def validar(valor: Decimal) -> float:
        redondeado = valor.quantize(paso, rounding=ROUND_HALF_UP)
        if abs(redondeado) >= tope:
            raise ValueError(f"importe fuera de rango: como mucho {precision - escala} cifras enteras")
        return float(redondeado)

    return validar


Dinero = Annotated[Decimal, AfterValidator(_a_la_escala(Money.precision, Money.scale)),
                   PlainSerializer(float, return_type=float)]
Tarifa = Annotated[Decimal, AfterValidator(_a_la_escala(Rate.precision, Rate.scale)),
                   PlainSerializer(float, return_type=float)]
