"""PENDIENTE 66 (10-12-2026): los WebSocket no dejan la sesión «idle in transaction».

Medido en Docker: la sesión de toda la conexión (chat, notificaciones, cuaderno…) se
quedaba con la transacción abierta y sus bloqueos; una migración en caliente esperaba
ese bloqueo y todas las consultas a esas tablas se encolaban detrás (504 en toda la app).
"""
import asyncio
from pathlib import Path

from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base
from sqlalchemy.pool import StaticPool

from app.core.async_db import run_db_y_soltar, soltar_transaccion

_Base = declarative_base()


class _Fila(_Base):
    __tablename__ = "fila_p66"
    id = Column(Integer, primary_key=True)
    nombre = Column(String)


def _sesion() -> Session:
    motor = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    _Base.metadata.create_all(motor)
    with Session(motor) as s:
        s.add(_Fila(id=1, nombre="uno"))
        s.commit()
    return Session(motor)


def test_soltar_cierra_la_transaccion_sin_caducar_lo_cargado():
    db = _sesion()
    fila = db.get(_Fila, 1)
    assert db.in_transaction()
    soltar_transaccion(db)
    assert not db.in_transaction()
    # Leer lo cargado no vuelve a la base (no abre otra transacción).
    assert fila.nombre == "uno"
    assert not db.in_transaction()
    assert db.expire_on_commit is True   # se restaura


def test_run_db_y_soltar_suelta_tambien_si_falla():
    db = _sesion()

    def leer():
        return db.get(_Fila, 1).nombre

    def fallar():
        db.get(_Fila, 1)
        raise ValueError("x")

    assert asyncio.run(run_db_y_soltar(db, leer)) == "uno"
    assert not db.in_transaction()
    try:
        asyncio.run(run_db_y_soltar(db, fallar))
    except ValueError:
        pass
    assert not db.in_transaction()


def test_los_websocket_de_larga_vida_sueltan_la_transaccion():
    raiz = Path(__file__).resolve().parents[1] / "app" / "api" / "v1" / "endpoints"
    ws = (raiz / "ws.py").read_text(encoding="utf-8")
    # Sondeos y mensajes (notificaciones y portal) pasan por `_en_sesion`.
    assert "run_db_y_soltar(db, fn, *args)" in ws
    # Tras el saludo: notificaciones, portal, documento y cuaderno.
    assert ws.count("await run_db(soltar_transaccion, db)") == 4
    colab = (raiz / "collaboration" / "ws.py").read_text(encoding="utf-8")
    assert "run_db_y_soltar(self.db, fn, *args)" in colab
    bi = (raiz / "bi_collaboration.py").read_text(encoding="utf-8")
    assert bi.count("run_db_y_soltar(") >= 2
