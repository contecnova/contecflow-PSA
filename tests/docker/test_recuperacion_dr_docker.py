"""Prueba de recuperación ante desastres real con Docker (PENDIENTE 54, DECISIONES §8).

Copia, borrado y restauración de verdad: un PostgreSQL de origen con el esquema real (`scripts/migrar.py`,
el mismo camino que setup y el servicio `migrate`), una empresa y entradas en la cadena HMAC de auditoría escritas con el código de la app y
ficheros en un volumen; copia en el formato de `setup backup` (`scripts/copia_docker.py`); se BORRA el
origen (contenedor y volumen) y `scripts/prueba_recuperacion.py` restaura en un entorno limpio, comprueba
filas, ficheros y cadena y mide RTO/RPO. Se salta si no hay Docker. Unos 2-3 min (las migraciones).
"""
from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))

import prueba_recuperacion as dr  # noqa: E402
from copia_docker import FICHEROS, verificar  # noqa: E402

pytestmark = pytest.mark.skipif(not dr.docker_disponible(), reason="Docker no responde")

SIEMBRA = """
import os, uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import app.models  # noqa: F401 (todos los modelos)
from app.models.mfa import Organization
from app.services.audit import audit_log
motor = create_engine(os.environ["DATABASE_URL"])
with Session(motor) as db:
    oid = str(uuid.uuid4())
    db.add(Organization(id=oid, name="Empresa DR", slug="empresa-dr-" + oid[:8], is_active=True))
    db.flush()
    for i in range(int(os.environ["DR_ENTRADAS"])):
        audit_log(db, None, "DR_PRUEBA", "pruebas", str(i), "fila", organization_id=oid, action_literal=True)
    db.commit()
"""


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _docker(*args, entrada=None) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], stdin=entrada, capture_output=True, check=True)


@pytest.fixture
def origen():
    entorno = dr.EntornoLimpio(dr.AJUSTES["DR_IMAGEN_POSTGRES"], 90)
    with entorno:
        yield entorno


def test_copia_borrado_y_restauracion_limpia(origen, tmp_path, monkeypatch):
    clave = "dr-" + secrets.token_hex(24)
    env = dict(os.environ, DATABASE_URL=origen.url, DATABASE_MIGRATIONS_URL=origen.url, SECRET_KEY=clave,
               CLIENT_PORTAL_SECRET="dr-portal-" + secrets.token_hex(8), PYTHONUTF8="1", DR_ENTRADAS="25")
    r = subprocess.run([sys.executable, "scripts/migrar.py"], cwd=RAIZ, env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    r = subprocess.run([sys.executable, "-c", SIEMBRA], cwd=RAIZ, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    filas_origen = dr.filas_por_tabla(origen)
    _docker("run", "--rm", "-v", f"{origen.volumenes[0]}:/datos", "alpine", "sh", "-c",
            "mkdir -p /datos/org/a && head -c 300000 /dev/urandom > /datos/org/a/doc.bin && echo hola > /datos/b.txt")

    # Copia en el formato de `setup backup`.
    copia = tmp_path / f"contecflow-docker-{datetime.now():%Y%m%d-%H%M%S}"
    copia.mkdir()
    with open(copia / "base.dump", "wb") as f:
        f.write(_docker("exec", origen.contenedor, "pg_dump", "-U", dr.USUARIO_DR, "-d", dr.BASE_DR, "-Fc").stdout)
    with open(copia / FICHEROS, "wb") as f:
        f.write(_docker("run", "--rm", "-v", f"{origen.volumenes[0]}:/datos:ro", "alpine",
                        "tar", "czf", "-", "-C", "/datos", ".").stdout)
    revision = " ".join(origen.psql("select version_num from alembic_version").split())
    (copia / "MANIFIESTO").write_text(
        f"fecha: {copia.name[len('contecflow-docker-'):]}\nmotor: postgresql-docker\nalembic: {revision}\n"
        f"{_sha(copia / 'base.dump')}  base.dump\n{_sha(copia / FICHEROS)}  {FICHEROS}\n", encoding="utf-8")
    verificar(str(copia))

    # Desastre: se borra el origen entero.
    origen.__exit__(None, None, None)
    assert subprocess.run(["docker", "inspect", origen.contenedor], capture_output=True).returncode != 0

    monkeypatch.setenv("SECRET_KEY", clave)
    time.sleep(1)
    acta = dr.prueba(copia)
    c = acta["comprobaciones"]
    assert c["alembic"]["ok"], c["alembic"]
    assert acta["filas_por_tabla"] == filas_origen
    assert c["ficheros"][FICHEROS]["copia"] == [2, 300005]
    assert c["ficheros"][FICHEROS]["ok"]
    assert c["cadena_auditoria"].get("verificada") and c["cadena_auditoria"]["empresas_rotas"] == 0, c["cadena_auditoria"]
    assert c["cadena_auditoria"]["filas"] >= 25
    assert acta["resultado"] == "apto", acta
    ruta = dr.guardar_acta(acta, tmp_path / "actas-dr")
    print(ruta.read_text(encoding="utf-8"))


def _contenedores_dr() -> set[str]:
    salida = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}"], capture_output=True, text=True).stdout
    return {n for n in salida.split() if n.startswith("contecflow-dr-")}


def test_copia_alterada_no_se_restaura(tmp_path):
    # 14-12-2026 (punto 62): se comparan los contenedores de antes y de después. Un entorno de una prueba anterior
    # cortada a mano (sin pasar por `EntornoLimpio.__exit__`) hacía fallar esta, que no crea ninguno.
    antes = _contenedores_dr()
    copia = tmp_path / "contecflow-docker-20261209-000000"
    copia.mkdir()
    (copia / "base.dump").write_bytes(b"x")
    with __import__("tarfile").open(copia / FICHEROS, "w:gz"):
        pass
    (copia / "MANIFIESTO").write_text(f"fecha: 20261209-000000\nalembic: x\n{'0' * 64}  base.dump\n"
                                      f"{_sha(copia / FICHEROS)}  {FICHEROS}\n", encoding="utf-8")
    with pytest.raises(Exception, match="huella"):
        dr.prueba(copia)
    assert _contenedores_dr() <= antes   # la copia alterada se rechaza antes de crear el entorno
