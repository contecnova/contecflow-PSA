"""El primer flush de un proceso que solo ha importado los modelos (scripts, workers) no falla (22-12-2026).

Antes, `flujos_en_bpm._apuntar` cargaba los adaptadores dentro del primer `after_flush`; esos módulos registran
escuchadores de `after_flush` y SQLAlchemy cortaba con «deque mutated during iteration». En pytest no se ve,
porque el conftest ya ha importado la aplicación entera: por eso va en un proceso aparte.
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
_GUION = """
import app.models
from app.db import flujos_en_bpm
from app.models.mfa import Organization
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
motor = create_engine("sqlite://")
Organization.__table__.create(motor)
assert flujos_en_bpm._VIGILADOS is not None, "los escuchadores no quedaron cargados al importar los modelos"
with Session(bind=motor) as s:
    s.query(Organization).count()   # consulta ORM (do_orm_execute) antes del primer guardado
    s.add(Organization(name="x", slug="x"))
    s.flush()
    s.commit()
print("OK")
"""


def test_primer_flush_sin_registros_dentro_de_un_evento():
    r = subprocess.run([sys.executable, "-c", _GUION], cwd=RAIZ, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and r.stdout.strip().endswith("OK"), r.stderr[-2000:]
