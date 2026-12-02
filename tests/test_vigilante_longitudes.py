"""El vigilante de longitudes de tests/conftest.py salta como lo haría PostgreSQL (02-12-2026).

SQLite no comprueba `String(n)`: sin el vigilante, un texto demasiado largo pasaba los tests y daba 500 en
producción (Certificaciones, versiones de marcos de 48 y 85 caracteres en `String(40)`; migración 261).
"""
import pytest

from app.models.mfa import Organization


def test_texto_mas_largo_que_su_columna_falla_en_los_tests(db):
    largo = Organization.__table__.c.name.type.length
    db.add(Organization(name="x" * (largo + 1), slug="vigilante-longitudes"))
    with pytest.raises(AssertionError, match=r"Organization\.name: .* String"):
        db.flush()
    db.rollback()


def test_texto_que_cabe_pasa(db):
    largo = Organization.__table__.c.name.type.length
    db.add(Organization(name="x" * largo, slug="vigilante-longitudes-ok"))
    db.flush()
    db.rollback()
