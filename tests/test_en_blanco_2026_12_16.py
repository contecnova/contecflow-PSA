"""Lo que la persona deja en blanco en un formulario es «sin valor» (fallos hallados al escribir el manual, punto 82)."""
from datetime import date

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import ForeignKey, String, create_engine
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db.referencias_vacias import registrar
from app.schemas._fechas import FechaOpcional, MomentoOpcional


def test_fecha_en_blanco_es_sin_fecha_y_una_mala_se_rechaza():
    class Formulario(BaseModel):
        fin: FechaOpcional = None
        aviso: MomentoOpcional = None

    vacio = Formulario(fin="", aviso="")
    assert (vacio.fin, vacio.aviso) == (None, None)
    assert Formulario(fin="2026-12-16").fin == date(2026, 12, 16)
    with pytest.raises(ValidationError):
        Formulario(fin="mañana")


def test_referencia_en_blanco_se_guarda_sin_referencia():
    from sqlalchemy.orm import DeclarativeBase

    class Base(DeclarativeBase):
        pass

    registrar(Base)

    class Tarea(Base):
        __tablename__ = "tarea"
        id: Mapped[str] = mapped_column(String, primary_key=True)

    class Hora(Base):
        __tablename__ = "hora"
        id: Mapped[str] = mapped_column(String, primary_key=True)
        tarea_id: Mapped[str | None] = mapped_column(ForeignKey("tarea.id"))
        nota: Mapped[str | None] = mapped_column(String)

    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    with Session(motor) as db:
        db.add_all([Tarea(id="t1"), Hora(id="h1", tarea_id="", nota=""), Hora(id="h2", tarea_id="t1")])
        db.commit()
        assert (db.get(Hora, "h1").tarea_id, db.get(Hora, "h1").nota) == (None, "")
        db.get(Hora, "h2").tarea_id = ""
        db.commit()
        assert db.get(Hora, "h2").tarea_id is None


def test_todos_los_modelos_lo_heredan():
    """El enganche está en la `Base` de verdad: las horas sin tarea ya no chocan con la clave ajena."""
    import app.models  # noqa: F401
    from app.db.referencias_vacias import _referencias, _vaciar
    from app.models.imputation import Imputation
    assert "task_id" in _referencias(Imputation.__mapper__)
    hora = Imputation(task_id="")
    _vaciar(Imputation.__mapper__, None, hora)
    assert hora.task_id is None


def test_las_horas_escritas_se_guardan_tal_cual():
    """La pantalla propone «2,25»; antes se guardaban 2 sin avisar."""
    from app.schemas.imputations import ImputationCreate
    horas = [ImputationCreate(project_id="p", date="2026-12-16", hours=h).hours for h in (2.25, 0.25, 7.333)]
    assert horas == [2.25, 0.25, 7.33]
