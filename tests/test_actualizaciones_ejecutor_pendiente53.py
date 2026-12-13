"""PENDIENTE 53: prueba de punta a punta del ejecutor de actualizaciones con versiones reales generadas aquí.

Se crea un repositorio git con varias etiquetas, se empaqueta cada una con `git archive` (igual que
`scripts/release.py`), se escribe su manifiesto con el SHA-256 del paquete y se firma con una clave Ed25519 de
prueba (formato SSHSIG de `ssh-keygen -Y sign`). La instalación es una carpeta con su `.env`, base SQLite real,
`uploads/` y los firmantes permitidos; la salud la sirve un HTTP local que lee la instalación. Se comprueba la
actualización completa, la política N-1, la firma y la vuelta atrás automática (fallo en la migración y en la salud).
La prueba en un servidor real (Docker y PostgreSQL) es la del PENDIENTE 62.
"""
from __future__ import annotations

import hashlib
import http.server
import json
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import threading
from pathlib import Path

import pytest

from app.services.actualizaciones import ejecutor as eje
from app.services.actualizaciones import firma as fir
from app.services.actualizaciones import origen as ori

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="hace falta git para generar las versiones")

SECRETO = "secreto-de-prueba-de-la-instalacion"

MIGRAR = '''import os, sqlite3, sys
url = [l.split("=", 1)[1].strip() for l in open(".env", encoding="utf-8") if l.startswith("DATABASE_URL=")][0]
con = sqlite3.connect(url.split("///", 1)[1])
con.execute("create table if not exists versiones (v text)")
con.execute("insert into versiones values (?)", (open("VERSION.txt").read().strip(),))
con.commit()
con.close()
sys.exit(1 if os.path.exists("FALLA_MIGRACION") else 0)
'''


def _clave() -> bytes:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    return Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                                      serialization.NoEncryption())


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=pruebas@contecflow.local", "-c", "user.name=Pruebas",
                    "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], cwd=repo, check=True,
                   capture_output=True)


def _escribir(repo: Path, ficheros: dict) -> None:
    for rel, contenido in ficheros.items():
        ruta = repo / rel
        if contenido is None:
            ruta.unlink(missing_ok=True)
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8")


def _publicar(repo: Path, origen: Path, version: str, clave: bytes, *, alterar_paquete=False) -> None:
    """Lo que deja `scripts/release.py publicar` en versiones/<v>/, más la firma del manifiesto."""
    carpeta = origen / version
    carpeta.mkdir(parents=True)
    paquete = carpeta / f"contecflow-{version}.tar.gz"
    subprocess.run(["git", "archive", "--format=tar.gz", f"--prefix=contecflow-{version}/", "-o", str(paquete), version],
                   cwd=repo, check=True)
    manifiesto = {"formato": 1, "producto": "contecflow", "version": version, "fecha": "2026-12-09T00:00:00+00:00",
                  "artefactos": [{"nombre": paquete.name, "sha256": hashlib.sha256(paquete.read_bytes()).hexdigest(),
                                  "bytes": paquete.stat().st_size}]}
    contenido = json.dumps(manifiesto, ensure_ascii=False, indent=2).encode()
    (carpeta / ori.MANIFIESTO).write_bytes(contenido)
    (carpeta / ori.FIRMA).write_text(fir.firmar(contenido, clave), encoding="utf-8")
    (carpeta / ori.NOTAS).write_text(f"Mejoras de {version}", encoding="utf-8")
    if alterar_paquete:
        with open(paquete, "ab") as f:
            f.write(b"\0")


class _Salud(http.server.BaseHTTPRequestHandler):
    instalacion: Path

    def do_GET(self):  # noqa: N802
        bien = (self.instalacion / "salud.txt").read_text(encoding="utf-8").strip() == "ok"
        self.send_response(200 if bien else 503)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ok" if bien else "error"}).encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    clave, clave_ajena = _clave(), _clave()
    firmantes = fir.linea_de_firmante("publica@contecflow.local", clave) + "\n"
    repo, origen, inst = tmp_path / "repo", tmp_path / "origen", tmp_path / "instalacion"
    repo.mkdir()
    _git(repo, "init", "-q")
    comunes = {"scripts/migrar.py": MIGRAR, "versiones/firmantes_permitidos": firmantes, "salud.txt": "ok\n",
               ".gitignore": "datos.db\nuploads/\nbackups/\n.env\n"}
    versiones = {
        "v1.0.0": {**comunes, "VERSION.txt": "v1.0.0", "app.txt": "uno", "retirado.txt": "se va en la 1.1"},
        "v1.1.0": {"VERSION.txt": "v1.1.0", "app.txt": "uno punto uno", "retirado.txt": None, "nuevo.txt": "nuevo"},
        "v2.0.0": {"VERSION.txt": "v2.0.0", "app.txt": "dos", "FALLA_MIGRACION": "x", "otro.txt": "solo en la 2"},
        "v3.0.0": {"VERSION.txt": "v3.0.0", "app.txt": "tres", "FALLA_MIGRACION": None},
    }
    for v, ficheros in versiones.items():
        _escribir(repo, ficheros)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", v)
        _git(repo, "tag", v)
    for v in versiones:
        _publicar(repo, origen, v, clave)
    # Instalación en la v1.0.0 como la deja setup (clon git): la primera actualización sabe qué ficheros traía la
    # versión instalada por `git ls-files`; las siguientes, por `instalada.json`. Más su .env, base y ficheros.
    subprocess.run(["git", "clone", "-q", str(repo), str(inst)], check=True, capture_output=True)
    _git(inst, "checkout", "-q", "v1.0.0")
    base = inst / "datos.db"
    sqlite3.connect(base).execute("create table versiones (v text)").connection.commit()
    (inst / "uploads").mkdir()
    (inst / "uploads" / "contrato.pdf").write_text("datos del cliente", encoding="utf-8")
    (inst / ".env").write_text(f"DATABASE_URL=sqlite:///{base}\nSECRET_KEY={SECRETO}\n", encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{base}")
    monkeypatch.setenv("UPLOAD_DIR", str(inst / "uploads"))
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "copias"))
    for k in ("AWS_S3_ENDPOINT_URL", "AWS_S3_BUCKET"):
        monkeypatch.delenv(k, raising=False)

    _Salud.instalacion = inst
    servidor = http.server.HTTPServer(("127.0.0.1", 0), _Salud)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    ajustes = {
        "ACTUALIZACIONES_ORIGEN": str(origen), "ACTUALIZACIONES_DIR": "backups/actualizaciones",
        "ACTUALIZACIONES_FIRMANTES": "versiones/firmantes_permitidos", "ACTUALIZACIONES_MODO": "local",
        "ACTUALIZACIONES_CMD_MIGRAR": f'"{sys.executable}" scripts/migrar.py',
        "ACTUALIZACIONES_CMD_PARAR": f'"{sys.executable}" -c "pass"',
        "ACTUALIZACIONES_CMD_REINICIO": f'"{sys.executable}" -c "pass"',
        "ACTUALIZACIONES_URL_SALUD": f"http://127.0.0.1:{servidor.server_port}/health",
        "ACTUALIZACIONES_SALUD_INTENTOS": 2, "ACTUALIZACIONES_SALUD_ESPERA_S": 0, "ACTUALIZACIONES_TIMEOUT_S": 10,
        "ACTUALIZACIONES_PASO_TIMEOUT_S": 120, "ACTUALIZACIONES_MAX_MB": 50, "ACTUALIZACIONES_COPIAS_CONSERVAR": 3,
        "ACTUALIZACIONES_CONSERVAR": ".env,.git,backups,uploads", "SECRET_KEY": SECRETO, "VERSION": "v1.0.0",
        "BACKEND_URL": "",
    }
    yield {"inst": inst, "origen": origen, "repo": repo, "ajustes": ajustes, "clave": clave, "clave_ajena": clave_ajena,
           "base": base, "tmp": tmp_path}
    servidor.shutdown()


def _orden(desde, hasta, n=1, propone="persona-a", aprueba="persona-b", secreto=SECRETO):
    return eje.firmar_orden({"id": f"sol{n}", "codigo": f"ACT-{n:04d}", "desde": desde, "hasta": hasta,
                             "propuesta_por": propone, "aprobada_por": aprueba, "aprobada_el": "2026-12-09"}, secreto)


def _filas(base):
    return [r[0] for r in sqlite3.connect(base).execute("select v from versiones order by rowid")]


def _pasos(e, sol):
    return [(d["paso"], d["estado"]) for d in eje.leer_diario(eje.carpeta_de_trabajo(e["inst"], e["ajustes"]), sol)]


def test_actualizacion_completa_n1_y_vuelta_atras(entorno):
    e = entorno
    inst, aj = e["inst"], e["ajustes"]
    trabajo = eje.carpeta_de_trabajo(inst, aj)

    # 1) v1.0.0 → v1.1.0: todos los pasos bien.
    r = eje.aplicar(inst, aj, _orden("v1.0.0", "v1.1.0", 1))
    assert r["estado"] == "completada", eje.leer_diario(trabajo, "sol1")
    assert [p for p, s in _pasos(e, "sol1") if s == "ok"] == list(eje.PASOS)
    assert (inst / "app.txt").read_text() == "uno punto uno"
    assert (inst / "nuevo.txt").exists() and not (inst / "retirado.txt").exists()
    assert (inst / "uploads" / "contrato.pdf").read_text() == "datos del cliente"
    assert "SECRET_KEY" in (inst / ".env").read_text()
    assert _filas(e["base"]) == ["v1.1.0"]
    assert eje.leer_instalada(inst, aj)["version"] == "v1.1.0"
    assert any(d.get("firmante") == "publica@contecflow.local" for d in eje.leer_diario(trabajo, "sol1"))

    # 2) N-1: desde la 1.1 no se puede ir a la 3 (hay que pasar por la 2). No toca nada.
    r = eje.aplicar(inst, aj, _orden("v1.1.0", "v3.0.0", 2))
    assert r["estado"] == "fallida" and r["paso"] == "descarga" and "N-1" in r["motivo"]
    assert (inst / "app.txt").read_text() == "uno punto uno"

    # 3) v2.0.0 cuya migración falla: vuelve atrás sola (ficheros y base).
    r = eje.aplicar(inst, aj, _orden("v1.1.0", "v2.0.0", 3))
    assert r["estado"] == "revertida" and r["paso"] == "migracion", eje.leer_diario(trabajo, "sol3")
    assert [p for p, s in _pasos(e, "sol3") if s == "ok"][-4:] == list(eje.PASOS_DE_VUELTA)
    assert (inst / "app.txt").read_text() == "uno punto uno"
    assert not (inst / "otro.txt").exists() and not (inst / "FALLA_MIGRACION").exists()
    assert _filas(e["base"]) == ["v1.1.0"], "la fila que escribió la migración fallida tiene que desaparecer"
    assert eje.leer_instalada(inst, aj)["version"] == "v1.1.0"


def test_salud_mala_vuelve_atras(entorno):
    e = entorno
    inst, aj = e["inst"], e["ajustes"]
    _escribir(e["repo"], {"salud.txt": "mal\n", "VERSION.txt": "v1.0.1"})
    _git(e["repo"], "commit", "-qam", "v1.0.1")
    _git(e["repo"], "tag", "v1.0.1")
    _publicar(e["repo"], e["origen"], "v1.0.1", e["clave"])
    r = eje.aplicar(inst, aj, _orden("v1.0.0", "v1.0.1", 7))
    assert r["estado"] == "revertida" and r["paso"] == "salud"
    assert (inst / "salud.txt").read_text().strip() == "ok"
    assert (inst / "VERSION.txt").read_text() == "v1.0.0"
    assert _filas(e["base"]) == []


def test_firma_y_huella_se_comprueban(entorno):
    e = entorno
    inst, aj = e["inst"], e["ajustes"]
    # Paquete alterado después de firmar el manifiesto.
    _escribir(e["repo"], {"VERSION.txt": "v1.0.2"})
    _git(e["repo"], "commit", "-qam", "v1.0.2")
    _git(e["repo"], "tag", "v1.0.2")
    _publicar(e["repo"], e["origen"], "v1.0.2", e["clave"], alterar_paquete=True)
    r = eje.aplicar(inst, aj, _orden("v1.0.0", "v1.0.2", 8))
    assert r["estado"] == "fallida" and r["paso"] == "verificacion" and "SHA-256" in r["motivo"]
    # Manifiesto firmado por alguien que no está en los firmantes permitidos de la instalación.
    _escribir(e["repo"], {"VERSION.txt": "v1.0.3"})
    _git(e["repo"], "commit", "-qam", "v1.0.3")
    _git(e["repo"], "tag", "v1.0.3")
    _publicar(e["repo"], e["origen"], "v1.0.3", e["clave_ajena"])
    r = eje.aplicar(inst, aj, _orden("v1.0.0", "v1.0.3", 9))
    assert r["estado"] == "fallida" and "firmantes permitidos" in r["motivo"]
    assert (inst / "VERSION.txt").read_text() == "v1.0.0"


def test_la_orden_tiene_que_ser_de_la_instalacion_y_con_sod(entorno):
    e = entorno
    inst, aj = e["inst"], e["ajustes"]
    r = eje.aplicar(inst, aj, _orden("v1.0.0", "v1.1.0", 10, secreto="otro-secreto"))
    assert r["estado"] == "fallida" and r["paso"] == "orden" and "firma" in r["motivo"]
    r = eje.aplicar(inst, aj, _orden("v1.0.0", "v1.1.0", 11, propone="misma", aprueba="misma"))
    assert r["estado"] == "fallida" and "separación de funciones" in r["motivo"]
    r = eje.aplicar(inst, aj, _orden("v0.9.0", "v1.1.0", 12))
    assert r["estado"] == "fallida" and "solicitud era desde" in r["motivo"]
    assert (inst / "app.txt").read_text() == "uno"


def test_pendientes_bloqueo_y_cli(entorno):
    e = entorno
    inst, aj = e["inst"], e["ajustes"]
    trabajo = eje.carpeta_de_trabajo(inst, aj)
    eje.escribir_orden(trabajo, _orden("v1.0.0", "v1.1.0", 20))
    assert [o["codigo"] for o in eje.ordenes_pendientes(trabajo)] == ["ACT-0020"]
    with eje.Bloqueo(trabajo):
        with pytest.raises(eje.PasoFallido):
            eje.aplicar_pendientes(inst, aj)
    resultados = eje.aplicar_pendientes(inst, aj)
    assert [r["estado"] for r in resultados] == ["completada"]
    assert eje.ordenes_pendientes(trabajo) == []


def test_paquete_con_ruta_fuera_se_rechaza(tmp_path):
    malo = tmp_path / "malo.tar.gz"
    with tarfile.open(malo, "w:gz") as t:
        f = tmp_path / "x"
        f.write_text("x")
        t.add(f, arcname="contecflow-v1.0.0/../../fuera.txt")
    with pytest.raises(eje.PasoFallido):
        eje.extraer_paquete(malo, tmp_path / "dest", "v1.0.0")
