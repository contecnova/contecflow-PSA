"""Exact-precision column types for monetary values.

Money was modelled as ``Column(Float)`` across the schema, which stores and
aggregates amounts in IEEE-754 binary floats — unacceptable for invoicing, tax,
revenue recognition and FX. These ``Numeric`` aliases store and aggregate money
exactly in PostgreSQL.

``Money``/``Rate`` (``asdecimal=False``) keep the Python-side value a ``float``:
the storage and the database ``SUM`` are exact, and every calculation goes
through ``app/core/dinero.py`` (``Decimal``, ROUND_HALF_UP), which reads a float
by its shortest repr, so a 2-decimal amount is recovered exactly.

``MoneyExact``/``RateExact`` (``asdecimal=True``, PENDIENTE 105, 22-12-2026)
return ``Decimal``: same database type (no migration), used by the money that
goes out to customers — invoices and their lines (``app/models/billing_reports.py``)
and cobros. Any ``float`` arithmetic on them fails loudly (``TypeError``) instead
of losing cents. The remaining ``Money`` columns move over area by area (the
pending list is in docs/auditoria/PENDIENTE.md, row 105).
"""
from sqlalchemy import Numeric

# Currency amounts: up to 9,999,999,999,999,999.99
Money = Numeric(18, 2, asdecimal=False)

# Rates / unit prices that need sub-cent precision (FX rates, hourly cost rates)
Rate = Numeric(18, 6, asdecimal=False)

# The same types, read as ``Decimal`` (PENDIENTE 105).
MoneyExact = Numeric(18, 2, asdecimal=True)
RateExact = Numeric(18, 6, asdecimal=True)
