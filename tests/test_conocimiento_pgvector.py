"""pgvector del índice común (F4, 30-11-2026): sustituye a `test_kb_vectores_pgvector.py`.

La KB ya no tiene vectores propios (`sd_kb_articles.embedding_vec` retirada en la migración 226): sus
artículos viven en `conocimiento_fragmentos` (fuente `kb`). Solo con PostgreSQL con pgvector
(`KB_PGVECTOR_URL`, lo da `scripts/test_postgres.py`); si no, se salta. Escrito sin ejecutar.
"""
from __future__ import annotations

import os

import pytest

URL = os.environ.get("KB_PGVECTOR_URL")
pytestmark = pytest.mark.skipif(not URL, reason="sin KB_PGVECTOR_URL (PostgreSQL con pgvector)")


def test_los_vectores_de_la_kb_van_al_indice_y_la_base_ordena():
    import sqlalchemy as sa
    from sqlalchemy.orm import Session
    from app.db.base import Base
    import app.models  # noqa: F401
    from app.models.conocimiento import ConocimientoFragmento
    from app.services.conocimiento import vectores_pg
    motor = sa.create_engine(URL)
    Base.metadata.create_all(motor)
    with motor.begin() as c:
        assert vectores_pg.preparar(c), "el PostgreSQL de la prueba no tiene pgvector"
        assert "embedding_vec" not in {col["name"] for col in sa.inspect(c).get_columns("sd_kb_articles")}
        c.execute(sa.text("INSERT INTO organizations (id, name, slug, is_active) VALUES ('opg', 'PG', 'pg', true) "
                          "ON CONFLICT DO NOTHING"))
    vectores_pg.olvidar()
    with Session(motor) as db:
        filas = []
        for i, v in enumerate(([1.0, 0.0, 0.0], [0.9, 0.1, 0.0], [0.0, 1.0, 0.0])):
            f = ConocimientoFragmento(organization_id="opg", fuente="kb", fuente_id=f"a{i}", orden=0, texto=f"t{i}",
                                      embedding=str(v), modelo_vector="local:prueba")
            db.add(f)
            db.flush()
            filas.append((f.id, v))
        vectores_pg.guardar(db, filas)
        db.commit()
        assert vectores_pg.hay_pgvector(db)
    with motor.begin() as c:
        assert vectores_pg.asegurar_indices(c) == [3]
