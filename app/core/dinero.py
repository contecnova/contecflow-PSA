"""Dinero exacto: la única utilidad para calcular importes (PENDIENTE 105, 22-12-2026; docs/FACTURACION_COBROS.md).

Todo cálculo con dinero —línea de factura, subtotal, IVA, total, cobros, rectificativas, conversión de divisa,
unidades menores de una pasarela— se hace aquí, en `Decimal`, y se redondea **una vez** con mitad hacia arriba
(`ROUND_HALF_UP`, el redondeo comercial) a la escala de su columna (`Money` = 2 decimales, `Rate` = 6; no se repiten
números aquí). Nunca `round(float(...), 2)`: `round` de Python redondea al par y el binario no representa 0,1 ni
2,675 (`round(2.675, 2)` da 2.67, `round(0.125, 2)` da 0.12 y `0.1 + 0.2` da 0.30000000000000004).

Entrada: acepta `Decimal`, `int`, `str` y `float`. Un `float` se lee por su forma más corta (`str(0.1)` = «0.1»), así
que un importe que viene de una columna `Money(asdecimal=False)` o de un esquema `Dinero` (ya redondeado al céntimo)
se recupera exacto. NaN, infinito o texto que no es número → `ValueError`.

Salida: `Decimal`. A la frontera JSON se pasa con `a_float` (la API sigue devolviendo número, no texto).

Decimales por moneda: no hay soporte en el producto salvo las monedas sin decimales de Stripe
(`stripe_service._ZERO_DECIMAL`, usado con `a_unidades_menores`); las facturas redondean a la escala de la columna.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Iterable, Optional, cast

from app.models.money import Money, Rate

#: Escala de los importes y de las tarifas/tipos (la de sus columnas).
ESCALA_DINERO: int = cast(int, Money.scale)
ESCALA_TARIFA: int = cast(int, Rate.scale)
CERO = Decimal(0)
_CIEN = Decimal(100)


def a_decimal(valor) -> Decimal:
    """El valor como `Decimal` exacto (sin redondear). `None` y texto vacío valen 0."""
    if valor is None or valor == "":
        return CERO
    if isinstance(valor, Decimal):
        d = valor
    else:
        try:
            d = Decimal(str(valor).strip()) if not isinstance(valor, bool) else Decimal(int(valor))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValueError(f"importe no válido: {valor!r}") from exc
    if not d.is_finite():
        raise ValueError(f"importe no válido: {valor!r}")
    return d


def redondear(valor, escala: int = ESCALA_DINERO) -> Decimal:
    """Al céntimo (o a `escala` decimales) con mitad hacia arriba."""
    return a_decimal(valor).quantize(Decimal(1).scaleb(-escala), rounding=ROUND_HALF_UP)


def sumar(valores: Iterable, escala: int = ESCALA_DINERO) -> Decimal:
    """Suma exacta y un solo redondeo al final (no se acumula error por línea)."""
    return redondear(sum((a_decimal(v) for v in valores), CERO), escala)


def porcentaje(base, tasa_pct) -> Decimal:
    """`base` × `tasa_pct` / 100 al céntimo (el IVA de una base, un descuento, una retención)."""
    return redondear(a_decimal(base) * a_decimal(tasa_pct) / _CIEN)


def importe_de_linea(cantidad, precio, descuento_pct=0) -> Decimal:
    """cantidad × precio × (1 − descuento %), redondeado una sola vez al céntimo."""
    return redondear(a_decimal(cantidad) * a_decimal(precio) * (_CIEN - a_decimal(descuento_pct)) / _CIEN)


def totales(importes_de_linea: Iterable, tasa_iva) -> tuple[Decimal, Decimal, Decimal]:
    """(subtotal, impuesto, total) de una factura: suma de las líneas, IVA sobre la base, total = base + IVA."""
    subtotal = sumar(importes_de_linea)
    impuesto = porcentaje(subtotal, tasa_iva)
    return subtotal, impuesto, subtotal + impuesto


def convertir(importe, tipo, *, inverso: bool = False) -> Decimal:
    """El importe en otra moneda con el tipo de cambio (`importe × tipo`, o `importe ÷ tipo` si es el inverso)."""
    tipo = a_decimal(tipo)
    if inverso:
        if tipo == 0:
            raise ValueError("tipo de cambio cero")
        return redondear(a_decimal(importe) / tipo)
    return redondear(a_decimal(importe) * tipo)


def proporcion(importe, parte, todo) -> Decimal:
    """`importe` × `parte` / `todo` al céntimo (0 si `todo` es 0): lo cobrado de una factura ya convertida, etc."""
    todo = a_decimal(todo)
    if todo == 0:
        return CERO
    return redondear(a_decimal(importe) * a_decimal(parte) / todo)


def a_unidades_menores(importe, decimales: int = ESCALA_DINERO) -> int:
    """El importe en la unidad menor de su moneda (céntimos; la propia unidad si la moneda no tiene decimales)."""
    return int(a_decimal(importe).scaleb(decimales).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def a_float(valor, escala: Optional[int] = ESCALA_DINERO) -> float:
    """Para la frontera JSON (la API devuelve número): redondeado a `escala` (sin redondear si es None)."""
    return float(a_decimal(valor) if escala is None else redondear(valor, escala))
