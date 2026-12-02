"""Contador de consultas por petición (02-12-2026): cuenta dentro de la petición y nada fuera."""
from sqlalchemy import create_engine, text

from app.core import consultas_por_peticion as cpp


def test_cuenta_las_consultas_de_la_peticion_y_nada_fuera():
    motor = create_engine("sqlite://")
    cpp.registrar_motor(motor)
    cpp.registrar_motor(motor)  # idempotente: no cuenta doble
    with motor.connect() as c:
        c.execute(text("select 1"))           # fuera de una petición: no cuenta
        token = cpp.empezar()
        for _ in range(3):
            c.execute(text("select 1"))
        assert cpp.terminar(token) == 3
        c.execute(text("select 1"))
    assert cpp._contador.get() is None


def test_la_linea_de_la_peticion_lleva_las_consultas(client, caplog):
    import logging
    with caplog.at_level(logging.INFO, logger="contecflow"):
        client.get("/api/v1/health")
    assert any("GET" in r.getMessage() and "[" in r.getMessage() for r in caplog.records)
